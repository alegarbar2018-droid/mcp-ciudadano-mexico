"""La carta que aprobó la dueña del proyecto y lo que no debe volver a pasar."""

import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_escritos import NEZA, Base  # antes: también abre src

from mcp_ciudadano_mexico import (destinatarios, escritos, representacion,
                                  senales)
from mcp_ciudadano_mexico.emergencias import detectar_emergencia
from mcp_ciudadano_mexico.temas import TEMAS

GDL = {"estado": "Jalisco", "municipio": "Guadalajara"}
FORMULARIO = re.compile(
    r"^(?:Lugar|A quién afecta|Ocurre desde|Fecha|Ya lo pedí|Desde cuándo):|"
    r"por un problema en|haga falta\b|Buen día", re.MULTILINE)
# Dos preposiciones o artículos seguidos: la frase quedó mal armada.
MAL_ARMADA = re.compile(
    r"\b(?:para para|en en|a el|de el|para en|que que|la la|el el|"
    r"para sobre)\b|\.\.|,,| ,| \.|: \.|None")


def cuerpo(texto):
    """Los párrafos entre el asunto y la firma."""
    return texto.split("\n\n", 1)[1].split("\n\nAtentamente")[0]


class TestModeloAprobado(Base):
    def test_sale_el_modelo_aprobado(self):
        asunto = ("Un bache que se puede resolver antes de que cause otro "
                  "accidente")
        texto = self.a.crear_borrador(
            "arreglar", "ay un bache", tema="baches", asunto=asunto + ".",
            hechos="Una señora ya se cayó ahí.",
            desde_cuando="hace unos tres meses", que_pide="reparar un bache",
            ubicacion="Calle Norte 5, colonia Prados de Aragón",
            ofrece_fotos=True, **NEZA)["texto"]
        self.assertIn(f"Asunto: {asunto}\n", texto)
        self.assertEqual(cuerpo(texto), (
            "Solicito su apoyo para reparar un bache en la calle Norte 5, "
            "colonia Prados de Aragón. Lleva unos tres meses. Una señora ya "
            "se cayó ahí.\n\n"
            "Atenderlo ahora ayudaría a evitar otro accidente y sería una "
            "mejora que toda la cuadra notaría. Puedo enviar fotos y "
            "confirmar cuando quede listo.\n\n"
            "Le agradeceré que me comparta el folio, la fecha estimada y una "
            "respuesta por escrito, con base en el artículo 8o. "
            "constitucional."))

    def test_sin_asunto_ni_pedido_se_lee_bien_en_todos_los_temas(self):
        for tema in TEMAS:
            for tono in escritos.INTENSIDADES:
                with self.subTest(tema=tema, tono=tono):
                    texto = self.a.crear_borrador(
                        "arreglar", "Esto pasa seguido.", tema=tema,
                        intensidad=tono, desde_cuando="3 meses",
                        a_quien_afecta="las familias", **GDL)["texto"]
                    self.assertNotRegex(texto, FORMULARIO)
                    self.assertNotRegex(cuerpo(texto), MAL_ARMADA)
                    self.assertNotIn("fotos", texto)
                    self.assertLess(len(texto.split()), 200)

    def test_fotos_solo_si_alguien_las_ofrecio(self):
        self.assertNotIn("fotos", self.borrador()["texto"])
        for cambios in ({"hechos": "Hay un bache. No tengo fotos."},
                        {"hechos": "Tengo fotos.", "ofrece_fotos": False}):
            self.assertNotIn("Puedo enviar fotos",
                             self.borrador(**cambios)["texto"])
        for cambios in ({"ofrece_fotos": True},
                        {"hechos": "Hay un bache y tengo fotos."}):
            self.assertIn("Puedo enviar fotos",
                          self.borrador(**cambios)["texto"])

    def test_el_pedido_va_en_la_primera_frase(self):
        for dicho, sigue in (
                ("Quiero que tapen el bache", "que tapen el bache"),
                ("tapar el bache", "tapar el bache"),
                ("La reparación del bache", "la reparación del bache"),
                ("pongan un tope", "que pongan un tope")):
            texto = self.borrador(que_pide=dicho)["texto"]
            self.assertIn(f"Solicito su apoyo para {sigue}", texto)
            self.assertNotIn("1. ", texto)
        # Lo que no se puede seguir se pide aparte, sin torcer la frase.
        self.assertIn("Le pido, por favor: taller para jóvenes.",
                      self.borrador(que_pide="taller para jóvenes")["texto"])
        varias = self.borrador(que_pide="tapar el bache; pintar el tope")
        self.assertIn("para tapar el bache y pintar el tope. Es en",
                      varias["texto"])

    def test_asunto_y_fotos_se_guardan_con_el_caso(self):
        caso = self.enviado(asunto="Un bache por resolver",
                            ofrece_fotos=True)
        guardado = self.abrir().consultar_caso(caso)
        self.assertEqual(guardado["asunto"], "Un bache por resolver")
        self.assertIs(guardado["ofrece_fotos"], True)
        self.assertIn("Puedo enviar fotos",
                      self.a.preparar_seguimiento(caso)["texto"])


class TestMismoDestinatario(Base):
    def test_sin_responsable_el_caso_va_a_donde_iba_el_borrador(self):
        datos = {"tema": "baches", "hechos": "Hay un bache.", **NEZA}
        borrador = self.a.crear_borrador("arreglar", "bache", **datos)
        caso = self.a.crear_caso("arreglar", "Bache", "bache", **datos)
        para = borrador["destinatarios"]["para"]
        self.assertEqual(caso["responsable_id"], para["id"])
        self.a.registrar_envio(caso["id"], "correo", "A-1", True,
                               "2026-11-10")
        # También los casos guardados antes, que quedaron sin institución.
        for viejo in (False, True):
            if viejo:
                with self.a.conn:
                    self.a.conn.execute(
                        "UPDATE casos SET responsable_id=NULL")
            s = self.a.preparar_seguimiento(caso["id"])
            self.assertNotIn("[institución", s["texto"])
            self.assertEqual(s["destinatarios"]["para"]["id"], para["id"])
            self.assertTrue(s["destinatarios"]["linea_para"])
            self.assertIn("artículo 8o. constitucional", s["texto"])

    def test_si_no_se_puede_saber_dice_que_falta(self):
        caso = self.a.crear_caso("arreglar", "Bache", "Hay un bache",
                                 tema="baches")
        self.assertIn("municipio", " ".join(caso["avisos"]))
        self.a.registrar_envio(caso["id"], "correo", None, True, "2026-11-10")
        s = self.a.preparar_seguimiento(caso["id"])
        self.assertIn("Falta la institución", " ".join(s["avisos"]))
        self.assertIn("canal", s["destinatarios"]["para"])


class TestAmenazas(Base):
    AMENAZA = "Hay un bache y si no lo tapan les voy a partir la madre"

    def revisa(self, escrito):
        d = escrito["destinatarios"]
        self.assertNotIn("partir", escrito["texto"])
        self.assertIn(escritos.FALTA_RELATO, escrito["texto"])
        self.assertEqual((d["linea_para"], d["linea_cc"]), ("", ""))
        self.assertIn("una amenaza", " ".join(escrito["avisos"]))

    def test_no_sale_en_ningun_escrito(self):
        datos = {"tema": "baches", **NEZA}
        b = self.a.crear_borrador("arreglar", self.AMENAZA, **datos)
        self.revisa(b)
        self.assertNotIn("partir", b["texto_corto"])
        caso = self.a.crear_caso("arreglar", "Bache", self.AMENAZA, **datos)
        self.assertIn("una amenaza", " ".join(caso["avisos"]))
        self.a.registrar_envio(caso["id"], "correo", "A-1", True,
                               "2026-11-10")
        self.revisa(self.a.preparar_seguimiento(caso["id"]))

    def test_con_hechos_limpios_ya_se_puede_enviar(self):
        b = self.a.crear_borrador(
            "arreglar", self.AMENAZA, hechos="Hay un bache.", tema="baches",
            **NEZA)
        self.assertTrue(b["destinatarios"]["linea_para"])
        self.assertNotIn("partir", b["texto"] + b["texto_corto"])

    def test_tampoco_entra_por_otro_campo(self):
        for campo in ("que_pide", "asunto", "intentos_previos",
                      "a_quien_afecta"):
            b = self.borrador(**{campo: "los voy a matar"})
            self.assertNotIn("matar", b["texto"] + b["texto_corto"], campo)
            self.assertEqual(b["destinatarios"]["linea_para"], "", campo)

    def test_lo_que_sufre_la_persona_no_es_amenaza_suya(self):
        for texto in ("Unos rateros me asaltaron",
                      "El vecino me dijo que me va a matar",
                      "Me gritó: les voy a partir la madre",
                      "Vamos a cerrar la calle en protesta"):
            self.assertEqual(senales.ofende_o_amenaza(texto), [], texto)


class TestAbuso(Base):
    def test_posible_abuso_a_menores(self):
        for texto in (
                "El maestro de mi hija la toca y le manda mensajes",
                "Mi hija dice que su tío la toca",
                "El entrenador le manda mensajes a mi hija en la noche",
                "El vecino le pide fotos a mi hijo",
                "El maestro encierra a mi hija en el salón",
                "Mi padrastro toca a mi hermanita"):
            e = detectar_emergencia(texto)
            self.assertIn("ninez", [e["tipo"], *e.get("tambien", ())], texto)
        accion = e["accion_inmediata"]
        for parte in ("911", "fiscalía", "No enfrentes", "no interrogues",
                      "no borres mensajes", "procuraduría de protección"):
            self.assertIn(parte, accion)
        self.assertLess(accion.index("911"), accion.index("fiscalía"))

    def test_tocar_no_siempre_es_abuso(self):
        for texto in (
                "A mi hija le toca pagar la inscripción",
                "El maestro de mi hija toca la guitarra",
                "Me toca pagar el predial", "A mi hijo le toca vacuna",
                "La guitarra de mi hija la toca su primo",
                "El vecino toca la bocina cuando duermen los niños",
                "El maestro le manda mensajes a mi hija con la tarea",
                "Mi vecino encierra su carro frente a la escuela de mi hijo",
                "El sol me toca el cuerpo"):
            self.assertIsNone(detectar_emergencia(texto), texto)

    def test_caerse_frente_a_una_casa_no_es_un_derrumbe(self):
        self.assertIsNone(detectar_emergencia(
            "un baches enorme afuera de mi casa y ya se cayo una señora"))
        for texto in ("en mi casa se cayó la barda", "mi casa se cayó",
                      "la barda de mi casa se cayó",
                      "la barda se cayó, una señora está abajo"):
            self.assertEqual(
                detectar_emergencia(texto)["tipo"], "derrumbe", texto)
        for texto in ("Hay un bache frente a mi casa. Una señora se cayó ahí",
                      "Una señora se cayó frente a mi casa"):
            self.assertIsNone(detectar_emergencia(texto), texto)
        self.assertEqual(detectar_emergencia(
            "Se cayó el techo de la casa")["tipo"], "derrumbe")

    def test_el_escrito_no_identifica_a_la_menor(self):
        b = self.a.crear_borrador(
            "reportar", "algo pasó", tema="escuela", **GDL,
            hechos="El maestro de mi hija Ana López la toca.")
        self.assertIsNotNone(b["emergencia"])
        self.assertNotIn("Ana", b["texto"] + b["texto_corto"])
        self.assertIn("identifique", b["avisos"][0])


class TestQuienYPorDonde(Base):
    def test_el_ayuntamiento_se_dice_una_vez(self):
        for rid in ("mun-14039-area-contraloria", "mun-09007-area-contraloria",
                    "mun-15058-area-obras-publicas"):
            nombre = self.a.crear_borrador(
                "reportar", "Hay un bache", rid)["texto"].split("\n")[0]
            self.assertLessEqual(
                len(re.findall("Ayuntamiento|Alcaldía", nombre)), 1, nombre)

    def test_ninguna_area_repite_su_ayuntamiento(self):
        for persona in self.a.personas:
            if "-area-" not in persona["id"]:
                continue
            ficha = self.a.resolver_responsable(persona["id"])
            nombre = self.a._con_ayuntamiento(ficha)
            self.assertLessEqual(nombre.count("Ayuntamiento"), 1, nombre)

    def test_la_solicitud_de_informacion_no_titula_con_el_relato(self):
        b = self.a.crear_borrador(
            "informacion", "Quiero saber cuanto gastaron en el parque de mi "
            "colonia que quedo todo mal hecho", tema="parques_mercados",
            **GDL)
        asunto = re.search(r"Asunto: (.*)", b["texto"])[1]
        self.assertEqual(asunto, "Solicitud de acceso a información pública: "
                                 "gasto y contratos, Guadalajara, Jalisco")

    def test_siempre_dice_institucion_y_canal(self):
        for cambios in ({}, {"responsable_id": "dip-15-29"},
                        {"responsable_id": "mun-14039", **GDL},
                        {"responsable_id": None, "estado": None,
                         "municipio": None, "tema": None}):
            d = self.borrador(**cambios)["destinatarios"]
            for quien in (d["para"], *d["sin_correo"], *d["con_copia"]):
                self.assertTrue(quien["institucion"] and quien["canal"],
                                quien)
            for quien in d["sin_correo"]:
                self.assertEqual(quien["aviso"], destinatarios._SIN_CORREO)

    def test_diputacion_sin_correo_lo_dice(self):
        with open(representacion.PADRON, encoding="utf-8") as f:
            sin_correo = next(p["id"] for p in json.load(f)[
                "diputaciones_federales"] if not p.get("email"))
        para = self.borrador(
            responsable_id=sin_correo)["destinatarios"]["para"]
        self.assertEqual(para["institucion"], "Cámara de Diputados")
        self.assertIn("No consta un correo", para["aviso"])

    def test_sin_correo_de_la_autoridad_las_copias_siguen(self):
        d = self.a.crear_borrador(
            "arreglar", "Hay un bache", "mun-14039", tema="baches",
            **GDL)["destinatarios"]
        self.assertEqual(d["linea_para"], "")
        self.assertTrue(d["linea_cc"])
        self.assertIn("oficialía de partes", d["como_enviarlo"])
        self.assertIn("folio", d["como_enviarlo"])



class TestSegundaRevision(Base):
    """Cartas reales que salieron mal en la segunda revisión."""

    def carta(self, **datos):
        return self.a.crear_borrador(**{
            "tipo": "arreglar", "descripcion": datos.get("hechos", "x"),
            **datos})

    def test_dos_pedidos_y_un_recibo_no_reclaman_un_cobro(self):
        b = self.carta(
            tema="agua_municipal", estado="Querétaro", municipio="Querétaro",
            hechos="Llevamos nueve días sin una gota de agua, aunque el "
                   "recibo sigue llegando puntual. En mi casa vive una "
                   "persona en silla de ruedas.",
            que_pide="restablecer el servicio de agua; enviar una pipa "
                     "mientras se arregla")
        self.assertIn("para restablecer el servicio de agua y enviar una "
                      "pipa mientras se arregla", b["texto"])
        self.assertNotIn("cobro", b["texto"])
        self.assertGreaterEqual(len(b["destinatarios"]["con_copia"]), 4)

    def test_no_inventa_un_reporte_ante_representantes(self):
        b = self.carta(responsable_id="sen-21-1", tema="carreteras_federales",
                       hechos="La carretera está oscura.",
                       intentos_previos="No lo he reportado antes")
        self.assertNotIn("reporte", b["texto"])
        self.assertNotIn("folio [", b["texto"])

    def test_una_propuesta_abre_con_la_idea(self):
        b = self.carta(tipo="proponer", tema="parques_mercados",
                       hechos="Hay un terreno abandonado.",
                       que_pide="poner juegos y bancas",
                       a_quien_afecta="las niñas y los niños", **GDL)
        self.assertIn("\n\nLe propongo poner juegos y bancas", b["texto"])
        self.assertEqual(b["texto"].lower().count("poner juegos"), 2)
        self.assertIn("Beneficiaría a las niñas", b["texto"])
        self.assertNotIn("parques, jardines o mercados", b["texto"])

    def test_el_beneficio_es_el_de_este_caso(self):
        b = self.carta(tema="baches", hechos="Hay un bache.", **GDL,
                       beneficio="Que las niñas lleguen sin rodear.")
        self.assertIn("Atenderlo ahora ayudaría a que las niñas lleguen sin "
                      "rodear.", b["texto"])
        # Una cifra que nadie contó no se copia.
        b = self.carta(tema="baches", hechos="Hay un bache.", **GDL,
                       beneficio="ahorrar 500 mil pesos")
        self.assertNotIn("500", b["texto"])
        for tema, hechos, dice in (
                ("agua_municipal", "Hay una fuga en la calle.",
                 "dejar de desperdiciar agua"),
                ("drenaje", "La coladera está sin tapa.", "evitar una caída"),
                ("baches", "La banqueta está levantada.",
                 "todas las personas puedan pasar")):
            self.assertIn(dice, self.carta(tema=tema, hechos=hechos,
                                           **GDL)["texto"])

    def test_beneficio_se_guarda_con_el_caso(self):
        caso = self.enviado(beneficio="que pase la ambulancia")
        self.assertIn("ayudaría a que pase la ambulancia",
                      self.abrir().preparar_seguimiento(caso)["texto"])

    def test_si_la_mandan_a_otra_oficina_escribe_a_esa(self):
        caso = self.enviado(hechos="Hay una alcantarilla sin tapa.",
                            tema="drenaje", que_pide="poner la tapa")
        self.a.registrar_respuesta(
            caso, "canalizacion", "No nos toca", "2026-12-19",
            institucion_destino="Comisión de Agua de Prueba")
        s = self.a.preparar_seguimiento(caso)
        self.assertTrue(s["texto"].startswith("Comisión de Agua de Prueba\n"))
        self.assertIn("El 19 de diciembre de 2026 me indicaron que a ustedes "
                      "les corresponde", s["texto"])
        self.assertIn("Solicito su apoyo para poner la tapa", s["texto"])
        self.assertNotIn("explica qué falta", s["texto"])
        self.assertTrue(s["destinatarios"]["linea_cc"])

    def test_un_casi_no_es_un_accidente(self):
        for hechos in ("El semáforo no funciona y casi choco ahí.",
                       "Casi me caigo. Todavía no hay accidentes.",
                       "No ha habido accidentes.",
                       "Casi hay un accidente cada mañana."):
            with self.subTest(hechos=hechos):
                b = self.carta(tema="vialidad", hechos=hechos, **GDL)
                self.assertIsNone(b["emergencia"])
                self.assertNotIn("otro accidente", b["texto"])
                self.assertIn("Solicito su apoyo", b["texto"])

    def test_lo_que_falta_para_todos_se_copia_y_lo_propio_no(self):
        colectivo = self.carta(tema="salud", estado="Oaxaca",
                               municipio="San Pedro Pochutla",
                               hechos="En el centro de salud no hay "
                                      "medicina para la presión.")
        self.assertTrue(colectivo["destinatarios"]["linea_cc"])
        propio = self.carta(tema="salud", estado="Oaxaca",
                            municipio="San Pedro Pochutla",
                            hechos="No hay mi medicina en el centro de "
                                   "salud.")
        self.assertEqual(propio["destinatarios"]["linea_cc"], "")
        internet = self.carta(tema="telecom", **GDL,
                              hechos="Llevo 12 días sin internet de Telmex.")
        self.assertEqual(internet["destinatarios"]["linea_cc"], "")
        self.assertNotIn("Cómo se llama", " ".join(internet["preguntas"]))

    def test_un_plazo_informado_vencido_se_dice(self):
        caso = self.enviado("2026-11-02")
        self.a.registrar_respuesta(caso, "acuse_con_folio", "Pasamos en 10 "
                                   "días", "2026-11-05",
                                   plazo_informado_dias=10)
        s = self.a.preparar_seguimiento(caso)
        self.assertIn("El 5 de noviembre de 2026 me informaron un plazo de "
                      "10 días, que ya pasó.", s["texto"])

    def test_el_lugar_no_se_repite_ni_se_pega_a_otro_verbo(self):
        for pide, donde in (
                ("atender a los perros sueltos de la colonia",
                 "colonia 10 de Abril"),
                ("revisar la descarga al río", "río Atoyac"),
                ("pintar las rayas de la carretera", "carretera federal")):
            texto = self.carta(tema="fauna", hechos="Pasa seguido.",
                               que_pide=pide, ubicacion=donde, **GDL)["texto"]
            self.assertIn(f"para {pide}. Es en ", texto)

    def test_la_solicitud_de_informacion_no_copia_el_mensaje_crudo(self):
        b = self.a.crear_borrador(
            "informacion", "kiero saber cuanto gastaron en la feria",
            que_pide="el gasto de la feria; los contratos", **GDL)
        self.assertNotIn("kiero", b["texto"] + b["texto_corto"])
        self.assertIn("1. El gasto de la feria.", b["texto"])

    def test_la_negativa_cuenta_que_respondieron(self):
        caso = self.enviado()
        self.a.registrar_respuesta(caso, "negativa_fundada",
                                   "No hay presupuesto para la poda",
                                   "2026-12-10")
        s = self.a.preparar_seguimiento(
            caso, que_falta="las ramas siguen tocando los cables")
        self.assertIn("Me respondieron que no hay presupuesto para la poda. "
                      "Las ramas siguen tocando los cables.", s["texto"])

    def test_sin_saber_el_organismo_de_agua_es_la_primera_pregunta(self):
        for lugar in (GDL, {"estado": "Coahuila", "municipio": "Saltillo"},
                      {"estado": "Baja California", "municipio": "Mexicali"}):
            b = self.carta(tema="drenaje", hechos="La coladera está tapada.",
                           **lugar)
            self.assertIn(lugar["municipio"], b["institucion"])
            self.assertIn("recibo de agua", b["preguntas"][0])

    def test_antes_de_copiar_una_queja_de_la_escuela_pregunta(self):
        b = self.carta(tema="escuela", **GDL, hechos="El director de la "
                       "primaria pide una cuota y si no, no inscribe a mi "
                       "hija.")
        self.assertEqual(b["destinatarios"]["linea_cc"], "")
        self.assertIn("tiene a cargo a tu hija", b["preguntas"][0])
        self.assertNotIn("Ley General de Educación", b["texto"])

    def test_una_mordida_de_perro_empieza_por_la_salud(self):
        b = self.carta(tema="fauna", **GDL, hechos="Ayer un perro mordió a "
                       "mi hijo en la pierna.")
        self.assertIn("unidad de salud", b["avisos"][0])
        self.assertIn("gob.mx/salud", b["avisos"][0])
        # Una mordida de dinero no es de un animal.
        b = self.carta(tema="vialidad", **GDL, hechos="Me pidieron mordida.")
        self.assertNotIn("unidad de salud", " ".join(b["avisos"]))

    def test_no_pregunta_lo_que_ya_dijo_del_agua(self):
        b = self.carta(tema="agua_municipal", hechos="El agua sale café.",
                       **GDL)
        self.assertNotIn("sucia o huele", " ".join(b["preguntas"]))
        b = self.carta(tema="drenaje", **GDL, hechos="La coladera está "
                       "tapada y se mete el agua sucia a las casas.")
        self.assertNotIn("agua potable", b["texto"])


if __name__ == "__main__":
    unittest.main()
