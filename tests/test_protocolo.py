"""Protocolo MCP por stdio y por HTTP, sin red y sin tocar la lógica."""

import contextlib
import http.client
import importlib.util
import inspect
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest import mock

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src"))

from mcp_ciudadano_mexico import __version__, casos  # noqa: E402
from mcp_ciudadano_mexico.emergencias import (  # noqa: E402
    MAX_INDICADOS, TIPOS_EMERGENCIA)
from mcp_ciudadano_mexico.errores import ErrorDominio  # noqa: E402
from mcp_ciudadano_mexico.server import (  # noqa: E402
    HERRAMIENTAS, HERRAMIENTAS_REMOTAS, PROMPTS, TOOLS, VERSIONES_PROTOCOLO,
    ServidorMCP, serializar, validar_argumentos)
from mcp_ciudadano_mexico.store import Almacen  # noqa: E402
from mcp_ciudadano_mexico.temas import TEMAS  # noqa: E402

VALORES_RAROS = [None, "", "x", "\ud800", 0, -1, 3.5, 10**30, float("nan"),
                 float("inf"), True, [], ["a"], {}, {"a": 1}]


def pedir(metodo, params=None, id_=1):
    mensaje = {"jsonrpc": "2.0", "id": id_, "method": metodo}
    if params is not None:
        mensaje["params"] = params
    return mensaje


def llamar(nombre, argumentos=None):
    return pedir("tools/call", {"name": nombre, "arguments": argumentos or {}})


def valor_valido(regla):
    if "enum" in regla:
        return regla["enum"][0]
    return {"string": "x", "boolean": True}.get(regla["type"],
                                                regla.get("minimum"))


def error_de(respuesta):
    return json.loads(respuesta["result"]["content"][0]["text"])["error"]


@contextlib.contextmanager
def sin_stderr():
    with contextlib.redirect_stderr(io.StringIO()) as salida:
        yield salida


class TestMensajes(unittest.TestCase):
    def setUp(self):
        self.servidor = ServidorMCP(mock.Mock(spec=[]))

    def codigo(self, mensaje):
        return self.servidor.procesar(mensaje)["error"]["code"]

    def test_mensajes_mal_formados(self):
        for mensaje in (None, "hola", 7, True, [], {}, {"id": 1},
                        {"id": 1, "method": 3}, {"id": 1, "method": ["ping"]},
                        {"id": None, "method": "ping"},
                        {"id": True, "method": "ping"},
                        {"id": [1], "method": "ping"},
                        {"id": 1.5, "method": "ping"}):
            with self.subTest(mensaje=mensaje):
                self.assertEqual(self.codigo(mensaje), -32600)

    def test_params_invalidos(self):
        for metodo, params in (
                ("initialize", [1]), ("tools/list", "x"), ("tools/call", 5),
                ("tools/call", {}), ("tools/call", {"name": [1]}),
                ("tools/call", {"name": "consultar_caso", "arguments": [1]}),
                ("tools/call", {"name": "no_existe"}),
                ("prompts/get", {"name": "no_existe"}),
                ("prompts/get", {"name": "reportar_problema"})):
            with self.subTest(metodo=metodo, params=params):
                self.assertEqual(self.codigo(pedir(metodo, params)), -32602)
        self.assertEqual(self.codigo(pedir("resources/list")), -32601)

    def test_json_invalido(self):
        for texto in ("{", "[" * 200000, "9" * 5000):
            respuesta = self.servidor.atender(texto)
            self.assertIn(respuesta["error"]["code"], (-32700, -32600))

    def test_notificaciones_y_respuestas_no_ejecutan_nada(self):
        almacen = mock.Mock()
        servidor = ServidorMCP(almacen)
        sin_id = llamar("eliminar_caso", {"caso_id": "c",
                                          "confirmacion_humana": True})
        del sin_id["id"]
        for mensaje in (sin_id, {"jsonrpc": "2.0", "id": 9, "result": {}},
                        {"method": "notifications/initialized"}):
            self.assertIsNone(servidor.procesar(mensaje))
        self.assertEqual(almacen.mock_calls, [])

    def test_lotes(self):
        respuestas = self.servidor.procesar(
            [pedir("ping"), {"method": "notifications/x"}, 5, [pedir("ping")]])
        self.assertEqual(len(respuestas), 3)
        self.assertEqual(respuestas[0]["result"], {})
        self.assertIsNone(self.servidor.procesar([{"method": "a"}]))
        self.assertEqual(self.codigo([pedir("ping")] * 21), -32600)

    def test_negocia_version(self):
        def acordada(pedida):
            return self.servidor.procesar(pedir(
                "initialize", {"protocolVersion": pedida}
            ))["result"]["protocolVersion"]

        for version in VERSIONES_PROTOCOLO:
            self.assertEqual(acordada(version), version)
        for otra in ("2026-07-28", "1999-99-99", 7, None, ["2025-06-18"]):
            self.assertEqual(acordada(otra), VERSIONES_PROTOCOLO[0])

    def test_instrucciones_llevan_las_reglas(self):
        for remoto in (False, True):
            texto = ServidorMCP(remoto=remoto).procesar(
                pedir("initialize", {}))["result"]["instructions"]
            for regla in ("911", "permiso", "texto exacto",
                          "pendiente_verificacion", "No prometas",
                          "Sin insultos", "«peligro»", "«tema»",
                          "temas_disponibles", "no elijas",
                          "desde la primera llamada",
                          "no repitas la consulta", "buscar_responsable"):
                self.assertIn(regla, texto)
            self.assertLess(len(texto), 2000)
            self.assertLess(texto.index("911"), texto.index("municipio"))


class TestLlamadas(unittest.TestCase):
    def test_exito_compacto_y_con_acentos(self):
        almacen = mock.Mock()
        almacen.consultar_caso.return_value = {"título": "Árbol caído"}
        r = ServidorMCP(almacen).procesar(
            llamar("consultar_caso", {"caso_id": "c"}))["result"]
        self.assertFalse(r["isError"])
        self.assertEqual(r["content"][0]["text"], '{"título":"Árbol caído"}')
        self.assertEqual(r["structuredContent"], {"título": "Árbol caído"})
        almacen.consultar_caso.assert_called_once_with(caso_id="c")

    def test_fallas_internas_no_matan_ni_filtran(self):
        casos_ = ((ErrorDominio("Ese caso no existe."), "Ese caso no existe."),
                  (sqlite3.OperationalError("database is locked"),
                   "está ocupada"),
                  (KeyError("secreto"), "Error interno"),
                  (RecursionError("secreto"), "Error interno"))
        for falla, esperado in casos_:
            almacen = mock.Mock()
            almacen.consultar_caso.side_effect = falla
            with self.subTest(falla=falla), sin_stderr():
                r = ServidorMCP(almacen).procesar(
                    llamar("consultar_caso", {"caso_id": "c"}))
                self.assertTrue(r["result"]["isError"])
                self.assertIn(esperado, error_de(r))
                self.assertNotIn("secreto", error_de(r))

    def test_resultado_no_serializable(self):
        almacen = mock.Mock()
        for malo in ({"x": float("nan")}, {"x": object()}):
            almacen.consultar_caso.return_value = malo
            with sin_stderr():
                r = ServidorMCP(almacen).procesar(
                    llamar("consultar_caso", {"caso_id": "c"}))
            self.assertIn("Error interno", error_de(r))
            serializar(r)

    def test_base_que_no_abre_no_impide_arrancar(self):
        with tempfile.TemporaryDirectory() as carpeta, sin_stderr(), \
                mock.patch.dict(os.environ, MCP_CIUDADANO_DB=carpeta):
            servidor = ServidorMCP()
            self.assertEqual(servidor.procesar(pedir("ping"))["result"], {})
            r = servidor.procesar(llamar("consultar_caso", {"caso_id": "c"}))
        self.assertTrue(r["result"]["isError"])

    def test_sin_base_de_casos_se_puede_orientar_y_redactar(self):
        """El 911 no puede depender de que abra un archivo."""
        with tempfile.TemporaryDirectory() as carpeta:
            danada = os.path.join(carpeta, "x.sqlite3")
            with open(danada, "wb") as archivo:
                archivo.write(b"esto no es una base" * 100)
            for ruta in (danada, os.path.join(danada, "c.sqlite3"), carpeta):
                with self.subTest(ruta=ruta), sin_stderr(), \
                        mock.patch.dict(os.environ, MCP_CIUDADANO_DB=ruta):
                    servidor = ServidorMCP()
                    self.addCleanup(servidor.cerrar)
                    r = servidor.procesar(llamar("identificar_competencia", {
                        "descripcion": "Mi esposo me está golpeando ahora"}))
                    self.assertFalse(r["result"]["isError"])
                    self.assertIn("911", json.dumps(
                        r["result"]["structuredContent"]["emergencia"]))
                    for nombre, datos in (
                            ("crear_borrador", {"tipo": "arreglar",
                                                "descripcion": "Un bache",
                                                "delicado": False}),
                            ("buscar_responsable", {"consulta": "agua"}),
                            ("cobertura_catalogo", {})):
                        r = servidor.procesar(llamar(nombre, datos))
                        self.assertFalse(r["result"]["isError"], nombre)
                    r = servidor.procesar(llamar("listar_casos"))
                    self.assertIn("MCP_CIUDADANO_DB", error_de(r))

    def test_cerrar_no_crea_la_base(self):
        with tempfile.TemporaryDirectory() as carpeta, mock.patch.dict(
                os.environ, MCP_CIUDADANO_DB=os.path.join(carpeta, "n/c.db")):
            servidor = ServidorMCP()
            servidor.procesar(llamar("cobertura_catalogo"))
            servidor.cerrar()
            self.assertEqual(os.listdir(carpeta), [])

    def test_valores_raros_en_cada_parametro(self):
        """Ningún tipo inesperado llega a la lógica ni rompe la respuesta."""
        servidor = ServidorMCP(Almacen(":memory:"))
        self.addCleanup(servidor.cerrar)
        errores = io.StringIO()
        with contextlib.redirect_stderr(errores):
            for tool in TOOLS:
                propiedades = tool["inputSchema"]["properties"]
                base = {n: valor_valido(propiedades[n])
                        for n in tool["inputSchema"]["required"]}
                for nombre in propiedades:
                    for valor in VALORES_RAROS:
                        r = servidor.procesar(
                            llamar(tool["name"], {**base, nombre: valor}))
                        serializar(r)
                        self.assertIn("isError", r["result"])
        self.assertNotIn("Traceback (most recent", errores.getvalue())


class TestIndicaciones(unittest.TestCase):
    """Lo que el asistente entendió llega a la respuesta."""

    def setUp(self):
        self.servidor = ServidorMCP(remoto=True)
        self.addCleanup(self.servidor.cerrar)

    def test_tema_y_peligro_llegan_por_el_protocolo(self):
        r = self.servidor.procesar(llamar("identificar_competencia", {
            "descripcion": "se le fue chueca", "tema": "salud",
            "peligro": "medica"}))["result"]["structuredContent"]
        self.assertEqual(r["tema"], "salud")
        self.assertEqual(r["confianza_tema"], "alta")
        self.assertEqual(r["emergencia"]["tipo"], "medica")

    def test_no_se_redacta_sin_decidir_si_es_delicado(self):
        """Las palabras no bastan: un rodeo saldría con copias."""
        servidor = ServidorMCP(Almacen(":memory:"))
        self.addCleanup(servidor.cerrar)
        datos = {"tipo": "reportar", "titulo": "Aviso", "tema": "alumbrado",
                 "descripcion": "Cada mes pasan por lo que ya sabemos y hay "
                                "que darles o nos va mal",
                 "estado": "Estado de México", "municipio": "Nezahualcóyotl"}
        for nombre in ("crear_borrador", "crear_caso"):
            d = {c: v for c, v in datos.items()
                 if c != "titulo" or nombre == "crear_caso"}
            self.assertIn("delicado",
                          error_de(servidor.procesar(llamar(nombre, d))))
            d["delicado"] = True
            r = servidor.procesar(llamar(nombre, d))
            r = r["result"]["structuredContent"]
            self.assertIsNone(r["texto"], nombre)
            self.assertIn("quiere_denunciar", r["antes_de_redactar"])
            r = servidor.procesar(llamar(
                nombre, {**d, "quiere_denunciar": True}))
            r = r["result"]["structuredContent"]
            self.assertFalse(r["destinatarios"]["linea_cc"], nombre)

    def test_peligro_acepta_uno_o_varios_en_todas(self):
        """Antes el borrador y el caso perdían el peligro ya señalado."""
        servidor = ServidorMCP(Almacen(":memory:"))
        self.addCleanup(servidor.cerrar)
        texto = "se le fue chueca"
        for nombre, datos in (
                ("identificar_competencia", {}),
                ("crear_borrador", {"tipo": "reportar", "delicado": False}),
                ("crear_caso", {"tipo": "reportar", "titulo": "Aviso",
                                "delicado": False})):
            for peligro, tipo, tambien in (
                    ("gas", "gas", None),
                    (["medica", "gas"], "gas", ["medica"])):
                with self.subTest(nombre=nombre, peligro=peligro):
                    r = servidor.procesar(llamar(nombre, {
                        "descripcion": texto, "peligro": peligro, **datos}))
                    e = r["result"]["structuredContent"]["emergencia"]
                    self.assertEqual(e["tipo"], tipo)
                    self.assertEqual(e.get("tambien"), tambien)


class TestValidacion(unittest.TestCase):
    ESQUEMA = HERRAMIENTAS["identificar_competencia"]["inputSchema"]

    def validar(self, **argumentos):
        return validar_argumentos(self.ESQUEMA,
                                  {"descripcion": "bache", **argumentos})

    def test_rechaza_con_mensaje_claro(self):
        for argumentos, esperado in (
                ({"descripcion": "  "}, "Falta: descripcion"),
                ({"descripcion": "a" * 5001}, "máximo es 5000"),
                ({"estado": "\ud800"}, "caracteres dañados"),
                ({"estado": ["Jalisco"]}, "estado debe ser texto"),
                ({"estado": True}, "estado debe ser texto"),
                ({"detalle": "todo"}, "resumen, completo"),
                ({"tema": "inventado"}, "agua_federal, agua_municipal"),
                ({"peligro": "susto"}, "gas, humo_encerrado"),
                ({"peligro": ["gas", "susto"]}, "gas, humo_encerrado"),
                ({"peligro": ["gas", 5]}, "peligro no es válido"),
                ({"peligro": []}, "de 1 a 3"),
                ({"peligro": ["gas"] * 4}, "de 1 a 3"),
                ({"latitud": 91}, "entre -90 y 90"),
                ({"latitud": float("nan")}, "debe ser un número"),
                ({"latitud": "19.4"}, "debe ser un número"),
                ({"permiso_ubicacion": "false"}, "true o false"),
                ({"permiso_ubicacion": 1}, "true o false"),
                ({"coordenadas": {}}, "Parámetro desconocido: coordenadas")):
            with self.subTest(argumentos=argumentos):
                with self.assertRaisesRegex(ErrorDominio,
                                            re.escape(esperado)):
                    self.validar(**argumentos)

    def test_corrige_lo_que_es_seguro(self):
        limpios = self.validar(codigo_postal=1000, estado=None, municipio="",
                               latitud=19, permiso_ubicacion=False)
        self.assertEqual(limpios, {
            "descripcion": "bache", "codigo_postal": "01000", "latitud": 19,
            "permiso_ubicacion": False})
        limite = HERRAMIENTAS["buscar_responsable"]["inputSchema"]
        self.assertEqual(validar_argumentos(limite, {"limite": 5.0}),
                         {"limite": 5})
        for malo in (0, 51, 2.5, True, "5"):
            with self.assertRaises(ErrorDominio):
                validar_argumentos(limite, {"limite": malo})


class TestContrato(unittest.TestCase):
    def test_cada_herramienta_tiene_un_metodo_que_acepta_su_esquema(self):
        for tool in TOOLS:
            with self.subTest(tool=tool["name"]):
                metodo = getattr(Almacen, tool["name"])
                firma = inspect.signature(metodo).parameters
                esquema = tool["inputSchema"]
                # Lo que contó la persona se revisa en _leer_contado.
                contado = {*casos._PARTES, *casos._DECIDE} \
                    if "contado" in firma else set()
                self.assertLessEqual(
                    set(esquema["properties"]), set(firma) | contado)
                self.assertLessEqual(contado, set(esquema["properties"]))
                obligatorios = {n for n, p in firma.items()
                                if p.default is p.empty
                                and n not in ("self", "contado")}
                self.assertLessEqual(obligatorios, set(esquema["required"]))

    def test_descripciones_titulos_y_anotaciones(self):
        for tool in TOOLS:
            with self.subTest(tool=tool["name"]):
                esquema = tool["inputSchema"]
                self.assertTrue(tool["title"] and tool["description"])
                self.assertFalse(esquema["additionalProperties"])
                self.assertLessEqual(set(esquema["required"]),
                                     set(esquema["properties"]))
                for nombre, regla in esquema["properties"].items():
                    self.assertTrue(regla.get("description"), nombre)
                    for forma in regla.get("anyOf", [regla]):
                        forma = forma.get("items", forma)
                        if forma["type"] == "string":
                            self.assertTrue("enum" in forma
                                            or "maxLength" in forma, nombre)

    def test_solo_eliminar_borra_y_solo_catalogo_jev_sale_a_la_red(self):
        def con(pista):
            return {t["name"] for t in TOOLS if t["annotations"][pista]}

        self.assertEqual(con("destructiveHint"), {"eliminar_caso"})
        self.assertEqual(con("openWorldHint"), {"catalogo_jev"})
        self.assertLessEqual(set(HERRAMIENTAS_REMOTAS), con("readOnlyHint"))
        self.assertFalse({"crear_caso", "registrar_envio", "calificar_caso",
                          "eliminar_caso"} & con("readOnlyHint"))

    def test_las_opciones_coinciden_con_el_dominio(self):
        def opciones(tool, campo):
            return set(HERRAMIENTAS[tool]["inputSchema"]["properties"]
                       [campo]["enum"])

        for tool, campo, dominio in (
                ("identificar_competencia", "tema", TEMAS),
                ("crear_caso", "tipo", casos.TIPOS_CASO),
                ("registrar_respuesta", "tipo_respuesta",
                 casos.TIPOS_RESPUESTA),
                ("listar_casos", "estado_caso", casos.ESTADOS_CASO),
                ("confirmar_resultado", "resultado", casos.RESULTADOS),
                ("calificar_caso", "aspecto", casos.ASPECTOS),
                ("estadisticas_publicas", "nivel", casos.NIVELES)):
            with self.subTest(tool=tool):
                self.assertEqual(opciones(tool, campo), set(dominio))

    def test_el_esquema_de_peligro_es_el_mismo_en_todas(self):
        for tool in ("identificar_competencia", "crear_borrador",
                     "crear_caso", "preparar_seguimiento"):
            uno, varios = HERRAMIENTAS[tool]["inputSchema"]["properties"][
                "peligro"]["anyOf"]
            self.assertEqual(uno["enum"], list(TIPOS_EMERGENCIA))
            self.assertEqual(varios["items"], uno)
            self.assertEqual(varios["maxItems"], MAX_INDICADOS)

    def test_para_publicar_advierte_de_comparar_versiones(self):
        campos = next(h for h in TOOLS if h["name"] == "estadisticas_publicas"
                      )["inputSchema"]["properties"]
        self.assertIn("fecha cercana", campos["para_publicar"]["description"])

    def test_prompts(self):
        for remoto, nombres in (
                (False, list(PROMPTS)),
                (True, ["reportar_problema", "pedir_informacion"])):
            servidor = ServidorMCP(mock.Mock(spec=[]), remoto=remoto)
            lista = servidor.procesar(pedir("prompts/list"))["result"]
            self.assertEqual([p["name"] for p in lista["prompts"]], nombres)
            disponibles = {t["name"] for t in servidor.herramientas}
            for prompt in lista["prompts"]:
                argumentos = {a["name"]: "dato 123"
                              for a in prompt["arguments"]}
                texto = servidor.procesar(pedir("prompts/get", {
                    "name": prompt["name"], "arguments": argumentos}
                ))["result"]["messages"][0]["content"]["text"]
                self.assertIn("dato 123", texto)
                self.assertRegex(texto, "(?i)no envíes nada")
                citadas = {n for n in HERRAMIENTAS if n in texto}
                self.assertTrue(citadas)
                self.assertLessEqual(citadas, disponibles)


class TestStdio(unittest.TestCase):
    def ejecutar(self, entrada, **entorno):
        with tempfile.TemporaryDirectory() as carpeta:
            env = {**os.environ, "PYTHONPATH": os.path.join(RAIZ, "src"),
                   "MCP_CIUDADANO_DB": os.path.join(carpeta, "c.sqlite3"),
                   **entorno}
            proc = subprocess.run(
                [sys.executable, "-m", "mcp_ciudadano_mexico.server"],
                input=entrada, capture_output=True, env=env, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return [json.loads(linea) for linea in proc.stdout.splitlines()]

    def test_sobrevive_a_todo_y_sigue_contestando(self):
        malos = [b"[" * 200000, b"no es json", b"null", b"[]", b"\xff\xfe",
                 b'{"id":NaN,"method":"ping"}',
                 b'{"id":"\\ud800","method":"ping"}',
                 json.dumps(llamar("cobertura_catalogo", {"estado": [9]}))
                 .encode()]
        ping = json.dumps(pedir("ping", id_=77)).encode()
        respuestas = self.ejecutar(b"\n".join([*malos, b"", ping]) + b"\n")
        self.assertEqual(len(respuestas), len(malos) + 1)
        self.assertEqual(respuestas[-1],
                         {"jsonrpc": "2.0", "id": 77, "result": {}})

    def test_utf8_aunque_la_consola_use_cp1252(self):
        mensaje = llamar("crear_borrador", {
            "tipo": "reportar", "descripcion": "Árbol caído → niños",
            "delicado": False})
        entrada = json.dumps(mensaje, ensure_ascii=False).encode("utf-8")
        respuesta, = self.ejecutar(entrada + b"\n", PYTHONUTF8="0",
                                   PYTHONIOENCODING="cp1252")
        self.assertIn("Árbol caído → niños",
                      respuesta["result"]["content"][0]["text"])

    def test_version(self):
        env = {**os.environ, "PYTHONPATH": os.path.join(RAIZ, "src")}
        salida = subprocess.run(
            [sys.executable, "-m", "mcp_ciudadano_mexico.server", "--version"],
            capture_output=True, text=True, env=env, timeout=60).stdout
        self.assertEqual(salida.strip(), __version__)


def cargar_remoto(**entorno):
    """Importa api/mcp.py como lo hace Vercel, con ese entorno."""
    ruta = os.path.join(RAIZ, "api", "mcp.py")
    spec = importlib.util.spec_from_file_location("api_mcp_prueba", ruta)
    modulo = importlib.util.module_from_spec(spec)
    os.environ.update(entorno)
    spec.loader.exec_module(modulo)
    return modulo


class TestRemoto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entorno = mock.patch.dict(os.environ)
        entorno.start()
        cls.addClassCleanup(entorno.stop)
        cls.modulo = cargar_remoto()
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), cls.modulo.handler)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.http.server_close)
        cls.addClassCleanup(cls.http.shutdown)

    def pedir(self, metodo="POST", cuerpo=None, ruta="/mcp", **cabeceras):
        conexion = http.client.HTTPConnection(
            *self.http.server_address, timeout=20)
        self.addCleanup(conexion.close)
        if isinstance(cuerpo, (dict, list)):
            cuerpo = json.dumps(cuerpo).encode()
        conexion.request(metodo, ruta, cuerpo, {
            k.replace("_", "-"): v for k, v in cabeceras.items()})
        respuesta = conexion.getresponse()
        return respuesta, respuesta.read()

    def rpc(self, mensaje, **cabeceras):
        respuesta, cuerpo = self.pedir(cuerpo=mensaje, **cabeceras)
        self.assertEqual(respuesta.status, 200, cuerpo)
        self.assertEqual(respuesta.headers["Access-Control-Allow-Origin"],
                         "*")
        return json.loads(cuerpo)

    def test_flujo_de_un_cliente(self):
        inicio = self.rpc(pedir("initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "x", "version": "1"}}),
            Accept="application/json, text/event-stream",
            Origin="https://claude.ai")["result"]
        self.assertEqual(inicio["protocolVersion"], "2025-06-18")
        self.assertIn("no guarda casos", inicio["instructions"])
        respuesta, cuerpo = self.pedir(
            cuerpo={"jsonrpc": "2.0", "method": "notifications/initialized"},
            MCP_Protocol_Version="2025-06-18")
        self.assertEqual((respuesta.status, cuerpo), (202, b""))
        self.assertEqual(respuesta.headers["Access-Control-Allow-Origin"],
                         "*")
        lista = self.rpc(pedir("tools/list"),
                         MCP_Protocol_Version="2025-06-18")
        nombres = [t["name"] for t in lista["result"]["tools"]]
        self.assertEqual(nombres, list(HERRAMIENTAS_REMOTAS))

    def test_llamadas(self):
        r = self.rpc(llamar("identificar_competencia", {
            "descripcion": "Hay un bache", "estado": "Jalisco",
            "municipio": "Guadalajara"}))
        self.assertFalse(r["result"]["isError"])
        r = self.rpc(llamar("crear_caso", {}))
        self.assertIn("servidor local", error_de(r))
        self.assertEqual(self.rpc(llamar("nope"))["error"]["code"], -32602)

    def test_cuenta_publica_dice_que_no_hay_casos(self):
        r = self.rpc(llamar("estadisticas_publicas"))["result"]
        self.assertFalse(r["structuredContent"]["datos_disponibles"])
        self.assertIsNone(r["structuredContent"]["totales"])
        self.assertIn("no guarda casos", r["content"][0]["text"])

    def test_cuerpos_rechazados(self):
        grande = b"x" * (self.modulo.MAX_CUERPO + 1)
        for cuerpo, cabeceras, estado, codigo in (
                (b"{", {}, 400, -32700), (b"", {}, 400, -32700),
                (b"\xff", {}, 400, -32700), (b"[1]", {}, 200, None),
                (b"null", {}, 400, -32600), (grande, {}, 413, -32600),
                (None, {"Content_Length": "-1"}, 400, -32600),
                (None, {"Content_Length": "abc"}, 400, -32600),
                (b"{}", {"MCP_Protocol_Version": "basura"}, 400, -32600)):
            with self.subTest(cuerpo=(cuerpo or b"")[:9], **cabeceras):
                respuesta, datos = self.pedir(cuerpo=cuerpo, **cabeceras)
                self.assertEqual(respuesta.status, estado)
                if codigo:
                    self.assertEqual(json.loads(datos)["error"]["code"],
                                     codigo)

    def test_sin_content_length(self):
        conexion = http.client.HTTPConnection(*self.http.server_address,
                                              timeout=20)
        self.addCleanup(conexion.close)
        conexion.putrequest("POST", "/mcp")
        conexion.putheader("Transfer-Encoding", "chunked")
        conexion.endheaders()
        self.assertEqual(conexion.getresponse().status, 411)

    def test_cuerpo_incompleto_no_cuelga(self):
        with mock.patch.object(self.modulo.handler, "timeout", 0.3):
            respuesta, _ = self.pedir(cuerpo=b"{}", Content_Length="50")
        self.assertEqual(respuesta.status, 408)

    def test_initialize_acepta_encabezado_de_version_mas_nueva(self):
        r = self.rpc(pedir("initialize", {"protocolVersion": "2026-07-28"}),
                     MCP_Protocol_Version="2026-07-28")
        self.assertEqual(r["result"]["protocolVersion"],
                         VERSIONES_PROTOCOLO[0])

    def test_otros_metodos(self):
        respuesta, cuerpo = self.pedir("OPTIONS")
        self.assertEqual((respuesta.status, cuerpo), (204, b""))
        self.assertIn("POST",
                      respuesta.headers["Access-Control-Allow-Methods"])
        for metodo in ("DELETE", "PUT", "PATCH"):
            respuesta, cuerpo = self.pedir(metodo)
            self.assertEqual(respuesta.status, 405)
            self.assertIn("POST", respuesta.headers["Allow"])
            self.assertIn("error", json.loads(cuerpo))
        respuesta, _ = self.pedir("GET", Accept="text/event-stream")
        self.assertEqual(respuesta.status, 405)
        respuesta, cuerpo = self.pedir("GET")
        info = json.loads(cuerpo)
        self.assertEqual(info["version"], __version__)
        self.assertEqual(info["remote_tools"], sorted(HERRAMIENTAS_REMOTAS))
        respuesta, cuerpo = self.pedir("HEAD")
        self.assertEqual((respuesta.status, cuerpo), (200, b""))

    def test_sirve_el_sitio(self):
        with open(os.path.join(RAIZ, "site", "index.html"), "rb") as archivo:
            sitio = archivo.read()
        for ruta in ("/", "/api/mcp?vista=sitio"):
            respuesta, cuerpo = self.pedir("GET", ruta=ruta)
            self.assertEqual(respuesta.status, 200)
            self.assertIn("text/html", respuesta.headers["Content-Type"])
            self.assertEqual(cuerpo, sitio)

    def test_sirve_el_mapa_piloto(self):
        with open(os.path.join(RAIZ, "site", "prados.html"), "rb") as archivo:
            mapa = archivo.read()
        for ruta in ("/prados", "/api/mcp?vista=prados"):
            respuesta, cuerpo = self.pedir("GET", ruta=ruta)
            self.assertEqual((respuesta.status, cuerpo), (200, mapa))
        for ruta in ("/prados/data/", "/api/mcp?capa="):
            respuesta, cuerpo = self.pedir(
                "GET", ruta=ruta + "colonia_cp.min.geojson")
            self.assertEqual(respuesta.status, 200)
            self.assertTrue(json.loads(cuerpo)["features"])
            for ajeno in ("no_existe.geojson", "resumen.json",
                          "../../vercel.json", "..%2F..%2Fvercel.json"):
                respuesta, _ = self.pedir("GET", ruta=ruta + ajeno)
                self.assertEqual(respuesta.status, 404, ruta + ajeno)

    def test_el_lugar_del_mapa_sirve_para_buscar(self):
        def leer(nombre):
            with open(os.path.join(RAIZ, "site", nombre),
                      encoding="utf-8") as archivo:
                return archivo.read()
        mapa, sitio = leer("prados.html"), leer("index.html")
        lugar = dict(re.findall(
            r"(\w+):'([^']*)'", re.search(r"LUGAR = \{([^}]*)\}", mapa)[1]))
        for campo in lugar:
            self.assertIn(f'id="{campo}"', sitio)
        self.assertIn('href="/prados"', sitio)
        lugar["codigo_postal"] = lugar.pop("cp")
        r = self.rpc(llamar("identificar_competencia",
                            {"descripcion": "luminaria apagada", **lugar}))
        self.assertFalse(r["result"]["isError"])
        self.assertIn("Nezahualcóyotl", r["result"]["content"][0]["text"])

    def test_lista_de_origenes_opcional(self):
        mensaje = pedir("ping")
        with mock.patch.dict(
                os.environ, MCP_ORIGENES_PERMITIDOS="https://a.mx, b"):
            respuesta, _ = self.pedir(cuerpo=mensaje, Origin="https://z.mx")
            self.assertEqual(respuesta.status, 403)
            self.rpc(mensaje, Origin="https://a.mx")
            self.rpc(mensaje)


class TestGastoRemoto(unittest.TestCase):
    LLAVES = {"OPENROUTER_API_KEY": "llave-falsa", "MCP_JEV_ENABLED": "1"}

    def clasificar(self, **entorno):
        """(¿intentó salir a la red?, texto devuelto) desde el remoto."""
        argumentos = {"descripcion": "luminaria apagada"}
        with mock.patch.dict(os.environ), \
                mock.patch("urllib.request.urlopen",
                           side_effect=OSError("sin red")) as red:
            os.environ.pop("MCP_JEV_REMOTO", None)
            cargar_remoto(**self.LLAVES, **entorno)
            servidor = ServidorMCP(remoto=True)
            r = servidor.procesar(llamar("catalogo_jev", argumentos))
            servidor.cerrar()
        self.assertFalse(r["result"]["isError"])
        return red.called, r["result"]["content"][0]["text"]

    def test_identificar_competencia_no_manda_el_texto_a_una_ia(self):
        with mock.patch.dict(os.environ, self.LLAVES), \
                mock.patch("urllib.request.urlopen") as red:
            servidor = ServidorMCP(Almacen(":memory:"))
            self.addCleanup(servidor.cerrar)
            r = servidor.procesar(llamar("identificar_competencia", {
                "descripcion": "luminaria apagada"}))
        self.assertFalse(r["result"]["isError"])
        self.assertFalse(red.called)

    def test_un_anonimo_no_gasta_la_llave(self):
        salio, texto = self.clasificar()
        self.assertFalse(salio)
        self.assertNotIn("llave-falsa", texto)

    def test_solo_con_permiso_aparte(self):
        self.assertTrue(self.clasificar(MCP_JEV_REMOTO="1")[0])


if __name__ == "__main__":
    unittest.main()
