"""Quién representa al lugar del que se habla y para qué pedirle ayuda.

El distrito sale de la tabla oficial del INE (sección -> municipio ->
distritos), nunca de una suposición: si un municipio tiene varios distritos se
devuelven todas las opciones y se dice cómo precisar. Importa el lugar del
problema, que puede no ser donde vive o vota la persona.
"""

import json
import os
import re
from datetime import date
from functools import lru_cache

from .catalogo import estado_correo, hoy
from .territorio import ESTADOS

BASE = os.path.dirname(os.path.abspath(__file__))
PADRON = os.path.join(BASE, "representantes.json")
DISTRITOS = os.path.join(BASE, "distritos_ine.json")

with open(os.path.join(BASE, "cabildos.json"), encoding="utf-8") as _f:
    _CABILDOS = json.load(_f)["cabildos"]

AYUDA = {
    "cabildo": {
        "pueden": ["Votar el presupuesto y las obras del municipio",
                   "Llevar tu petición o proyecto a sesión de cabildo",
                   "Pedir cuentas a las direcciones del ayuntamiento"],
        "nota": "Sus facultades exactas dependen de la ley municipal de cada "
                "estado."},
    "concejo": {
        "pueden": ["Supervisar y evaluar las acciones de gobierno de la "
                   "alcaldía"],
        "nota": "Puedes llevar tu petición a una concejalía.",
        "fundamento": "Constitución Política de la Ciudad de México, "
                      "artículo 53, apartado C"},
    "diputacion_local": {
        "pueden": ["Gestionar tu petición ante el gobierno del estado o el municipio",
                   "Proponer un exhorto a la autoridad que no responde",
                   "Impulsar recursos en el presupuesto estatal y cambios a leyes locales"]},
    "diputacion_federal": {
        "pueden": ["Gestionar tu petición ante dependencias federales",
                   "Proponer un exhorto a la autoridad que no responde",
                   "Impulsar proyectos cuando la Cámara discute el presupuesto federal"],
        "orden_nombre": "La Cámara los publica con los apellidos primero."},
    "senadurias": {
        "pueden": ["Proponer un exhorto a autoridades federales o locales",
                   "Impulsar cambios a leyes federales",
                   "Dar visibilidad a un problema de todo el estado"]},
}
NOTA = ("Según su cargo, quien te representa puede gestionar, exhortar, "
        "presupuestar o legislar, pero no ejecuta obras ni da órdenes a la "
        "autoridad, y un exhorto no obliga. Reporta primero a la autoridad "
        "responsable y lleva ese folio cuando pidas ayuda.")


@lru_cache(maxsize=None)
def _leer(ruta):
    """El archivo o None si aún no se ha cargado. Un JSON roto sí es error."""
    if not os.path.exists(ruta):
        return None
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


# Último día del periodo que está en el padrón (artículos 51 y 56
# constitucionales: tres años las diputaciones y seis las senadurías).
FIN_DEL_PERIODO = {"diputaciones_federales": date(2027, 8, 31),
                   "senadurias": date(2030, 8, 31)}


def _padron(ruta):
    """(padrón sin las listas cuyo periodo ya terminó, avisos)."""
    padron = _leer(ruta) or {}
    vencidas = [k for k, fin in FIN_DEL_PERIODO.items()
                if padron.get(k) and hoy() > fin]
    avisos = [f"El {FIN_DEL_PERIODO[k]} terminó el periodo de las "
              f"{k.replace('_', ' ')} registradas: busca en el sitio oficial "
              "quién ocupa hoy el cargo." for k in vencidas]
    return {k: v for k, v in padron.items() if k not in vencidas}, avisos


def _numero(valor):
    """Número escrito como '05', 5 o 'Distrito 5'. Si hay varios, ninguno."""
    hallados = re.findall(r"[0-9]+", str(valor or ""))
    return int(hallados[0]) if len(hallados) == 1 else None


def _leer_numero(valor, que, avisos):
    """El número que dio la persona; si no se entiende, lo avisa."""
    numero = _numero(valor)
    if not numero and str(valor or "").strip():
        avisos.append(f"No entendí {que} «{valor}»: escribe solo un número.")
    return numero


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


def _distrito_del_lugar(indicado, ambito, clave, numeros, origen, tabla,
                        avisos):
    """(distritos, de dónde salieron). Manda el lugar del problema."""
    del_lugar = numeros.get(ambito)
    if not indicado:
        return del_lugar, origen
    distrito = f"El distrito {ambito} {indicado}"
    if not _existe_distrito(indicado, ambito, clave, tabla):
        avisos.append(f"{distrito} no existe en {ESTADOS[clave]}: revísalo.")
        return del_lugar, origen
    if del_lugar and indicado not in del_lugar:
        avisos.append(f"{distrito} no corresponde al lugar del problema; "
                      "se usa el lugar del problema.")
        return del_lugar, origen
    if not del_lugar:
        avisos.append(f"{distrito} es el que indicaste: no pude comprobar "
                      "que corresponda al lugar del problema.")
    return [indicado], "distrito indicado"


def _opciones(padron, lista, clave, numeros):
    """Una opción por distrito. Sin nombre también sirve: el escrito se
    dirige a la oficina de ese distrito."""
    por_distrito = {p["distrito"]: p for p in padron.get(lista, [])
                    if p.get("clave_entidad") == clave
                    and p.get("principio") == "mayoria" and p.get("distrito")}
    prefijo = "dip" if lista == "diputaciones_federales" else "loc"
    return [breve(por_distrito[n]) if n in por_distrito else
            {"id": f"{prefijo}-{clave}-{n}", "distrito": n, "nombre": None,
             "estado_dato": "pendiente_verificacion"}
            for n in numeros]


def _vigencia_correo(persona):
    """Un correo del padrón es verificado salvo que diga otra cosa o ya sea
    viejo."""
    return estado_correo({
        "email_estado": persona.get("email_estado", "verificado"),
        "email_verificado_en": persona.get("verificado_en")})


def breve(persona):
    if persona.get("email") and _vigencia_correo(persona) != "verificado":
        persona = {**persona, "email_estado": _vigencia_correo(persona)}
    return {k: persona[k] for k in (
        "id", "nombre", "distrito", "email", "email_estado", "telefono",
        "fuente_url", "verificado_en", "nota") if persona.get(k)}


def _con_fuente_comun(bloque):
    """Dice una sola vez la fuente y la fecha que comparten las opciones."""
    opciones = bloque["opciones"]
    comunes = {}
    for campo in ("fuente_url", "verificado_en"):
        valores = {o.get(campo) for o in opciones}
        if len(opciones) > 1 and len(valores) == 1 and None not in valores:
            comunes[campo] = valores.pop()
    bloque["opciones"] = [{k: v for k, v in o.items() if k not in comunes}
                          for o in opciones]
    return {**bloque, **comunes}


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
            f"El municipio tiene {len(numeros)} distritos. Di la sección electoral del lugar; "
            "si vives ahí, viene en tu credencial. No la publiques.")
        # Aún no se sabe cuál es: el correo se da al saber el distrito.
        salida["opciones"] = [
            {k: v for k, v in o.items() if not k.startswith("email")}
            for o in salida["opciones"]]
    if not any(o.get("nombre") for o in salida["opciones"]):
        # Se dice una vez, no en cada distrito.
        salida["nombres"] = "pendiente_verificacion"
        salida["opciones"] = [{"id": o["id"], "distrito": o["distrito"]}
                              for o in salida["opciones"]]
    return _con_fuente_comun(salida)


def representantes(clave_entidad=None, cvegeo=None, seccion=None,
                   distrito_federal=None, distrito_local=None, rutas=(PADRON, DISTRITOS)):
    """Representantes del lugar, de lo más cercano a lo más general."""
    if not clave_entidad:
        return {"estado": "falta_ubicacion", "nota": NOTA,
                "como_precisar": "Dime al menos el estado; con municipio y sección es más exacto."}
    padron, leidos = _padron(rutas[0])
    tabla = _leer(rutas[1])
    seccion = _leer_numero(seccion, "la sección", leidos)
    fed = _leer_numero(distrito_federal, "el distrito federal", leidos)
    loc = _leer_numero(distrito_local, "el distrito local", leidos)
    numeros, origen, avisos = _distritos(tabla, cvegeo, seccion, clave_entidad)
    avisos = leidos + avisos
    federales, segun_federal = _distrito_del_lugar(
        fed, "federal", clave_entidad, numeros, origen, tabla, avisos)
    locales, segun_local = _distrito_del_lugar(
        loc, "local", clave_entidad, numeros, origen, tabla, avisos)
    senadurias = [p for p in padron.get("senadurias", [])
                  if p.get("clave_entidad") == clave_entidad
                  and p.get("principio") != "proporcional"]
    cabildo = {"quienes": "Regidurías y sindicatura del ayuntamiento",
               **AYUDA["cabildo"]}
    if conocido := cabildo_de(f"mun-{cvegeo}"):
        cabildo["integrantes"] = (
            f"Constan {len(conocido['integrantes'])}, con correo: vienen en "
            "crear_borrador y en investigar_sitio_oficial.")
        cabildo["fuente_url"] = conocido["fuente_url"]
    if clave_entidad == "09":
        cabildo = {"quienes": "Concejalías de la alcaldía", **AYUDA["concejo"]}
    local = _por_distrito(padron, "diputaciones_locales", clave_entidad,
                          locales, segun_local, AYUDA["diputacion_local"])
    federal = _por_distrito(padron, "diputaciones_federales", clave_entidad,
                            federales, segun_federal, AYUDA["diputacion_federal"])
    if local["estado"] == federal["estado"] == "varias_posibles":
        federal["como_precisar"] = (
            f"Son {len(federales)}: la sección del lugar del problema dice cuál.")
    return {
        "cabildo": cabildo, "diputacion_local": local, "diputacion_federal": federal,
        "senadurias": _con_fuente_comun({
            "estado": "identificada" if senadurias else "pendiente",
            "opciones": [breve(p) for p in senadurias],
            **AYUDA["senadurias"]}),
        "avisos": avisos,
        "nota": NOTA,
    }


def cabildo_de(municipio_id):
    """Sindicaturas y regidurías de ese ayuntamiento, o None.

    Todas o ninguna: aquí no se elige a nadie. Al terminar su periodo dejan
    de darse.
    """
    cabildo = _CABILDOS.get(municipio_id)
    if not cabildo or hoy() > date.fromisoformat(cabildo["hasta"]):
        return None
    return cabildo


_CARGOS = {"sen": "Senaduría", "dip": "Diputación federal",
           "loc": "Diputación local"}
_MAX_DISTRITO = 60  # solo para rechazar números absurdos sin tabla del INE


def es_representante(id_):
    return bool(re.match(r"(?:sen|dip|loc)-", id_ or ""))


_ENTIDAD = "|".join(ESTADOS)
# Ids sin distrito: senadurías y lugares de representación proporcional.
_SIN_DISTRITO = re.compile(
    rf"sen-(?:{_ENTIDAD}|rp)-[1-9][0-9]*|dip-rp-[1-5]-[1-9][0-9]*|"
    rf"loc-(?:{_ENTIDAD})-rp-[1-9][0-9]*")


def organo_de_representante(id_):
    """Id del órgano de quien representa, o None si el id no es válido.

    Basta la forma del id: también responde si aún no hay padrón.
    """
    id_ = str(id_ or "")
    if not (_SIN_DISTRITO.fullmatch(id_) or _distrito_sin_nombre(id_, None)):
        return None
    organos = {"sen": "senado", "dip": "diputados"}
    return organos.get(id_[:3]) or f"ent-{id_[4:6]}-congreso"


def registro_representante(id_, rutas=(PADRON, DISTRITOS)):
    """Registro con la forma del catálogo para cualquier id de este módulo."""
    if not es_representante(id_):
        return None
    padron, _ = _padron(rutas[0])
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
            "email_estado": _vigencia_correo(persona)
                            if correo else "pendiente_verificacion",
            "email_fuente_url": persona.get("email_fuente_url"),
            "email_verificado_en": persona.get("verificado_en")
                                   if correo else None},
        "fuente": "Sitio oficial del órgano legislativo"
                  if persona.get("nombre") else None,
        "fuente_url": persona.get("fuente_url"),
        "verificado_en": persona.get("verificado_en"),
    }


def _existe_distrito(numero, ambito, clave, tabla):
    """Según la tabla del INE; si no trae ese dato, solo que sea creíble."""
    conocidos = {n for k, m in (tabla or {"municipios": {}})[
        "municipios"].items() if k[:2] == clave for n in m[ambito]}
    if conocidos:
        return numero in conocidos
    return 1 <= numero <= _MAX_DISTRITO


def _distrito_sin_nombre(id_, tabla):
    partes = re.fullmatch(r"(dip|loc)-(\d\d)-([1-9]\d?)", id_)
    if not partes or partes[2] not in ESTADOS:
        return None
    ambito = "federal" if partes[1] == "dip" else "local"
    numero = int(partes[3])
    if not _existe_distrito(numero, ambito, partes[2], tabla):
        return None
    return {"clave_entidad": partes[2], "distrito": numero}
