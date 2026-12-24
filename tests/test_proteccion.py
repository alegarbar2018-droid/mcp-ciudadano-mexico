"""Lo que protege a quien escribe: a quién se copia, qué se copia y qué no.

Cada frase salió de una revisión donde la carta quedó amable y con copias.
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_escritos import NEZA, Base  # antes: también abre src

from mcp_ciudadano_mexico import escritos, senales
from mcp_ciudadano_mexico.casos import ErrorDominio
from mcp_ciudadano_mexico.privacidad import (
    avisos_privacidad, identifica_a_un_menor, sin_nombre_de_menor)

RODEOS = (
    ("transporte", "el chofer sienta a mi hija en sus piernas todos los dias"),
    ("escuela", "el profe de educacion fisica le baja el short"),
    ("basura", "el de la basura me nalgueo"),
    ("alumbrado", "venden cristal toda la noche"),
    ("parques_mercados", "vienen a cobrarnos la cuota o nos queman el puesto"),
    ("licencias_locales", "me dijo que si me acostaba con el salia mas rapido"),
    ("licencias_locales",
     "el inspector me pide sexo a cambio de la licencia"),
    ("alumbrado", "no hay luz y aprovecha para agarrarle las piernas a mi "
                  "niña cuando va por el pan"),
    ("basura", "mi vecino quema basura pero es muy violento y no quiero "
               "problemas, que no sepa que fui yo"),
    ("baches", "hay corrupcion en la obra de la calle, se robaron el dinero"),
    ("vialidad", "un transito me pidio mordida de 500 pesos"),
    ("seguridad_local", "venden mota en la esquina"),
    # Sin una palabra que lo diga: basta que alguien le haga algo a otro.
    ("basura", "mi hermano me encierra y no me deja sacar ni la basura"),
    ("alumbrado", "el velador le mete mano a mi sobrina cuando pasa"),
    ("escuela", "la maestra pellizca a mi hijo enfrente de todos"))
INOCENTES = (
    ("agua_municipal", "el inspector del agua vino y nos cobro 200 pesos con "
                       "recibo oficial"),
    ("ruido", "me toca el cuarto de al lado y no puedo dormir"),
    ("salubridad", "los mosquitos nos tienen acosados"),
    ("baches", "cuando pasan los camiones se oye como balazo"),
    ("ruido", "echan cohetes que parecen balazos"),
    ("transporte", "el chofer del microbus maneja muy rapido"),
    ("alumbrado", "mi hija sale tarde de la universidad y la calle esta "
                  "oscura"),
    ("agua_municipal", "la vecina nos llena las cubetas cuando no cae agua"),
    ("vialidad", "la maestra ayuda a cruzar a las niñas porque no hay "
                 "semaforo"),
    ("seguridad_local", "queremos mas patrullas y camaras en la colonia"))


def lineas(salida):
    d = salida["destinatarios"]
    return d["linea_para"], d["linea_cc"]


class TestDelicados(Base):
    def todos(self, tema, relato, **datos):
        """Borrador, caso, seguimiento y seguimiento formal."""
        b = self.a.crear_borrador("reportar", relato, tema=tema, **NEZA,
                                  **datos)
        c = self.a.crear_caso("reportar", "Problema en mi colonia", relato,
                              tema=tema, **NEZA, **datos)
        self.a.registrar_envio(c["id"], "ventanilla", "F-1", True,
                               "2026-10-01")
        return (b, c, self.a.preparar_seguimiento(c["id"]),
                self.a.preparar_seguimiento(c["id"], "formal"))

    def test_los_rodeos_no_llevan_copia_en_ningun_escrito(self):
        for tema, relato in RODEOS:
            with self.subTest(relato=relato):
                salidas = self.todos(tema, relato)
                self.assertEqual({lineas(s)[1] for s in salidas}, {""})
                self.assertNotIn("Solicito su apoyo", salidas[0]["texto"])
                self.assertNotIn("Atenderlo ahora", salidas[2]["texto"])

    def test_lo_comun_sigue_amable_y_con_copias(self):
        for tema, relato in INOCENTES:
            with self.subTest(relato=relato):
                b = self.a.crear_borrador("arreglar", relato, tema=tema,
                                          **NEZA)
                self.assertIsNone(b["emergencia"])
                self.assertIn("Solicito su apoyo", b["texto"])
                self.assertTrue(lineas(b)[1])

    def test_la_marca_del_asistente_vale_en_todo_el_caso(self):
        relato = "ahi pasan cosas en la noche"
        self.assertTrue(lineas(self.todos("alumbrado", relato)[0])[1])
        for salida in self.todos("alumbrado", relato, delicado=True,
                                 quiere_denunciar=True):
            self.assertEqual(lineas(salida)[1], "")
            self.assertNotIn("Solicito su apoyo", salida["texto"]
                             if "texto" in salida else str(salida["escrito"]))

    def test_antes_de_las_copias_le_recuerda_al_asistente(self):
        """Ninguna lista reconoce todos los rodeos."""
        b = self.borrador()
        claves = list(b["destinatarios"])
        self.assertIn("delicado=true", b["destinatarios"]["antes_de_copiar"])
        self.assertLess(claves.index("antes_de_copiar"),
                        claves.index("linea_cc"))
        self.assertNotIn("antes_de_copiar", self.borrador(
            delicado=False)["destinatarios"])

    def test_si_hay_duda_pregunta_y_false_la_quita(self):
        datos = dict(tipo="reportar", tema="transporte", **NEZA,
                     descripcion="el chofer nos encierra y no abre")
        b = self.a.crear_borrador(**datos)
        self.assertEqual(lineas(b)[1], "")
        self.assertIn("¿Alguien está lastimando", b["preguntas"][0])
        self.assertIn("delicado=false", b["destinatarios"]
                      ["sin_copias_porque"])
        self.assertTrue(lineas(self.a.crear_borrador(
            **datos, delicado=False))[1])
        # Lo que el texto sí cuenta no se borra con false.
        datos["descripcion"] = "el chofer me manosea"
        self.assertEqual(lineas(self.a.crear_borrador(
            **datos, delicado=False))[1], "")

    def test_el_seguimiento_recuerda_el_peligro_y_lo_dice_primero(self):
        relato = ("el conserje se mete al baño cuando estan las niñas, y hay "
                  "un bache enfrente")
        *_, s, formal = self.todos("baches", relato, peligro="ninez")
        for salida in (s, formal):
            self.assertEqual(list(salida)[0], "emergencia")
            self.assertEqual(salida["emergencia"]["tipo"], "ninez")
            self.assertEqual(lineas(salida), ("", ""))

    def test_el_peligro_se_puede_agregar_al_seguimiento(self):
        caso = self.enviado()
        s = self.a.preparar_seguimiento(caso, peligro="extorsion")
        self.assertEqual(s["emergencia"]["tipo"], "extorsion")
        self.assertEqual(lineas(s)[1], "")
        with self.assertRaises(ErrorDominio):
            self.a.preparar_seguimiento(caso, delicado="sí")

    def test_un_abuso_con_fuga_de_gas_no_se_copia(self):
        b = self.a.crear_borrador(
            "reportar", "huele a gas en la escuela y el maestro toca a las "
                        "niñas", tema="escuela", **NEZA)
        self.assertIn("ninez", (b["emergencia"]["tipo"],
                                *b["emergencia"].get("tambien", ())))
        self.assertEqual(lineas(b)[1], "")

    def test_el_abuso_no_se_cuenta_al_area_del_servicio(self):
        b = self.a.crear_borrador(
            "reportar", "hay cables caidos en la calle y mi vecino toca a mi "
                        "hija", tema="alumbrado",
            que_pide="reparar el alumbrado", **NEZA)
        self.assertIn("Procuraduría de Protección", b["institucion"])
        self.assertNotIn("reparar el alumbrado", b["texto"])
        self.assertIn("no es una denuncia penal", " ".join(b["avisos"]))
        self.assertIn("otro escrito", " ".join(b["avisos"]))

    def test_un_golpe_no_se_manda_a_obras_publicas(self):
        b = self.a.crear_borrador(
            "reportar", "hay un bache y mi esposo me pega", tema="baches",
            **NEZA)
        self.assertEqual(lineas(b), ("", ""))
        self.assertIn("Fiscalía", b["destinatarios"]["como_enviarlo"])


class TestAntesDeContarlo(Base):
    RELATO = ("ya no aguanto los perros sueltos del vecino. fui a decirle y me "
              "enseño lo que trae fajado y pregunto a que hora llega mi señora")
    DATOS = {"tema": "fauna", "delicado": True, **NEZA}

    def pide(self, nombre, **datos):
        if nombre == "crear_caso":
            datos["titulo"] = "Perros sueltos"
        return getattr(self.a, nombre)(
            "arreglar", descripcion=self.RELATO, **self.DATOS, **datos)

    def test_no_hay_escrito_hasta_que_la_persona_decide(self):
        for nombre in ("crear_borrador", "crear_caso"):
            for datos in ({}, {"quiere_denunciar": False},
                          {"quiere_denunciar": False, "hechos":
                           "El vecino me amenazó con una pistola."}):
                r = self.pide(nombre, **datos)
                self.assertIsNone(r["texto"], (nombre, datos))
                self.assertNotIn("destinatarios", r)
        self.assertEqual(self.a.listar_casos()["casos"], [])

    def test_solo_el_tramite_deja_fuera_y_sin_guardar_lo_delicado(self):
        limpio = {"quiere_denunciar": False,
                  "hechos": "Hay perros sueltos en la calle.",
                  "que_pide": "recoger a los perros sueltos"}
        b = self.pide("crear_borrador", **limpio)
        c = self.pide("crear_caso", **limpio)
        self.a.registrar_envio(c["id"], "ventanilla", "F-1", True,
                               "2026-10-01")
        s = self.a.preparar_seguimiento(c["id"])
        for salida in (b, c, s, self.a.consultar_caso(c["id"])):
            self.assertNotRegex(str(salida), "fajado|mi señora")
        self.assertIn("perros sueltos", b["texto"])
        self.assertEqual({lineas(x)[1] for x in (b, c, s)}, {""})

    def test_la_emergencia_se_dice_aunque_no_haya_escrito(self):
        r = self.a.crear_borrador(
            "reportar", "se me hace raro lo de mi vecina", delicado=True,
            peligro="violencia_familiar")
        self.assertEqual(next(iter(r)), "emergencia")
        self.assertIn("911", str(r["emergencia"]))


class TestQuienLoConto(Base):
    def avisa(self, hechos, **datos):
        r = self.a.crear_borrador(
            "reportar", "aviso", hechos=hechos, tema="corrupcion",
            delicado=True, quiere_denunciar=True,
            **NEZA, **datos)
        return any("quién te lo contó" in a for a in r["avisos"])

    def test_avisa_si_el_texto_delata_a_quien_dio_la_informacion(self):
        for hechos in (
                "Según mi cuñado, la obra ya se pagó completa.",
                "Mi cuñado trabaja en la constructora y la mitad regresó.",
                "Me contó mi vecina que venden permisos.",
                "Lo supe por mi hermano, que es policía."):
            self.assertTrue(self.avisa(hechos), hechos)
        for hechos in (
                "Se comenta que la obra ya se pagó completa.",
                "Me pidieron dinero para dejar salir a mi hermano.",
                "Temo por mi hijo. Le cobran por usar la cancha."):
            self.assertFalse(self.avisa(hechos), hechos)


class TestQueFalta(Base):
    def seguimiento(self, que_falta):
        caso = self.enviado()
        self.a.registrar_respuesta(caso, "respuesta_sustantiva", "Irán",
                                   "2026-12-01")
        return self.a.preparar_seguimiento(caso, que_falta=que_falta)

    def test_no_copia_insultos_ni_amenazas(self):
        for dicho in ("son unos pendejos", "si no vienen los voy a quemar"):
            s = self.seguimiento(dicho)
            self.assertNotIn(dicho[:12], s["texto"])
            self.assertEqual(lineas(s), ("", ""))

    def test_un_abuso_o_una_mordida_quitan_copias_y_amabilidad(self):
        s = self.seguimiento("me pidieron mordida para taparlo")
        self.assertEqual(lineas(s)[1], "")
        self.assertNotIn("Atenderlo ahora", s["texto"])
        s = self.seguimiento("su primo toca a mi hija Sofía")
        self.assertIn("ninez", (s["emergencia"]["tipo"],
                                *s["emergencia"].get("tambien", ())))
        self.assertNotIn("Sofía", s["texto"])
        self.assertEqual(lineas(s)[1], "")

    def test_avisa_de_datos_personales(self):
        s = self.seguimiento("mi curp es GOMC800101MDFRRN09")
        self.assertIn("CURP", " ".join(s["avisos"]))


class TestAmenazasPropias(Base):
    def test_no_se_copian_y_las_lineas_van_vacias(self):
        for dicho in (
                "ya se donde vive el regidor, mas le vale arreglar el drenaje",
                "pongan el semaforo o van a correr sangre",
                "yo voy a ir con mi gente a quemarlo",
                "los voy a envenenar",
                "yo mismo voy a buscar al presidente y le rompo su madre",
                "los voy a sacar a madrazos",
                "les vamos a tronar los vidrios"):
            with self.subTest(dicho=dicho):
                b = self.a.crear_borrador("arreglar", dicho, tema="baches",
                                          **NEZA)
                self.assertIn(escritos.FALTA_RELATO, b["texto"])
                self.assertEqual(lineas(b), ("", ""))
                self.assertIn("puede perjudicarte", " ".join(b["avisos"]))


class TestOficinaAcusada(Base):
    def test_no_va_a_la_oficina_de_quien_se_acusa(self):
        for tema, relato, va in (
                ("vialidad", "un transito me pidio mordida de 500 pesos",
                 "Contraloría"),
                ("baches", "hay corrupcion en la obra de la calle, se "
                           "robaron el dinero", "Contraloría"),
                ("basura", "el chofer del camion de basura pide mordida",
                 "Contraloría"),
                ("parques_mercados", "el guardia del parque me toco los "
                                     "pechos", "Fiscalía")):
            with self.subTest(relato=relato):
                b = self.a.crear_borrador("reportar", relato, tema=tema,
                                          **NEZA)
                self.assertIn(va, b["institucion"])

    def test_si_la_persona_la_indico_no_se_llena_para(self):
        b = self.a.crear_borrador(
            "reportar", "el chofer del camion de basura pide mordida",
            "mun-15058-area-servicios-publicos", tema="basura", **NEZA)
        self.assertEqual(lineas(b), ("", ""))
        self.assertIn("Contraloría", b["destinatarios"]["como_enviarlo"])


class TestMenores(Base):
    def test_nada_que_identifique_a_la_nina_llega_a_la_carta(self):
        for relato in (
                "El maestro toca a mi hija Sofía Ramírez, tiene 6 años y va "
                "en 1o A de la primaria Hidalgo",
                "el maestro toca a mi hija sofia ramirez de 6 años",
                "Sofía Ramírez es mi hija y su maestro la toca",
                "El maestro toca a mi hija. Se llama Sofía y tiene 6 años",
                "El maestro toca a Sofía, mi hija, en el salón de primero B"):
            with self.subTest(relato=relato):
                b = self.a.crear_borrador(
                    "reportar", relato, tema="escuela",
                    que_pide="que cambien al maestro de Sofía Ramírez",
                    a_quien_afecta="a Sofía Ramírez de 6 años", **NEZA)
                self.assertEqual(b["emergencia"]["tipo"], "ninez")
                todo = json.dumps([b["texto"], b["texto_corto"]],
                                  ensure_ascii=False).lower()
                for dato in ("sofía", "sofia", "ramírez", "ramirez",
                             "6 años", "1o a", "primero b"):
                    self.assertNotIn(dato, todo)
                self.assertEqual(lineas(b)[1], "")

    def test_si_no_se_puede_limpiar_lo_pide_de_nuevo(self):
        b = self.a.crear_borrador(
            "reportar", "El maestro toca a mi hija, tiene 6 años y va en 1o A",
            tema="escuela", **NEZA)
        self.assertIn(escritos.FALTA_RELATO_MENOR, b["texto"])
        self.assertEqual(lineas(b), ("", ""))
        self.assertIn("sin nombre", b["destinatarios"]["como_enviarlo"])

    def test_reconoce_lo_que_identifica(self):
        self.assertEqual(sin_nombre_de_menor("mi hija Sofía llora"),
                         "mi hija llora")
        for dicho in ("tiene 6 años", "va en 1o A", "se llama Sofía"):
            self.assertTrue(identifica_a_un_menor(dicho), dicho)
        self.assertFalse(identifica_a_un_menor(
            "El maestro toca a mi hija en la primaria Benito Juárez"))


class TestPrivacidad(Base):
    def test_avisa_de_datos_de_otras_personas(self):
        for dicho in (
                "el señor Ernesto Pacheco que vive en Violetas 45 hace ruido",
                "no hay luz frente a mi casa en Rosales 128 interior 3, salgo "
                "a las 5 am y me quedo sola con mis hijos",
                "en mi casa vive un enfermo de VIH",
                "Juan Carlos Méndez del taxi 4521 que estuvo en la cárcel"):
            self.assertTrue(avisos_privacidad(dicho), dicho)
        for dicho in ("Hay un bache en la calle Benito Juárez",
                      "Lomas de Casa Blanca, Querétaro",
                      "La coladera está tapada desde hace 3 meses"):
            self.assertFalse(avisos_privacidad(dicho), dicho)


class TestSenales(unittest.TestCase):
    def test_un_accidente_que_no_paso_no_cuenta(self):
        for dicho in ("casi choco ahí", "casi me caigo. Todavía no hay "
                      "accidentes", "No ha habido accidentes",
                      "por poco se cae una señora"):
            self.assertFalse(senales.ya_hubo_accidente(dicho), dicho)
        for dicho in ("Una señora ya se cayó ahí", "Mi cuñado chocó ayer",
                      "No hay luz y ayer atropellaron a un perro"):
            self.assertTrue(senales.ya_hubo_accidente(dicho), dicho)

    def test_una_falta_de_servicio_no_es_un_cobro(self):
        self.assertFalse(senales.es_de_una_casa(
            "Llevamos nueve días sin una gota de agua, aunque el recibo "
            "sigue llegando puntual"))
        self.assertTrue(senales.es_de_una_casa(
            "No llega el agua y mi recibo vino carísimo"))
        self.assertTrue(senales.es_de_una_casa(
            "se me fue el internet de Telmex", "telecom"))
        self.assertFalse(senales.es_de_una_casa(
            "no hay señal de celular en el pueblo", "telecom"))


if __name__ == "__main__":
    unittest.main()
