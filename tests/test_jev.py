import json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from mcp_ciudadano_mexico.jev import (cargar_catalogo_jev, construir_request,
    candidatos_etapa2, clasificar_con_jev, fallback_palabras_clave, resumen_catalogo_jev)
from mcp_ciudadano_mexico.store import Almacen

class TestCatalogoJev(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.load(open(os.path.join(os.path.dirname(__file__), "..", "src/mcp_ciudadano_mexico/catalogo_jev.json"), encoding="utf-8"))

    def test_conteos_cruzados(self):
        c = self.doc["cobertura"]
        self.assertEqual(c["temas"], 26)
        self.assertEqual(c["nodos_nacionales"], 2766)
        self.assertEqual(c["funcionarios_en_personas_json"], 240)
        self.assertEqual(c["funcionarios_enlazados"], 240)
        self.assertEqual(c["nodos_titular_pendiente"], 2542)
        self.assertGreaterEqual(c["palabras_clave"], 450)
        self.assertGreaterEqual(c["roles"], 100)
        self.assertEqual(len(self.doc["nodos"]), 2766)
        self.assertEqual(len(self.doc["funcionarios"]), 240)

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
        self.assertEqual(resumen_catalogo_jev()["temas"], 26)

    def test_sin_inventar_contactos(self):
        for f in self.doc["funcionarios"]:
            self.assertTrue(f["fuente"] and f["verificado_en"])
            if not f["contacto"]["email_institucional"]:
                self.assertEqual(f["contacto"]["email_estado"], "pendiente_verificacion")
        self.assertEqual(sum(1 for n in self.doc["nodos"]
                             if n["contacto"]["cuenta_publica_institucional"]), 5)

if __name__ == "__main__":
    unittest.main()
