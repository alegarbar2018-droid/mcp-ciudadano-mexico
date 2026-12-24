"""Reglas de evidencia compartidas por todos los scripts del catálogo.

Aquí se decide qué cuenta como sitio oficial y qué nivel de evidencia tiene
cada titular y cada correo. Ningún otro script debe repetir estas reglas.
"""
import os
import re
import sys
from urllib.parse import urlsplit

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(RAIZ, "data")
SRC = os.path.join(RAIZ, "src", "mcp_ciudadano_mexico")
sys.path.insert(0, os.path.join(RAIZ, "src"))
from mcp_ciudadano_mexico.territorio import ESTADOS, norm  # noqa: E402,F401

# Instituciones públicas cuyo sitio no termina en .gob.mx. Para agregar una,
# confirma antes en un sitio .gob.mx que el dominio es suyo.
HOSTS_OFICIALES = ("gob.mx", "ine.mx", "cndh.org.mx", "banxico.org.mx",
                   "inegi.org.mx", "conatrib.org.mx", "congresopuebla.mx",
                   "fgr.org.mx")

ESTADOS_TITULAR = {
    "verificado": "Consta en una página oficial.",
    "fuente_secundaria": "Consta en prensa, Wikipedia u otro sitio no oficial: "
                         "confirma en el sitio oficial.",
    "pendiente_confirmacion_oficial": "Titular probable, sin confirmar "
                                      "en fuente oficial vigente.",
    "pendiente_verificacion": "Sin titular cargado.",
}
ESTADOS_EMAIL = {
    "verificado": "Publicado en una página oficial, con URL y fecha.",
    "por_reverificar": "Consta en una página oficial vieja o dudosa: "
                       "confírmalo antes de escribir.",
    "publicado_sin_url": "Tomado de un sitio oficial, pero falta la página "
                         "exacta que lo muestra.",
    "pendiente_verificacion": "Sin correo cargado.",
}
USOS_EMAIL = {
    "titular": "De la persona titular o de su propia oficina o área.",
    "secretaria_particular": "De la secretaría particular del titular.",
    "atencion_ciudadana": "Atención a la ciudadanía.",
    "general": "Correo general de la institución.",
    "transparencia": "Solo solicitudes de información pública.",
    "quejas_oic": "Quejas contra personal de la institución.",
    "denuncia": "Denuncias del tema de la institución.",
    "tema_especifico": "Un programa o tema concreto, no atención general.",
    "buzon_web": "Buzón del sitio web.",
}

CORREO = re.compile(r"[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)+", re.I)
CORREO_GRATUITO = re.compile(
    r"@(gmail|hotmail|outlook|live|msn|yahoo|icloud|prodigy|proton(mail)?)\.",
    re.I)
# Su mesa directiva rota: el nombre solo sirve si se sabe cuándo termina.
CONGRESO = re.compile(r"ent-\d\d-congreso")


def host(url):
    """Dominio de una URL http(s) sin 'www.' ni puerto, o '' si no es válida.

    Una barra invertida, un carácter de control o un usuario («a@b») hacen
    que el navegador abra un dominio distinto del que se lee aquí.
    """
    if not url or re.search(r"[\s\\\x00-\x1f\x7f]", url):
        return ""
    try:
        partes = urlsplit(url)
        nombre = partes.hostname or ""
    except ValueError:
        return ""
    if "@" in partes.netloc:
        return ""
    return nombre.removeprefix("www.") if partes.scheme in ("http", "https") else ""


def dominio_oficial(nombre):
    return any(nombre == h or nombre.endswith("." + h) for h in HOSTS_OFICIALES)


def es_oficial(url):
    return dominio_oficial(host(url))


def fuente_vieja(texto, consultado):
    """El año de una URL o fecha si es anterior al de la consulta, o None.

    En «2024-2027» cuenta el primero: el otro es el fin del periodo.
    """
    anios = re.findall(r"(?<!\d)(?<!\d{4}-)20[0-4]\d(?!\d)", texto or "")
    viejo = anios and consultado and max(anios) < consultado[:4]
    return max(anios) if viejo else None


def estado_titular(titular, fuente_url, declarado=None):
    """Nivel de evidencia del nombre. Solo se respeta lo declarado a mano
    cuando baja el nivel; nunca se puede declarar 'verificado'."""
    if not titular:
        return "pendiente_verificacion"
    if declarado == "pendiente_confirmacion_oficial":
        return declarado
    return "verificado" if es_oficial(fuente_url) else "fuente_secundaria"


def estado_email(email, fuente_url, fecha, declarado=None):
    if not email:
        return "pendiente_verificacion"
    if not fuente_url:
        return "publicado_sin_url"
    if declarado == "por_reverificar" or not fecha or not es_oficial(fuente_url):
        return "por_reverificar"
    return "verificado"
