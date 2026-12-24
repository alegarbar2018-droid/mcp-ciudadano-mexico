"""Que el escrito proteja a quien lo firma y diga lo que esa persona contó."""

import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_escritos import HOY, Base  # antes: también abre src y scripts

import cotejar_leyes
import validate_datos as vd
from mcp_ciudadano_mexico import destinatarios, escritos, senales
from mcp_ciudadano_mexico.temas import TEMAS

GDL = {"estado": "Jalisco", "municipio": "Guadalajara"}
AYTO = "mun-14039"
BACHE = {"tema": "baches", "responsable_id": AYTO, **GDL}


class TestSenales(unittest.TestCase):
    def test_reconoce_lo_delicado_aunque_no_diga_delito(self):
        for texto in (
                "En el rancho de mi vecino sacan huachicol",
                "Venden droga y andan armados",
                "Los policías me pararon y me pidieron dinero",
                "El chofer me tocó las piernas",
                "El maestro de mi hija la toca",
                "A mi hijo le hacen bullying",
                "Me quieren dar dinero por mi voto",
                "El dueño ya me amenazó",
                "No nos da agua porque no votamos por él",
                "Mi vecino golpea a su perro",
                "Están cortando árboles en el cerro",
                "Me da miedo que sepan que fui yo"):
            self.assertTrue(senales.hay_delito(texto), texto)

    def test_no_se_alarma_con_lo_cotidiano(self):
        for texto in (
                "Un árbol amenaza con caer sobre la casa",
                "Me toca pagar el predial en mayo",
                "Van a romper el concreto armado de la calle",
                "Pago mi recibo cada mes", "El parque está abandonado",
                "Cortaron el árbol de la banqueta",
                "La policía no pasa por aquí",
                "Falta alumbrado en la droguería de la esquina"):
            self.assertFalse(senales.hay_delito(texto), texto)

    def test_comprar_votos_no_acusa_a_quien_recibe_la_queja(self):
        self.assertFalse(senales.acusa_autoridad(
            "Me quieren dar dinero por mi voto"))
        self.assertTrue(senales.acusa_autoridad(
            "El regidor no nos da agua porque no votamos por él"))

    def test_dice_que_no_conviene_enviar(self):
        for texto, malo in (
                ("Son unos rateros", "insultos"),
                ("Voy a ir a quemar la presidencia", "amenaza"),
                ("Si lo arregla, toda la colonia vota por usted", "votos"),
                ("YA ESTOY MUY CANSADA DE ESTO", "mayúsculas")):
            self.assertIn(malo, " ".join(senales.no_conviene(texto)), texto)
        for texto in ("El bache lleva tres meses", "Llamé a la CFE y al SAT",
                      "Si no votamos por él nos quita el agua"):
            self.assertEqual(senales.no_conviene(texto), [], texto)


class TestProteccion(Base):
    def reporta(self, texto, tema, rid=AYTO, **cambios):
        return self.a.crear_borrador(
            "reportar", texto, rid, tema=tema, **{**GDL, **cambios})

    def test_un_delito_es_sobrio_y_sin_copias_con_cualquier_tema(self):
        for texto, tema, rid in (
                ("Sacan huachicol en un rancho", "hidrocarburos", "pemex"),
                ("El chofer me tocó las piernas", "transporte",
                 "ent-14-movilidad"),
                ("El maestro de mi hija la toca", "escuela",
                 "ent-14-educacion"),
                ("El dueño ya me amenazó por quejarme del ruido", "ruido",
                 AYTO)):
            b = self.reporta(texto, tema, rid)
            self.assertEqual(b["tono"], "sobrio", texto)
            self.assertEqual(b["destinatarios"]["con_copia"], [], texto)
            self.assertNotIn("ayudaría", b["texto"])
            self.assertIn(escritos.DAR_NOMBRE, b["preguntas"])
            self.assertIn("no es una denuncia", " ".join(b["avisos"]))

    def test_la_queja_no_se_entrega_a_quien_se_acusa(self):
        b = self.reporta("Los policías nos piden dinero", "seguridad_local")
        avisos = " ".join(b["avisos"])
        self.assertIn("no lo entregues en su misma oficina", avisos)
        self.assertIn("Contraloría del Ayuntamiento de Guadalajara", avisos)
        b = self.reporta("Un inspector me pidió mordida", "corrupcion",
                         "mun-14039-area-contraloria")
        self.assertNotIn("su misma oficina", " ".join(b["avisos"]))
        b = self.reporta("Me quieren dar dinero por mi voto", "elecciones",
                         "ine")
        self.assertNotIn("su misma oficina", " ".join(b["avisos"]))

    def test_pedir_copias_en_lo_delicado_avisa(self):
        b = self.reporta("Un inspector me pidió mordida", "corrupcion",
                         "mun-14039-area-contraloria", copias=True)
        self.assertTrue(b["destinatarios"]["con_copia"])
        self.assertIn("deja de ser confidencial", " ".join(b["avisos"]))

    def test_no_deja_pasar_insultos_ni_amenazas_sin_aviso(self):
        b = self.a.crear_borrador(
            "arreglar", "Son unos rateros, voy a ir a quemar la presidencia",
            **BACHE)
        self.assertIn(escritos.NO_ASI, " ".join(b["avisos"]))
        # Eso no se copia a ningún lado, y así no hay qué enviar.
        for texto in (b["texto"], b["texto_corto"]):
            self.assertNotRegex(texto, "rateros|quemar")
            self.assertIn(escritos.FALTA_RELATO, texto)
        self.assertEqual(b["destinatarios"]["linea_para"], "")
        self.assertEqual(b["destinatarios"]["linea_cc"], "")
        self.assertIn("no lo envíes",
                      b["destinatarios"]["como_enviarlo"])

    def test_un_dato_personal_detiene_las_copias(self):
        b = self.a.crear_borrador(
            "reportar", "Mi número de servicio es 123456789012 y hay baches",
            **BACHE)
        self.assertEqual(b["destinatarios"]["con_copia"], [])
        self.assertIn("dato personal",
                      b["destinatarios"]["sin_copias_porque"])


class TestAQuienVa(Base):
    def test_propone_la_institucion_y_pide_confirmarla(self):
        b = self.a.crear_borrador(
            "arreglar", "hay un bache enorme", estado="México",
            municipio="Nezahualcóyotl")
        self.assertIn("Obras Públicas", b["institucion"])
        self.assertIn("Confírmalo", " ".join(b["avisos"]))
        self.assertIn("Artículo 115", str(b["por_que_estas_leyes"]))

    def test_si_falta_un_dato_lo_pregunta_y_da_opciones(self):
        b = self.a.crear_borrador(
            "reportar", "Un policía de tránsito me pidió 500 pesos",
            tema="corrupcion", estado="Estado de México",
            municipio="Ecatepec de Morelos")
        self.assertIn("[institución competente]", b["texto"])
        self.assertIn("¿en qué institución trabaja",
                      " ".join(b["preguntas"]))
        self.assertIn("identificar_competencia",
                      b["destinatarios"]["como_enviarlo"])

    def test_la_tala_en_un_cerro_va_a_profepa(self):
        b = self.a.crear_borrador(
            "reportar", "Están cortando árboles en el cerro",
            tema="medio_ambiente", estado="Estado de México",
            municipio="Valle de Bravo")
        self.assertIn("PROFEPA", b["institucion"])

    def test_la_informacion_del_municipio_se_pide_al_municipio(self):
        b = self.a.crear_borrador(
            "informacion", "Quiero saber cuánto se gastó en la feria",
            estado="Aguascalientes", municipio="Calvillo")
        self.assertIn("Ayuntamiento de Calvillo", b["texto"])
        # La Plataforma es el canal, no quien contesta.
        b = self.a.crear_borrador(
            "informacion", "Quiero saber cuánto se gastó en la feria",
            "fed-transparencia", estado="Aguascalientes",
            municipio="Calvillo")
        self.assertIn("Ayuntamiento de Calvillo", b["texto"])
        b = self.a.crear_borrador(
            "informacion", "Quiero saber cuánto gastó el gobierno del estado",
            "fed-transparencia", estado="Aguascalientes",
            municipio="Calvillo")
        self.assertNotIn("Ayuntamiento de Calvillo", b["texto"])

    def test_una_carretera_no_se_da_por_municipal(self):
        b = self.a.crear_borrador(
            "arreglar", "Hay un bache en la carretera federal 15", **BACHE)
        self.assertIn("SICT", " ".join(b["avisos"]))
        self.assertNotIn("artículo 115", b["texto"])

    def test_a_quien_representa_se_le_dice_ante_que_autoridad(self):
        b = self.a.crear_borrador(
            "arreglar", "No tenemos agua", "sen-32-1", tema="agua_municipal",
            estado="Zacatecas", municipio="Fresnillo")
        self.assertIn("Solicito su gestión ante la autoridad responsable "
                      "(Ayuntamiento de Fresnillo) para", b["texto"])
        self.assertIn("valorar un exhorto", b["texto"])


class TestCobros(Base):
    def test_un_cobro_no_se_trata_como_un_apagon(self):
        lugar = {"tema": "electricidad", "responsable_id": "cfe",
                 "estado": "Yucatán", "municipio": "Mérida"}
        b = self.a.crear_borrador(
            "arreglar", "Me llegó un recibo de luz de 6 mil pesos", **lugar)
        self.assertIn("que se revise el cobro", b["texto"])
        self.assertEqual(b["destinatarios"]["con_copia"], [])
        b = self.a.crear_borrador(
            "arreglar", "Se fue la luz en toda la colonia", **lugar)
        self.assertNotIn("cobro", b["texto"])
        self.assertTrue(b["destinatarios"]["con_copia"])

    def test_no_cita_el_8o_a_las_empresas_del_estado(self):
        b = self.a.crear_borrador(
            "arreglar", "Se fue la luz", "cfe", tema="electricidad", **GDL)
        self.assertNotIn("artículo 8o.", b["texto"])

    def test_pregunta_por_el_peligro_si_depende_de_un_equipo(self):
        b = self.a.crear_borrador(
            "reportar", "Me cortaron la luz y uso oxígeno en casa", "cfe",
            tema="electricidad", **GDL)
        self.assertEqual(b["preguntas"][0], escritos._EN_PELIGRO)

    def test_profeco_y_condusef_reciben_una_queja_contra_la_empresa(self):
        for rid, tema, texto in (
                ("profeco", "telecom", "Me cobran un servicio que no pedí"),
                ("condusef", "servicios_financieros",
                 "El banco me cobró una compra que no hice")):
            b = self.a.crear_borrador(
                "reportar", texto, rid, tema=tema, **GDL)
            self.assertIn("que se reciba mi queja contra la", b["texto"])
            self.assertIn("conciliación", b["texto"])
            self.assertNotIn("lo turne", b["texto"])


class TestRedaccion(Base):
    def test_dos_problemas_caben_y_se_pregunta(self):
        b = self.a.crear_borrador(
            "arreglar", "No hay luz en los postes y se sale el drenaje",
            AYTO, tema="alumbrado", **GDL)
        self.assertIn("que también se atienda lo que cuento sobre drenaje",
                      b["texto"])
        self.assertIn("Parecen dos problemas", " ".join(b["preguntas"]))

    def test_no_dice_que_ya_escribio_si_no_consta(self):
        sin = self.a.crear_borrador(
            "arreglar", "Hay un bache", intensidad="recordatorio", **BACHE)
        self.assertNotIn("Le escribo de nuevo", sin["texto"])
        self.assertIn("¿Cuándo lo pediste antes", " ".join(sin["preguntas"]))
        con = self.a.crear_borrador(
            "arreglar", "Hay un bache", intensidad="recordatorio",
            intentos_previos="Escribí hace un mes, folio 889", **BACHE)
        self.assertIn("Le escribo de nuevo", con["texto"])
        self.assertIn("folio 889", con["texto"].split("\n\n")[0])

    def test_una_negativa_pide_revision_y_avisa_del_recurso(self):
        b = self.a.crear_borrador(
            "arreglar", "Hay un bache", intensidad="formal",
            intentos_previos="Me contestaron que no lo harán", **BACHE)
        self.assertIn("Que se revise la decisión", b["texto"])
        self.assertIn(escritos.AVISO_RECURSO, b["avisos"])

    def test_el_seguimiento_se_entiende_solo(self):
        caso = self.enviado(titulo="Bache")
        texto = self.a.preparar_seguimiento(caso)["texto"]
        for parte in ("Hay un bache muy grande.", "Calle Norte 5",
                      "folio F-9", "Adjunto copia de mi escrito"):
            self.assertIn(parte.lower(), texto.lower())

    def test_el_seguimiento_pide_el_folio_que_falta(self):
        caso = self.a.crear_caso(
            "arreglar", "Bache", "Hay un bache", **BACHE)["id"]
        self.a.registrar_envio(caso, "ventanilla", None, True, "2026-11-10")
        self.assertIn("el folio de mi escrito (no lo tengo)",
                      self.a.preparar_seguimiento(caso)["texto"])


class TestPreguntas(Base):
    def test_no_pregunta_lo_que_ya_contaron(self):
        b = self.a.crear_borrador(
            "arreglar", "Hay un bache y ya se cayeron dos motos", **BACHE)
        self.assertNotIn("¿Ya causó algún accidente o daño?", b["preguntas"])

    def test_no_pregunta_dos_veces_si_da_su_nombre(self):
        b = self.a.crear_borrador(
            "reportar", "Los policías nos piden dinero", AYTO,
            tema="seguridad_local", **GDL)
        self.assertEqual(sum("nombre" in p for p in b["preguntas"]), 1)


class TestDatosEInformacion(Base):
    def test_los_datos_propios_no_son_informacion_publica(self):
        b = self.a.crear_borrador(
            "informacion", "Quiero el expediente médico de mi mamá", "imss")
        self.assertIn("Solicitud de acceso a datos personales", b["texto"])
        self.assertNotIn("contrato", b["texto"].lower())
        self.assertIn(escritos.AVISO_DATOS_PROPIOS, b["avisos"])

    def test_si_no_contestaron_va_un_recurso_y_no_una_queja(self):
        b = self.a.crear_borrador(
            "reportar", "No me contestaron, folio 330", "fed-transparencia",
            tema="transparencia", **GDL)
        self.assertIn("Asunto: Recurso de revisión, folio 330", b["texto"])
        self.assertIn(escritos.AUTORIDAD_GARANTE, b["texto"])
        self.assertEqual(b["destinatarios"]["con_copia"], [])
        self.assertEqual(b["por_que_estas_leyes"], [])
        self.assertNotRegex(b["texto"], r"\d+ días")
        caso = self.a.crear_caso(
            "reportar", "Sin respuesta", "No me contestaron, folio 330",
            responsable_id="fed-transparencia", tema="transparencia", **GDL)
        self.assertIn("recurso de revisión", caso["avisos"][0])


class TestCopiasYLeyes(Base):
    def test_el_cotejo_de_leyes_nota_un_cambio(self):
        """El texto de la ley no va en el repo: aquí se prueba el programa."""
        ley = ("Última Reforma DOF 15-12-2025\nArtículo 90. Otra cosa.\n"
               "Artículo 91. Las denuncias podrán\n3 de 90\nser anónimas.\n"
               "Artículo 92. Fin.")
        dato = {"articulo": "Artículo 91", "ultima_reforma": "2025-12-15",
                "cita": "Las denuncias podrán ser anónimas."}
        self.assertIsNone(cotejar_leyes.problema(dato, ley))
        for cambio, dice in (({"ultima_reforma": "2025-12-14"}, "cambió"),
                             ({"articulo": "Artículo 92"}, "no está"),
                             ({"cita": "Podrán ser secretas"}, "no está")):
            self.assertIn(dice, cotejar_leyes.problema(
                {**dato, **cambio}, ley))
        for x in escritos.FUNDAMENTOS:
            self.assertTrue(x["fuente_url"].startswith(
                "https://www.diputados.gob.mx/LeyesBiblio/pdf/"), x["id"])
            self.assertRegex(x["ultima_reforma"], r"^\d{4}-\d\d-\d\d$")

    def test_dice_cuantas_senadurias_faltan(self):
        b = self.a.crear_borrador(
            "arreglar", "El puente está dañado", "mun-04002", tema="vialidad",
            estado="Campeche", municipio="Campeche")
        copias = [c for c in b["destinatarios"]["con_copia"]
                  if "enadur" in str(c)]
        if len(copias) < 3:
            # A la persona se le explica cuál falta; en la carta, no.
            self.assertIn("con correo publicado", b["texto"])
            self.assertNotIn("de las tres", b["texto"])

    def test_una_palabra_parecida_no_trae_una_ley(self):
        for texto, tema, rid, ajena in (
                ("Se apagó la luz del salón", "escuela", "ent-14-educacion",
                 "Artículo 7"),
                ("Un funcionario me causa un perjuicio", "justicia",
                 "ent-14-fiscalia", "Artículo 17"),
                ("Una señora desplaza a la gente en el mercado",
                 "parques_mercados", AYTO, "Artículo 115")):
            b = self.a.crear_borrador(
                "reportar", texto, rid, tema=tema, **GDL)
            self.assertNotIn(ajena, str(b["por_que_estas_leyes"]), texto)

    def test_el_validador_revisa_a_quien_se_exceptua(self):
        malo = [{**escritos.FUNDAMENTOS[0],
                 "excepto_responsables": ["no-existe"]}]
        errores = list(vd.errores_fundamentos(
            malo, TEMAS, HOY.isoformat(), {"cfe"}))
        self.assertTrue(any("excepto_responsables" in e for e in errores),
                        errores)

    def test_lo_que_se_entrega_en_papel_no_supone_un_correo(self):
        d = self.a.crear_borrador(
            "arreglar", "Hay un bache", **BACHE)["destinatarios"]
        self.assertEqual(d["linea_para"], "")
        self.assertIn(destinatarios._EN_PAPEL, d["como_enviarlo"])
        self.assertFalse(re.search(r"correo confirmado de [A-Z]",
                                   d["como_enviarlo"]))


if __name__ == "__main__":
    unittest.main()
