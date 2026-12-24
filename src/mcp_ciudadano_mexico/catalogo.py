"""Catálogo nacional: instituciones, 32 entidades, 2,478 municipios y alcaldías.

Aquí se cargan los datos, se ubica el lugar del que habla la persona y se
prepara lo que se muestra de cada registro, con su vigencia al día de hoy.
Los registros del catálogo se comparten: nunca se modifican.
"""

import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

from .errores import ErrorDominio
from .territorio import ALIAS_MUNICIPIO, ESTADOS, canon_estado, norm

BASE = os.path.dirname(os.path.abspath(__file__))
# Criterio propio: pasado este tiempo se pide confirmar el dato.
DIAS_DATO_RECIENTE = 180
MAX_POSIBLES = 12


@lru_cache(maxsize=None)
def leer_json(nombre):
    """Un archivo de datos del paquete. Sin él no hay respuesta honesta."""
    ruta = os.path.join(BASE, nombre)
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise ErrorDominio(
            f"No se pudo leer {nombre} ({type(e).__name__}). Reinstala el "
            "servidor o corre scripts/pipeline.py --sin-red.") from e


# ---------- lo que se muestra de un registro ----------
def hoy():
    """Fecha en el centro de México, para comparar vigencias."""
    return datetime.now(timezone(timedelta(hours=-6))).date()


def _fecha(texto):
    try:
        return date.fromisoformat(texto or "")
    except ValueError:
        return None


def nombre_institucion(nodo):
    if nodo["nivel"] == "municipal" and nodo["id"].count("-") == 1:
        prefijo = ("Alcaldía " if nodo["clave_entidad"] == "09"
                   else "Ayuntamiento de ")
        return prefijo + nodo["nombre"]
    if re.fullmatch(r"ent-\d\d", nodo["id"]):
        return f"Gobierno {de_estado(nodo['clave_entidad'])}"
    return nodo["nombre"]


def de_estado(clave):
    """'de Jalisco', 'del Estado de México', 'de la Ciudad de México'."""
    articulo = {"09": "de la", "15": "del"}.get(clave, "de")
    return f"{articulo} {ESTADOS[clave]}"


_CONGRESO = re.compile(r"ent-\d\d-congreso")


def titularidad(registro):
    """Quién es titular hoy, con qué evidencia y qué conviene confirmar."""
    titular = registro.get("titular")
    estado = registro.get("titular_estado") or "pendiente_verificacion"
    datos, avisos = {}, []
    vence = _fecha(registro.get("vigente_hasta"))
    if titular and vence and vence < hoy():
        datos["ultimo_titular_registrado"] = titular
        titular, estado = None, "periodo_vencido"
        avisos.append(f"El periodo registrado terminó el {vence}: confirma "
                      "quién ocupa hoy el cargo.")
    elif titular and estado == "pendiente_confirmacion_oficial":
        datos["titular_por_confirmar"] = titular
        titular = None
        avisos.append("Hay un nombre probable, sin confirmar en una fuente "
                      "oficial vigente.")
    elif titular and estado == "fuente_secundaria":
        avisos.append("El nombre consta en una fuente no oficial: confírmalo "
                      "en el sitio de la institución.")
    # Una mesa directiva puede durar solo unos meses.
    if titular and not vence and _CONGRESO.fullmatch(registro["id"]):
        avisos.append("No consta cuándo termina este encargo: confirma quién "
                      "preside hoy.")
    datos.update(titular=titular, titular_estado=estado)

    suplente = registro.get("en_funciones")
    if suplente:
        hasta = _fecha(suplente.get("hasta"))
        if hasta and hasta < hoy():
            avisos.append(f"La suplencia registrada terminó el {hasta}: "
                          "confirma quién despacha.")
        else:
            datos["en_funciones"] = sin_vacios(suplente)
            avisos.append(f"{suplente['nombre']} está en funciones: dirige "
                          "el escrito al cargo, no a una persona.")
    visto = _fecha(registro.get("verificado_en"))
    if titular and visto and (hoy() - visto).days > DIAS_DATO_RECIENTE:
        avisos.append(f"Dato consultado el {visto}: confirma que siga "
                      "vigente.")
    if avisos:
        datos["avisos"] = avisos
    return datos


def sin_vacios(datos):
    return {k: v for k, v in datos.items() if v not in (None, "", [], {})}


_SIN_CONTACTO = {"email": None, "telefono": None, "sitio": None,
                 "formulario": None, "email_estado": "pendiente_verificacion"}
# Correos que no sirven para una petición general.
USOS_RESTRINGIDOS = {
    "transparencia": "solicitudes de información",
    "quejas_oic": "quejas contra personas servidoras públicas",
    "denuncia": "denuncias", "tema_especifico": "un tema específico"}

AVISO_CORREO_SIN_USO = ("No consta para qué sirve este correo: confírmalo "
                        "antes de escribir.")


def contacto_visible(contacto):
    """Los canales de una institución, con el uso real del correo."""
    contacto = contacto or {}
    visible = {**_SIN_CONTACTO,
               **{k: v for k, v in sin_vacios(contacto).items()
                  if k not in ("cuenta_estado", "estado", "nota")}}
    uso = contacto.get("email_uso")
    if contacto.get("email") and uso in USOS_RESTRINGIDOS:
        visible["aviso_correo"] = ("Este correo es solo para "
                                   f"{USOS_RESTRINGIDOS[uso]}.")
    elif contacto.get("email") and not uso:
        visible["aviso_correo"] = AVISO_CORREO_SIN_USO
    return visible


def ficha(nodo):
    """Registro listo para responder: institución, titular, canal y fuente."""
    return {
        "id": nodo["id"], "nombre": nombre_institucion(nodo),
        **titularidad(nodo),
        **sin_vacios({k: nodo.get(k) for k in (
            "rol", "nivel", "poder", "territorio", "cabecera")}),
        "contacto": contacto_visible(nodo.get("contacto")),
        **sin_vacios({k: nodo.get(k) for k in (
            "fuente", "fuente_url", "verificado_en", "nota")}),
    }


def ficha_breve(nodo):
    """Lo mínimo para mostrar a quién ocupa un poder y dónde confirmarlo."""
    if not nodo:
        return None
    datos = titularidad(nodo)
    datos.pop("avisos", None)
    contacto = nodo.get("contacto") or {}
    return {"id": nodo["id"], "nombre": nombre_institucion(nodo), **datos,
            "contacto": sin_vacios({"sitio": contacto.get("sitio")
                                    or nodo.get("fuente_url")})}


# ---------- catálogo ----------
_PREFIJO_MUNICIPIO = re.compile(
    r"^(?:(?:la )?(?:alcaldia|delegacion)(?: de)?|(?:el )?municipio de|"
    r"(?:el )?ayuntamiento de) ")
_LUGAR_EN_TEXTO = re.compile(
    r"\b(?:en|alcaldia|municipio de|ayuntamiento de|alcaldia de) (?=(\w.*))")
_ANTES_DEL_ESTADO = {"de", "del", "en"}
# Palabras comunes que también son nombre de municipio.
_AMBIGUOS_EN_TEXTO = {"centro", "progreso", "la paz", "reforma", "general"}


def _estado_al_inicio(partes):
    """Clave del estado con que empiezan esas palabras, o None.

    Sin abreviaturas cortas: «son», «sin» y «ver» también son palabras.
    """
    if partes and partes[0] in _ANTES_DEL_ESTADO:
        partes = partes[1:]
    dichos = (" ".join(partes[:n]) for n in range(len(partes), 0, -1))
    return next((clave for dicho in dichos if len(dicho) > 3
                 for clave in [canon_estado(dicho)] if clave), None)


def _ordenados(municipios):
    return sorted(municipios,
                  key=lambda m: (-(m.get("poblacion") or 0), m["cvegeo"]))


class CatalogoNacional:
    def __init__(self):
        self.doc = leer_json("catalogo_nacional.json")
        self.municipios = self.doc["municipios"]
        self.colonias = self.doc["colonias"]
        self.nodos = self.doc["nodos_federales_estatales"]
        self.entidades = self.doc["entidades"]
        self._por_id = {n["id"]: n for n in (
            *self.nodos, *self.municipios, *self.colonias)}
        self.indice_busqueda = None  # lo llena responsables.py una vez
        self._por_nombre = {}
        for m in self.municipios:
            self._por_nombre.setdefault(norm(m["nombre"]), []).append(m)

    def nodo(self, nodo_id):
        return self._por_id.get(nodo_id)

    def gobierno_estatal(self, clave):
        return self.nodo(f"ent-{clave}")

    def congreso_estatal(self, clave):
        return self.nodo(f"ent-{clave}-congreso")

    def judicial_estatal(self, clave):
        return self.nodo(f"ent-{clave}-judicial")

    def cobertura(self, estado=None, nivel=None):
        """Cuánto hay cargado y cuánto falta, en total o por entidad."""
        cob = dict(self.doc["cobertura"])
        if estado:
            clave = canon_estado(estado)
            por_estado = cob.pop("municipios_por_estado")
            cob["estado_consultado"] = {
                nombre: datos for nombre, datos in por_estado.items()
                if clave and datos.get("clave") == clave}
            if not clave:
                cob["aviso"] = (f"No reconozco el estado «{estado}». Escribe "
                                "su nombre completo, por ejemplo Jalisco.")
        if nivel:
            cob["nivel_consultado"] = {nivel: cob["por_nivel"].get(nivel)}
        cob["nota"] = (
            "«verificado» consta en una página oficial; «fuente_secundaria» "
            "consta en prensa u otro sitio y hay que confirmarlo; lo demás "
            "está pendiente. Nada se inventa.")
        return cob

    # ---------- ubicación ----------
    def municipios_llamados(self, nombre):
        """Municipios con ese nombre, alias o clave INEGI, en todo el país."""
        q = _PREFIJO_MUNICIPIO.sub("", norm(nombre))
        q = re.sub(r"^cd ", "ciudad ", q)
        clave = re.fullmatch(r"(?:mun )?(\d{5})", q)
        if clave:
            nodo = self.nodo(f"mun-{clave[1]}")
            return [nodo] if nodo else []
        hallados = list(self._por_nombre.get(q, []))
        entidad, oficial = ALIAS_MUNICIPIO.get(q, (None, None))
        return hallados + [
            m for m in self._por_nombre.get(norm(oficial), [])
            if m["clave_entidad"] == entidad and m not in hallados]

    def _parecidos(self, nombre, clave=None):
        buscadas = set(_PREFIJO_MUNICIPIO.sub("", norm(nombre)).split())
        return [m for m in self.municipios
                if buscadas and buscadas <= set(norm(m["nombre"]).split())
                and clave in (None, m["clave_entidad"])]

    def _elegir_municipio(self, nombre, clave, estado_dudoso, avisos):
        """(municipio o None, opciones). Ante la duda no elige."""
        iguales = self.municipios_llamados(nombre)
        opciones = [m for m in iguales if clave in (None, m["clave_entidad"])]
        if len(opciones) == 1 and not estado_dudoso:
            if not clave:
                avisos.append(f"Entendí {opciones[0]['territorio']}. Si no es "
                              "ahí, dime el estado.")
            return opciones[0], []
        if opciones:
            avisos.append(f"Hay más de un lugar posible para «{nombre}»: "
                          "confirma cuál es antes de escribir a alguien.")
            return None, opciones
        parecidos = self._parecidos(nombre, clave)
        if clave and len(parecidos) == 1:
            avisos.append(f"Entendí {parecidos[0]['territorio']}. Confirma "
                          "que sea ese municipio.")
            return parecidos[0], []
        lugar = f" en {ESTADOS[clave]}" if clave else ""
        avisos.append(f"No encontré el municipio «{nombre}»{lugar}. Revisa "
                      "el nombre o el estado.")
        return None, parecidos or iguales

    def _colonia_piloto(self, colonia, codigo_postal):
        """(colonia, segura). Solo hay colonias de Nezahualcóyotl."""
        q, cp = norm(colonia), norm(codigo_postal)
        por_nombre = [c for c in self.colonias if q and norm(c["nombre"]) == q]
        por_cp = [c for c in self.colonias if cp and c["codigo_postal"] == cp]
        ambas = [c for c in por_nombre if c in por_cp]
        if ambas or por_cp:
            return (ambas or [por_cp[0]])[0], True
        return (por_nombre[0] if por_nombre else None), False

    def _nombrados(self, texto):
        """Por cada «en ...»: [(nombre, municipios, palabras que siguen)].

        Del nombre más largo al más corto.
        """
        for lugar in _LUGAR_EN_TEXTO.finditer(norm(texto)):
            partes = lugar[1].split()
            nombres = [(" ".join(partes[:n]), partes[n:n + 6])
                       for n in range(min(6, len(partes)), 0, -1)]
            yield [(nombre, self.municipios_llamados(nombre), siguen)
                   for nombre, siguen in nombres]

    def municipios_en_texto(self, texto, clave=None):
        """Municipios que la descripción menciona. Solo para preguntar."""
        hallados = []
        for opciones in self._nombrados(texto):
            for nombre, municipios, _ in opciones:
                iguales = [m for m in municipios
                           if nombre not in _AMBIGUOS_EN_TEXTO
                           and clave in (None, m["clave_entidad"])]
                if iguales:
                    hallados += [m for m in iguales if m not in hallados]
                    break
        return hallados

    def _municipios_con_estado(self, texto):
        """Municipios escritos junto a su estado: «en Ecatepec, Edomex».

        Nombrar los dos es claro; un municipio solo puede ser una calle.
        """
        hallados = []
        for opciones in self._nombrados(texto):
            for _, municipios, siguen in opciones:
                clave = municipios and _estado_al_inicio(siguen)
                iguales = [m for m in municipios
                           if m["clave_entidad"] == clave]
                if iguales:
                    hallados += [m for m in iguales if m not in hallados]
                    break
        return hallados

    def _otro_lugar_en_texto(self, texto, clave, mun):
        """Municipios que la descripción nombra fuera del lugar indicado."""
        if not clave:
            return []
        dichos = self._municipios_con_estado(texto)
        coincide = (mun in dichos if mun else
                    clave in {m["clave_entidad"] for m in dichos})
        return [] if coincide else dichos

    def ubicar(self, estado=None, municipio=None, colonia=None,
               codigo_postal=None, texto=None):
        """Lugar del problema por clave INEGI, sin suponer lo que no consta.

        {clave, municipio, colonia, avisos, contradice, dudoso,
        municipios_posibles}
        contradice: los datos señalan dos lugares; no se elige ninguno.
        dudoso: el texto nombra otro lugar. Puede ser donde trabaja, así que
        se conserva el que la persona indicó y se le pide confirmarlo.
        """
        avisos, posibles, mun = [], [], None
        nombre, _, resto = str(municipio or "").partition(",")
        clave, otra = canon_estado(estado), canon_estado(resto)
        if norm(resto) == "mexico" and otra not in {
                m["clave_entidad"] for m in self.municipios_llamados(nombre)}:
            otra = None  # «Zapopan, México»: aquí es el país
        clave = clave or otra
        estado_dudoso = bool(norm(estado)) and not clave
        if estado_dudoso:
            avisos.append(f"No reconozco el estado «{estado}». Escribe su "
                          "nombre completo.")
        if norm(nombre):
            mun, posibles = self._elegir_municipio(
                nombre.strip(), clave, estado_dudoso, avisos)
        col, segura = self._colonia_piloto(colonia, codigo_postal)
        if col:
            neza = self.nodo(col["municipio_id"])
            otro_lugar = (mun is not neza if mun else
                          clave not in (None, neza["clave_entidad"]))
            if otro_lugar:
                if segura:
                    dicho = mun["territorio"] if mun else ESTADOS[clave]
                    avisos.append(
                        f"El código postal {codigo_postal} es de "
                        f"{neza['territorio']}, no de {dicho}: "
                        "confirma el lugar.")
                    if not mun:
                        posibles = posibles or [neza]
                col = None
            elif not mun:
                if segura and not norm(nombre) and not estado_dudoso:
                    mun = neza
                else:
                    posibles, col = posibles or [neza], None
        elif norm(codigo_postal) and not mun:
            avisos.append("Todavía no puedo ubicar ese código postal: dime "
                          "municipio o alcaldía y estado.")
        if not mun and not posibles:
            posibles = self.municipios_en_texto(texto, clave)
        if mun:
            clave = mun["clave_entidad"]
        contradice = bool(clave and not mun and posibles and clave not in {
            m["clave_entidad"] for m in posibles})
        otros = []
        if clave and otra and otra != clave:
            avisos.append(f"Diste dos estados: {ESTADOS[clave]} y "
                          f"{ESTADOS[otra]}. Confirma cuál es.")
            llamados = self.municipios_llamados(nombre)
            posibles = [m for m in llamados
                        if m["clave_entidad"] in (clave, otra)] or llamados
            contradice, mun, col = True, None, None
            if {m["clave_entidad"] for m in posibles} != {clave}:
                clave = None  # ni el estado es seguro
        else:
            otros = self._otro_lugar_en_texto(texto, clave, mun)
        if otros:
            indicado = mun["territorio"] if mun else ESTADOS[clave]
            avisos.insert(0, f"Indicaste {indicado}, pero mencionas "
                          f"{otros[0]['territorio']}. Confirma dónde está el "
                          f"problema: por ahora uso {indicado}.")
            posibles = [mun] if mun else posibles
            posibles = posibles + [m for m in otros if m not in posibles]
        return {"clave": clave, "municipio": mun, "colonia": col,
                "avisos": avisos, "contradice": contradice,
                "dudoso": bool(otros),
                "municipios_posibles": [
                    sin_vacios({"id": m["id"], "municipio": m["nombre"],
                                "estado": m["estado"], "cvegeo": m["cvegeo"],
                                "cabecera": m.get("cabecera")})
                    for m in _ordenados(posibles)[:MAX_POSIBLES]]}


@lru_cache(maxsize=None)
def catalogo_compartido():
    """Un solo catálogo por proceso: leerlo en cada petición es lento."""
    return CatalogoNacional()


# ---------- ruta de seguimiento ----------
REGLAS_SEGUIMIENTO = [
    "Un solo mensaje claro: hecho, lugar general, petición, folio y plazo.",
    "Tono firme y respetuoso, sin insultos, amenazas ni envíos masivos.",
    "Solo canales institucionales; nunca cuentas personales.",
    "Sin datos personales tuyos en público.",
    "Si no responden en el plazo, escala con el mismo folio.",
    "Un acuse automático no cuenta como respuesta.",
]


def ruta_presion(directo, coadyuvante, control, tema=None):
    """A quién acudir y en qué orden, con cuentas públicas verificadas."""
    cuentas = [
        {"institucion": n["nombre"], "cuenta_publica_institucional": cuenta,
         "verificada_en": n.get("verificado_en")}
        for n in (directo, coadyuvante, control) if isinstance(n, dict)
        for cuenta in [(n.get("contacto") or {}).get(
            "cuenta_publica_institucional")] if cuenta]
    return {
        "directo": directo, "coadyuvante": coadyuvante,
        "control_escalamiento": control,
        "etiquetas_institucionales_verificadas": cuentas,
        "etiquetas_estado": "verificadas" if cuentas else (
            "pendiente_verificacion: no etiquetes cuentas personales ni "
            "adivines usuarios"),
        "reglas": REGLAS_SEGUIMIENTO, "tema": tema}
