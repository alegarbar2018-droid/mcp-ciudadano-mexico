"""A quién le toca: quién hizo el hecho, dónde fue y quién da el servicio."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from mcp_ciudadano_mexico.competencia import (TEMAS, confianza_tema,
                                              institucion_nombrada, puntuar)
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

    def test_si_no_consta_el_organismo_se_pide_mirar_el_recibo(self):
        for lugar, id_ in ((GUADALAJARA, "mun-14039"),
                           (("Chihuahua", "Juárez"), "mun-08037"),
                           (("Yucatán", "Mérida"), "mun-31050")):
            for texto in self.TEXTOS:
                with self.subTest(lugar=lugar, texto=texto):
                    r = self.rutear(texto, lugar)
                    self.assertEqual(r["responsable"]["id"], id_)
                    self.assertNotEqual(r["confianza"], "alta")
                    self.assertIn("recibo", r["datos_faltan"][0])
                    self.assertIn("recibo", r["por_que"])
                    self.assertIn("concesionaria", r["por_que"])

    def test_las_siglas_del_organismo_valen_en_su_estado(self):
        self.revisar((("La CESPT no arregla la fuga", "ent-02-agua"),),
                     ("Baja California", None))
        self.revisar((("La CEA me cobró de más", "ent-22-agua"),),
                     ("Querétaro", "Querétaro"))
        self.revisar((("La JAPAM no arregla la fuga",
                       "mun-22016-area-odapas"),), ("Querétaro", None))
        self.revisar((("La CEA me cobró de más", "mun-14039"),))
        self.revisar((("Un empleado de la CESPT me pidió mordida",
                       "ent-02-contraloria"),),
                     ("Baja California", "Tijuana"))


class TestDelito(ConAlmacen):
    TALA = ("Jalisco", "Tala")

    def test_lo_que_ya_paso_se_denuncia_en_la_fiscalia(self):
        for frase in ("Me robaron el celular en el camión y quiero levantar "
                      "la denuncia", "Quiero denunciar un robo a mi casa",
                      "Me asaltaron en la esquina",
                      "Se metieron a robar a mi casa y ya se fueron",
                      "Mi vecino me amenazó de muerte y quiero denunciarlo",
                      "Un desconocido me amenazó",
                      "Me robaron y la fiscalía no está haciendo nada",
                      "Quiero denunciar que venden droga en la esquina"):
            with self.subTest(frase=frase):
                r = self.rutear(frase, self.TALA)
                self.assertEqual(r["responsable"]["id"], "ent-14-fiscalia")
                self.assertIn("Policía municipal", r["coadyuvante"])
                self.assertIn("denuncia en la fiscalía", r["siguiente_paso"])
                self.assertEqual(
                    r["opciones_segun_institucion"]["para pedir vigilancia"]
                    ["id"], "mun-14083")

    def test_en_curso_o_falta_de_vigilancia_es_la_policia_municipal(self):
        self.revisar([(frase, "mun-14083") for frase in (
            "Falta vigilancia, hay muchos robos",
            "Queremos más patrullas porque roban mucho",
            "La patrulla nunca pasa y ya nos robaron dos veces",
            "Hay venta de droga en la esquina",
            "Quiero denunciar que no hay vigilancia en la colonia",
            "Están asaltando a una señora ahorita")], self.TALA)
        self.assertIsNotNone(self.rutear(
            "Están asaltando a una señora ahorita", self.TALA)["emergencia"])

    def test_una_agresion_no_se_trata_como_crisis_propia(self):
        for frase, tema in (
                ("mi esposo quiere quitarme la vida", "violencia_familiar"),
                ("mi vecino quiere quitarme la vida", "seguridad_local"),
                ("quiero quitarme la vida", "salud_mental")):
            with self.subTest(frase=frase):
                self.assertEqual(puntuar(frase)[0]["tema"], tema)

    def test_desalojo_sin_juez_empieza_por_la_defensoria(self):
        self.revisar((
            ("Me quieren sacar de la casa que rento sin orden de un juez",
             "ent-14-defensoria"),
            ("Me quieren desalojar sin juicio", "ent-14-defensoria"),
            ("Me llegó una demanda de desalojo", "ent-14-judicial")))


class TestTrabajoEnGobierno(ConAlmacen):
    def test_no_se_manda_a_profedet(self):
        for frase in ("Trabajo en el ayuntamiento y me despidieron",
                      "Trabajo en el gobierno del estado y me despidieron",
                      "Soy policía municipal y no me pagan aguinaldo",
                      "Soy maestra estatal y me deben tres quincenas",
                      "Me despidieron del ayuntamiento",
                      "El ayuntamiento de Guadalajara me despidió",
                      "La alcaldía no me ha pagado mi salario",
                      "Trabajo en la presidencia municipal y me despidieron",
                      "Trabajo como intendente en el palacio municipal y no "
                      "me pagan el aguinaldo",
                      "Trabajo en el Poder Judicial del estado y me "
                      "despidieron", "Trabajo en el DIF y me despidieron",
                      "Trabajo en la Secretaría de Salud y me despidieron",
                      "Soy profesor de una universidad estatal y no me pagan "
                      "el aguinaldo", "Trabajo en el taller municipal y no "
                      "me pagan",
                      "Me deben la quincena en la Secretaría de Educación",
                      "Soy maestra y no me han pagado mi sueldo en la "
                      "secundaria estatal",
                      # Federal: tampoco se afirma PROFEDET.
                      "Trabajo en el INE y me despidieron",
                      "Trabajo en IMSS Bienestar y me despidieron",
                      "Soy burócrata federal y no me pagan el aguinaldo",
                      "Soy trabajador de base de la SEP y me quitaron la "
                      "plaza",
                      # Antes se iban a otro tema.
                      "Soy policía municipal y me dieron de baja",
                      "Soy maestra de primaria estatal y me deben tres meses "
                      "de sueldo",
                      "Mi esposo trabaja en el DIF municipal y no le pagan",
                      "Soy secretaria en el juzgado estatal y mi jefe me "
                      "acosa", "Trabajo para el gobierno del estado y no me "
                      "dan vacaciones"):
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

    def test_imss_pemex_infonavit_correos_y_cfe_van_a_profedet(self):
        # Los cuatro primeros constan en sus preguntas frecuentes; CFE, en
        # su manual. Las ligas están en competencia.py.
        for frase in ("Trabajo en el IMSS y no me pagan las guardias",
                      "Trabajo en el hospital general del IMSS y no me pagan",
                      "Trabajo en Pemex y me rescindieron el contrato",
                      "Me corrieron de Pemex",
                      "Trabajo en el Infonavit y no me pagan",
                      "Trabajo en Correos de México y me despidieron",
                      "Trabajo en el Servicio Postal Mexicano y me "
                      "despidieron",
                      "La CFE me despidió",
                      "El IMSS no me ha pagado mi sueldo",
                      "Soy guardia de seguridad privada en el IMSS y la "
                      "empresa me debe un mes"):
            with self.subTest(frase=frase):
                r = self.rutear(frase)
                self.assertEqual(r["tema"], "laboral")
                self.assertEqual(r["responsable"]["id"], "profedet")
                self.assertEqual(r["confianza"], "alta")

    def test_lo_que_debe_la_institucion_no_es_un_sueldo(self):
        self.revisar((
            ("El IMSS no me paga mi pensión", "imss"),
            ("Soy pensionado del IMSS y no me depositaron el aguinaldo",
             "imss"),
            ("Trabajo en la CFE y no hay luz en mi casa", "cfe")))
        self.assertNotIn("asunto de trabajo", json.dumps(
            puntuar("El banco me descontó de mi sueldo un cobro"),
            ensure_ascii=False))

    def test_el_despido_gana_sobre_donde_se_trabaja(self):
        for frase, id_ in (
                ("Soy barrendero del municipio y me deben dos quincenas",
                 None),
                ("Trabajo en la basura del municipio y no me dieron "
                 "aguinaldo", None),
                ("Soy chofer del DIF y me corrieron", None),
                ("Me despidieron por pedir permiso de maternidad en la "
                 "alcaldía", None),
                ("Cuido niños en una guardería y no me pagan mi sueldo",
                 "profedet"),
                ("Trabajo en la escuela y me despidieron", "profedet"),
                ("Me despidieron por estar embarazada", "profedet")):
            with self.subTest(frase=frase):
                r = self.rutear(frase)
                self.assertEqual(r["tema"], "laboral")
                self.assertEqual(r["confianza_tema"], "alta")
                self.assertEqual(r["responsable"]["id"], id_)

    def test_la_alcaldia_puede_ser_solo_el_lugar(self):
        self.revisar((
            ("Trabajo en una tienda de la alcaldía Tlalpan y me despidieron",
             "profedet"),
            ("Trabajo en la alcaldía Tlalpan y me despidieron", None),
            ("Trabajo en un taller de la alcaldía y me despidieron", None)),
            ("CDMX", "Tlalpan"))

    def test_quien_trabaja_en_una_empresa_si_va_a_profedet(self):
        self.revisar([(frase, "profedet") for frase in (
            "Me despidieron de la fábrica", "Mi patrón no me paga",
            "Me despidieron de una tienda en el municipio de Tala",
            "Soy vecina del municipio de Tala y me despidieron",
            "Trabajo en una tienda y el ayuntamiento la clausuró, me "
            "despidieron",
            "Trabajo en el municipio de Zapopan en una fábrica y no me pagan "
            "mis horas extra",
            "Trabajo en una cocina en el municipio de Tala y no me pagan",
            "Soy albañil del municipio de Tala y mi patrón no me paga",
            "Trabajo en una farmacia frente al ayuntamiento y me despidieron",
            "Trabajo en una empresa que da limpieza al ayuntamiento y no me "
            "pagan",
            "Soy mesero, el gobierno no ayuda y no me pagan",
            "Me despidieron de una constructora que hace obras del gobierno"
        )])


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

    def test_el_tema_indicado_aparte_gana_sobre_el_texto(self):
        frase = "hay un bache tema: poda"
        for tema in TEMAS:
            with self.subTest(tema=tema):
                resultados = puntuar(frase, tema_indicado=tema)
                self.assertEqual(resultados[0]["tema"], tema)
                self.assertEqual(confianza_tema(resultados), "alta")
        self.assertEqual(puntuar(frase, tema_indicado="inventado")[0]["tema"],
                         "poda")
        self.assertEqual(puntuar("algo raro", tema_indicado="medio ambiente")
                         [0]["tema"], "medio_ambiente")

    def test_formas_de_escribir_el_tema(self):
        for tema in TEMAS:
            for texto in (f"tema: {tema}", f"tema : {tema}",
                          f"TEMA:{tema.replace('_', ' ')}",
                          f"«tema: {tema.replace('_', '-')}».",
                          f"tema: vialidad tema: {tema} por favor"):
                with self.subTest(texto=texto):
                    self.assertEqual(
                        puntuar(f"hay un bache {texto}")[0]["tema"], tema)
        for texto, tema in (("tema: medio ambiente", "medio_ambiente"),
                            ("tema: violencia de género",
                             "violencia_familiar"),
                            ("tema: fauna tema: inventado", "fauna"),
                            ("sistema: fauna", "baches")):
            with self.subTest(texto=texto):
                self.assertEqual(
                    puntuar(f"hay un bache {texto}")[0]["tema"], tema)

    def test_un_dano_viejo_que_sigue_ahi_conserva_la_confianza(self):
        for frase, tema, confianza in (
                ("Hace una semana se cayó un poste con cables en la calle y "
                 "ahí sigue", "electricidad", "alta"),
                ("El año pasado se cayó un cable de luz y no lo quitan",
                 "electricidad", "alta"),
                ("El techo de la escuela se cayó hace un año y ahí sigue",
                 "escuela", "media")):
            with self.subTest(frase=frase):
                resultados = puntuar(frase)
                self.assertEqual(resultados[0]["tema"], tema)
                self.assertEqual(confianza_tema(resultados), confianza)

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


class TestProblemasCotidianos(ConAlmacen):
    def test_el_tema(self):
        # Escritas distinto de las frases con que se midió el error.
        for frase, tema in (
                ("Pavimentaron mal y la calle quedó levantada", "baches"),
                ("Repavimentaron hace un mes y ya se abrió todo", "baches"),
                ("La banqueta de la escuela está destruida", "baches"),
                ("El vecino pone música hasta la madrugada", "ruido"),
                ("El perro de al lado ladra toda la noche", "ruido"),
                ("Construyen tres pisos sin licencia", "licencias_locales"),
                ("Qué permiso necesito para una fonda", "licencias_locales"),
                ("El seguro del carro no responde", "servicios_financieros"),
                ("Mi hija salió ayer y no regresa ni contesta",
                 "personas_desaparecidas"),
                ("Pongan un tope frente a la primaria", "vialidad"),
                ("Falta una señal vial en el crucero", "vialidad"),
                ("Tienen un perro encadenado sin agua", "fauna"),
                ("La Guardia Nacional revisó mi celular",
                 "derechos_humanos"),
                # No deben cambiar.
                ("Quiero sacar el agua de la casa, se inundó",
                 "agua_municipal"),
                ("El seguro social no me paga la incapacidad",
                 "seguridad_social"),
                ("Los ambulantes tapan la banqueta", "parques_mercados")):
            with self.subTest(frase=frase):
                self.assertEqual(puntuar(frase)[0]["tema"], tema)

    def test_sin_dependencia_conocida_no_se_nombra_al_ayuntamiento(self):
        self.revisar((("Me discriminaron por ser gay", None),))

    def test_transito_municipal_dice_de_quien_es(self):
        self.revisar((("Un agente de tránsito municipal me pidió mordida",
                       CONTRALORIA),))


class TestPalabrasConDosSentidos(ConAlmacen):
    def test_estar_al_corriente_no_es_electricidad(self):
        for frase, tema in (
                ("Nos cortaron el agua sin avisar y estamos al corriente",
                 "agua_municipal"),
                ("Estoy al corriente con el predial y me quieren embargar",
                 "predial"),
                ("Se llevó la corriente a un señor", "proteccion_civil"),
                ("No hay corriente en mi casa", "electricidad"),
                ("Me cortaron la luz y estoy al corriente",
                 "electricidad")):
            with self.subTest(frase=frase):
                temas = [r["tema"] for r in puntuar(frase)]
                self.assertEqual(temas[0], tema)
                if tema != "electricidad":
                    self.assertNotIn("electricidad", temas)

    def test_tala_es_un_municipio(self):
        for frase, tema in (
                ("Baches en Tala", "baches"),
                ("Trabajo en el ayuntamiento de Tala y me despidieron",
                 "laboral"),
                ("Denuncio tala clandestina en Tala", "medio_ambiente")):
            with self.subTest(frase=frase):
                temas = [r["tema"] for r in puntuar(frase)]
                self.assertEqual(temas[0], tema)
                self.assertEqual("medio_ambiente" in temas,
                                 tema == "medio_ambiente")

    def test_desborde_y_humo_van_a_proteccion_civil(self):
        for frase, tema in (
                ("Se desbordó el río y se metió a las casas",
                 "proteccion_civil"),
                ("Metimos el anafre al cuarto y mi mamá se desmayó",
                 "proteccion_civil"),
                ("La presa está por desbordarse", "agua_federal")):
            with self.subTest(frase=frase):
                r = self.rutear(frase)
                self.assertTrue(r["emergencia"])
                self.assertEqual(r["tema"], tema)


class TestSeguroYVivienda(ConAlmacen):
    def test_el_seguro_es_el_imss(self):
        for frase in ("En el Seguro me dieron la cita con el especialista "
                      "hasta dentro de ocho meses",
                      "El Seguro Social no me atiende",
                      "Me dieron incapacidad en el Seguro y no la pagan",
                      "El IMSS no me da mi medicina"):
            with self.subTest(frase=frase):
                r = self.rutear(frase)
                self.assertEqual(r["responsable"]["id"], "imss")
                self.assertEqual(r["confianza"], "alta")
                self.assertNotIn("ISSSTE", " ".join(r["datos_faltan"]))

    def test_un_seguro_privado_no_es_el_imss(self):
        for frase in ("El seguro no me quiere pagar el choque",
                      "En el seguro del coche no me contestan",
                      "El seguro médico privado no autoriza mi cirugía"):
            with self.subTest(frase=frase):
                responsable = self.rutear(frase)["responsable"] or {}
                self.assertNotEqual(responsable.get("id"), "imss")

    def test_vivienda_sin_urgencia_medica(self):
        for frase, nombre in (
                ("El Infonavit me sigue descontando y ya terminé de pagar "
                 "mi casa", "INFONAVIT"),
                ("El FOVISSSTE no me entrega mi escritura", "FOVISSSTE")):
            with self.subTest(frase=frase):
                r = self.rutear(frase)
                self.assertIn(nombre, r["responsable"]["nombre"])
                self.assertNotIn("urgencia", r["siguiente_paso"])
                self.assertNotIn("IMSS", " ".join(r["datos_faltan"]))

    def test_en_una_clinica_si_se_habla_de_la_urgencia(self):
        r = self.a._ruteador.rutear("seguridad_social", "El ISSSTE no atiende")
        self.assertIn("urgencias", r["siguiente_paso"])


class TestCuotasFotosYObras(ConAlmacen):
    def test_la_cuota_escolar_no_es_extorsion(self):
        for frase, tema in (
                ("En la primaria de mi hija piden cuota obligatoria para "
                 "inscribirla", "escuela"),
                ("Nos piden una cuota obligatoria en el kínder público",
                 "escuela"),
                ("Unos tipos nos piden cuota a los maestros de la escuela",
                 "extorsion"),
                ("Me piden cuota por dejarme trabajar", "extorsion")):
            with self.subTest(frase=frase):
                self.assertEqual(self.rutear(frase)["tema"], tema)

    def test_amenaza_con_fotos_va_a_la_fiscalia(self):
        self.revisar([(frase, "ent-14-fiscalia") for frase in (
            "Me piden dinero para no publicar mis fotos íntimas",
            "Me amenazan con publicar mis fotos desnuda si no deposito",
            "Mi ex amenaza con subir mis fotos íntimas")])
        self.assertEqual(
            puntuar("Tomé fotos del bache y las voy a publicar")[0]["tema"],
            "baches")

    def test_denunciar_una_obra_no_es_pedir_un_permiso(self):
        for frase, denuncia in (
                ("Obra sin permiso junto a mi casa, quiero que la clausuren",
                 True),
                ("Mi vecino abrió un taller sin licencia", True),
                ("Abrieron un bar junto a la primaria y creo que no tiene "
                 "permiso", True),
                ("Están levantando un edificio de ocho pisos donde solo "
                 "dejan tres", True),
                ("Quiero abrir una tienda y no sé qué licencia necesito",
                 False),
                ("Me clausuraron por no tener licencia", False)):
            with self.subTest(frase=frase):
                r = self.rutear(frase)
                self.assertEqual(r["tema"], "licencias_locales")
                self.assertEqual(r["responsable"]["id"], "mun-14039")
                self.assertRegex(r["siguiente_paso"], "inspección.*folio")
                destino = self.a._ruteador.rutear(
                    "licencias_locales", frase, "14",
                    self.a.catalogo_nacional.nodo("mun-14039"))
                self.assertEqual("siguiente_paso" in destino, denuncia)


class TestLugarDelTexto(ConAlmacen):
    def avisos(self, frase, *lugar):
        r = self.rutear(frase, lugar)
        return [a for a in r["avisos"] if "mencionas" in a], r

    def test_otro_municipio_sin_su_estado(self):
        for frase, estado, municipio, dice in (
                ("Bache en Tlalpan", "CDMX", "Coyoacán", "Tlalpan"),
                ("Hay baches en Cancún", "Yucatán", "Mérida", "Cancún"),
                ("Baches en el municipio de Tala", "Jalisco", "Guadalajara",
                 "Tala"),
                ("Baches en la alcaldía de Tlalpan", "CDMX", "Coyoacán",
                 "Tlalpan")):
            with self.subTest(frase=frase):
                avisos, r = self.avisos(frase, estado, municipio)
                self.assertEqual(len(avisos), 1)
                self.assertIn(dice, avisos[0])
                self.assertEqual(r["confianza"], "baja")

    def test_calles_colonias_y_nombres_repetidos_no_avisan(self):
        for frase in ("Bache en Tlalpan 1200", "Bache en Tlalpan y Ermita",
                      "Bache en Tlalpan esquina Ermita",
                      "Bache en la colonia Guadalajara",
                      "Bache en la calle Zapopan", "Bache en Carmen",
                      "Bache en Benito Juárez", "Bache en Coyoacán"):
            with self.subTest(frase=frase):
                self.assertEqual(
                    self.avisos(frase, "CDMX", "Coyoacán")[0], [])
        # Suchiate, Chiapas, tiene su propia Ciudad Hidalgo.
        self.assertEqual(self.avisos("Bache en Ciudad Hidalgo", "Chiapas",
                                     "Suchiate")[0], [])

    def test_ciudades_con_otro_nombre_de_municipio(self):
        for ciudad, estado, id_, municipio in (
                ("Villahermosa", "Tabasco", "27004", "Centro"),
                ("Ciudad Obregón", "Sonora", "26018", "Cajeme"),
                ("Los Mochis", "Sinaloa", "25001", "Ahome"),
                ("Chetumal", "Quintana Roo", "23004", "Othón P. Blanco"),
                ("Cd. Victoria", "Tamaulipas", "28041", "Victoria"),
                ("Ciudad Mante", "Tamaulipas", "28021", "El Mante"),
                ("Ciudad del Carmen", "Campeche", "04003", "Carmen"),
                ("Ciudad Guzmán", "Jalisco", "14023", "Zapotlán el Grande"),
                ("Ciudad Hidalgo", "Michoacán", "16034", "Hidalgo"),
                ("Ciudad Acuña", "Coahuila", "05002", "Acuña"),
                ("Ciudad Cuauhtémoc", "Chihuahua", "08017", "Cuauhtémoc"),
                ("Puerto Escondido", "Oaxaca", "20318",
                 "San Pedro Mixtepec"),
                ("Ixtapa", "Guerrero", "12038", "Zihuatanejo de Azueta")):
            with self.subTest(ciudad=ciudad):
                r = self.rutear("Hay un bache", (estado, ciudad))
                self.assertEqual(r["responsable"]["id"], f"mun-{id_}")
                self.assertTrue(any(
                    f"{ciudad} pertenece al municipio de {municipio}," in a
                    for a in r["avisos"]), r["avisos"])

    def test_esas_ciudades_valen_solo_en_su_estado(self):
        self.revisar((("Hay un bache", None),), ("Chiapas", "Ciudad Hidalgo"))
        self.revisar((("Hay un bache", "mun-07044"),), ("Chiapas", "Ixtapa"))
        self.revisar((("Hay un bache", None),), (None, "Villahermosa"))
        # Hay Tula de Allende y Atotonilco de Tula: se pregunta.
        self.revisar((("Hay un bache", None),), ("Hidalgo", "Tula"))


if __name__ == "__main__":
    unittest.main()
