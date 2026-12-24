"""Quién representa al lugar del que se habla y para qué pedirle ayuda.

El distrito sale de la tabla oficial del INE (sección -> municipio ->
distritos), nunca de una suposición: si un municipio tiene varios distritos se
devuelven todas las opciones y se dice cómo precisar. Importa el lugar del
problema, que puede no ser donde vive o vota la persona.
"""

import json
import os
from functools import lru_cache

BASE = os.path.dirname(os.path.abspath(__file__))
PADRON = os.path.join(BASE, "representantes.json")
DISTRITOS = os.path.join(BASE, "distritos_ine.json")

AYUDA = {
    "cabildo": {
        "pueden": ["Votar el presupuesto y las obras del municipio",
                   "Llevar tu petición o proyecto a sesión de cabildo",
                   "Pedir cuentas a las direcciones del ayuntamiento"],
        "no_pueden": ["Ordenar por su cuenta una reparación"]},
    "diputacion_local": {
        "pueden": ["Gestionar tu petición ante el gobierno del estado o el municipio",
                   "Proponer un exhorto a la autoridad que no responde",
                   "Impulsar recursos en el presupuesto estatal y cambios a leyes locales"],
        "no_pueden": ["Ejecutar obras ni dar órdenes al ayuntamiento"]},
    "diputacion_federal": {
        "pueden": ["Gestionar tu petición ante dependencias federales",
                   "Proponer un exhorto a la autoridad que no responde",
                   "Impulsar proyectos cuando la Cámara discute el presupuesto federal"],
        "no_pueden": ["Ejecutar obras ni dar órdenes a otra autoridad"]},
    "senadurias": {
        "pueden": ["Proponer un exhorto a autoridades federales o locales",
                   "Impulsar cambios a leyes federales",
                   "Dar visibilidad a un problema de todo el estado"],
        "no_pueden": ["Aprobar el presupuesto federal de gastos: eso toca a la Cámara de Diputados",
                      "Ejecutar obras ni dar órdenes a otra autoridad"]},
}
NOTA = ("Tus representantes ayudan a gestionar, exhortar, presupuestar y "
        "legislar; no sustituyen a la autoridad que debe resolver. Primero "
        "reporta al responsable y consigue folio: con ese folio tu petición "
        "a quien te representa pesa más. Un exhorto no es obligatorio.")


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
    por_distrito = {p["distrito"]: p for p in padron.get(lista, [])
                    if p["clave_entidad"] == clave and p.get("distrito")}
    return [por_distrito.get(n) or {"distrito": n, "clave_entidad": clave, "nombre": None,
                                    "estado_dato": "pendiente_verificacion"}
            for n in numeros]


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
                       "opciones": senadurias, **AYUDA["senadurias"]},
        "avisos": avisos,
        "nota": NOTA,
    }


def buscar_representante(id_, ruta=PADRON):
    padron = _leer(ruta) or {}
    return next((p for lista in ("senadurias", "diputaciones_federales", "diputaciones_locales")
                 for p in padron.get(lista, []) if p["id"] == id_), None)
