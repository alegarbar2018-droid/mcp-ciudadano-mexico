"""A quién le toca: quién hizo el hecho, dónde fue y quién da el servicio."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from mcp_ciudadano_mexico.competencia import (institucion_nombrada,
                                              puntuar)
from mcp_ciudadano_mexico.server import Almacen

GUADALAJARA = ("Jalisco", "Guadalajara")
CONTRALORIA = "mun-14039-area-contraloria"


class ConAlmacen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Almacen(":memory:")

    @classmethod
    def tearDownClass(cls):
        cls.a.conn.close()

    def rutear(self, frase, lugar=GUADALAJARA):
        return self.a.identificar_competencia(frase, *lugar)

    def revisar(self, casos, lugar=GUADALAJARA):
        for frase, esperado in casos:
            with self.subTest(frase=frase, lugar=lugar):
                self.assertEqual(
                    self.rutear(frase, lugar)["responsable"]["id"], esperado)


class TestQuienLoHizo(ConAlmacen):
    def test_la_institucion_de_la_victima_no_es_la_senalada(self):
        self.revisar((
            ("Mi papá es jubilado de Pemex y un policía municipal lo golpeó",
             "ent-14-cedh"),
            ("Mi esposo es militar y un policía municipal lo golpeó",
             "ent-14-cedh"),
            ("Trabajo en la CFE y el policía municipal me golpeó",
             "ent-14-cedh"),
            ("Un policía me golpeó y me quitó mi INE",
             "ent-14-cedh"),
            ("Le enseñé mi INE y el policía municipal me golpeó",
             "ent-14-cedh"),
            ("Saliendo del IMSS un policía municipal me golpeó",
             "ent-14-cedh"),
            ("Soy pensionada del IMSS, un inspector municipal me pidió una "
             "mordida por mi puesto", CONTRALORIA),
            ("Le di mi INE al inspector municipal y me pidió una mordida",
             CONTRALORIA),
            ("Trabajo en la CFE y en el ayuntamiento me pidieron una "
             "mordida", CONTRALORIA)))

    def test_si_es_la_unica_o_la_senalada_si_cuenta(self):
        self.revisar((
            ("Soy militar y un superior me golpeó", "cndh"),
            ("Soy pensionado del IMSS y me pidieron una mordida en la "
             "ventanilla", "anticorrupcion"),
            ("Trabajo en la CFE y mi jefe me pidió una mordida",
             "anticorrupcion"),
            ("Fui al IMSS y me pidieron una mordida, ya le avisé al "
             "ayuntamiento", "anticorrupcion"),
            ("Trabajo en el ayuntamiento y mi jefe me pidió una mordida, ya "
             "le avisé al SAT", CONTRALORIA),
            ("Quiero denunciar a la Guardia Nacional porque me golpeó, el "
             "ayuntamiento no hace nada", "cndh")))

    def test_en_salud_cuenta_la_institucion_de_la_persona(self):
        self.revisar((
            ("Soy derechohabiente del ISSSTE y no me dan mi pensión, el "
             "gobierno del estado no ayuda", "issste"),))

    def test_el_trabajo_de_la_persona_no_cambia_el_tema(self):
        for frase, tema in (
                ("Trabajo en la CFE y me despidieron", "laboral"),
                ("Trabajo en Pemex y no hay luz en mi casa", "electricidad"),
                ("Trabajo en el IMSS", "seguridad_social")):
            with self.subTest(frase=frase):
                self.assertEqual(puntuar(frase)[0]["tema"], tema)


class TestEnElMunicipioDe(ConAlmacen):
    def test_la_informacion_se_pide_a_ese_ayuntamiento(self):
        self.revisar((("Solicité información en la alcaldía de Coyoacán y no "
                       "contestan", "mun-09003"),), ("CDMX", "Coyoacán"))
        self.revisar((("Quiero saber cuánto gastaron en el municipio de "
                       "Coatzacoalcos en la feria", "mun-30039"),),
                     ("Veracruz", "Coatzacoalcos"))

    def test_en_una_mordida_solo_dice_el_lugar(self):
        toluca = ("Estado de México", "Toluca")
        r = self.rutear("Me pidieron mordida en el municipio de Toluca",
                        toluca)
        self.assertIsNone(r["responsable"]["id"])
        self.assertIn("institución", r["datos_faltan"][0])

    def test_otra_institucion_tiene_preferencia(self):
        inst = institucion_nombrada(
            "en el municipio de Tala el IMSS me pidió una mordida")
        self.assertEqual((inst["nombre"], inst["solo_lugar"]),
                         ("IMSS", False))
        self.assertTrue(institucion_nombrada(
            "en el municipio de Tala me pidieron dinero")["solo_lugar"])


class TestNombresDeLugar(ConAlmacen):
    def test_quemar_basura_es_del_municipio_aunque_el_lugar_diga_rio(self):
        self.revisar((
            ("Queman basura en Bosques de la Victoria", "mun-14039"),
            ("Queman basura en Lagunas de Chapultepec", "mun-14039"),
            ("Queman basura en la avenida de los Bosques", "mun-14039"),
            ("Queman basura en la calle de la Laguna", "mun-14039"),
            ("Queman llantas en la ladrillera cerca del río", "mun-14039"),
            ("Una fábrica echa humo negro en Río Churubusco 120", None)))

    def test_el_dano_al_rio_o_al_bosque_si_cuenta(self):
        self.revisar((
            ("Queman el bosque", "profepa"),
            ("La fábrica echa humo y tira desechos al río", "conagua"),
            ("El río huele mal y contamina el aire", "conagua")))

    def test_una_calle_con_nombre_de_institucion(self):
        self.revisar((
            ("Hay baches en la avenida IMSS", "mun-14039"),
            ("Hay baches en la av. IMSS, llevan meses", "mun-14039"),
            ("Hay baches en la avenida Pemex 120", "mun-14039"),
            ("Tiraron cascajo en la calle Fiscalía", "mun-14039"),
            ("Fuga de agua enfrente de la clínica 25 del IMSS", "mun-14039"),
            ("Un policía me golpeó en la calle Soldados", "ent-14-cedh"),
            ("El camión de la basura no pasa desde el lunes en la colonia "
             "Pemex", "mun-14039"),
            # Aquí la institución es quien tiene el problema.
            ("En mi colonia Pemex tiene una fuga de gasolina", "pemex"),
            ("Me atendieron mal en la clínica del IMSS", "imss")))


class TestAgua(ConAlmacen):
    TEXTOS = ("No me llega agua desde hace una semana", "drenaje tapado")

    def test_quien_da_el_servicio(self):
        for lugar, esperado, nombre in (
                (("Baja California", "Tijuana"), "ent-02-agua", "CESPT"),
                (("Baja California", "Playas de Rosarito"), "ent-02-agua",
                 "CESPT"),
                (("Querétaro", "Querétaro"), "ent-22-agua", "(CEA)"),
                (("Querétaro", "San Juan del Río"), "mun-22016-area-odapas",
                 "JAPAM")):
            for texto in self.TEXTOS:
                with self.subTest(lugar=lugar, texto=texto):
                    r = self.rutear(texto, lugar)
                    directo = r["responsable"]
                    self.assertEqual(directo["id"], esperado)
                    self.assertIn(nombre, directo["nombre"])
                    self.assertIsNone(directo["titular"])
                    self.assertRegex(directo["nota"], "[Cc]onfirma")
                    # No se abrió una fuente oficial: nunca «alta».
                    self.assertEqual(r["confianza"], "media")
                    self.assertIn("recibo", r["por_que"])
                    self.assertEqual(
                        self.a.resolver_responsable(esperado)["nombre"],
                        directo["nombre"])

    def test_donde_no_consta_se_pide_mirar_el_recibo(self):
        for municipio in ("Mexicali", "Ensenada", "Tecate", "San Quintín",
                          None):
            for texto in self.TEXTOS:
                with self.subTest(municipio=municipio, texto=texto):
                    r = self.rutear(texto, ("Baja California", municipio))
                    self.assertIsNone(r["responsable"]["id"])
                    self.assertEqual(r["confianza"], "baja")
                    self.assertIn("recibo", r["datos_faltan"][0])
                    self.assertIn("no consta", r["por_que"])

    def test_los_demas_servicios_siguen_en_el_ayuntamiento(self):
        self.revisar((("hay un bache", "mun-02004"),),
                     ("Baja California", "Tijuana"))
        self.revisar((("no hay agua", "mun-14039"),))


class TestTrabajoEnGobierno(ConAlmacen):
    def test_no_se_manda_a_profedet(self):
        for frase in ("Trabajo en el ayuntamiento y me despidieron",
                      "Trabajo en el gobierno del estado y me despidieron",
                      "Soy policía municipal y no me pagan aguinaldo",
                      "Soy maestra estatal y me deben tres quincenas",
                      "Me despidieron del ayuntamiento",
                      "El ayuntamiento de Guadalajara me despidió"):
            with self.subTest(frase=frase):
                r = self.rutear(frase)
                self.assertEqual(r["tema"], "laboral")
                self.assertIsNone(r["responsable"]["id"])
                self.assertEqual(r["confianza"], "baja")
                self.assertIn("por confirmar", r["responsable"]["nombre"])
                self.assertNotIn("ribunal", json.dumps(
                    [r["responsable"], r["por_que"]]))
                self.assertIn("plazos", r["siguiente_paso"])
                self.assertIn("gobierno", r["datos_faltan"][0])
                (caso, opcion), = r["opciones_segun_institucion"].items()
                self.assertIn("empresa", caso)
                self.assertEqual(opcion["id"], "profedet")

    def test_quien_trabaja_en_una_empresa_si_va_a_profedet(self):
        self.revisar([(frase, "profedet") for frase in (
            "Me despidieron de la fábrica", "Mi patrón no me paga",
            "Me despidieron de una tienda en el municipio de Tala",
            "Soy vecina del municipio de Tala y me despidieron",
            "Trabajo en una tienda y el ayuntamiento la clausuró, me "
            "despidieron")])


class TestTemaElegidoYHechosViejos(ConAlmacen):
    def test_elegir_otra_opcion_la_pone_primero(self):
        vistas = 0
        for frase in ("pedí información en el hospital y no me atienden",
                      "el policía me golpeó y me pidió mordida",
                      "me piden mordida para el permiso de mi negocio",
                      "hay un bache y no pasa la basura"):
            for otra in self.rutear(frase)["alternativas"]:
                with self.subTest(frase=frase, tema=otra["tema"]):
                    r = self.rutear(f"{frase}\ntema: {otra['tema']}")
                    self.assertEqual(r["tema"], otra["tema"])
                    self.assertEqual(r["confianza_tema"], "alta")
                    vistas += 1
        self.assertGreater(vistas, 3)

    def test_lo_que_se_cayo_hace_tiempo_es_una_reparacion(self):
        for frase, tema in (
                ("el techo de la escuela se cayo el año pasado", "escuela"),
                ("el techo de la cancha se cayo hace un año y no la "
                 "arreglan", "parques_mercados"),
                ("el puente se cayo hace dos años y no lo reconstruyen",
                 "proteccion_civil"),
                ("hace una semana se cayo un poste y no viene la cfe",
                 "electricidad"),
                # Sigue pasando, o acaba de pasar.
                ("desde hace un año el techo de la escuela se esta cayendo",
                 "proteccion_civil"),
                ("se cayo el techo de la escuela", "proteccion_civil")):
            with self.subTest(frase=frase):
                self.assertEqual(puntuar(frase)[0]["tema"], tema)


if __name__ == "__main__":
    unittest.main()
