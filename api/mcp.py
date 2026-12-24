import json, os, sys
from urllib.parse import parse_qs, urlparse
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from mcp_ciudadano_mexico.server import ServidorMCP
from mcp_ciudadano_mexico.store import Almacen

# Remoto público sin auth: solo lecturas/borrador/estadísticas semilla.
# Casos persistentes quedan en el servidor local stdio (SQLite propia).
PERMITIDAS = {"buscar_responsable", "identificar_competencia", "crear_borrador", "estadisticas_publicas", "cobertura_catalogo", "catalogo_jev"}

class handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def _json(self, code, obj):
        body = b"" if code == 204 else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, MCP-Protocol-Version, Mcp-Session-Id")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_OPTIONS(self):
        self._json(204, {})
    def do_GET(self):
        # Raíz: sitio Mapa completo de México (site/index.html en el repo).
        # /mcp GET: info del servidor MCP.
        parsed = urlparse(self.path or "/")
        path = parsed.path
        query = parse_qs(parsed.query)
        vista = (query.get("vista") or [""])[0]
        if path.startswith("/prados/data/") or vista == "prados-data":
            name=os.path.basename((query.get("file") or [path])[0])
            if name.endswith((".geojson",".json")):
                try:
                    with open(os.path.join(os.path.dirname(__file__),"..","prados","output",name),"rb") as f: body=f.read()
                    self.send_response(200); self.send_header("Content-Type","application/geo+json; charset=utf-8"); self.send_header("Access-Control-Allow-Origin","*"); self.send_header("Content-Length",str(len(body))); self.send_header("Cache-Control","public, max-age=3600"); self.end_headers(); self.wfile.write(body); return
                except OSError: pass
        if vista == "prados" or path in ("/prados","/prados/","/site/prados.html"):
            try:
                with open(os.path.join(os.path.dirname(__file__),"..","site","prados.html"),"rb") as f: body=f.read()
                self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body); return
            except OSError: pass
        if "vista=sitio" in (self.path or "") or path in ("/", "/site", "/site/", "/site/index.html", "/index.html"):
            try:
                with open(os.path.join(os.path.dirname(__file__), "..", "site", "index.html"), "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            except OSError:
                pass
        self._json(200, {"name": "mcp-ciudadano-mexico", "transport": "streamable-http", "endpoint": "/mcp", "remote_tools": sorted(PERMITIDAS), "note": "Casos persistentes: usa el servidor local stdio. No envía mensajes a autoridades."})
    def do_POST(self):
        try:
            msg = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except Exception as e:
            return self._json(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(e)}})
        if msg.get("method") == "tools/call" and (msg.get("params") or {}).get("name") not in PERMITIDAS:
            return self._json(200, {"jsonrpc": "2.0", "id": msg.get("id"), "result": {"content": [{"type": "text", "text": json.dumps({"error": "Herramienta de casos disponible solo en el servidor local stdio con tu SQLite; el remoto público es de lectura/borradores/estadísticas semilla, sin datos personales."}, ensure_ascii=False)}], "isError": True}})
        resp = ServidorMCP(Almacen(":memory:")).procesar(msg)
        if resp is None:
            self.send_response(202); self.send_header("Content-Length", "0"); self.end_headers(); return
        self._json(200, resp)
    def log_message(self, *a):
        pass
