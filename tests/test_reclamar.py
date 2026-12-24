"""Reclamar que no publican o que no entregan la información."""

import json
import os
import re
import sys
import unittest
from datetime import date
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(__file__))

from test_directorio import ConAlmacen as Base  # antes: también abre src

from mcp_ciudadano_mexico import reclamar
from mcp_ciudadano_mexico.errores import ErrorDominio
from mcp_ciudadano_mexico.server import HERRAMIENTAS, HERRAMIENTAS_REMOTAS
from mcp_ciudadano_mexico.territorio import ESTADOS

NEZA = {"estado": "Estado de México", "municipio": "Nezahualcóyotl"}
GDL = {"estado": "Jalisco", "municipio": "Guadalajara"}


class TestReclamar(Base):
    def denuncia(self, que="los contratos de bacheo de 2026",
                 donde="en su página, el 23 de diciembre", **datos):
        return self.a.reclamar_transparencia(
            "no_publican", que, donde_busco=donde, **(datos or NEZA))

    def recurso(self, paso="no_contestaron", **datos):
        return self.a.reclamar_transparencia(
            paso, "el contrato de la basura", **(datos or GDL))

    def test_la_denuncia_trae_lo_que_pide_la_ley(self):
        r = self.denuncia()
        for parte in ("Ayuntamiento de Nezahualcóyotl",
                      "contratos de bacheo de 2026", "el 23 de diciembre",
                      "artículo 65, fracción XXV", "artículos 88 a 90",
                      "[correo electrónico]"):
            self.assertIn(parte, r["texto"])
        self.assertLess(len(r["texto"].split()), 175)
        # Invita: no acusa ni amenaza.
        self.assertNotRegex(r["texto"], r"(?i)exijo|incumpl|sanci|opac")
        self.assertIsNone(r["limite_estimado"])
        self.assertIn("denuncia penal", r["no_es"])

    def test_antes_de_denunciar_hay_que_buscar(self):
        r = self.denuncia(donde=None)
        self.assertIsNone(r["texto"])
        self.assertIn("investigar_sitio_oficial", r["pregunta"])
        self.assertEqual([p["que"] for p in r["ruta"]],
                         ["Búscalo", "Pídelo", "Reclama", "Acude a un juez"])

    def test_le_dice_su_parte_al_asistente(self):
        busca = " ".join(self.denuncia(donde=None)["para_el_asistente"])
        for idea in ("Búscala tú", "Ya no hace falta denunciar",
                     "«donde_busco»", "Si no puedes abrir páginas"):
            self.assertIn(idea, busca)
        for r in (self.denuncia(), self.recurso()):
            entrega = " ".join(r["para_el_asistente"])
            self.assertIn("visto bueno", entrega)
            self.assertIn("No lo presentes", entrega)
        # Sirve para Muse o cualquier otro: no depende de uno.
        self.assertNotRegex(json.dumps(r, ensure_ascii=False),
                            r"Claude|Muse|skill")

    def test_el_nombre_solo_aparece_si_lo_da(self):
        self.assertNotRegex(self.denuncia()["texto"], r"\[.*nombre")
        r = self.denuncia(nombre_solicitante="Ana Ruiz", **NEZA)
        self.assertTrue(r["texto"].endswith("Ana Ruiz"))
        self.assertTrue(self.recurso()["texto"].endswith("[nombre]"))

    def test_en_el_estado_de_mexico_ya_no_es_el_infoem(self):
        for r in (self.denuncia(), self.recurso(**NEZA)):
            self.assertTrue(r["texto"].startswith(
                "Secretaría de la Contraloría del Gobierno del Estado"))
            self.assertNotIn("INFOEM", r["texto"])
            self.assertIn("No confirmamos", r["quien_revisa"]["por_que"])
            self.assertTrue(r["quien_revisa"]["fuente_url"].endswith(".pdf"))
            self.assertIn("suspensión de plazos", " ".join(r["avisos"]))
        congreso = self.denuncia(responsable_id="ent-15-congreso")
        self.assertIn("Contraloría interna del Congreso",
                      congreso["quien_revisa"]["autoridad"])

    def test_las_autonomas_no_van_con_la_contraloria_del_gobierno(self):
        for clave in ("15", "14"):
            r = self.denuncia(responsable_id=f"ent-{clave}-cedh")
            self.assertTrue(r["quien_revisa"]["autoridad"].startswith(
                "Órgano interno de control (Comisión de Derechos Humanos"))
            self.assertEqual(r["quien_revisa"]["consta"], clave == "15")
            # La fiscalía es autónoma solo en algunos estados.
            for organo in ("fiscalia", "defensoria"):
                r = self.denuncia(responsable_id=f"ent-{clave}-{organo}")
                self.assertIsNone(r["quien_revisa"]["autoridad"])
                self.assertTrue(r["texto"].startswith("[autoridad que"))
        # Las demás oficinas del gobierno sí.
        r = self.denuncia(responsable_id="ent-15-agua")
        self.assertIn("Secretaría de la Contraloría",
                      r["quien_revisa"]["autoridad"])

    def test_donde_no_consta_no_nombra_a_nadie(self):
        for clave in set(ESTADOS) - set(reclamar.ENTIDADES):
            r = self.denuncia(responsable_id=f"ent-{clave}")
            self.assertFalse(r["quien_revisa"]["consta"])
            self.assertTrue(r["texto"].startswith("[autoridad que revisa"))
            self.assertIn("instituto", r["quien_revisa"]["por_que"])

    def test_en_lo_federal_depende_del_poder(self):
        for id_, quien in (("sict", "Transparencia para el Pueblo"),
                           ("senado", "Contraloría interna (Senado"),
                           ("scjn", "Órgano de control y disciplina"),
                           ("ine", "Órgano interno de control")):
            r = self.denuncia(responsable_id=id_)
            self.assertIn(quien, r["quien_revisa"]["autoridad"], id_)
            self.assertNotIn("Artículo 3, fracción IV", [
                x["articulo"] for x in r["por_que_estas_leyes"]])
        for id_ in ("asf", "prodecon"):
            r = self.denuncia(responsable_id=id_)
            self.assertFalse(r["quien_revisa"]["consta"])

    def test_el_recurso_se_puede_dejar_donde_no_contestaron(self):
        r = self.recurso(folio="123", **GDL)
        self.assertIn("misma Unidad de Transparencia",
                      r["donde_presentarlo"][0]["que"])
        self.assertIn("Folio: 123", r["texto"])
        self.assertIn("no la hubo", r["texto"])
        self.assertIn("dinero federal", " ".join(r["despues"]))

    def test_solo_calcula_la_fecha_si_hay_de_donde(self):
        with patch.object(reclamar, "_hoy", lambda: date(2026, 12, 7)):
            # Lo federal: 20 días para contestar y 15 para el recurso.
            r = self.recurso(responsable_id="sict",
                             fecha_solicitud="2026-11-03")
            self.assertEqual(r["limite_estimado"], "2026-12-23")
            pronto = self.recurso(responsable_id="sict",
                                  fecha_solicitud="2026-12-01")
            self.assertIn("Todavía no vence", pronto["plazo"])
            local = self.recurso(fecha_solicitud="2026-11-03", **GDL)
            self.assertIsNone(local["limite_estimado"])
            negada = self.recurso("la_negaron", fecha_respuesta="2026-12-01",
                                  **GDL)
            self.assertEqual(negada["limite_estimado"], "2026-12-22")
            vieja = self.recurso("la_negaron", fecha_respuesta="2026-10-01",
                                 **GDL)
            self.assertIn("Ya pasó", vieja["plazo"])

    def test_avisa_si_no_parece_obligatoria(self):
        r = self.denuncia("por qué cerraron mi calle")
        self.assertIn("tipo «informacion»", " ".join(r["avisos"]))
        self.assertNotIn("artículo 65", r["texto"])
        for texto, fraccion in (("cuánto gana la alcaldesa", "VII"),
                                ("el directorio de obras", "VI"),
                                ("la licitación del parque", "XXVI"),
                                ("el presupuesto de 2026", "XIX"),
                                ("el reglamento de tránsito", "I")):
            self.assertEqual(reclamar.obligacion(texto)[0], fraccion, texto)

    def test_no_acepta_insultos_ni_datos_al_reves(self):
        self.assertIsNone(self.denuncia(
            "los contratos de esos rateros pendejos")["texto"])
        for datos in ({"que_paso": "otra"}, {"que_informacion": " . "},
                      {"fecha_solicitud": "2026-12-02",
                       "fecha_respuesta": "2026-12-01"},
                      {"fecha_solicitud": "ayer"}):
            with self.subTest(datos=datos), self.assertRaises(ErrorDominio):
                self.a.reclamar_transparencia(**{
                    "que_paso": "la_negaron", "que_informacion": "x",
                    **GDL, **datos})
        for datos in ({}, {"municipio": "Zzzzz"},
                      {"responsable_id": "transparencia-pueblo"}):
            with self.subTest(datos=datos), self.assertRaisesRegex(
                    ErrorDominio, "qué institución"):
                self.a.reclamar_transparencia("la_negaron", "x", **datos)

    def test_sin_municipio_avisa_que_va_al_estado(self):
        r = self.recurso(estado="Jalisco")
        self.assertIn("gobierno del estado", r["avisos"][0])

    def test_una_solicitud_comun_avisa_del_cambio(self):
        def avisos(**lugar):
            return " ".join(self.a.crear_borrador(
                "informacion", "Contratos de bacheo", delicado=False,
                **lugar)["avisos"])
        self.assertIn("SAIMEX", avisos(responsable_id="mun-15058"))
        self.assertNotIn("SAIMEX", avisos(responsable_id="mun-14039"))
        self.assertNotIn("SAIMEX", avisos(responsable_id="sict"))

    def test_esta_en_el_servidor_publico(self):
        nombre = "reclamar_transparencia"
        self.assertIn(nombre, HERRAMIENTAS_REMOTAS)
        self.assertEqual(
            HERRAMIENTAS[nombre]["inputSchema"]["properties"]["que_paso"][
                "enum"], list(reclamar.QUE_PASO))

    def test_los_datos_traen_fuente_y_fecha(self):
        for clave, x in reclamar.ENTIDADES.items():
            self.assertIn(clave, ESTADOS)
            self.assertTrue(x["fuente_url"].startswith("https://"))
            self.assertRegex(x["consultado_en"], r"^\d{4}-\d\d-\d\d$")
            self.assertIsNotNone(
                self.a.resolver_responsable(x["responsable_id"]))
        for r in (self.denuncia(), self.recurso()):
            self.assertLess(len(json.dumps(r, ensure_ascii=False)), 9000)
            self.assertFalse(re.search(r"None|\{\w+\}", r["texto"]))


if __name__ == "__main__":
    unittest.main()
