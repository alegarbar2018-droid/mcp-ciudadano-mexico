"""Cada ayuntamiento reparte el trabajo como dice su reglamento."""

import os
import re
import sys
import unittest
from datetime import date
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(__file__))
from test_directorio import ConAlmacen as Base  # antes: también abre src

from mcp_ciudadano_mexico.ruteo import REPARTO_LOCAL
from mcp_ciudadano_mexico.store import Almacen
from mcp_ciudadano_mexico.temas import TEMAS

NEZA = {"estado": "Estado de México", "municipio": "Nezahualcóyotl"}
EN_NEZA = {
    "El semáforo no sirve": "seguridad",
    "Me pusieron una multa injusta de tránsito": "seguridad",
    "Las rayas del cruce ya no se ven": "servicios-publicos",
    "Hay un coche abandonado en mi calle": "movilidad",
    "Pusieron un puesto que tapa la banqueta": "movilidad",
    "Los vendedores ambulantes no dejan pasar": "movilidad",
    "Quiero poner un puesto": "movilidad",
    "Los baños del mercado no sirven": "fomento-economico",
    "El tianguis tapa mi cochera": "fomento-economico",
    "Quiero abrir un negocio": "fomento-economico",
    "Un bar sin permiso abrió junto a mi casa": "fomento-economico",
    "El panteón está abandonado": "secretaria-ayuntamiento",
    "Hay un perro abandonado": "medio-ambiente",
    "cerraron la calle con una pluma los vecinos": "movilidad",
    "vecinos apartan lugar con botes en la calle": "movilidad",
    "me multaron injustamente": "seguridad",
    # Como lo escribe la gente, con todo y faltas.
    "hay un bachesote en av pantitlan": "obras-publicas",
    "ay un oyo grandote en la calle 7": "obras-publicas",
    "se inunda toda la calle cuando llueve": "odapas",
    "no ay agua en mi casa desde el lunes": "odapas",
    "no a pasado la basura en toda la semana": "servicios-publicos",
    "me multaron en mi negocio": "fomento-economico",
    "en el dif no me quieren atender": "dif",
    "quiero terapia en el dif": "dif",
    # Lo que no cambia, aunque comparta palabras.
    "Falta un tope": "movilidad",
    "Hay un bache": "obras-publicas",
    "El parque junto al mercado está descuidado": "servicios-publicos",
    "No hay luz en el parque": "servicios-publicos",
    "El vecino construye un local sin permiso": "desarrollo-urbano",
}


class TestReparto(Base):
    def quien(self, texto, **lugar):
        return self.a.identificar_competencia(texto, **(lugar or NEZA))

    def test_en_neza_manda_su_reglamento(self):
        for texto, area in EN_NEZA.items():
            with self.subTest(texto):
                self.assertEqual(self.quien(texto)["responsable"]["id"],
                                 f"mun-15058-area-{area}")

    def test_la_mordida_de_una_patrulla_no_es_extorsion(self):
        r = self.quien("la patrulla me pidió dinero para no llevarme")
        self.assertEqual((r["tema"], r["emergencia"]), ("corrupcion", None))
        r = self.quien("un policía municipal me pidió dinero para no llevarme")
        self.assertEqual(r["responsable"]["id"], "mun-15058-area-contraloria")
        for texto in ("me piden dinero para no llevarse a mi hijo",
                      "unos policías me piden dinero o me matan"):
            self.assertEqual(self.quien(texto)["emergencia"]["tipo"],
                             "extorsion", texto)

    def test_un_riesgo_en_el_dif_no_se_manda_al_dif(self):
        for texto in ("en el DIF maltratan a los niños",
                      "el DIF me quitó a mis hijos"):
            self.assertEqual(self.quien(texto)["responsable"]["id"],
                             "ent-15-proteccion-ninez", texto)
        r = self.quien("en el DIF no me quieren atender",
                       estado="Jalisco", municipio="Guadalajara")
        self.assertEqual(r["responsable"]["nombre"], "DIF de tu municipio")

    def test_dice_el_articulo_y_no_la_oficina_usual(self):
        r = self.quien("Quiero abrir un negocio")
        self.assertIn("artículo 103", r["por_que"])
        self.assertIn("Fomento Económico", r["rol_directo"])
        self.assertTrue(r["responsable"]["titular"])

    def test_la_carta_va_a_la_misma_oficina(self):
        b = self.a.crear_borrador(
            "arreglar", "El semáforo no sirve", tema="vialidad",
            delicado=False, **NEZA)
        self.assertIn("Comisaría", b["texto"].split("\n")[0])

    def test_no_se_aplica_en_otro_municipio(self):
        for lugar in ({"estado": "Jalisco", "municipio": "Guadalajara"},
                      {"estado": "Estado de México", "municipio": "Toluca"}):
            r = self.quien("El semáforo no sirve", **lugar)
            self.assertNotIn("15058", r["responsable"]["id"])
            self.assertNotIn("Reglamento Orgánico", r["por_que"])


class TestDatos(unittest.TestCase):
    def test_cada_regla_tiene_oficina_articulo_y_cita(self):
        a = Almacen(":memory:")
        for municipio, suyo in REPARTO_LOCAL.items():
            url = urlsplit(suyo["fuente_url"])
            self.assertTrue(url.scheme == "https"
                            and url.hostname.endswith(".gob.mx"))
            self.assertLessEqual(date.fromisoformat(suyo["reformado_en"]),
                                 date.fromisoformat(suyo["consultado_en"]))
            for r in suyo["reglas"]:
                with self.subTest(r["articulo"], area=r["area"]):
                    ficha = a.resolver_responsable(
                        f"{municipio}-area-{r['area']}")
                    self.assertTrue(ficha["contacto"]["email"])
                    self.assertLessEqual(set(r["temas"]), set(TEMAS))
                    self.assertTrue(r["cita"] and r["atiende"])
                    for campo in ("dice", "salvo"):
                        re.compile(r.get(campo, ""))


if __name__ == "__main__":
    unittest.main()
