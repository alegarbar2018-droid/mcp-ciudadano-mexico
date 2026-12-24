#!/usr/bin/env python3
"""Recorre todas las subpáginas de un sitio oficial y hace su inventario.

    python3 scripts/recorrer_sitio.py https://www.neza.gob.mx/ --carpeta CARPETA

Sigue los enlaces de un dominio .gob.mx, una visita a la vez y con pausa, y
apunta cada página y cada documento: dirección, título, desde dónde se llega y
de qué parece tratar. Con --leer además baja los documentos que casan con esas
palabras y saca su texto (necesita pdftotext).

Es respetuoso: obedece robots.txt, no usa cookies ni entra a formularios, y si
el sitio pide ir más despacio o pone una comprobación contra robots, espera y,
si sigue, se detiene y lo dice. No intenta saltársela. Todo queda guardado: al
repetir la misma orden continúa donde se quedó.

Lo que encuentra es una pista. Una persona, o el asistente, abre el documento
antes de usarlo. Ver docs/investigar-un-sitio.md.
"""

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from urllib.parse import quote, unquote, urldefrag, urljoin, urlsplit, urlunsplit

AGENTE = "recorrer-sitio/1.0 (consulta de informacion publica)"
DOCUMENTOS = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".ods",
              ".odt", ".ppt", ".pptx", ".zip", ".rar", ".json", ".xml")
_NO_SIRVE = re.compile(
    r"\.(?:jpe?g|png|gif|svg|webp|ico|css|js|woff2?|ttf|eot|mp[34]|avi|mov|"
    r"webm|map|exe|apk)$", re.I)
# Calendarios, sesiones y órdenes de columnas: enlaces que no se acaban.
_TRAMPA = re.compile(r"(?:^|[?&])(?:PHPSESSID|sid|C=[NMSD];O=|replytocom|"
                     r"month|mes|date|fecha|share|print)=?", re.I)
_FRENA = {409, 429, 503}
_ESPERAS = (60, 120, 240, 300)  # y a la quinta seguida se detiene
INTENTOS = 3  # por página, en vueltas distintas
MAX_BYTES = 40 * 1024 * 1024
# De qué parece tratar, por su nombre y su dirección.
ASUNTOS = (
    ("directorio", r"directori|organigrama|quien es quien|titulares|"
                   r"directores|servidores publicos"),
    ("cabildo", r"cabildo|regidor|sindic|acta de|actas"),
    ("gaceta", r"gaceta|periodico oficial"),
    ("normas", r"reglamento|bando|manual|lineamiento|codigo|decalogo|"
               r"regulacion|ley |acuerdo"),
    ("dinero", r"presupuesto|egresos|cuenta publica|ley de ingresos|srft|"
               r"sevac|conac|titulo v|deuda|nomina|sueldo|tabulador"),
    ("obra", r"\bobras?\b|licitacion|contrato|faismun|fais\b|fism|fortamun|"
             r"adjudicacion|proveedor"),
    ("metas", r"\bpae\b|evaluacion|indicador|\bmir\b|plan de desarrollo|"
              r"planeacion|informe de gobierno|\bpbrm?\b|metas"),
    ("participar", r"contraloria social|cocicovi|consejo|convocatoria|"
                   r"participacion|consulta|audiencia|presupuesto particip"),
    ("tramites", r"tramite|servicio|requisito|cedula|ventanilla|licencia"),
    ("quejas", r"queja|denuncia|buzon|atencion ciudadana|sugerencia"),
    ("riesgos", r"atlas|proteccion civil|riesgo|inundaci"),
)


def norm(texto):
    plano = unicodedata.normalize("NFD", unquote(texto or "")).lower()
    plano = "".join(c for c in plano if unicodedata.category(c) != "Mn")
    return re.sub(r"[\s_\-+/.]+", " ", plano)


def asuntos(*textos):
    todo = norm(" ".join(t for t in textos if t))
    return [nombre for nombre, patron in ASUNTOS if re.search(patron, todo)]


def limpiar(base, enlace):
    """La dirección completa y siempre escrita igual, o None."""
    try:
        completa = urldefrag(urljoin(base, html.unescape(enlace).strip()))[0]
        p = urlsplit(completa)
        if p.scheme not in ("http", "https") or not p.hostname:
            return None
        ruta = re.sub(r"/{2,}", "/", quote(unquote(p.path), safe="/%:@!$&'()*+,;=~"))
        return urlunsplit(("https", p.hostname.lower(), ruta or "/",
                           p.query, ""))
    except ValueError:
        return None


def es_documento(url):
    return urlsplit(url).path.lower().endswith(DOCUMENTOS)


class _Lector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.titulo, self.texto, self.enlaces = "", [], []
        self._salta, self._en, self._abierto = 0, None, None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("script", "style"):
            self._salta += 1
        elif tag == "title":
            self._en = "title"
        elif tag == "a" and d.get("href"):
            self._abierto = [d["href"], ""]
            self.enlaces.append(self._abierto)
        elif tag in ("iframe", "frame", "embed") and d.get("src"):
            self.enlaces.append([d["src"], d.get("title") or ""])
        elif tag == "object" and d.get("data"):
            self.enlaces.append([d["data"], ""])

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._salta = max(0, self._salta - 1)
        elif tag == "title":
            self._en = None
        elif tag == "a":
            self._abierto = None

    def handle_data(self, datos):
        if self._salta or not datos.strip():
            return
        if self._en == "title":
            self.titulo += datos.strip()
            return
        self.texto.append(datos.strip())
        if self._abierto:
            self._abierto[1] = f"{self._abierto[1]} {datos.strip()}".strip()


def leer_html(crudo, tipo=""):
    juego = re.search(r"charset=[\"']?([\w-]+)", tipo + crudo[:3000].decode(
        "latin-1"), re.I)
    for codigo in ("utf-8", juego and juego.group(1), "latin-1"):
        try:
            texto = crudo.decode(codigo)
            break
        except (LookupError, UnicodeDecodeError, TypeError):
            continue
    lector = _Lector()
    lector.feed(texto)
    return lector


class Freno(Exception):
    """El sitio pidió parar."""


class Recorrido:
    def __init__(self, inicio, carpeta, pausa=4.0, tambien=(), abrir=None,
                 dormir=time.sleep):
        self.inicio = limpiar(inicio, "")
        dominio = urlsplit(self.inicio or "").hostname or ""
        self.dominios = {dominio, *tambien}
        for d in self.dominios:
            if not d.endswith(".gob.mx") and d not in tambien:
                raise ValueError(f"No es un dominio .gob.mx: {d or inicio}")
        self.carpeta, self.pausa, self.dormir = carpeta, pausa, dormir
        self.abrir = abrir or self._abrir
        self.robots, self.ultimo, self.frenos = {}, 0.0, 0
        self.ruta = os.path.join(carpeta, "inventario.json")
        self.estado = {"inicio": self.inicio, "por_ver": [self.inicio],
                       "paginas": {}, "documentos": {}, "fuera": {},
                       "fallas": {}, "robots_no": [], "intentos": {}}
        if os.path.exists(self.ruta):
            with open(self.ruta, encoding="utf-8") as f:
                self.estado = json.load(f)
        os.makedirs(os.path.join(carpeta, "texto"), exist_ok=True)

    # ---------- red ----------
    def _abrir(self, url):
        pedido = urllib.request.Request(url, headers={
            "User-Agent": AGENTE, "Accept-Language": "es-MX,es"})
        try:
            with urllib.request.urlopen(pedido, timeout=40) as r:
                return (r.status, r.headers.get("Content-Type", ""),
                        r.read(MAX_BYTES), r.geturl())
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", ""), b"", url

    def pedir(self, url):
        """(código, tipo, contenido, dirección final), con pausa."""
        falta = self.pausa - (time.monotonic() - self.ultimo)
        if falta > 0 and self.ultimo:
            self.dormir(falta)
        respuesta = self.abrir(url)
        self.ultimo = time.monotonic()
        if respuesta[0] not in _FRENA:
            self.frenos = 0
            return respuesta
        # Pidió ir más despacio: se espera y se sigue a menor velocidad.
        if self.frenos >= len(_ESPERAS):
            raise Freno(f"El sitio pidió parar ({respuesta[0]}) en {url}")
        espera = _ESPERAS[self.frenos]
        self.frenos += 1
        self.pausa = min(self.pausa * 1.3, 30)
        print(f"{respuesta[0]} en {url}: espero {espera} s y sigo cada "
              f"{self.pausa:.0f} s", file=sys.stderr)
        self.dormir(espera)
        return respuesta

    def permitido(self, url):
        dominio = urlsplit(url).hostname
        if dominio not in self.robots:
            lector = urllib.robotparser.RobotFileParser()
            codigo, _, crudo, _ = self.pedir(f"https://{dominio}/robots.txt")
            lector.parse(crudo.decode("utf-8", "replace").splitlines()
                         if codigo == 200 else [])
            self.robots[dominio] = lector
        return self.robots[dominio].can_fetch(AGENTE, url)

    # ---------- recorrido ----------
    def _es_de_aqui(self, url):
        dominio = urlsplit(url).hostname
        return dominio in self.dominios or f"www.{dominio}" in self.dominios \
            or dominio.removeprefix("www.") in self.dominios

    def _misma_casa(self, url):
        """neza.gob.mx y www.neza.gob.mx son el mismo sitio."""
        dominio = urlsplit(url).hostname
        for d in self.dominios:
            if d.removeprefix("www.") == dominio.removeprefix("www."):
                return url.replace(f"//{dominio}", f"//{d}", 1)
        return url

    def apuntar(self, desde, enlaces):
        e = self.estado
        for enlace, dicho in enlaces:
            url = limpiar(desde, enlace)
            if not url or _NO_SIRVE.search(urlsplit(url).path):
                continue
            if not self._es_de_aqui(url):
                e["fuera"].setdefault(url, desde)
                continue
            url = self._misma_casa(url)
            if es_documento(url):
                nombre = unquote(url.rsplit("/", 1)[-1])
                e["documentos"].setdefault(url, {
                    "nombre": nombre, "dicho": dicho[:200], "desde": desde,
                    "asuntos": asuntos(urlsplit(url).path, dicho)})
            elif (url not in e["paginas"] and url not in e["fallas"]
                  and url not in e["por_ver"] and url not in e["robots_no"]
                  and not _TRAMPA.search(urlsplit(url).query)
                  and len(urlsplit(url).path.split("/")) < 14):
                e["por_ver"].append(url)

    def paso(self):
        """Abre la siguiente página. False si ya no hay."""
        e = self.estado
        if not e["por_ver"]:
            return False
        url = e["por_ver"][0]
        if not self.permitido(url):
            e["robots_no"].append(e["por_ver"].pop(0))
            return True
        try:
            codigo, tipo, crudo, final = self.pedir(url)
        except (OSError, urllib.error.URLError) as error:
            codigo, tipo, crudo, final = 0, str(error)[:200], b"", url
        e["por_ver"].pop(0)
        if codigo in _FRENA:
            # Se deja para el final; quizá solo esa página no abre.
            veces = e.setdefault("intentos", {}).get(url, 0) + 1
            e["intentos"][url] = veces
            if veces < INTENTOS or not e["paginas"]:
                e["por_ver"].append(url)
                return True
        if codigo != 200:
            e["fallas"][url] = codigo or tipo
            return True
        final = limpiar(final, "") or url
        if not self._es_de_aqui(final):
            e["fuera"].setdefault(final, url)
            return True
        if "html" not in tipo.lower():
            e["documentos"].setdefault(url, {
                "nombre": unquote(url.rsplit("/", 1)[-1]), "dicho": "",
                "desde": url, "tipo": tipo, "asuntos": asuntos(url)})
            return True
        lector = leer_html(crudo, tipo)
        texto = "\n".join(lector.texto)
        clave = hashlib.sha1(url.encode()).hexdigest()[:12]
        with open(os.path.join(self.carpeta, "texto", f"{clave}.txt"), "w",
                  encoding="utf-8") as f:
            f.write(f"{url}\n{lector.titulo}\n\n{texto}")
        e["paginas"][url] = {
            "titulo": lector.titulo[:200], "texto": f"texto/{clave}.txt",
            "palabras": len(texto.split()),
            "asuntos": asuntos(urlsplit(url).path, lector.titulo)}
        self.apuntar(final, lector.enlaces)
        return True

    def guardar(self):
        temporal = f"{self.ruta}.nuevo"
        with open(temporal, "w", encoding="utf-8") as f:
            json.dump(self.estado, f, ensure_ascii=False, indent=1)
        os.replace(temporal, self.ruta)

    def recorrer(self, maximo, minutos):
        fin = time.monotonic() + minutos * 60
        vistas = 0
        try:
            while vistas < maximo and time.monotonic() < fin and self.paso():
                vistas += 1
                self.guardar()
        finally:
            self.guardar()
        return not self.estado["por_ver"]

    def leer(self, patron, maximo):
        """Baja los documentos que casan y saca su texto."""
        busca, hechos = re.compile(patron, re.I), 0
        for url, d in self.estado["documentos"].items():
            if hechos >= maximo:
                break
            if d.get("texto") or d.get("falla") or not busca.search(
                    norm(f"{url} {d['dicho']}")):
                continue
            if not self.permitido(url):
                d["falla"] = "robots.txt"
                continue
            hechos += 1
            try:
                codigo, _, crudo, _ = self.pedir(url)
            except (OSError, urllib.error.URLError) as error:
                codigo, crudo = str(error)[:200], b""
            if codigo in _FRENA:
                continue  # queda pendiente para otra vez
            if codigo != 200 or not crudo:
                d["falla"] = codigo
                continue
            self._sacar_texto(url, d, crudo)
            self.guardar()
        self.guardar()
        return hechos

    def _sacar_texto(self, url, d, crudo):
        d["bytes"] = len(crudo)
        clave = hashlib.sha1(url.encode()).hexdigest()[:12]
        fin = os.path.splitext(urlsplit(url).path)[1].lower() or ".bin"
        carpeta = os.path.join(self.carpeta, "documentos")
        os.makedirs(carpeta, exist_ok=True)
        archivo = os.path.join(carpeta, clave + fin)
        with open(archivo, "wb") as f:
            f.write(crudo)
        d["archivo"] = f"documentos/{clave}{fin}"
        if not crudo.startswith(b"%PDF"):
            return
        salida = os.path.join(self.carpeta, "texto", f"{clave}.txt")
        try:
            subprocess.run(["pdftotext", "-layout", archivo, salida],
                           check=True, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as error:
            d["falla"] = f"sin texto: {type(error).__name__}"
            return
        with open(salida, encoding="utf-8", errors="replace") as f:
            d["palabras"] = len(f.read().split())
        d["texto"] = f"texto/{clave}.txt"
        if d["palabras"] < 20:
            d["es_imagen"] = True  # escaneado: hay que mirarlo


def resumen(estado):
    lineas = [f"{len(estado['paginas'])} páginas vistas, "
              f"{len(estado['por_ver'])} por ver, "
              f"{len(estado['documentos'])} documentos, "
              f"{len(estado['fallas'])} no abrieron, "
              f"{len(estado['robots_no'])} vedadas por robots.txt."]
    cuenta = {}
    for d in estado["documentos"].values():
        for a in d["asuntos"] or ["sin clasificar"]:
            cuenta[a] = cuenta.get(a, 0) + 1
    lineas += [f"  {n:5} {a}" for a, n in sorted(
        cuenta.items(), key=lambda x: -x[1])]
    return "\n".join(lineas)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("inicio", help="dirección del sitio oficial")
    p.add_argument("--carpeta", required=True)
    p.add_argument("--pausa", type=float, default=4.0,
                   help="segundos entre visitas (mínimo 2)")
    p.add_argument("--maximo", type=int, default=500, help="páginas por vez")
    p.add_argument("--minutos", type=float, default=30)
    p.add_argument("--tambien", action="append", default=[],
                   help="otro dominio que sí sea de la institución")
    p.add_argument("--leer", metavar="PALABRAS",
                   help="baja los documentos que casan (expresión regular)")
    a = p.parse_args()
    try:
        r = Recorrido(a.inicio, a.carpeta, max(2.0, a.pausa), a.tambien)
    except ValueError as error:
        sys.exit(str(error))
    try:
        if a.leer:
            print(f"{r.leer(a.leer, a.maximo)} documentos bajados.")
        else:
            completo = r.recorrer(a.maximo, a.minutos)
            print("Recorrido completo." if completo else
                  "Quedan páginas: repite la orden para continuar.")
    except Freno as freno:
        r.guardar()
        print(f"{freno}. Quedó guardado: inténtalo más tarde, no de "
              "inmediato.")
        print(resumen(r.estado))
        sys.exit(2)
    print(resumen(r.estado))


if __name__ == "__main__":
    main()
