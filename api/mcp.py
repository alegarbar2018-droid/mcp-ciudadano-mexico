"""MCP remoto público (Streamable HTTP sin sesión) y sitio, en Vercel.

Sin autenticación y sin memoria: cada petición se atiende por separado y no
se guarda nada. Los casos solo existen en el servidor local por stdio.
"""

import os
import re
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "src"))

from mcp_ciudadano_mexico import __version__  # noqa: E402
from mcp_ciudadano_mexico.server import (  # noqa: E402
    HERRAMIENTAS_REMOTAS, JSON_INVALIDO, SOLICITUD_INVALIDA,
    VERSIONES_PROTOCOLO, ServidorMCP, error_rpc, serializar)

MAX_CUERPO = 64 * 1024
MAX_DESCARTE = 5 * 1024 * 1024
SITIO = os.path.join(RAIZ, "site", "index.html")
RUTAS_SITIO = ("/", "/site", "/site/", "/site/index.html", "/index.html")
PRADOS = os.path.join(RAIZ, "site", "prados.html")
RUTAS_PRADOS = ("/prados", "/prados/", "/site/prados.html")
CAPAS = os.path.join(RAIZ, "prados", "output")
CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "POST, GET, HEAD, OPTIONS",
    "Access-Control-Allow-Headers":
        "Content-Type, Accept, Authorization, MCP-Protocol-Version, "
        "Mcp-Session-Id, Mcp-Method, Mcp-Name, Last-Event-ID",
    "Access-Control-Max-Age": "86400",
}
INFO = {
    "name": "mcp-ciudadano-mexico",
    "version": __version__,
    "transport": "streamable-http",
    "endpoint": "/mcp",
    "protocol_versions": list(VERSIONES_PROTOCOLO),
    "remote_tools": sorted(HERRAMIENTAS_REMOTAS),
    "note": "No guarda casos ni envía mensajes a autoridades. Para llevar "
            "tus casos usa el servidor local por stdio.",
}


def impedir_gasto_anonimo():
    """Quita de este proceso la llave de OpenRouter.

    Cualquiera puede llamar a este servidor: MCP_JEV_ENABLED, pensada para el
    uso local, no basta para que un desconocido gaste el saldo de quien lo
    publica. Hace falta además MCP_JEV_REMOTO=1.
    """
    if os.environ.get("MCP_JEV_REMOTO") != "1":
        os.environ.pop("OPENROUTER_API_KEY", None)
        os.environ.pop("MCP_JEV_ENABLED", None)


impedir_gasto_anonimo()


def origen_permitido(origen):
    """Por omisión entra cualquiera: es público y no usa credenciales."""
    lista = os.environ.get("MCP_ORIGENES_PERMITIDOS", "")
    permitidos = [o.strip() for o in lista.split(",") if o.strip()]
    return not permitidos or origen is None or origen in permitidos


class PeticionRechazada(Exception):
    def __init__(self, estado, mensaje, codigo=SOLICITUD_INVALIDA):
        super().__init__(mensaje)
        self.estado = estado
        self.codigo = codigo


class handler(BaseHTTPRequestHandler):
    timeout = 15  # segundos sin recibir datos antes de soltar la conexión

    def _responder(self, estado, cuerpo=b"", tipo=None, extra=None):
        self.send_response(estado)
        for nombre, valor in {**CORS, **(extra or {})}.items():
            self.send_header(nombre, valor)
        if tipo:
            self.send_header("Content-Type", tipo)
        if estado != 204:
            self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def _json(self, estado, objeto, extra=None):
        self._responder(estado, serializar(objeto).encode("ascii"),
                        "application/json; charset=utf-8", extra)

    def do_OPTIONS(self):
        self._responder(204)

    def do_GET(self):
        ruta, _, consulta = self.path.partition("?")
        consulta = parse_qs(consulta)
        vista = consulta.get("vista", [""])[0]
        capa = consulta.get("capa", [""])[0]
        if ruta.startswith("/prados/data/"):
            capa = ruta.removeprefix("/prados/data/")
        if capa:
            return self._capa(capa)
        if vista == "prados" or ruta in RUTAS_PRADOS:
            pagina = PRADOS
        elif vista == "sitio" or ruta in RUTAS_SITIO:
            pagina = SITIO
        else:
            pagina = None
        if pagina and os.path.exists(pagina):  # si no está, da la ficha
            return self._archivo(pagina, "text/html; charset=utf-8")
        if "text/event-stream" in self.headers.get("Accept", ""):
            return self._no_permitido()  # no hay canal de eventos
        return self._json(200, INFO)

    do_HEAD = do_GET

    def _archivo(self, ruta, tipo, extra=None):
        with open(ruta, "rb") as archivo:
            self._responder(200, archivo.read(), tipo, extra)

    def _capa(self, nombre):
        """Capa del mapa piloto; solo archivos GeoJSON de su carpeta."""
        ruta = os.path.join(CAPAS, nombre)
        if (not re.fullmatch(r"[a-z0-9_]+(\.min)?\.geojson", nombre)
                or not os.path.exists(ruta)):
            return self._json(404, {"error": "No existe esa capa."})
        return self._archivo(ruta, "application/geo+json; charset=utf-8",
                             {"Cache-Control": "public, max-age=3600"})

    def _no_permitido(self):
        self._json(405, error_rpc(SOLICITUD_INVALIDA,
                                  "Método no permitido. Usa POST."),
                   {"Allow": "POST, GET, HEAD, OPTIONS"})

    do_DELETE = do_PUT = do_PATCH = _no_permitido

    def do_POST(self):
        try:
            if not origen_permitido(self.headers.get("Origin")):
                raise PeticionRechazada(403, "Origen no permitido.")
            respuesta = self._atender(self._leer_cuerpo())
        except PeticionRechazada as exc:
            return self._json(exc.estado, error_rpc(exc.codigo, str(exc)))
        if respuesta is None:
            return self._responder(202)
        return self._json(self._estado_http(respuesta), respuesta)

    def _leer_cuerpo(self):
        declarado = self.headers.get("Content-Length")
        if declarado is None:
            raise PeticionRechazada(411, "Falta Content-Length.")
        if not (declarado.isascii() and declarado.isdigit()):
            raise PeticionRechazada(400, "Content-Length no es válido.")
        largo = int(declarado[:20])
        if largo > MAX_CUERPO:
            self._descartar(min(largo, MAX_DESCARTE))
            raise PeticionRechazada(
                413, f"El mensaje pasa de {MAX_CUERPO // 1024} KB. "
                     "Resume el texto.")
        return self._leer(largo)

    def _leer(self, largo):
        try:
            return self.rfile.read(largo)
        except TimeoutError:
            raise PeticionRechazada(
                408, "El mensaje no llegó completo.") from None

    def _descartar(self, largo):
        # Cerrar sin leer corta al cliente antes de que vea el 413.
        while largo > 0:
            leido = len(self._leer(min(largo, MAX_CUERPO)))
            if not leido:
                return
            largo -= leido

    def _atender(self, cuerpo):
        try:
            texto = cuerpo.decode("utf-8")
        except UnicodeDecodeError:
            raise PeticionRechazada(400, "El mensaje no está en UTF-8.",
                                    JSON_INVALIDO) from None
        self._revisar_version(texto)
        servidor = ServidorMCP(remoto=True)
        try:
            return servidor.atender(texto)
        finally:
            servidor.cerrar()

    def _revisar_version(self, texto):
        version = self.headers.get("MCP-Protocol-Version")
        # initialize pasa siempre: ahí es donde se acuerda la versión.
        if version in (None, *VERSIONES_PROTOCOLO) or '"initialize"' in texto:
            return
        raise PeticionRechazada(
            400, f"Versión de protocolo no soportada: {version[:40]}. "
                 f"Soportadas: {', '.join(VERSIONES_PROTOCOLO)}.")

    @staticmethod
    def _estado_http(respuesta):
        codigo = (respuesta.get("error", {}).get("code")
                  if isinstance(respuesta, dict) else None)
        return 400 if codigo in (JSON_INVALIDO, SOLICITUD_INVALIDA) else 200

    def log_message(self, *args):
        """Sin bitácora: las consultas pueden traer datos personales."""
