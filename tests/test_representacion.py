"""Datos ficticios: ningún nombre corresponde a una persona real."""
import json, os, sys, tempfile, unittest
from datetime import date, timedelta
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(RAIZ, "src"), os.path.join(RAIZ, "scripts")]
import aplicar_correos_buscador
import importar_distritos
from unittest import mock
from mcp_ciudadano_mexico import catalogo, representacion, responsables
from mcp_ciudadano_mexico.catalogo import contacto_visible
from mcp_ciudadano_mexico.representacion import (DISTRITOS, _leer,
                                                 PADRON as PUBLICADO,
                                                 organo_de_representante,
                                                 registro_representante,
                                                 representantes)
from mcp_ciudadano_mexico.store import Almacen
from validar_padron import validar

F = {"fuente_url": "https://web.diputados.gob.mx/x", "verificado_en": "2026-12-24"}
PADRON = {
    "senadurias": [
        {"id": "sen-15-1", "nombre": "Persona A", "principio": "mayoria", "clave_entidad": "15", **F},
        {"id": "sen-14-1", "nombre": "Persona B", "principio": "mayoria", "clave_entidad": "14", **F},
        {"id": "sen-rp-1", "nombre": "Persona C", "principio": "proporcional", "clave_entidad": "15", **F}],
    "diputaciones_federales": [
        {"id": "dip-15-29", "nombre": "Persona D", "principio": "mayoria", "clave_entidad": "15", "distrito": 29, **F},
        {"id": "dip-14-29", "nombre": "Persona E", "principio": "mayoria", "clave_entidad": "14", "distrito": 29, **F}]}
TXT = ("ENTIDAD|DISTRITO FEDERAL|DISTRITO LOCAL|NOMBRE MUNICIPIO|SECCION\n"
       "15|29|41|NEZAHUALCOYOTL|100\n15|31|25|NEZAHUALCOYOTL|0200\n15|1|13|JILOTEPEC|300\n")


class TestRepresentantes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        ruta = lambda n: os.path.join(self.tmp.name, n)
        with open(ruta("p.json"), "w") as f: json.dump(PADRON, f)
        with open(ruta("ine.txt"), "w", encoding="cp1252") as f: f.write(TXT)
        importar_distritos.main([ruta("ine.txt"), "--corte", "2026-10-15", "--fuente", "https://ine.mx",
                                 "--salida", ruta("d.json")])
        self.rutas = (ruta("p.json"), ruta("d.json"))

    def pedir(self, **kw):
        return representantes(rutas=self.rutas, **kw)

    def test_municipio_con_varios_distritos_no_adivina(self):
        r = self.pedir(clave_entidad="15", cvegeo="15058")
        fed = r["diputacion_federal"]
        self.assertEqual(fed["estado"], "varias_posibles")
        self.assertEqual([o["distrito"] for o in fed["opciones"]], [29, 31])
        self.assertIsNone(fed["opciones"][1]["nombre"])
        self.assertIn("lugar del problema", fed["como_precisar"])

    def test_seccion_o_distrito_precisan(self):
        r = self.pedir(clave_entidad="15", cvegeo="15058", seccion="0100")
        self.assertEqual(r["diputacion_federal"]["opciones"][0]["nombre"], "Persona D")
        self.assertEqual(r["diputacion_local"]["estado"], "distrito_sin_nombre")
        r = self.pedir(clave_entidad="14", distrito_federal="Distrito 29")
        self.assertEqual(r["diputacion_federal"]["opciones"][0]["nombre"], "Persona E")

    def test_municipio_con_un_solo_distrito(self):
        r = self.pedir(clave_entidad="15", cvegeo="15045")
        self.assertEqual([o["distrito"] for o in r["diputacion_federal"]["opciones"]], [1])

    def test_manda_el_lugar_del_problema(self):
        r = self.pedir(clave_entidad="15", cvegeo="15058", seccion=300)
        self.assertEqual(r["diputacion_federal"]["estado"], "varias_posibles")
        self.assertTrue(r["avisos"])

    def test_el_distrito_indicado_debe_ser_del_lugar(self):
        def distritos(**kw):
            r = self.pedir(clave_entidad="15", distrito_federal="1",
                           distrito_local="13", **kw)
            return [[o["distrito"] for o in r[k]["opciones"]] for k in (
                "diputacion_federal", "diputacion_local")], r["avisos"]
        numeros, avisos = distritos(cvegeo="15058")
        self.assertEqual(numeros, [[29, 31], [25, 41]])
        self.assertEqual(len(avisos), 2)
        self.assertIn("no corresponde al lugar", avisos[0])
        numeros, avisos = distritos(cvegeo="15058", seccion="100")
        self.assertEqual(numeros, [[29], [41]])
        self.assertEqual(len(avisos), 2)
        self.assertEqual(distritos(cvegeo="15045"), ([[1], [13]], []))
        # Solo con el estado se acepta, pero se dice que no está comprobado.
        numeros, avisos = distritos()
        self.assertEqual(numeros, [[1], [13]])
        self.assertIn("no pude comprobar", avisos[0])

    def test_un_distrito_que_no_existe_o_no_se_entiende_se_avisa(self):
        for rutas in (self.rutas, ("/no", "/no")):
            for valor in ("29 o 31", "29 (Edomex 15)", "77", "²", "XXIX",
                          "0"):
                r = representantes("15", distrito_federal=valor, rutas=rutas)
                with self.subTest(valor=valor, rutas=rutas):
                    self.assertEqual(r["diputacion_federal"]["opciones"], [])
                    self.assertEqual(len(r["avisos"]), 1)
        self.assertIn("«no sé»", self.pedir(
            clave_entidad="15", seccion="no sé")["avisos"][0])
        # La tabla cargada decide: el 55 es creíble, pero no está en ella.
        r = self.pedir(clave_entidad="15", distrito_federal="55")
        self.assertEqual(r["diputacion_federal"]["opciones"], [])
        r = representantes("06", distrito_federal="55", rutas=("/no", "/no"))
        self.assertIn("no pude comprobar", r["avisos"][0])

    def test_todo_id_ofrecido_se_resuelve(self):
        for kw in ({"cvegeo": "15058"}, {"distrito_federal": "77"},
                   {"distrito_federal": "1", "distrito_local": "25"}):
            r = self.pedir(clave_entidad="15", **kw)
            for nivel in ("diputacion_federal", "diputacion_local",
                          "senadurias"):
                for o in r[nivel]["opciones"]:
                    self.assertTrue(registro_representante(
                        o["id"], self.rutas), o)

    def test_padron_valido_con_proporcionales_sin_entidad(self):
        rp = {"nombre": "Persona F", "principio": "proporcional", **F}
        padron = {
            "senadurias": [*PADRON["senadurias"], {"id": "sen-rp-2", **rp}],
            "diputaciones_federales": [
                *PADRON["diputaciones_federales"],
                {"id": "dip-rp-5-12", "circunscripcion": 5, **rp},
                {"id": "dip-rp-5-13", "clave_entidad": "15",
                 "distrito": 29, **rp}]}
        self.assertEqual(validar(padron)[0], [])
        ruta = os.path.join(self.tmp.name, "rp.json")
        with open(ruta, "w") as f: json.dump(padron, f)
        r = representantes("15", distrito_federal="29",
                           rutas=(ruta, self.rutas[1]))
        self.assertEqual(r["diputacion_federal"]["opciones"][0]["nombre"],
                         "Persona D")
        self.assertEqual(len(r["senadurias"]["opciones"]), 1)
        self.assertTrue(registro_representante(
            "sen-rp-2", (ruta, self.rutas[1])))

    def test_en_cdmx_es_concejo_y_no_cabildo(self):
        concejo = self.pedir(clave_entidad="09", cvegeo="09003")["cabildo"]
        texto = json.dumps(concejo, ensure_ascii=False).lower()
        self.assertIn("supervisar y evaluar", texto)
        for ajeno in ("cabildo", "ayuntamiento", "municip", "presupuest"):
            self.assertNotIn(ajeno, texto)
        cabildo = self.pedir(clave_entidad="15", cvegeo="15058")["cabildo"]
        self.assertIn("sesión de cabildo", " ".join(cabildo["pueden"]))
        self.assertIn("dependen de la ley", cabildo["nota"])

    def test_senadurias_solo_de_la_entidad(self):
        r = self.pedir(clave_entidad="15")
        self.assertEqual([p["nombre"] for p in r["senadurias"]["opciones"]], ["Persona A"])
        self.assertEqual(r["diputacion_federal"]["estado"], "pendiente")

    def test_sin_datos_ni_ubicacion_no_inventa(self):
        r = representantes(clave_entidad="15", cvegeo="15058", rutas=("/no", "/no"))
        self.assertEqual(r["senadurias"]["opciones"], [])
        self.assertEqual(representantes()["estado"], "falta_ubicacion")

    def test_municipio_desconocido_detiene_la_importacion(self):
        ruta = os.path.join(self.tmp.name, "malo.txt")
        with open(ruta, "w") as f: f.write(TXT + "15|1|1|NO EXISTE|400\n")
        with self.assertRaises(SystemExit) as e:
            importar_distritos.main([ruta, "--corte", "x", "--fuente", "y", "--salida", ruta + ".json"])
        self.assertIn("15|NO EXISTE", str(e.exception))

    def test_dos_municipios_con_el_mismo_nombre_no_se_mezclan(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "x.txt")
            with open(ruta, "w") as f:
                f.write("ENTIDAD|DISTRITO FEDERAL|NOMBRE MUNICIPIO|SECCION\n"
                        "20|6|SAN JUAN MIXTEPEC|1193\n"
                        "20|10|SAN JUAN MIXTEPEC|1204\n")
            base = [ruta, "--corte", "x", "--fuente", "y",
                    "--salida", ruta + ".json"]
            with self.assertRaises(SystemExit) as e:
                importar_distritos.main(base)
            self.assertIn("20|SAN JUAN MIXTEPEC|6", str(e.exception))
            with open(ruta + ".eq", "w") as f:
                json.dump({"20|SAN JUAN MIXTEPEC|6": "20208",
                           "20|SAN JUAN MIXTEPEC|10": "20209"}, f)
            importar_distritos.main([*base, "--equivalencias", ruta + ".eq"])
            with open(ruta + ".json") as f:
                municipios = json.load(f)["municipios"]
        self.assertEqual({k: v["federal"] for k, v in municipios.items()},
                         {"20208": [6], "20209": [10]})


class TestPadronPublicado(unittest.TestCase):
    """El padrón y la tabla del INE que se publican deben cuadrar entre sí."""

    def test_completo_y_coherente(self):
        padron, tabla = _leer(PUBLICADO), _leer(DISTRITOS)
        catalogo = Almacen(":memory:").catalogo_nacional.municipios
        self.assertEqual({m["cvegeo"] for m in catalogo},
                         set(tabla["municipios"]))
        distritos = {(k[:2], n) for k, m in tabla["municipios"].items()
                     for n in m["federal"]}
        self.assertEqual(distritos, {
            (p["clave_entidad"], p["distrito"])
            for p in padron["diputaciones_federales"]
            if p["principio"] == "mayoria"})
        por_municipio = {}
        for entidad, secciones in tabla["secciones"].items():
            for federal, _, cvegeo in secciones.values():
                self.assertEqual(cvegeo[:2], entidad)
                por_municipio.setdefault(cvegeo, set()).add(federal)
        self.assertEqual(por_municipio, {
            k: set(m["federal"]) for k, m in tabla["municipios"].items()})

    def test_la_fuente_comun_se_dice_una_vez(self):
        senado = representantes("15")["senadurias"]
        self.assertEqual(len(senado["opciones"]), 3)
        self.assertIn("senado.gob.mx", senado["fuente_url"])
        for opcion in senado["opciones"]:
            self.assertNotIn("fuente_url", opcion)


class TestEnHerramientas(unittest.TestCase):
    def setUp(self):
        self.a = Almacen(":memory:"); self.addCleanup(self.a.conn.close)

    def test_competencia_y_busqueda_dicen_quien_representa(self):
        r = self.a.identificar_competencia(
            "bache en mi calle", estado="Estado de México", municipio="Nezahualcóyotl",
            distrito_federal="29")
        opcion = r["representantes"]["diputacion_federal"]["opciones"][0]
        self.assertEqual(opcion["id"], "dip-15-29")
        self.assertTrue(r["responsable"]["id"].startswith("mun-15058"))
        self.assertEqual(self.a.buscar_responsable("¿Quiénes son mis senadores?")
                         ["representantes"]["estado"], "falta_ubicacion")
        self.assertNotIn("representantes", self.a.buscar_responsable("bache"))

    def test_lugar_contradictorio_no_identifica_a_nadie(self):
        falta = "falta_ubicacion"
        for estado, extra, esperado in (
                ("CDMX", {"municipio": "Nezahualcóyotl"}, falta),
                ("CDMX", {"municipio": "Nezahualcóyotl, Estado de México"},
                 falta),
                ("Jalisco", {"codigo_postal": "57179"}, falta),
                ("Jalisco", {"municipio": "Zapopann"}, None),
                ("Estado de México", {"codigo_postal": "57179"}, None)):
            with self.subTest(estado=estado, **extra):
                r = self.a.identificar_competencia(
                    "bache", estado=estado, seccion_electoral="100", **extra)
                self.assertEqual(r["representantes"].get("estado"), esperado)
                if esperado:
                    self.assertIn("confirma",
                                  r["representantes"]["como_precisar"])
                    self.assertTrue(r["avisos"])
                    self.assertEqual(
                        r["municipios_posibles"][0]["id"], "mun-15058")

    def test_dos_lugares_en_los_datos_no_identifican_a_nadie(self):
        r = self.a.identificar_competencia(
            "bache", estado="CDMX", municipio="Benito Juárez, Quintana Roo",
            seccion_electoral="100")
        self.assertEqual(r["representantes"].get("estado"),
                         "falta_ubicacion")
        self.assertIn("confirma", r["representantes"]["como_precisar"])

    def test_otro_lugar_en_el_texto_no_borra_a_quien_representa(self):
        """Puede ser donde trabaja: manda el lugar que indicó."""
        lugar = {"estado": "Jalisco", "municipio": "Zapopan"}
        simple = self.a.identificar_competencia("bache", **lugar)
        otro = self.a.identificar_competencia(
            "trabajo en Tonalá, Jalisco y hay un bache en mi calle", **lugar)
        self.assertEqual(otro["representantes"], simple["representantes"])
        self.assertIn("Tonalá", otro["avisos"][0])

    def test_reconoce_a_quien_pregunta_por_su_representante(self):
        for consulta in ("quién es mi concejal", "concejales", "concejalías",
                         "concejo", "quién me representa", "sindicaturas",
                         "regidurías", "regidores"):
            r = self.a.buscar_responsable(consulta, estado="CDMX",
                                          municipio="Coyoacán")
            self.assertIn("representantes", r, consulta)
        self.assertNotIn("representantes", self.a.buscar_responsable(
            "un bache representa un peligro"))

    def test_preguntar_quien_es_no_es_un_problema(self):
        neza = {"estado": "Edomex", "municipio": "Neza"}
        for texto in ("quién es mi regidor", "quien me representa en neza",
                      "cómo se llama el presidente municipal"):
            r = self.a.identificar_competencia(texto, **neza)
            self.assertTrue(r["pregunta_quien_es"], texto)
            self.assertNotIn("temas_disponibles", r)
            cabildo = r["representantes"]["cabildo"]
            self.assertEqual(len(cabildo["integrantes"]), 14)
            self.assertIn("verificado_en", cabildo)
            self.assertLess(len(json.dumps(r, ensure_ascii=False)), 8500)
        # Sin padrón del cabildo, no se inventa a nadie.
        r = self.a.identificar_competencia(
            "quién es mi regidor", estado="Edomex", municipio="Toluca")
        self.assertNotIn("integrantes", r["representantes"]["cabildo"])
        # Con un problema, o con una queja, no es solo una pregunta.
        for texto in ("quién es mi regidor, hay un bache",
                      "mi regidor me pidió favores"):
            self.assertNotIn("pregunta_quien_es",
                             self.a.identificar_competencia(texto, **neza))

    def test_la_busqueda_interpreta_la_consulta_una_sola_vez(self):
        for nombre in ("norm", "canon_tema"):
            with mock.patch.object(
                    responsables, nombre,
                    wraps=getattr(responsables, nombre)) as funcion:
                self.a.buscar_responsable("mi " * 100)
                self.a.buscar_responsable("municipio de Juárez")
            self.assertLess(funcion.call_count, 20, nombre)

    def test_correo_sin_uso_conocido_lo_avisa(self):
        correo = {"email": "a@x.gob.mx"}
        self.assertIn("No consta", contacto_visible(correo)["aviso_correo"])
        for contacto in (None, {}, {**correo, "email_uso": "titular"}):
            self.assertNotIn("aviso_correo", contacto_visible(contacto))

    def test_organo_de_representante(self):
        for id_, organo in (
                ("dip-15-29", "diputados"), ("dip-rp-5-12", "diputados"),
                ("sen-15-1", "senado"), ("sen-rp-1", "senado"),
                ("loc-15-41", "ent-15-congreso"),
                ("loc-09-rp-3", "ent-09-congreso")):
            self.assertEqual(organo_de_representante(id_), organo)
            self.assertTrue(self.a.resolver_responsable(organo), organo)
        for id_ in (None, "", "dip-", "dip-99-1", "dip-15-0", "dip-15-99",
                    "loc-15-x", "loc-99-1", "sen-99-1", "sen-15-1\n",
                    "mun-15058", "diputados", 15):
            self.assertIsNone(organo_de_representante(id_), id_)

    def test_borrador_a_representante_pide_gestion_y_folio(self):
        b = self.a.crear_borrador("arreglar", "El bache sigue abierto", "dip-15-29")
        self.assertTrue(b["texto"].startswith("Diputación federal del distrito 29"))
        self.assertIn("Solicito su gestión", b["texto"])
        self.assertNotIn("Mi reporte a esa autoridad", b["texto"])
        self.assertNotIn("reparación o atención de lo descrito", b["texto"])

    def test_correo_sin_abrir_la_ficha_no_se_da_por_bueno(self):
        """Visto solo en el buscador: se muestra aparte, con su ficha."""
        ficha = "https://sitl.diputados.gob.mx/LXVI_leg/curricula.php?dipt=1"
        original = representacion._leer

        def leer(ruta):
            datos = original(ruta)
            if not datos or "diputaciones_federales" not in datos:
                return datos
            return {**datos, "diputaciones_federales": [
                {**p, "email": "d@diputados.gob.mx",
                 "email_fuente_url": ficha, "email_estado": "por_reverificar"}
                if p["id"] == "dip-15-29" else p
                for p in datos["diputaciones_federales"]]}

        with mock.patch.object(representacion, "_leer", leer):
            d = self.a.crear_borrador(
                "arreglar", "El bache sigue abierto", "dip-15-29",
                delicado=False)["destinatarios"]
        self.assertEqual(d["linea_para"], "")
        self.assertEqual(d["para"]["estado_correo"], "por_reverificar")
        self.assertIn(ficha, d["como_enviarlo"])

    def test_ids_imposibles_no_se_resuelven(self):
        for id_ in ("dip-99-1", "dip-15-0", "dip-15-99", "loc-15-x", "sen-15-4", "dip-"):
            self.assertIsNone(self.a.resolver_responsable(id_), id_)

    def test_emergencia_va_primero_en_borrador_y_caso(self):
        for r in (self.a.crear_borrador("reportar", "huele a gas en mi casa"),
                  self.a.crear_caso("reportar", "Fuga", "huele a gas en mi casa")):
            self.assertEqual(next(iter(r)), "emergencia")
            self.assertEqual(r["emergencia"]["telefonos"][0]["numero"], "911")


class TestCorreosDelBuscador(unittest.TestCase):
    DATO = {"email": "a@x.gob.mx", "email_fuente_url": "https://x.gob.mx/f",
            "email_uso": "general", "nota": "n"}

    def test_entran_por_confirmar_y_no_pisan_uno_verificado(self):
        padron = {"diputaciones_federales": [
            {"id": "dip-15-29"}, {"id": "dip-15-30", "email": "b@x.gob.mx"}]}
        self.assertEqual(aplicar_correos_buscador.en_padron(
            padron, {"dip-15-29": self.DATO, "dip-15-30": self.DATO}), 1)
        nueva, firme = padron["diputaciones_federales"]
        self.assertEqual(nueva["email_estado"], "por_reverificar")
        self.assertEqual(firme["email"], "b@x.gob.mx")
        registros, catalogo = {}, {"municipios": [
            {"id": "mun-1", "contacto": {}},
            {"id": "mun-2", "contacto": {"email_estado": "verificado"}}]}
        aplicar_correos_buscador.en_fragmento(
            registros, catalogo, {"mun-1": self.DATO, "mun-2": self.DATO})
        self.assertEqual(list(registros), ["mun-1"])
        self.assertEqual(registros["mun-1"]["contacto"]["email_estado"],
                         "por_reverificar")

    def test_rechaza_personales_y_sin_pagina(self):
        for cambio in ({"email": "a@gmail.com"}, {"email": "a en x"},
                       {"email_fuente_url": ""}):
            with self.assertRaises(ValueError, msg=cambio):
                aplicar_correos_buscador.revisar("x", {**self.DATO, **cambio})

    def test_con_varios_distritos_no_da_correos(self):
        """Hasta saber la sección no se sabe a quién le toca."""
        federal = representantes("15", "15058")["diputacion_federal"]
        self.assertEqual(federal["estado"], "varias_posibles")
        self.assertNotIn("email", json.dumps(federal))


class TestVigencia(unittest.TestCase):
    """Lo que hoy es cierto deja de darse por bueno cuando envejece."""

    def test_al_terminar_el_periodo_no_se_dan_nombres(self):
        with mock.patch.object(representacion, "hoy",
                               lambda: date(2027, 8, 31)):
            ultimo = representantes("15", "15058")
        with mock.patch.object(representacion, "hoy",
                               lambda: date(2027, 9, 1)):
            despues = representantes("15", "15058")
            ficha = representacion.registro_representante("dip-15-29")
        self.assertIn("nombre", ultimo["diputacion_federal"]["opciones"][0])
        self.assertNotIn("Ulloa", json.dumps(despues))
        self.assertIn("terminó el periodo", " ".join(despues["avisos"]))
        self.assertTrue(despues["senadurias"]["opciones"])
        self.assertIsNone(ficha["titular"])
        self.assertIsNone(ficha["contacto"]["email"])

    def test_un_correo_de_hace_mas_de_un_anio_se_vuelve_a_confirmar(self):
        for dias, estado in ((365, "verificado"), (366, "por_reverificar")):
            visto = (catalogo.hoy() - timedelta(days=dias)).isoformat()
            with self.subTest(dias=dias):
                self.assertEqual(catalogo.contacto_visible({
                    "email": "a@x.gob.mx", "email_estado": "verificado",
                    "email_verificado_en": visto})["email_estado"], estado)
                self.assertEqual(representacion.breve({
                    "id": "sen-1", "email": "a@x.gob.mx",
                    "verificado_en": visto}).get("email_estado",
                                                 "verificado"), estado)


class TestValidar(unittest.TestCase):
    def test_acepta_y_rechaza(self):
        self.assertEqual(validar(PADRON)[0], [])
        base = PADRON["diputaciones_federales"][0]
        for cambio in ({"partido": "X"}, {"fuente_url": "https://es.wikipedia.org/x"}, {"distrito": None},
                       {"email": "a@gmail.com", "email_fuente_url": F["fuente_url"]},
                       {"email": "a@diputados.gob.mx"}, {"verificado_en": None}):
            self.assertTrue(validar({"diputaciones_federales": [{**base, **cambio}]})[0], cambio)
        con_correo = {**base, "email": "a@diputados.gob.mx",
                      "email_fuente_url": F["fuente_url"]}
        for estado, bien in (("por_reverificar", True), ("verificado", False),
                             ("otro", False)):
            self.assertEqual(not validar({"diputaciones_federales": [
                {**con_correo, "email_estado": estado}]})[0], bien, estado)
        self.assertTrue(validar({"diputaciones_federales": [
            {**base, "email_estado": "por_reverificar"}]})[0])
        self.assertTrue(validar({"diputaciones_federales": [base, base]})[0])
        # Un dato faltante es un error que se informa, no una falla.
        for cambio in ({"clave_entidad": None}, {"id": None},
                       {"id": "dip-otro"}):
            malo = {k: v for k, v in {**base, **cambio}.items() if v}
            self.assertTrue(validar(
                {"diputaciones_federales": [malo]},
                {"municipios": {"15058": {"federal": [29]}}})[0], cambio)


if __name__ == "__main__":
    unittest.main()
