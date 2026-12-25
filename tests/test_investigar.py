"""Revisar a fondo el sitio oficial de una institución."""

import json
import os
import re
import sys
import unittest
from datetime import date
from unittest.mock import patch
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(__file__))

from test_directorio import ConAlmacen as Base  # antes: también abre src

from mcp_ciudadano_mexico import investigar, representacion
from mcp_ciudadano_mexico.errores import ErrorDominio
from mcp_ciudadano_mexico.server import HERRAMIENTAS_REMOTAS, TOOLS
from mcp_ciudadano_mexico.store import Almacen

NOMBRE = "investigar_sitio_oficial"


class TestInvestigar(Base):
    def ver(self, *lugar, **datos):
        return self.a.investigar_sitio_oficial(*lugar, **datos)

    def primeras(self, r, n=3):
        return [s["seccion"] for s in r["que_abrir"][:n]]

    def test_pide_recorrer_todas_las_subpaginas(self):
        pasos = " ".join(self.ver(estado="Jalisco",
                                  municipio="Zapopan")["como_recorrerlo"])
        for idea in ("mapa del sitio", "subpáginas",
                     "hasta que ya no salgan nuevos", "PDF",
                     "no lo evadas"):
            self.assertIn(idea, pasos)

    def test_las_secciones_cambian_con_la_institucion(self):
        for datos, si, no in (
                ({"estado": "Jalisco", "municipio": "Zapopan"},
                 "Cabildo", "Concejo:"),
                ({"estado": "CDMX", "municipio": "Iztapalapa"},
                 "Concejo", "Cabildo"),
                ({"responsable_id": "ent-14-congreso"},
                 "Sesiones y comisiones", "Obra pública"),
                ({"responsable_id": "bienestar"},
                 "Diario Oficial", "Cabildo")):
            with self.subTest(datos=datos):
                todas = " ".join(self.primeras(self.ver(**datos), 99))
                self.assertIn(si, todas)
                self.assertNotIn(no, todas)

    def test_lo_del_tema_va_primero(self):
        zapopan = {"estado": "Jalisco", "municipio": "Zapopan"}
        for tema, seccion in (("baches", "Obra pública"),
                              ("proteccion_civil", "Protección civil"),
                              ("corrupcion", "Contraloría")):
            with self.subTest(tema=tema):
                self.assertIn(seccion, " ".join(self.primeras(
                    self.ver(tema=tema, **zapopan), 2)))
        self.assertEqual(self.ver(tema="tema raro", **zapopan)["que_abrir"],
                         self.ver(**zapopan)["que_abrir"])

    def test_nada_revela_el_problema_en_el_buscador(self):
        r = self.ver(estado="Jalisco", municipio="Zapopan",
                     tema="violencia_familiar")
        self.assertNotIn("violencia", json.dumps(r, ensure_ascii=False))

    def test_sin_sitio_lo_dice(self):
        sin = next(m for m in self.a.catalogo_nacional.municipios
                   if not m["contacto"].get("sitio"))
        r = self.ver(responsable_id=sin["id"])
        self.assertNotIn("sitio", r)
        self.assertIn(".gob.mx", r["sin_sitio"])
        self.assertTrue(all("site:gob.mx" in s["busqueda"]
                            for s in r["que_abrir"]))

    def test_sin_institucion_pregunta(self):
        for datos in ({}, {"responsable_id": "estado-mexicano"},
                      {"municipio": "Benito Juárez"}):
            with self.subTest(datos=datos), self.assertRaises(ErrorDominio):
                self.ver(**datos)

    def test_lo_ya_revisado_llega_con_enlace(self):
        for rid in ("mun-15058", "mun-15058-area-obras-publicas",
                    "mun-15058-area-odapas"):
            with self.subTest(rid=rid):
                visto = self.ver(responsable_id=rid)["ya_revisado"]
                self.assertTrue(visto["encontrado"])
                self.assertIn("confirma", visto["aviso"])
        self.assertNotIn("ya_revisado", self.ver(
            estado="Jalisco", municipio="Zapopan"))

    def test_esta_en_el_servidor_publico(self):
        self.assertIn(NOMBRE, HERRAMIENTAS_REMOTAS)
        t = next(t for t in TOOLS if t["name"] == NOMBRE)
        self.assertTrue(t["annotations"]["readOnlyHint"])

    def test_cabe_en_una_respuesta(self):
        for rid in ("mun-15058", "mun-15058-area-odapas"):
            for tema in (None, *sorted(set().union(
                    *investigar._PRIMERO.values()))):
                r = json.dumps(self.ver(responsable_id=rid, tema=tema),
                               ensure_ascii=False)
                self.assertLess(len(r), 11000, (rid, tema))

    def test_explica_para_que_sirve_lo_que_toca_al_tema(self):
        vistos = self.ver(responsable_id="mun-15058", tema="baches")[
            "ya_revisado"]["encontrado"]
        con_uso = [h["que"] for h in vistos if "sirve_para" in h]
        self.assertTrue(con_uso and "Obras de 2025" in con_uso[0])
        self.assertTrue(all(h["url"] for h in vistos))


class TestCabildo(Base):
    NEZA = {"estado": "Estado de México", "municipio": "Nezahualcóyotl"}

    def carta(self, descripcion="Hay un bache enorme en mi calle",
              delicado=False, **datos):
        return self.a.crear_borrador(
            "arreglar", descripcion, delicado=delicado,
            responsable_id="mun-15058-area-obras-publicas",
            tema=datos.pop("tema", "baches"), **self.NEZA, **datos)

    def test_van_todas_las_personas_y_aparte_de_las_copias(self):
        d = self.carta()["destinatarios"]
        cabildo = d["cabildo"]
        self.assertEqual(len(cabildo["integrantes"]), 14)
        self.assertEqual(cabildo["linea"].count("@neza.gob.mx"), 14)
        self.assertNotIn("regidor", d["linea_cc"])
        self.assertNotIn("Cabildo", json.dumps(d["sin_correo"]))
        self.assertIn("adolfopresidente@neza.gob.mx", d["linea_cc"])

    def test_dice_como_hablar_en_la_sesion_abierta(self):
        h = self.carta()["destinatarios"]["cabildo"]["hablar_en_sesion"]
        self.assertIn("sin voto", h["que_es"])
        self.assertIn("tema fijo", h["cuidado"])
        self.assertTrue(h["requisitos"])
        self.assertTrue(urlsplit(h["fuente_url"]).hostname.endswith(
            ".gob.mx"))

    def test_no_se_ofrece_si_expone_a_la_persona(self):
        for datos in ({"delicado": True}, {"copias": False},
                      {"tema": "corrupcion", "descripcion":
                       "El director de obras me pidió dinero para arreglar"}):
            with self.subTest(datos=datos):
                self.assertNotIn(
                    "cabildo", self.carta(**datos).get(
                        "destinatarios", {}))

    def test_no_se_dan_cuando_ya_termino_su_periodo(self):
        with patch.object(representacion, "hoy",
                          return_value=date(2028, 1, 1)):
            self.assertIsNone(representacion.cabildo_de("mun-15058"))

    def test_datos_completos_oficiales_y_sin_partido(self):
        for mun, c in representacion._CABILDOS.items():
            self.assertTrue(urlsplit(c["fuente_url"]).hostname.endswith(
                ".gob.mx"))
            correos = [p["email"] for p in c["integrantes"]]
            self.assertEqual(len(correos), len(set(correos)))
            for p in c["integrantes"]:
                self.assertEqual(set(p),
                                 {"cargo", "nombre", "email", "telefono"})
                self.assertTrue(p["email"].endswith(".gob.mx"), mun)


class TestSitiosRevisados(unittest.TestCase):
    def test_cada_hallazgo_es_oficial_y_util(self):
        a = Almacen(":memory:")
        for s in investigar.SITIOS:
            self.assertIsNotNone(a.resolver_responsable(s["de"]))
            date.fromisoformat(s["revisado_en"])
            self.assertTrue(s["alcance"])
            urls = [h["url"] for h in s["encontrado"]]
            self.assertEqual(len(urls), len(set(urls)))
            for h in s["encontrado"]:
                with self.subTest(h=h["que"]):
                    u = urlsplit(h["url"])
                    self.assertEqual(u.scheme, "https")
                    self.assertTrue(u.hostname.endswith(".gob.mx"))
                    self.assertIn(h["seccion"], investigar.SECCIONES)
                    self.assertTrue(h["sirve_para"])
                    if "fecha" in h:
                        date.fromisoformat(h["fecha"])
                    self.assertIsNone(re.search(r"@", h["que"]))

    def test_el_documento_que_explica_el_recorrido_existe(self):
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.assertTrue(os.path.isfile(
            os.path.join(raiz, "docs", "investigar-un-sitio.md")))


class TestSkill(unittest.TestCase):
    def test_solo_nombra_lo_que_existe(self):
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ruta = os.path.join(raiz, ".claude", "skills", "ciudadano-mexico",
                            "SKILL.md")
        with open(ruta, encoding="utf-8") as f:
            _, cabecera, cuerpo = f.read().split("---\n", 2)
        self.assertIn("name: ciudadano-mexico\n", cabecera)
        descripcion = re.search(r"description: (.+)", cabecera)[1]
        self.assertLessEqual(len(descripcion), 1024)
        self.assertNotIn(": ", descripcion)  # rompería la cabecera
        citados = re.findall(r"`([\w./-]+)`", cuerpo)
        for archivo in (c for c in citados if "/" in c):
            self.assertTrue(os.path.isfile(os.path.join(raiz, archivo)))
        for nombre in ("identificar_competencia", "crear_borrador", NOMBRE,
                       "solicitar_directorio"):
            self.assertIn(nombre, citados)
            self.assertIn(nombre, HERRAMIENTAS_REMOTAS)


if __name__ == "__main__":
    unittest.main()
