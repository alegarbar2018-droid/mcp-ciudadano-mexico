"""Reglas de evidencia del catálogo y del proceso que lo genera."""
import ast
import contextlib
import copy
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import build_catalogo_jev as bj
import build_catalogo_nacional as bc
import fuentes
import sync_personas as sp
import validate_catalogo_jev as vj
import validate_datos as vd

HOY = "2026-12-24"
GENERADOS = ("catalogo_nacional.json", "personas.json", "catalogo_jev.json")


def leer(nombre):
    with open(os.path.join(fuentes.SRC, nombre), encoding="utf-8") as f:
        return json.load(f)


NACIONAL, PERSONAS, JEV = (leer(x) for x in GENERADOS)
NODOS = {n["id"]: n for g in ("nodos_federales_estatales", "municipios", "colonias")
         for n in NACIONAL[g]}
MAPA = bc.leer("personas_mapa.json")["personas"]
PERSONA = {p["id"]: p for p in PERSONAS["personas"]}


def ov(titular="Ana Pérez", **kw):
    return {"titular": titular, "rol": "Presidenta", "fuente": "Sitio oficial",
            "fuente_url": "https://x.gob.mx/cabildo", "verificado_en": HOY, **kw}


def correo(email="presidencia@x.gob.mx", **kw):
    return {"email": email, "email_fuente_url": "https://x.gob.mx/d",
            "email_verificado_en": HOY, **kw}


class TestFuentes(unittest.TestCase):
    def test_sitios_oficiales(self):
        for url in ("https://www.gob.mx/salud", "http://tepic.gob.mx/a?b=1",
                    "https://consulta.monterrey.gob.mx:8443/x", "https://ine.mx/",
                    "https://directorio.cndh.org.mx/", "https://conatrib.org.mx/d"):
            self.assertTrue(fuentes.es_oficial(url), url)

    def test_no_basta_parecerse_a_un_sitio_oficial(self):
        for url in (None, "", "https://gob.mx.falso.com/x", "https://fine.mx/",
                    "https://es.wikipedia.org/wiki/gob.mx", "ftp://x.gob.mx/",
                    "https://x.gob.mx/con espacio", "https://congresomich.site/",
                    "https://x.gob.mx@falso.com/", "http://[mal",
                    "https://falso.com\\@x.gob.mx/a",
                    "https://falso.com\\.x.gob.mx/a",
                    "https://ana@x.gob.mx/a", "https://x.gob.mx/\x01a"):
            self.assertFalse(fuentes.es_oficial(url), url)

    def test_nadie_puede_declararse_verificado(self):
        wiki, oficial = "https://es.wikipedia.org/wiki/X", "https://x.gob.mx/"
        estado = fuentes.estado_titular
        self.assertEqual(estado("Ana", wiki, "verificado"), "fuente_secundaria")
        self.assertEqual(estado("Ana", oficial), "verificado")
        self.assertEqual(estado("Ana", oficial, "pendiente_confirmacion_oficial"),
                         "pendiente_confirmacion_oficial")
        self.assertEqual(estado(None, oficial, "verificado"), "pendiente_verificacion")

    def test_correo_verificado_exige_url_oficial_y_fecha(self):
        estado, url = fuentes.estado_email, "https://x.gob.mx/"
        self.assertEqual(estado("a@x.gob.mx", url, HOY), "verificado")
        self.assertEqual(estado("a@x.gob.mx", None, HOY, "verificado"), "publicado_sin_url")
        self.assertEqual(estado("a@x.gob.mx", url, None, "verificado"), "por_reverificar")
        self.assertEqual(estado("a@x.gob.mx", "https://blog.com/", HOY), "por_reverificar")
        self.assertEqual(estado(None, url, HOY), "pendiente_verificacion")


class TestAplicar(unittest.TestCase):
    def nodo(self, **kw):
        n = bc.nodo_base(id="mun-1", nivel="municipal")
        bc.aplicar(n, ov(**kw))
        return n

    def test_el_relevo_no_hereda_nada_de_la_persona_anterior(self):
        """Vale también para correos del cargo: nadie los confirmó con la nueva."""
        for email in ("nbustamante@x.gob.mx", "oficialia@x.gob.mx"):
            n = self.nodo(
                titular="Norma Bustamante", secretario_particular="Luis",
                vigente_hasta="2026-12-01", nota="Correo personal",
                contacto=correo(email, telefono="55", sitio="https://x.gob.mx",
                                formulario="https://x.gob.mx/f"),
                foto={"url": "https://x.gob.mx/n.jpg", "credito": "X",
                      "fuente_url": "https://x.gob.mx"})
            self.assertTrue(n["foto"]["verificada"])
            bc.aplicar(n, ov())
            bc.fijar_estados(n)
            c = n["contacto"]
            self.assertEqual(n["titular"], "Ana Pérez")
            self.assertEqual(
                (c["email"], c["email_fuente_url"], c["email_verificado_en"], c["telefono"]),
                (None,) * 4)
            self.assertEqual(c["email_estado"], "pendiente_verificacion")
            self.assertFalse(n["foto"]["verificada"])
            self.assertEqual((n["secretario_particular"], n["vigente_hasta"], n["nota"]),
                             (None,) * 3)
            self.assertEqual((c["sitio"], c["formulario"]),
                             ("https://x.gob.mx", "https://x.gob.mx/f"))

    def test_la_misma_persona_conserva_lo_que_el_registro_no_menciona(self):
        n = self.nodo(contacto=correo(telefono="55"), nota="Horario de 9 a 15")
        bc.aplicar(n, ov(titular="ANA PEREZ", verificado_en="2027-01-01"))
        self.assertEqual(n["contacto"]["email"], "presidencia@x.gob.mx")
        self.assertEqual(n["contacto"]["email_verificado_en"], HOY)
        self.assertEqual(n["nota"], "Horario de 9 a 15")

    def test_null_borra_y_ausente_conserva(self):
        n = self.nodo(contacto=correo(telefono="55"))
        bc.aplicar(n, {"contacto": {"telefono": None}})
        self.assertIsNone(n["contacto"]["telefono"])
        self.assertEqual(n["contacto"]["email"], "presidencia@x.gob.mx")
        bc.aplicar(n, {"contacto": {"email": None}})
        self.assertIsNone(n["contacto"]["email_fuente_url"])
        bc.aplicar(n, {"titular": None})
        bc.fijar_estados(n)
        self.assertEqual((n["titular"], n["titular_estado"]),
                         (None, "pendiente_verificacion"))

    def test_correo_nuevo_no_toma_la_evidencia_del_anterior(self):
        n = self.nodo(contacto=correo(email_uso="titular"), nota="Correo de X")
        bc.aplicar(n, {"contacto": {"email": "otro@x.gob.mx"}, "verificado_en": HOY})
        bc.fijar_estados(n)
        c = n["contacto"]
        self.assertEqual(c["email_estado"], "publicado_sin_url")
        self.assertEqual((c["email_uso"], c["email_verificado_en"], n["nota"]), (None,) * 3)

    def test_la_nota_de_pendiente_se_va_al_llegar_el_titular(self):
        n = bc.nodo_base(id="mun-1", nota=bc.NOTA_INEGI)
        bc.aplicar(n, ov())
        self.assertIsNone(n["nota"])

    def test_otra_persona_sin_rol_detiene_la_construccion(self):
        """Antes se quedaba con el rol de la persona anterior."""
        n = self.nodo()
        with self.assertRaisesRegex(ValueError, "falta su rol"):
            bc.aplicar(n, ov(titular="Luis Soto", rol=None))

    def test_clave_mal_escrita_detiene_la_construccion(self):
        for malo in (ov(titlar="x"), ov(contacto={"correo": "a@x.gob.mx"})):
            with self.assertRaises(ValueError):
                bc.aplicar(bc.nodo_base(id="mun-1"), malo)

    def test_foto_verificada_exige_imagen_credito_y_pagina(self):
        self.assertEqual(
            bc.foto_norm({"credito": "Wikipedia", "fuente_url": "https://w.org"})["estado"],
            "referencia_sin_imagen")
        self.assertFalse(bc.foto_norm({"url": "https://x/f.jpg"})["verificada"])


class TestPublicado(unittest.TestCase):
    def test_validadores_sin_errores(self):
        self.assertEqual(vd.revisar(NACIONAL, PERSONAS["personas"], HOY)[0], [])
        self.assertEqual(vj.revisar(JEV, NACIONAL, PERSONAS["personas"]), [])

    def test_wikipedia_y_prensa_no_son_verificado(self):
        for n in NODOS.values():
            if n["titular_estado"] == "verificado":
                self.assertTrue(fuentes.es_oficial(n["fuente_url"]), n["id"])
        self.assertEqual(NODOS["presidencia"]["titular"], "Claudia Sheinbaum Pardo")
        self.assertEqual(NODOS["presidencia"]["titular_estado"], "fuente_secundaria")

    def test_nombres_por_confirmar_no_cuentan_como_titular(self):
        por_confirmar = {i for i, n in NODOS.items()
                         if n["titular_estado"] == "pendiente_confirmacion_oficial"}
        self.assertEqual(por_confirmar, {
            "renapo", "asf", "mun-15013", "mun-18017", "mun-25012",
            "ent-11-congreso", "ent-18-congreso", "ent-27-congreso",
            "ent-28-congreso", "ent-32-congreso"})
        for c in NACIONAL["cobertura"]["por_nivel"].values():
            self.assertEqual(c["con_titular"],
                             c["titular_verificado"] + c["titular_fuente_secundaria"])
            self.assertEqual(c["nodos"], c["con_titular"] + c["titular_pendiente"])

    def test_el_uso_distingue_correos_que_no_son_de_atencion(self):
        self.assertEqual(PERSONA["conagua"]["contacto"]["email_uso"], "transparencia")
        self.assertEqual(PERSONA["cofepris"]["contacto"]["email_uso"], "tema_especifico")

    def test_un_correo_de_una_pagina_vieja_no_es_verificado(self):
        for id_ in ("ine", "asf", "conagua", "transparencia-pueblo",
                    "ent-18-congreso", "mun-27004"):
            self.assertEqual(NODOS[id_]["contacto"]["email_estado"],
                             "por_reverificar", id_)
        for n in NODOS.values():
            c = n["contacto"]
            if c["email_estado"] == "verificado":
                self.assertIsNone(fuentes.fuente_vieja(
                    c["email_fuente_url"], c["email_verificado_en"]), n["id"])

    def test_un_encargo_corto_dice_cuando_termina_o_pide_confirmar(self):
        for n in NODOS.values():
            if "encargo corto" in " ".join(
                    vd.avisos_evidencia(n, n.get("titular"))):
                self.assertRegex(n["nota"], "(?i)conf[ií]rma", n["id"])

    def test_el_sitio_no_es_una_nota_de_prensa(self):
        for n in NODOS.values():
            self.assertNotRegex(n["contacto"].get("sitio") or "",
                                r"/(?:noticias?|boletin\w*|prensa)/.", n["id"])
        # La nota sigue como fuente de quien ocupa el cargo.
        monterrey = NODOS["mun-19039"]
        self.assertEqual(monterrey["contacto"]["sitio"],
                         "https://www.monterrey.gob.mx/")
        self.assertIn("/noticias/", monterrey["fuente_url"])

    def test_correo_dudoso_del_imss(self):
        self.assertEqual(NODOS["imss"]["contacto"]["email_estado"], "por_reverificar")
        self.assertIn("800 623 2323", NODOS["imss"]["nota"])

    def test_el_estado_de_mexico_no_se_llama_mexico(self):
        for n in NODOS.values():
            if n["nivel"] != "federal":
                self.assertEqual(n["estado"], fuentes.ESTADOS[n["clave_entidad"]], n["id"])
        self.assertEqual(NODOS["ent-15"]["nombre"], "Estado de México")
        self.assertEqual(PERSONA["ent-15"]["territorio"], "Estado de México")
        self.assertEqual(NODOS["ent-15-congreso"]["nombre"], "Congreso del Estado de México")

    def test_licencias_temporales_muestran_a_ambas_personas(self):
        casos = {"mun-14039": ("Verónica Delgadillo", "Fabiola Cuan"),
                 "mun-19039": ("Adrián", "César Garza"),
                 "mun-14097": ("Gerardo Quirino", "Luis Javier Gómez")}
        for id_, (titular, en_funciones) in casos.items():
            for registro in (NODOS[id_], PERSONA[id_]):
                nombre = registro.get("titular") or registro.get("nombre")
                self.assertTrue(nombre.startswith(titular), nombre)
                self.assertTrue(registro["en_funciones"]["nombre"].startswith(en_funciones))
                self.assertNotRegex(registro["rol"], "(?i)licencia|suplente|despacho")

    def test_el_ine_cita_la_pagina_de_su_titular_actual(self):
        self.assertIn("blanca-y-cruz", NODOS["ine"]["fuente_url"])

    def test_no_quedan_restos_del_ift(self):
        telecom = next(t for t in JEV["temas"] if t["id"] == "telecom")
        self.assertIn("CRT", telecom["competencias"][0])
        self.assertNotIn("atdt", telecom["funcionarios_enlazados_ids"])


class TestSync(unittest.TestCase):
    def test_un_titular_retirado_no_reaparece(self):
        nacional = copy.deepcopy(NACIONAL)
        nodo = next(n for n in nacional["municipios"] if n["id"] == "mun-09002")
        del nodo["titular"]
        ids = {p["id"] for p in sp.generar_personas(nacional, MAPA)}
        self.assertEqual(set(PERSONA) - ids, {"mun-09002"})

    def test_otra_persona_no_hereda_desde(self):
        nacional = copy.deepcopy(NACIONAL)
        nodo = next(n for n in nacional["nodos_federales_estatales"] if n["id"] == "presidencia")
        self.assertTrue(PERSONA["presidencia"]["desde"])
        nodo["titular"] = "Otra Persona"
        nuevas = sp.generar_personas(nacional, MAPA)
        self.assertIsNone(nuevas[0]["desde"])


class TestValidador(unittest.TestCase):
    """Cada regla debe fallar cuando el dato está mal."""

    def errores(self, cambio, id_="mun-08037"):
        nacional, personas = copy.deepcopy(NACIONAL), copy.deepcopy(PERSONAS["personas"])
        nodo = next(n for n in nacional["municipios"] if n["id"] == id_)
        persona = next(p for p in personas if p["id"] == id_)
        cambio(nodo, persona)
        return "\n".join(vd.revisar(nacional, personas, HOY)[0])

    def test_detecta(self):
        def en_ambos(campo, valor):
            def cambio(n, p):
                n["contacto"][campo] = p["contacto"][campo] = valor
            return cambio
        casos = [
            (lambda n, p: n.update(titular="Otra"), "el nodo dice Otra"),
            (lambda n, p: p["contacto"].update(email="viejo@x.gob.mx"), "contacto.email distinto"),
            (lambda n, p: p.update(foto={"verificada": True}), "foto distinto"),
            (en_ambos("email_fuente_url", None), "su evidencia da publicado_sin_url"),
            (en_ambos("email_verificado_en", None), "su evidencia da por_reverificar"),
            (en_ambos("email", "alcalde@gmail.com"), "correo personal"),
            (en_ambos("sitio", "https://x.gob.mx/a b"), "URL inválida en contacto.sitio"),
            (en_ambos("email_uso", "lo que sea"), "email_uso inválido"),
            (lambda n, p: n.update(fuente_url="https://es.wikipedia.org/x"),
             "su fuente da fuente_secundaria"),
            (lambda n, p: n.update(id="mun-01001"), "id repetido mun-01001"),
            (lambda n, p: n["contacto"].update(sitio=None), "cobertura.por_nivel.municipal"),
        ]
        for cambio, mensaje in casos:
            with self.subTest(mensaje):
                self.assertIn(mensaje, self.errores(cambio))

    def test_un_periodo_vencido_es_aviso_y_no_error(self):
        errores, avisos = vd.revisar(NACIONAL, PERSONAS["personas"], "2030-01-01")
        self.assertEqual(errores, [])
        self.assertTrue(any("venció el 2026-12-20" in a for a in avisos))
        self.assertTrue(any("la suplencia de Luis Javier" in a for a in avisos))


    def test_avisa_de_fuentes_viejas_y_encargos_sin_fin(self):
        def avisos(id_, cambio):
            n = copy.deepcopy(NODOS[id_])
            cambio(n)
            return " | ".join(vd.avisos_registro(n, n["titular"], HOY))
        vieja = {"fuente_url": "https://x.gob.mx/2024/a", "titular": "Ana"}
        self.assertIn("parece de 2024",
                      avisos("mun-08037", lambda n: n.update(vieja)))
        self.assertIsNone(fuentes.fuente_vieja("https://x.gob.mx/2026/2025", HOY))
        self.assertEqual(
            fuentes.fuente_vieja("https://x.gob.mx/periodo-2024-2027", HOY), "2024")
        for rol in ("Presidenta, diciembre 2026", "Presidenta (2026-12-17)",
                    "Presidenta, primer periodo ordinario"):
            for hasta, avisa in ((None, True), ("2027-01-31", False)):
                texto = avisos("ent-02-congreso", lambda n: n.update(
                    rol=rol, vigente_hasta=hasta))
                self.assertEqual("encargo corto" in texto, avisa, rol)


class TestProceso(unittest.TestCase):
    def test_los_json_publicados_salen_de_data(self):
        """En una copia limpia el proceso produce exactamente lo versionado."""
        with tempfile.TemporaryDirectory() as t:
            sin_cache = shutil.ignore_patterns("__pycache__", "*.gz")
            for carpeta in ("data", "scripts", "src"):
                shutil.copytree(os.path.join(RAIZ, carpeta), os.path.join(t, carpeta),
                                ignore=sin_cache)
            destino = os.path.join(t, "src", "mcp_ciudadano_mexico")
            for nombre in GENERADOS:
                os.remove(os.path.join(destino, nombre))
            r = subprocess.run(
                [sys.executable, os.path.join(t, "scripts", "pipeline.py"), "--sin-red"],
                capture_output=True, text=True, cwd=t)
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
            for nombre in GENERADOS:
                with open(os.path.join(destino, nombre), "rb") as f:
                    nuevo = f.read()
                with open(os.path.join(fuentes.SRC, nombre), "rb") as f:
                    self.assertTrue(nuevo == f.read(),
                                    f"{nombre}: corre scripts/pipeline.py --sin-red")

    def test_ningun_diccionario_repite_claves(self):
        for ruta in glob.glob(os.path.join(RAIZ, "scripts", "*.py")):
            with open(ruta, encoding="utf-8") as f:
                arbol = ast.parse(f.read())
            for d in (n for n in ast.walk(arbol) if isinstance(n, ast.Dict)):
                claves = [k.value for k in d.keys if isinstance(k, ast.Constant)]
                self.assertEqual(len(claves), len(set(claves)), f"{ruta}:{d.lineno}")

    def test_los_validadores_terminan_bien_desde_la_consola(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(vd.main(["--fecha", HOY]), 0)
            self.assertEqual(vj.main(), 0)


class TestDocumentacion(unittest.TestCase):
    """Las tablas de «Estado actual» deben decir lo mismo que los datos."""

    def tabla(self, documento):
        with open(os.path.join(RAIZ, "docs", documento), encoding="utf-8") as f:
            seccion = f.read().split("## Estado actual", 1)[1].split("\n## ", 1)[0]
        filas = re.findall(r"^\| ([^|]+?) \| ([^|]+?) \|", seccion, re.M)
        return {k: int(v.replace(",", "")) for k, v in filas
                if re.fullmatch(r"[\d,]+", v)}

    def test_catalogo_nacional(self):
        c = NACIONAL["cobertura"]
        personas, correos = c["personas_por_evidencia"], c["correos_por_evidencia"]
        self.assertEqual(self.tabla("catalogo-nacional.md"), {
            "Nodos en total": c["total_nodos"],
            **{f"Nodos de nivel {k}": v["nodos"] for k, v in c["por_nivel"].items()},
            "Personas en personas.json": len(PERSONA),
            "Titular `verificado`": personas["verificado"],
            "Titular `fuente_secundaria`": personas["fuente_secundaria"],
            "Titular `pendiente_confirmacion_oficial`": personas["pendiente_confirmacion_oficial"],
            "Municipios y alcaldías sin titular confirmado":
                c["por_nivel"]["municipal"]["titular_pendiente"],
            "Correos institucionales": sum(correos.values()),
            "Correo `verificado`": correos["verificado"],
            "Correo `por_reverificar`": correos["por_reverificar"],
            "Correo `publicado_sin_url`": correos["publicado_sin_url"],
            "Fotos con imagen, crédito y página": c["personas_con_foto_verificada"]})

    def test_jev(self):
        c = JEV["cobertura"]
        self.assertEqual(self.tabla("jev-openrouter.md"), {
            "Temas": c["temas"], "Roles": c["roles"],
            "Palabras clave": c["palabras_clave"],
            "Ejemplos ciudadanos": c["ejemplos_ciudadano"],
            "Anti-ejemplos": c["anti_ejemplos"],
            "Funcionarios enlazados": c["funcionarios_enlazados"],
            "Nodos sin titular confirmado": c["nodos_titular_pendiente"]})


if __name__ == "__main__":
    unittest.main()
