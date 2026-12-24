import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from mcp_ciudadano_mexico.catalogo import leer_json
from mcp_ciudadano_mexico.jev import (candidatos_etapa2, cargar_catalogo_jev,
                                      clasificar_con_jev, construir_request,
                                      fallback_palabras_clave)
from mcp_ciudadano_mexico.store import Almacen
from mcp_ciudadano_mexico.temas import TEMAS


class TestCatalogoJev(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = cargar_catalogo_jev()
        cls.nacional = leer_json("catalogo_nacional.json")

    def test_conteos_cruzados(self):
        c = self.doc["cobertura"]
        origen = self.nacional["cobertura"]
        personas = len(leer_json("personas.json")["personas"])
        self.assertEqual({t["id"] for t in self.doc["temas"]}, set(TEMAS))
        self.assertEqual(c["temas"], len(TEMAS))
        self.assertEqual(c["nodos_nacionales"], origen["total_nodos"])
        self.assertEqual(c["funcionarios_en_personas_json"], personas)
        self.assertEqual(len(self.doc["funcionarios"]), personas)
        self.assertEqual(c["nodos_titular_pendiente"], sum(
            n["titular_pendiente"] for n in origen["por_nivel"].values()))
        self.assertEqual(c["palabras_clave"], sum(
            len(frases) for t in TEMAS.values()
            for frases in t["claves"].values()))

    def test_preguntas_openrouter_acotadas(self):
        r = construir_request("Luminaria apagada en Prados de Aragón",
                              "Estado de México", "Nezahualcóyotl", "Prados de Aragón", "57179")
        self.assertEqual(r["model"], "typesafe/jev-1.16")
        self.assertNotIn("OPENROUTER_API_KEY", json.dumps(r))
        for q in r["questions"].values():
            if q["type"] == "choice":
                self.assertTrue(2 <= len(q["criteria"]) <= 255)
            if q["type"] == "score":
                self.assertTrue(2 <= len(q["criteria"]) <= 10)
        tipos = {q["type"] for q in r["questions"].values()}
        self.assertEqual(tipos, {"choice", "score", "noul"})
        etapa2 = candidatos_etapa2("alumbrado", "Estado de México", "Nezahualcóyotl")
        self.assertLessEqual(etapa2["opciones_enviadas"], 255)
        self.assertIn("mun-15058-area-servicios-publicos", etapa2["criteria"])

    def test_fallback_sin_llave(self):
        os.environ.pop("OPENROUTER_API_KEY", None)
        r = clasificar_con_jev("La luminaria de mi calle está apagada",
                               "Estado de México", "Nezahualcóyotl", "Prados de Aragón")
        self.assertEqual(r["fuente_decision"], "fallback_palabras_clave_catalogo_jev")
        self.assertEqual(r["principal"]["tema"], "alumbrado")
        self.assertFalse(r["jev"]["usado"])
        f = fallback_palabras_clave("Me pidieron mordida para la licencia")
        self.assertEqual(f["principal"]["tema"], "corrupcion")

    def test_herramienta_mcp_catalogo_jev(self):
        a = Almacen(":memory:")
        r = a.catalogo_jev(descripcion="Luminaria apagada en Prados de Aragón",
                           estado="Estado de México", municipio="Nezahualcóyotl",
                           colonia="Prados de Aragón", codigo_postal="57179")
        self.assertEqual(r["modelo"], "typesafe/jev-1.16")
        self.assertEqual(r["endpoint_principal"], "https://openrouter.ai/api/v1/decisions")
        self.assertEqual(r["endpoint_alternativo_systemone"], "https://openrouter.ai/api/v1/systemone")
        self.assertFalse(r["resumen"]["llave_configurada"])
        self.assertEqual(r["clasificacion"]["principal"]["tema"], "alumbrado")
        self.assertIn("mun-15058-area-servicios-publicos",
                      r["etapa2_candidatos"]["criteria"])
        self.assertEqual(list(r)[0], "emergencia")
        self.assertNotIn("request_etapa1_sin_llave", r)

    def test_la_peticion_a_openrouter_solo_se_incluye_si_se_pide(self):
        r = Almacen(":memory:").catalogo_jev("Hay un bache",
                                             incluir_request=True)
        self.assertEqual(r["request_etapa1_sin_llave"]["model"],
                         "typesafe/jev-1.16")

    def test_candidatos_solo_del_mismo_lugar(self):
        def ids(*lugar):
            return set(candidatos_etapa2("baches", *lugar)["criteria"])

        self.assertIn("mun-08037", ids("Chihuahua", "Juárez"))
        for ajeno in ("mun-09014", "mun-12001", "mun-15057", "mun-20067"):
            self.assertNotIn(ajeno, ids("Chihuahua", "Juárez"))
        self.assertFalse([i for i in ids(None, None) if i[:4] == "mun-"])
        self.assertNotIn("ent-09", candidatos_etapa2(
            "salud", "México")["criteria"])

    def test_una_respuesta_mala_de_openrouter_usa_el_respaldo(self):
        entorno = {"OPENROUTER_API_KEY": "llave-de-prueba",
                   "MCP_JEV_ENABLED": "1"}
        for cuerpo in (b"[]", b"{}", b"no es json",
                       b'{"answers": {"tema": "baches"}}',
                       b'{"answers": {"tema": {"choice": ["x"],'
                       b' "confidence": 0.9}}}'):
            respuesta = mock.MagicMock()
            respuesta.__enter__.return_value.read.return_value = cuerpo
            with self.subTest(cuerpo=cuerpo), \
                    mock.patch.dict(os.environ, entorno), \
                    mock.patch("urllib.request.urlopen",
                               return_value=respuesta):
                r = clasificar_con_jev("Hay un bache")
                self.assertEqual(r["principal"]["tema"], "baches")
                self.assertFalse(r["jev"]["usado"])
                self.assertNotIn("llave-de-prueba", json.dumps(r))

    def test_sin_inventar_contactos(self):
        for f in self.doc["funcionarios"]:
            self.assertTrue(f["fuente"] and f["verificado_en"])
            if not f["contacto"]["email_institucional"]:
                self.assertEqual(f["contacto"]["email_estado"], "pendiente_verificacion")
        nodos = (self.nacional["nodos_federales_estatales"]
                 + self.nacional["municipios"])
        con_cuenta = {n["id"] for n in nodos
                      if n["contacto"].get("cuenta_publica_institucional")}
        self.assertEqual(len(con_cuenta), 5)


if __name__ == "__main__":
    unittest.main()
