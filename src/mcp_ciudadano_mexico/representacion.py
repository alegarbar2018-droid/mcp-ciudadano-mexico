"""Quién representa al lugar del que se habla y para qué pedirle ayuda.

El distrito sale de la tabla oficial del INE (sección -> municipio ->
distritos), nunca de una suposición: si un municipio tiene varios distritos se
devuelven todas las opciones y se dice cómo precisar. Importa el lugar del
problema, que puede no ser donde vive o vota la persona.
"""

import json
import os
import re
from functools import lru_cache

from .territorio import ESTADOS

BASE = os.path.dirname(os.path.abspath(__file__))
PADRON = os.path.join(BASE, "representantes.json")
DISTRITOS = os.path.join(BASE, "distritos_ine.json")

AYUDA = {
    "cabildo": {
        "pueden": ["Votar el presupuesto y las obras del municipio",
                   "Llevar tu petición o proyecto a sesión de cabildo",
                   "Pedir cuentas a las direcciones del ayuntamiento"]},
    "diputacion_local": {
        "pueden": ["Gestionar tu petición ante el gobierno del estado o el municipio",
                   "Proponer un exhorto a la autoridad que no responde",
                   "Impulsar recursos en el presupuesto estatal y cambios a leyes locales"]},
    "diputacion_federal": {
        "pueden": ["Gestionar tu petición ante dependencias federales",
                   "Proponer un exhorto a la autoridad que no responde",
                   "Impulsar proyectos cuando la Cámara discute el presupuesto federal"]},
    "senadurias": {
        "pueden": ["Proponer un exhorto a autoridades federales o locales",
                   "Impulsar cambios a leyes federales",
                   "Dar visibilidad a un problema de todo el estado"]},
}
NOTA = ("Quien te representa puede gestionar, exhortar, presupuestar y "
        "legislar, pero no ejecuta obras ni da órdenes a la autoridad, y un "
        "exhorto no obliga. Reporta primero a la autoridad responsable y "
        "lleva ese folio cuando pidas ayuda.")


@lru_cache(maxsize=None)
def _leer(ruta):
    """El archivo o None si aún no se ha cargado. Un JSON roto sí es error."""
    if not os.path.exists(ruta):
        return None
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def _numero(valor):
    """Número de distrito o sección escrito como '05', 5 o 'Distrito 5'."""
    digitos = "".join(c for c in str(valor or "") if c.isdigit())
    return int(digitos) if digitos else None


def _distritos(tabla, cvegeo, seccion, clave):
    """(distritos posibles, de dónde salieron, avisos)."""
    if not tabla:
        return {}, None, []
    municipio = tabla["municipios"].get(cvegeo) if cvegeo else None
    avisos = []
    if seccion and clave:
        fila = tabla["secciones"].get(clave, {}).get(str(seccion))
        if not fila:
            avisos.append(f"La sección {seccion} no aparece en esa entidad; revísala.")
        elif cvegeo and fila[2] != cvegeo:
            avisos.append("La sección es de otro municipio que el del problema; "
                          "se usa el lugar del problema.")
        else:
            return {"federal": [fila[0]], "local": [fila[1]] if fila[1] else []}, "sección electoral", avisos
    return municipio or {}, "municipio" if municipio else None, avisos


def _opciones(padron, lista, clave, numeros):
    """Una opción por distrito. Sin nombre también sirve: el escrito se
    dirige a la oficina de ese distrito."""
    por_distrito = {p["distrito"]: p for p in padron.get(lista, [])
                    if p["clave_entidad"] == clave and p.get("distrito")}
    prefijo = "dip" if lista == "diputaciones_federales" else "loc"
    return [breve(por_distrito[n]) if n in por_distrito else
            {"id": f"{prefijo}-{clave}-{n}", "distrito": n, "nombre": None,
             "estado_dato": "pendiente_verificacion"}
            for n in numeros]


def breve(persona):
    return {k: persona[k] for k in (
        "id", "nombre", "distrito", "principio", "email", "telefono",
        "fuente_url", "verificado_en", "nota") if persona.get(k)}


def _por_distrito(padron, lista, clave, numeros, origen, ayuda):
    salida = {"estado": "pendiente", "opciones": [], **ayuda}
    if not numeros:
        salida["como_precisar"] = ("Falta el distrito del lugar. Consulta el mapa del INE "
                                   "(https://cartografia.ine.mx/sige8) o dime el distrito.")
        return salida
    salida["opciones"] = _opciones(padron, lista, clave, numeros)
    salida["segun"] = origen
    if len(numeros) == 1:
        salida["estado"] = "identificada" if salida["opciones"][0].get("nombre") else "distrito_sin_nombre"
    else:
        salida["estado"] = "varias_posibles"
        salida["como_precisar"] = (
            f"El municipio tiene {len(numeros)} distritos. Di la sección electoral del lugar "
            "del problema; si es donde vives, viene en tu credencial. No la publiques.")
    return salida


def representantes(clave_entidad=None, cvegeo=None, seccion=None,
                   distrito_federal=None, distrito_local=None, rutas=(PADRON, DISTRITOS)):
    """Representantes del lugar, de lo más cercano a lo más general."""
    if not clave_entidad:
        return {"estado": "falta_ubicacion", "nota": NOTA,
                "como_precisar": "Dime al menos el estado; con municipio y sección es más exacto."}
    padron = _leer(rutas[0]) or {}
    numeros, origen, avisos = _distritos(_leer(rutas[1]), cvegeo, _numero(seccion), clave_entidad)
    fed, loc = _numero(distrito_federal), _numero(distrito_local)
    senadurias = [p for p in padron.get("senadurias", [])
                  if p["clave_entidad"] == clave_entidad and p["principio"] != "proporcional"]
    return {
        "cabildo": {"quienes": "Regidurías y sindicatura del ayuntamiento"
                    if clave_entidad != "09" else "Concejalías de la alcaldía", **AYUDA["cabildo"]},
        "diputacion_local": _por_distrito(
            padron, "diputaciones_locales", clave_entidad,
            [loc] if loc else numeros.get("local"),
            "distrito indicado" if loc else origen, AYUDA["diputacion_local"]),
        "diputacion_federal": _por_distrito(
            padron, "diputaciones_federales", clave_entidad,
            [fed] if fed else numeros.get("federal"),
            "distrito indicado" if fed else origen, AYUDA["diputacion_federal"]),
        "senadurias": {"estado": "identificada" if senadurias else "pendiente",
                       "opciones": [breve(p) for p in senadurias], **AYUDA["senadurias"]},
        "avisos": avisos,
        "nota": NOTA,
    }


_CARGOS = {"sen": "Senaduría", "dip": "Diputación federal",
           "loc": "Diputación local"}
_MAX_DISTRITO = 60  # solo para rechazar números absurdos sin tabla del INE


def es_representante(id_):
    return bool(re.match(r"(?:sen|dip|loc)-", id_ or ""))


def registro_representante(id_, rutas=(PADRON, DISTRITOS)):
    """Registro con la forma del catálogo para cualquier id de este módulo."""
    if not es_representante(id_):
        return None
    padron = _leer(rutas[0]) or {}
    persona = next((p for lista in ("senadurias", "diputaciones_federales",
                                    "diputaciones_locales")
                    for p in padron.get(lista, []) if p["id"] == id_), None)
    if not persona:
        persona = _distrito_sin_nombre(id_, _leer(rutas[1]))
    if not persona:
        return None
    clave, distrito = persona.get("clave_entidad"), persona.get("distrito")
    nombre = _CARGOS[id_[:3]]
    if distrito:
        nombre += f" del distrito {distrito}"
    if clave:
        nombre += f", {ESTADOS[clave]}"
    correo = persona.get("email")
    return {
        "id": id_, "nombre": nombre, "titular": persona.get("nombre"),
        "titular_estado": "verificado" if persona.get("nombre")
                          else "pendiente_verificacion",
        "rol": "Representante; gestiona, no ejecuta",
        "nivel": "estatal" if id_.startswith("loc") else "federal",
        "poder": "legislativo", "clave_entidad": clave,
        "territorio": ESTADOS[clave] if clave else "México",
        "contacto": {
            "email": correo, "telefono": persona.get("telefono"),
            "email_uso": "titular" if correo else None,
            "email_estado": "verificado" if correo
                            else "pendiente_verificacion",
            "email_fuente_url": persona.get("email_fuente_url"),
            "email_verificado_en": persona.get("verificado_en")
                                   if correo else None},
        "fuente": "Sitio oficial del órgano legislativo"
                  if persona.get("nombre") else None,
        "fuente_url": persona.get("fuente_url"),
        "verificado_en": persona.get("verificado_en"),
    }


def _distrito_sin_nombre(id_, tabla):
    partes = re.fullmatch(r"(dip|loc)-(\d\d)-([1-9]\d?)", id_)
    if not partes or partes[2] not in ESTADOS:
        return None
    ambito = "federal" if partes[1] == "dip" else "local"
    numero = int(partes[3])
    if tabla:
        existe = any(numero in m[ambito] for k, m in tabla["municipios"].items()
                     if k[:2] == partes[2])
    else:
        existe = numero <= _MAX_DISTRITO
    return {"clave_entidad": partes[2], "distrito": numero} if existe else None
