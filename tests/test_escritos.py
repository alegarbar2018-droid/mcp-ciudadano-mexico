"""Escritos: redacción, leyes, tono, copias y datos guardados."""

import json
import os
import re
import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from unittest import mock

RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
sys.path.insert(0, os.path.dirname(__file__))

import lista_trabajo_funcionarios as lista
import validate_datos as vd
from mcp_ciudadano_mexico import casos, escritos
from mcp_ciudadano_mexico.store import Almacen, ErrorDominio
from mcp_ciudadano_mexico.temas import TEMAS
from test_casos import ESQUEMA_ORIGINAL

HOY = date(2026, 12, 24)
CRUDO = ("ola pues es q ya tiene 3 meses un baches enorme en mi calle y ya se "
         "cayo una moto")
OBRAS = "mun-15058-area-obras-publicas"
NEZA = {"estado": "Estado de México", "municipio": "Nezahualcóyotl"}
BACHE = {
    "tipo": "arreglar", "descripcion": CRUDO, "tema": "baches",
    "hechos": "Hay un bache muy grande. Ya se cayó una moto.",
    "desde_cuando": "hace 3 meses", "responsable_id": OBRAS,
    "ubicacion": "Calle Norte 5, colonia Prados de Aragón, Nezahualcóyotl",
    **NEZA}
RECLAMOS = re.compile(
    r"inconformidad|exijo|exig|daré seguimiento|si no recibo|so pena|"
    r"consecuencias|voto|partido|agradezco su", re.IGNORECASE)


class Base(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = os.path.join(carpeta.name, "casos.sqlite3")
        self.a = self.abrir()
        reloj = mock.patch.object(casos, "_hoy", lambda: HOY)
        reloj.start()
        self.addCleanup(reloj.stop)

    def abrir(self):
        almacen = Almacen(self.ruta)
        self.addCleanup(lambda: almacen._conn and almacen._conn.close())
        return almacen

    def borrador(self, **cambios):
        return self.a.crear_borrador(**{**BACHE, **cambios})

    def enviado(self, fecha="2026-11-02", **cambios):
        datos = {**BACHE, "titulo": "Bache en Norte 5", **cambios}
        caso_id = self.a.crear_caso(**datos)["id"]
        self.a.registrar_envio(caso_id, "ventanilla", "F-9", True, fecha)
        return caso_id


class TestLimpieza(unittest.TestCase):
    def test_limpia_solo_lo_seguro(self):
        for crudo, limpio in (
                ("  hola   hay  un bache ", "Hay un bache."),
                ("Hola, buenas tardes: no hay luz!", "No hay luz!"),
                ("ola pues no pasa la basura", "Pues no pasa la basura."),
                ("uno\n\n\n\ndos", "Uno\n\ndos."),
                ("hola", "Hola."),
                # Nada de esto es un saludo.
                ("Ola de robos en la colonia", "Ola de robos en la colonia."),
                ("ola de calor", "Ola de calor."),
                ("Buenas noches de sueño no hay", None)):
            esperado = limpio or crudo + "."
            self.assertEqual(escritos.limpiar(crudo), esperado, crudo)

    def test_no_cambia_ninguna_palabra_de_los_hechos(self):
        limpio = escritos.limpiar(CRUDO)
        self.assertEqual(limpio.lower().rstrip("."), CRUDO[4:])

    def test_desde_cuando_y_a_quien_afecta_se_leen_bien(self):
        for dicho, frase in (
                ("hace 3 meses", "Esto ocurre desde hace 3 meses."),
                ("3 meses", "Esto ocurre desde hace 3 meses."),
                ("desde enero", "Esto ocurre desde enero."),
                ("El 3 de marzo", "Ocurrió el 3 de marzo."),
                ("ayer en la tarde", "Ocurrió ayer en la tarde."),
                ("todas las noches", "Pasa todas las noches."),
                ("no me acuerdo bien", "Sobre cuándo empezó: "
                 "no me acuerdo bien.")):
            self.assertEqual(escritos._desde(dicho), frase)
        for dicho, frase in (
                ("vecinos", "Afecta a vecinos."),
                ("El kínder", "Afecta al kínder."),
                ("afecta a todos", "Afecta a todos.")):
            self.assertEqual(escritos._afecta(dicho), frase)


class TestPeticion(Base):
    def test_el_primer_escrito_invita_y_dice_todo(self):
        b = self.borrador(a_quien_afecta="vecinos y motociclistas",
                          intentos_previos="llamé y me dieron el folio 456",
                          nombre_solicitante="Ana Pérez")
        texto = b["texto"]
        for parte in ("Asunto: Apoyo para reparar un bache en la calle "
                      "Norte 5", "Solicito su apoyo para reparar un bache",
                      "Hay un bache muy grande.", "Lleva 3 meses.",
                      "Afecta a vecinos y motociclistas", "folio 456",
                      "respuesta por escrito", "artículo 8o.", "Ana Pérez",
                      "Con copia para:"):
            self.assertIn(parte, texto)
        self.assertNotRegex(texto, RECLAMOS)
        # Solo queda por llenar lo imprescindible.
        self.assertEqual(re.findall(r"\[.*?\]", texto),
                         ["[correo o teléfono para recibir la respuesta]"])
        self.assertLess(len(texto.split()), 150)

    def test_el_beneficio_va_al_principio_y_la_ley_al_final(self):
        texto = self.borrador()["texto"]
        orden = [texto.index(p) for p in (
            "Solicito su apoyo", "Lleva 3 meses", "Hay un bache",
            "ayudaría a evitar otro accidente", "Le agradeceré",
            "con base en el artículo 8o. constitucional", "Atentamente", "Con copia para")]
        self.assertEqual(orden, sorted(orden))
        self.assertEqual(texto.count("ayudaría a"), 1)

    def test_el_formal_pone_la_ley_antes_y_sigue_siendo_respetuoso(self):
        texto = self.borrador(intensidad="formal")["texto"]
        self.assertLess(texto.index("Con base en"), texto.index("Hay un bache"))
        self.assertNotIn("ayudaría", texto)
        self.assertNotRegex(texto, RECLAMOS)

    def test_tres_peticiones_como_maximo_ademas_del_folio(self):
        for tema in TEMAS:
            for tipo in escritos.TIPOS_CASO - {"informacion"}:
                for rid in ("cndh", "dip-15-29"):
                    texto = self.a.crear_borrador(
                        tipo, "Hechos.", rid, tema=tema)["texto"]
                    puntos = re.findall(r"^\d\. .*", texto, re.MULTILINE)
                    self.assertLessEqual(len(puntos), 3, (tema, tipo))
                    # Un solo punto no es una lista.
                    self.assertNotEqual(len(puntos), 1, (tema, tipo))
                    self.assertNotIn("folio", " ".join(puntos))
                    self.assertIn("respuesta por escrito"
                                  if rid == "cndh" else "me responda por "
                                  "escrito" if tipo in ("arreglar", "reportar")
                                  else "por escrito", texto)
                    self.assertNotRegex(texto, RECLAMOS)
        pedido = self.borrador(que_pide="tapar; pintar; avisar; revisar")
        self.assertIn("1. Pintar.\n2. Avisar. Revisar.\n\n", pedido["texto"])

    def test_si_solo_llega_lo_crudo_avisa_al_asistente(self):
        crudo = self.a.crear_borrador("arreglar", CRUDO)
        self.assertIn("Redáctalos", crudo["para_el_asistente"])
        self.assertIn("3 meses un baches enorme", crudo["texto"])
        self.assertNotIn("Ola", crudo["texto"])
        self.assertNotIn("para_el_asistente", self.borrador())
        self.assertIn("largos", self.borrador(
            hechos="Hay un bache. " * 90)["para_el_asistente"])

    def test_texto_corto_y_preguntas_respetan_su_limite(self):
        largo = "Hay un bache muy grande en la esquina. " * 60
        for tipo in escritos.TIPOS_CASO:
            b = self.a.crear_borrador(
                tipo, largo, OBRAS, hechos=largo[:2900], tema="baches",
                ubicacion="Calle " + "muy larga " * 40, que_pide=largo[:900],
                desde_cuando="desde " + "hace mucho " * 15, **NEZA)
            self.assertLessEqual(len(b["texto_corto"]), 500, tipo)
            self.assertLessEqual(len(b["preguntas"]), 3, tipo)
            self.assertTrue(b["que_adjuntar"] and b["estrategia"])
        pobre = self.a.crear_borrador("arreglar", "hay un bache")
        self.assertEqual(len(pobre["preguntas"]), 3)
        self.assertIn("municipio", pobre["preguntas"][0])

    def test_pide_la_calle_si_solo_se_sabe_el_municipio(self):
        b = self.borrador(ubicacion=None)
        self.assertIn("en [calle y colonia], Nezahualcóyotl", b["texto"])
        self.assertIn("calle", b["preguntas"][0])
        ya_dicho = self.borrador(ubicacion=None,
                                 hechos="Hay un bache en la calle Norte 5.")
        self.assertNotIn("[calle", ya_dicho["texto"])

    def test_reconocer_solo_si_la_persona_quiere(self):
        frase = "compartiré el resultado"
        self.assertNotIn(frase, self.borrador()["texto"])
        self.assertIn(frase, self.borrador(ofrece_reconocer=True)["texto"])
        self.assertNotIn(frase, self.borrador(
            ofrece_reconocer=True, intensidad="formal")["texto"])

    def test_rechaza_opciones_que_no_existen(self):
        for malo in ({"intensidad": "amenazante"}, {"copias": "sí"},
                     {"ofrece_reconocer": 1}, {"hechos": 5}):
            with self.assertRaises(ErrorDominio):
                self.borrador(**malo)


class TestAsuntosDelicados(Base):
    def test_son_sobrios_y_sin_beneficio(self):
        for tema in escritos.SOBRIOS:
            b = self.a.crear_borrador("reportar", "Hechos.", "mun-15058",
                                      tema=tema, ofrece_reconocer=True,
                                      **NEZA)
            self.assertEqual(b["tono"], "sobrio", tema)
            self.assertNotRegex(b["texto"], "ayudaría|Con gusto|Buen día")
            self.assertEqual(b["destinatarios"]["linea_cc"], "", tema)
            self.assertIn("exponer", b["destinatarios"]["sin_copias_porque"])

    def test_un_abuso_cuenta_aunque_el_tema_sea_otro(self):
        b = self.borrador(hechos="Hay un bache y un inspector me pidió "
                                 "mordida.")
        self.assertEqual(b["tono"], "sobrio")
        self.assertEqual(b["destinatarios"]["con_copia"], [])
        # Un lugar cercano no vuelve delicado un bache.
        b = self.borrador(hechos="Hay un bache frente al hospital.")
        self.assertEqual(b["tono"], "cordial")

    def test_un_peligro_en_la_calle_es_sobrio_pero_se_copia(self):
        b = self.borrador(tema="electricidad", responsable_id="cfe",
                          descripcion="hay un cable caido echando chispas",
                          hechos=None)
        self.assertTrue(b["emergencia"])
        self.assertEqual(b["tono"], "sobrio")
        self.assertTrue(b["destinatarios"]["con_copia"])

    def test_la_denuncia_puede_ir_sin_nombre(self):
        b = self.a.crear_borrador("reportar", "Me pidieron mordida.",
                                  "mun-15058-area-contraloria",
                                  tema="corrupcion")
        self.assertIn("quita esta línea si no quieres darlo", b["texto"])
        self.assertIn("constituyen una falta administrativa", b["texto"])

    def test_la_persona_puede_decidir_las_copias(self):
        b = self.a.crear_borrador("reportar", "Hechos.", "mun-15058",
                                  tema="corrupcion", copias=True, **NEZA)
        self.assertTrue(b["destinatarios"]["con_copia"])
        b = self.borrador(copias=False)
        self.assertEqual(b["destinatarios"]["linea_cc"], "")
        self.assertIn("decidió", b["estrategia"])
        self.assertNotIn("Con copia", b["texto"])


class TestLeyes(Base):
    def normas(self, **cambios):
        return [n["norma"] for n in
                self.borrador(**cambios)["por_que_estas_leyes"]]

    def test_dos_como_maximo_y_con_su_fuente(self):
        for tema in TEMAS:
            for rid in ("mun-15058", "mun-09007", "ent-15", "cndh"):
                b = self.a.crear_borrador("reportar", "x", rid, tema=tema)
                leyes = b["por_que_estas_leyes"]
                self.assertIn(len(leyes), (1, 2))
                self.assertIn("8o.", leyes[0]["norma"])
                for ley in leyes:
                    self.assertTrue(ley["que_dice"] and ley["cita"])
                    self.assertTrue(ley["fuente_url"].startswith("http"))

    def test_el_115_es_solo_de_municipios_y_no_de_la_ciudad(self):
        self.assertIn("115", self.normas()[1])
        for rid, tema in (("mun-09007", "baches"), ("ent-15", "baches"),
                          ("ent-19-agua", "agua_municipal"),
                          ("mun-ayuntamiento-generico", "baches"),
                          (None, "baches"), ("sict", "baches")):
            normas = " ".join(self.normas(
                responsable_id=rid, tema=tema, estado=None, municipio=None))
            self.assertNotIn("115", normas, rid)

    def test_las_que_dependen_del_caso_solo_si_el_texto_lo_dice(self):
        def escuela(hechos):
            return " ".join(self.normas(
                tema="escuela", hechos=hechos, descripcion=hechos,
                responsable_id="ent-15-seceducacion"))
        self.assertIn("Educación", escuela(
            "En la primaria pública cobran cuota para inscribir."))
        # Si no se sabe que es pública, no se cita.
        self.assertNotIn("Educación", escuela("Cobran cuota para inscribir."))
        self.assertNotIn("Educación", escuela("Se cayó una barda."))
        self.assertNotIn("Educación", escuela(
            "El colegio particular cobra otra cuota."))

    def test_a_quien_gestiona_no_se_le_cita_la_obligacion_de_otro(self):
        self.assertEqual(len(self.normas(responsable_id="dip-15-29")), 1)

    def test_ningun_escrito_afirma_un_plazo(self):
        for tema in TEMAS:
            texto = self.a.crear_borrador("arreglar", "x", "mun-15058",
                                          tema=tema)["texto"]
            self.assertNotRegex(texto, r"plazo|\d+ días", tema)

    def test_el_validador_detecta_un_fundamento_sin_respaldo(self):
        def errores(**cambios):
            norma = {**escritos.FUNDAMENTOS[3], **cambios}
            return list(vd.errores_fundamentos([norma], TEMAS, "2026-12-24"))
        self.assertIn("115", escritos.FUNDAMENTOS[3]["articulo"])
        self.assertEqual(errores(), [])
        for malo in ({"cita": ""}, {"fuente_url": "https://ejemplo.com/x"},
                     {"consultado_en": "2027-01-01"}, {"temas": ["nada"]},
                     {"niveles": ["federal"]}, {"excepto_entidades": []},
                     {"solo_tipos": ["queja"]}):
            self.assertTrue(errores(**malo), malo)
        norma = escritos.FUNDAMENTOS[0]
        self.assertTrue(list(vd.errores_fundamentos(
            [norma, norma], TEMAS, "2026-12-24")))


class TestDestinatarios(Base):
    def destinos(self, **cambios):
        return self.borrador(**cambios)["destinatarios"]

    def test_lineas_listas_para_pegar(self):
        d = self.destinos()
        self.assertEqual(d["linea_para"],
                         "direccionobraspublicas@nezahualcoyotl.gob.mx")
        self.assertEqual(d["linea_cc"].count("@senado.gob.mx"), 3)
        for quien in (d["para"], *d["con_copia"]):
            for campo in ("cargo", "por_que", "correo", "uso", "fuente_url"):
                self.assertTrue(quien[campo], campo)
            self.assertEqual(quien["estado_correo"], "verificado")
        for quien in d["sin_correo"]:
            self.assertTrue(quien["canal"])
            self.assertNotIn("correo", quien)
        self.assertIn("todo el texto", d["aviso_privacidad"])

    def test_cada_escalon_conserva_y_suma(self):
        cc = [set(self.destinos(intensidad=i)["linea_cc"].split(", "))
              for i in escritos.INTENSIDADES]
        self.assertLessEqual(cc[0], cc[1])
        self.assertLessEqual(cc[1], cc[2])
        self.assertIn("contraloriainterna@nezahualcoyotl.gob.mx", cc[2])
        self.assertNotIn("contraloriainterna@nezahualcoyotl.gob.mx", cc[0])

    def test_ningun_correo_sin_verificar_ni_de_otro_uso_en_las_lineas(self):
        buenos = {}
        for m in (*self.a.catalogo_nacional.municipios, *self.a.personas):
            c = m["contacto"]
            if c.get("email"):
                buenos[c["email"]] = (c["email_estado"], c.get("email_uso"))
        municipios = [m for m in self.a.catalogo_nacional.municipios
                      if m["contacto"].get("email")][:150]
        self.assertTrue(municipios)
        for m in municipios:
            d = self.a.crear_borrador("arreglar", "x", m["id"],
                                      tema="alumbrado",
                                      intensidad="formal")["destinatarios"]
            lineas = [x for x in f"{d['linea_para']}, {d['linea_cc']}"
                      .split(", ") if x]
            self.assertLessEqual(len(lineas), 6)
            self.assertEqual(len(lineas), len(set(lineas)))
            for correo in lineas:
                estado, uso = buenos.get(correo, ("verificado", "titular"))
                self.assertEqual(estado, "verificado", correo)
                self.assertNotIn(uso, (None, "transparencia"), correo)
            for quien in d.get("por_confirmar", []):
                self.assertIn("sin confirmar", quien["aviso"])

    def test_las_senadurias_van_todas_sin_mirar_partido(self):
        for m, clave in (("mun-14039", "14"), ("mun-02004", "02")):
            d = self.a.crear_borrador("arreglar", "x", m,
                                      tema="baches")["destinatarios"]
            ids = {q["id"] for q in d["con_copia"] + d["sin_correo"]
                   if q.get("id", "").startswith("sen-")}
            self.assertEqual(ids, {f"sen-{clave}-{n}" for n in (1, 2, 3)})
            self.assertNotIn("partido", json.dumps(d))

    def test_no_elige_diputacion_si_hay_varias(self):
        d = self.destinos()
        self.assertNotIn("dip-", json.dumps(d))
        self.assertIn("sección", d["falta_para_copiar"])
        self.assertTrue([p for p in self.borrador()["preguntas"]
                         if "sección" in p])
        unica = {"estado": "identificada", "opciones": [{"id": "dip-15-29"}]}
        base = self.a._representantes(
            self.a.catalogo_nacional.ubicar(**NEZA))
        with mock.patch.object(self.a, "_representantes", return_value={
                **base, "diputacion_federal": unica}):
            d = self.destinos(seccion="1")
        quien, = [q for q in d["sin_correo"] + d.get("por_confirmar", [])
                  if q.get("id") == "dip-15-29"]
        self.assertIn("distrito 29", quien["cargo"])
        if quien.get("estado_correo") == "por_reverificar":
            # Se ofrece aparte, con su página, y no se cuela en CC.
            self.assertNotIn(quien["correo"], d["linea_cc"])
            self.assertIn("fuente_url", quien["aviso"])
            self.assertIn("por_confirmar", d["como_enviarlo"])
        self.assertNotIn("sección", d.get("falta_para_copiar", ""))

    def test_la_carta_nombra_cargos_y_no_personas_ni_correos(self):
        b = self.borrador(intensidad="formal")
        pie = b["texto"].split("Con copia para:")[1]
        self.assertIn("Senadurías del Estado de México", pie)
        self.assertNotIn("@", pie)
        for quien in b["destinatarios"]["con_copia"]:
            if quien.get("nombre"):
                self.assertNotIn(quien["nombre"], pie)

    def test_sin_correo_dice_el_mejor_canal(self):
        d = self.destinos(responsable_id="mun-14039", estado="Jalisco",
                          municipio="Guadalajara")
        self.assertEqual(d["linea_para"], "")
        self.assertIn("guadalajara.gob.mx", d["como_enviarlo"])
        d = self.a.crear_borrador("arreglar", "un bache")["destinatarios"]
        self.assertIn("identificar_competencia", d["como_enviarlo"])

    def test_a_quien_representa_se_copia_la_autoridad_responsable(self):
        d = self.destinos(responsable_id="dip-15-29")
        self.assertEqual([q["id"] for q in d["con_copia"]],
                         [OBRAS, "sen-15-1", "sen-15-2", "sen-15-3"])

    def test_si_el_lugar_se_contradice_no_copia_a_representantes(self):
        d = self.destinos(estado="Jalisco", municipio="Guadalajara")
        self.assertNotIn("sen-", json.dumps(d))


class TestInformacion(Base):
    def pedir(self, texto, **datos):
        return self.a.crear_borrador("informacion", texto, **{
            "responsable_id": "mun-15058", **datos})

    def test_convierte_la_pregunta_en_documentos(self):
        b = self.pedir("hola quiero saber cuánto gastaron en el parque",
                       desde_cuando="2025")
        for parte in ("Quiero saber cuánto gastaron", "Contrato", "Monto",
                      "Facturas", "Fechas de inicio", "Área y cargo",
                      "Periodo: 2025."):
            self.assertIn(parte, b["texto"])
        self.assertIn("Programa o calendario", self.pedir(
            "cada cuánto pasa la basura")["texto"])
        propio = self.pedir("El parque", que_pide="El plano; el permiso")
        self.assertIn("1. El plano.\n2. El permiso.", propio["texto"])

    def test_es_neutra_y_va_solo_a_transparencia(self):
        b = self.pedir("Cuánto costó la obra", tema="baches", copias=True)
        self.assertEqual(b["tono"], "neutral")
        self.assertNotRegex(b["texto"], "ayudaría|Con gusto|apoyo")
        d = b["destinatarios"]
        self.assertEqual(d["linea_para"], "transparencia@neza.gob.mx")
        self.assertEqual((d["con_copia"], d["linea_cc"]), ([], ""))
        self.assertNotIn("nombre", b["texto"])  # no es requisito


class TestCasosGuardados(Base):
    def test_guarda_todo_lo_contado(self):
        datos = {**BACHE, "a_quien_afecta": "vecinos",
                 "intentos_previos": "folio 1", "que_pide": "bachear",
                 "ofrece_reconocer": True, "copias": False}
        caso = self.a.crear_caso(titulo="Bache", seccion="1", **datos)
        self.assertIn("Hay un bache muy grande.", caso["escrito"]["texto"])
        self.assertEqual(caso["destinatarios"]["linea_cc"], "")
        guardado = self.abrir().consultar_caso(caso["id"])
        for campo, valor in datos.items():
            self.assertEqual(guardado[campo], valor, campo)

    def test_registra_a_quien_se_copio(self):
        caso_id = self.enviado()
        self.assertIsNone(self.a.consultar_caso(caso_id)["con_copia"])
        self.a.registrar_envio(caso_id, "ventanilla", None, True,
                               con_copia="las senadurías")
        self.assertEqual(self.a.consultar_caso(caso_id)["con_copia"],
                         "las senadurías")
        s = self.a.preparar_seguimiento(caso_id)
        self.assertEqual(s["copias_anteriores"]["registradas"],
                         "las senadurías")

    def test_un_reintento_anterior_a_los_campos_nuevos_coincide(self):
        args = ("arreglar", "T", "D")
        uno = self.a.crear_caso(*args, idempotency_key="k")
        self.assertEqual(
            self.a.crear_caso(*args, idempotency_key="k")["id"], uno["id"])
        with self.assertRaises(ErrorDominio):
            self.a.crear_caso(*args, idempotency_key="k", hechos="Otros.")

    def test_la_migracion_no_pierde_nada(self):
        anterior = self.ruta + ".vieja"
        conn = sqlite3.connect(anterior)
        conn.executescript(ESQUEMA_ORIGINAL)
        conn.execute(
            "INSERT INTO casos (id, tipo, titulo, descripcion, estado_caso, "
            "creado_en, enviado_en, folio, canal_envio) VALUES ('caso-1',"
            "'arreglar','Bache','hay un bache','enviado',"
            "'2026-11-01T00:00:00+00:00','2026-11-01T12:00:00-06:00','F-1',"
            "'correo')")
        conn.commit()
        conn.close()
        almacen = Almacen(anterior)
        self.addCleanup(lambda: almacen.conn.close())
        caso = almacen.consultar_caso("caso-1")
        self.assertEqual(almacen._version_esquema(), casos.VERSION_ESQUEMA)
        self.assertEqual((caso["descripcion"], caso["folio"]),
                         ("hay un bache", "F-1"))
        for campo in (*casos._PARTES, "copias", "con_copia"):
            self.assertIsNone(caso[campo], campo)
        self.assertIn("F-1", almacen.preparar_seguimiento("caso-1")["texto"])


class TestSeguimiento(Base):
    def test_el_escalon_sale_de_los_hechos(self):
        def intensidad(caso_id):
            s = self.a.preparar_seguimiento(caso_id)
            self.assertTrue(s["por_que_esta_intensidad"])
            return s["intensidad"]
        self.assertEqual(intensidad(self.enviado("2026-12-22")), "cordial")
        self.assertEqual(intensidad(self.enviado()), "recordatorio")
        negado = self.enviado()
        self.a.registrar_respuesta(negado, "negativa_fundada", "No hay",
                                   "2026-12-01")
        self.assertEqual(intensidad(negado), "formal")
        vencido = self.enviado()
        self.a.registrar_respuesta(
            vencido, "acuse_con_folio", fecha_respuesta="2026-11-03",
            plazo_informado_dias=10, plazo_en_dias_habiles=False)
        self.assertEqual(intensidad(vencido), "formal")

    def test_la_persona_puede_cambiar_el_tono_y_decir_que_falta(self):
        caso_id = self.enviado()
        s = self.a.preparar_seguimiento(caso_id, intensidad="formal")
        self.assertEqual(s["tono"], "formal")
        self.assertIn("eligió la persona", s["por_que_esta_intensidad"])
        self.a.registrar_respuesta(caso_id, "respuesta_sustantiva", "Irán",
                                   "2026-12-01")
        s = self.a.preparar_seguimiento(caso_id)
        self.assertIn("[explica qué falta]", s["texto"])
        self.assertEqual(s["preguntas"], ["¿Qué te falta que resuelvan?"])
        s = self.a.preparar_seguimiento(caso_id, que_falta="no han ido")
        self.assertIn("El problema sigue: no han ido.", s["texto"])

    def test_no_reclama_y_conserva_a_quien_se_copio(self):
        primero = self.borrador()["destinatarios"]["linea_cc"].split(", ")
        for tono in escritos.INTENSIDADES:
            s = self.a.preparar_seguimiento(self.enviado(), intensidad=tono)
            self.assertNotRegex(s["texto"], RECLAMOS)
            self.assertLessEqual(
                set(primero),
                set(s["destinatarios"]["linea_cc"].split(", ")))


class TestDatosDeLosEscritos(unittest.TestCase):
    def test_cada_tema_tiene_nombre_y_un_solo_grupo(self):
        self.assertEqual(set(escritos.NOMBRE_TEMA), set(TEMAS))
        en_grupos = [t for g in escritos.GRUPOS for t in g.temas]
        self.assertEqual(sorted(en_grupos), sorted(TEMAS))
        for grupo in escritos.GRUPOS:
            self.assertLessEqual(len(grupo.pide), 3)
            self.assertTrue(grupo.pregunta and grupo.adjunta)
        self.assertEqual(set(escritos.PARA), set(TEMAS))
        # En lo delicado no se dice qué bien haría atenderlo.
        self.assertFalse(set(escritos.AYUDA) & escritos.SOBRIOS)

    def test_lista_de_municipios_sin_correo_util(self):
        def municipio(n, poblacion, **contacto):
            return {"id": f"mun-{n}", "poblacion": poblacion, "contacto": {
                "email_estado": "pendiente_verificacion", **contacto}}
        sirve = {"email": "a@x.gob.mx", "email_estado": "verificado",
                 "email_uso": "general"}
        municipios = [
            municipio("00001", 10), municipio("00002", 99, **sirve),
            municipio("00003", 50, **{**sirve, "email_uso": "transparencia"}),
            municipio("00004", 70), municipio("00005", 80, **{
                **sirve, "email_estado": "por_reverificar"})]
        areas = [{"id": "mun-00004-area-obras-publicas", "contacto": sirve}]
        self.assertEqual(
            [m["id"] for m in lista.sin_correo_util(municipios, areas)],
            ["mun-00005", "mun-00003", "mun-00001"])


if __name__ == "__main__":
    unittest.main()
