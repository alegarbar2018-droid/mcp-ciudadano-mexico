#!/usr/bin/env python3
"""Genera catalogo_nacional.json a partir de las fuentes de data/.

Entradas, de la más antigua a la más reciente (la última manda):
- inegi-mgem.json: municipios y alcaldías del Catálogo Único del INEGI.
- mapa-overview-*.json y mapa-colonias-neza-*.json: nodos federales y
  estatales, y colonias piloto de Nezahualcóyotl.
- personas_mapa.json: alcaldías de CDMX y presidencia de Nezahualcóyotl.
- prioritarios_verificados.json y fragmento_*.json: registros revisados.
- fragmento_correos_buscador.json: correos por confirmar, vistos en el
  buscador (aplicar_correos_buscador.py).
- fragmento_verificacion_estados.json: lo aprobado por aplicar_verificacion.py.

Nunca inventa titulares, correos, fotos ni cuentas: lo que no consta queda
null y pendiente_verificacion. En los fragmentos, una clave con null BORRA el
dato y una clave ausente lo conserva: así se corrige o retira un registro.

Uso: python3 scripts/build_catalogo_nacional.py [--sin-red] [--fecha AAAA-MM-DD]
     (lo normal es correr scripts/pipeline.py, que hace todos los pasos)
"""
import argparse
import json
import os
import urllib.request
from datetime import date

from fuentes import (DATA, ESTADOS, ESTADOS_EMAIL, ESTADOS_TITULAR, SRC,
                     estado_email, estado_titular, norm)

SALIDA = os.path.join(SRC, "catalogo_nacional.json")
INEGI = "https://gaia.inegi.org.mx/wscatgeo/v2/mgem/{:02d}"
INEGI_DOC = "https://inegi.org.mx/servicios/catalogounico.html"
FUENTE_INEGI = ("INEGI — Catálogo Único de Claves Geoestadísticas (API gaia); "
                "población Censo 2020")
NOTA_INEGI = (
    "Nodo territorial INEGI. Titular, correo, foto y cuenta pública se "
    "verifican por fases en sitio oficial; mientras tanto ruta: oficialía de "
    "partes del ayuntamiento/alcaldía y gobierno estatal como coadyuvante.")
VERSION = "0.5.0"

# Municipio capital por clave de entidad (en CDMX no hay: son alcaldías).
CAPITALES = {
    "01": "Aguascalientes", "02": "Mexicali", "03": "La Paz", "04": "Campeche",
    "05": "Saltillo", "06": "Colima", "07": "Tuxtla Gutiérrez",
    "08": "Chihuahua", "10": "Durango", "11": "Guanajuato",
    "12": "Chilpancingo de los Bravo", "13": "Pachuca de Soto",
    "14": "Guadalajara", "15": "Toluca", "16": "Morelia", "17": "Cuernavaca",
    "18": "Tepic", "19": "Monterrey", "20": "Oaxaca de Juárez", "21": "Puebla",
    "22": "Querétaro", "23": "Othón P. Blanco", "24": "San Luis Potosí",
    "25": "Culiacán", "26": "Hermosillo", "27": "Centro", "28": "Victoria",
    "29": "Tlaxcala", "30": "Xalapa", "31": "Mérida", "32": "Zacatecas",
}
TEMAS_MUNICIPALES = [
    "agua_municipal", "drenaje", "alumbrado", "baches", "basura",
    "seguridad_local", "licencias_locales", "ruido", "poda", "predial",
    "parques_mercados", "corrupcion", "transparencia"]
# Ids del fragmento federal que no son "fed-" + id del nodo.
MAPA_FED = {"fed-sabg": "anticorrupcion", "fed-camara-diputados": "diputados"}

CLAVES_EMAIL = ("email", "email_fuente_url", "email_verificado_en",
                "email_uso", "email_estado")
CLAVES_CONTACTO = ("telefono", "sitio", "formulario",
                   "cuenta_publica_institucional")
CLAVES_OPCIONALES = ("secretario_particular", "oficialia", "secretaria_general",
                     "en_funciones", "vigente_hasta", "nota")
CLAVES_REGISTRO = {
    "id", "nivel", "poder", "territorio", "estado", "clave_entidad",
    "nombre", "rol", "temas", "titular", "titular_estado", "contacto", "foto",
    "fuente", "fuente_url", "verificado_en", *CLAVES_OPCIONALES}


def leer(nombre, obligatorio=True):
    ruta = os.path.join(DATA, nombre)
    if not obligatorio and not os.path.exists(ruta):
        return {}
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def escribir(ruta, doc):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))


def leer_inegi(sin_red, fecha):
    """{'descargado_en': fecha, '01': [filas], ...}"""
    if sin_red:
        return leer("inegi-mgem.json")
    out = {"descargado_en": fecha or date.today().isoformat()}
    for clave in ESTADOS:
        req = urllib.request.Request(
            INEGI.format(int(clave)),
            headers={"User-Agent": "mcp-ciudadano-mexico/0.5 (+open source)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            out[clave] = json.load(r)["datos"]
        print(f"{clave}: {len(out[clave])}")
    with open(os.path.join(DATA, "inegi-mgem.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


# --- Un nodo y cómo se le aplica un registro -------------------------------

def foto_pendiente():
    return {"verificada": False, "estado": "pendiente_verificacion"}


def contacto_vacio(**conocido):
    claves = (*CLAVES_EMAIL, *CLAVES_CONTACTO)
    return {**dict.fromkeys(claves), **conocido}


def nodo_base(**kw):
    n = {"id": None, "nombre": None, "nivel": None, "poder": None, "rol": None,
         "titular": None, "titular_estado": None, "territorio": None,
         "estado": None, "clave_entidad": None, "cvegeo": None,
         "cabecera": None, "poblacion": None, "temas": [],
         "palabras_clave": [], "foto": foto_pendiente(),
         "contacto": contacto_vacio(), "fuente": None, "fuente_url": None,
         "verificado_en": None, "fase": None, "prioridad": None,
         **dict.fromkeys(CLAVES_OPCIONALES)}
    n.update(kw)
    return n


def foto_norm(f, fecha=None):
    """Una foto solo cuenta como verificada con imagen, crédito y página."""
    if not f:
        return foto_pendiente()
    foto = {"credito": f.get("credito"), "fuente_url": f.get("fuente_url"),
            "verificada_en": f.get("verificada_en") or fecha}
    if not foto["credito"] or not foto["fuente_url"]:
        return foto_pendiente()
    if not f.get("url"):
        return {"verificada": False, "estado": "referencia_sin_imagen", **foto}
    return {"verificada": True, "estado": "verificada", "url": f["url"], **foto}


def olvidar_titular(n):
    """Otra persona en el cargo: no hereda correo, teléfono, foto ni equipo.

    Solo sobreviven el sitio y el formulario, que son de la institución.
    """
    c = n["contacto"]
    n["contacto"] = contacto_vacio(sitio=c["sitio"], formulario=c["formulario"])
    n["foto"] = foto_pendiente()
    n.update(dict.fromkeys(CLAVES_OPCIONALES))


def aplicar_contacto(n, c, fecha):
    anterior = n["contacto"]["email"]
    if anterior and "email" in c and c["email"] != anterior:
        n["nota"] = None  # hablaba del correo anterior
    for clave in CLAVES_CONTACTO:
        if clave in c:
            n["contacto"][clave] = c[clave] or None
    if "email" in c:
        # El correo y su evidencia viajan juntos: nunca se mezclan dos fuentes.
        n["contacto"].update({k: c.get(k) or None for k in CLAVES_EMAIL})
        if c.get("email_fuente_url") and not c.get("email_verificado_en"):
            n["contacto"]["email_verificado_en"] = fecha


def aplicar(n, ov):
    """Aplica un registro de una fuente a su nodo (ver regla de null arriba)."""
    desconocidas = set(ov) - CLAVES_REGISTRO
    contacto = ov.get("contacto") or {}
    desconocidas |= set(contacto) - {*CLAVES_EMAIL, *CLAVES_CONTACTO, "cuenta_estado"}
    if desconocidas:
        raise ValueError(f"{n['id']}: claves desconocidas {sorted(desconocidas)}")
    if "titular" in ov:
        otra_persona = norm(ov["titular"]) != norm(n["titular"])
        relevo = n["titular"] and ov["titular"] and otra_persona
        if relevo and not ov.get("rol"):  # no heredar el rol de la anterior
            raise ValueError(f"{n['id']}: cambia la persona y falta su rol")
        if n["titular"] and otra_persona:
            olvidar_titular(n)
        if otra_persona or n["titular_estado"]:
            n["nota"] = None  # decía que faltaba el titular o confirmarlo
        n["titular"] = ov["titular"] or None
        n["titular_estado"] = ov.get("titular_estado")
    for clave in ("nombre", "rol", "temas"):
        if ov.get(clave):
            n[clave] = ov[clave]
    aplicar_contacto(n, contacto, ov.get("verificado_en"))
    for clave in CLAVES_OPCIONALES:  # después: el correo nuevo borra la nota
        if clave in ov:
            n[clave] = ov[clave] or None
    if "foto" in ov:
        foto = foto_norm(ov["foto"], ov.get("verificado_en"))
        # Un fragmento con foto "pendiente" no borra la referencia del mapa.
        if ov["foto"] is None or foto["verificada"]:
            n["foto"] = foto
    if ov.get("fuente_url"):
        for clave in ("fuente", "fuente_url", "verificado_en"):
            n[clave] = ov.get(clave)


def fijar_estados(n):
    """Calcula los niveles de evidencia con lo que quedó en el nodo."""
    c = n["contacto"]
    n["titular_estado"] = estado_titular(
        n["titular"], n["fuente_url"], n["titular_estado"])
    c["email_estado"] = estado_email(
        c["email"], c["email_fuente_url"], c["email_verificado_en"],
        c["email_estado"])
    c["cuenta_estado"] = ("verificado" if c["cuenta_publica_institucional"]
                          else "pendiente_verificacion")


# --- Lectura de cada fuente ------------------------------------------------

def nodos_del_mapa(mapa):
    nodos = []
    for o in mapa["nodes"]:
        estado = ESTADOS[o["stateCode"]] if o["level"] == "estatal" else None
        es_gobierno_estatal = estado and o["id"] == f"ent-{o['stateCode']}"
        nodos.append(nodo_base(
            id=o["id"], nombre=estado if es_gobierno_estatal else o["name"],
            nivel=o["level"], poder=o["branch"], rol=o["titularRole"],
            titular=o["titular"], territorio=estado or "México", estado=estado,
            clave_entidad=o["stateCode"],
            temas=[o["topic"]] if o["topic"] else [],
            foto=foto_norm({"credito": o["photoCredit"],
                            "fuente_url": o["photoSourceUrl"]},
                           o["photoVerifiedAt"]),
            contacto=contacto_vacio(sitio=o["website"], telefono=o["phone"],
                                    formulario=o["formUrl"]),
            fuente=o["sourceLabel"], fuente_url=o["sourceUrl"],
            verificado_en=o["verifiedAt"], fase=o["phase"],
            nota=o["contactNote"]))
    return nodos


def nodos_municipales(inegi):
    municipios = []
    for clave, estado in ESTADOS.items():
        for r in inegi[clave]:
            pob = int(r["pob_total"]) if str(r.get("pob_total") or "").isdigit() else None
            prioridad = None
            if CAPITALES.get(clave) == r["nomgeo"]:
                prioridad = "capital"
            elif (pob or 0) >= 500000:
                prioridad = "grande_500k"
            municipios.append(nodo_base(
                id=f"mun-{r['cvegeo']}", nombre=r["nomgeo"], nivel="municipal",
                poder="ejecutivo",
                rol=("Alcalde/alcaldesa" if clave == "09"
                     else "Presidente o presidenta municipal"),
                territorio=f"{r['nomgeo']}, {estado}", estado=estado,
                clave_entidad=clave, cvegeo=r["cvegeo"],
                cabecera=r.get("nom_cab"), poblacion=pob,
                temas=TEMAS_MUNICIPALES, prioridad=prioridad, fase=3,
                fuente=FUENTE_INEGI, fuente_url=INEGI_DOC,
                verificado_en=inegi["descargado_en"], nota=NOTA_INEGI))
    return municipios


def nodos_colonia(colonias):
    return [{
        **nodo_base(
            id=o["id"], nombre=o["name"], nivel="colonia", poder="municipal",
            rol="Responsable: Ayuntamiento de Nezahualcóyotl (área por tema)",
            territorio=f"{o['name']}, Nezahualcóyotl, {ESTADOS['15']}",
            estado=ESTADOS["15"], clave_entidad="15", cvegeo=o["cvegeo"],
            temas=TEMAS_MUNICIPALES, fase=4, fuente=o["sourceLabel"],
            fuente_url=o["sourceUrl"], verificado_en=o["verifiedAt"],
            nota=o["contactNote"],
            contacto=contacto_vacio(sitio=o["website"], telefono=o["phone"])),
        "codigo_postal": o["postalCode"], "municipio_id": o["parentId"],
    } for o in colonias["results"]]


def registro_de_persona(p):
    """Una persona municipal de personas_mapa.json como registro de nodo."""
    c = dict(p["contacto"])
    c.pop("estado", None)
    return {"titular": p["nombre"], "rol": p["rol"], "nota": c.pop("nota"),
            "contacto": c, "fuente": p["fuente"], "fuente_url": p["fuente_url"],
            "verificado_en": p["verificado_en"]}


def registros():
    """(archivo, id de nodo, registro) de todas las fuentes, en orden."""
    archivo = "personas_mapa.json"
    for p in leer(archivo)["personas"]:
        if p["nivel"] == "municipal" and "-area-" not in p["id"]:
            yield archivo, p["id"], registro_de_persona(p)
    archivo = "prioritarios_verificados.json"
    for cvegeo, ov in leer(archivo).items():
        yield archivo, f"mun-{cvegeo}", ov
    archivo = "fragmento_capitales_grandes.json"
    for cvegeo, ov in leer(archivo)["municipios"].items():
        yield archivo, f"mun-{cvegeo}", ov
    archivo = "fragmento_estatal.json"
    estatal = leer(archivo)
    for clave, d in estatal["congresos_judiciarios"].items():
        for organo in ("congreso", "judicial"):
            yield archivo, f"ent-{clave}-{organo}", d[organo]
    for ov in estatal["nodos_nuevos"]:
        yield archivo, ov["id"], ov
    archivo = "fragmento_federal_legislativo.json"
    for ov in leer(archivo)["nodos_nuevos"]:
        yield archivo, MAPA_FED.get(ov["id"], ov["id"].removeprefix("fed-")), ov
    archivo = "fragmento_correos_buscador.json"
    for id_, ov in leer(archivo, obligatorio=False).get("registros", {}).items():
        yield archivo, id_, ov
    archivo = "fragmento_verificacion_estados.json"
    for id_, ov in sorted(leer(archivo, obligatorio=False).get("registros", {}).items()):
        yield archivo, id_, ov


def nodo_nuevo(id_, ov):
    """Institución que no venía en el mapa: el registro debe decir cuál es."""
    if not ov.get("nombre") or id_.startswith("mun-"):
        raise ValueError(f"{id_}: no existe en el catálogo y el registro no la describe")
    clave = id_[4:6] if id_.startswith("ent-") else None
    return nodo_base(
        id=id_, nivel="estatal" if clave else "federal",
        poder=norm(ov.get("poder") or "ejecutivo"),
        territorio=ESTADOS[clave] if clave else "México",
        estado=ESTADOS[clave] if clave else None, clave_entidad=clave,
        fase=2 if clave else 1)


# --- Cobertura y salida ----------------------------------------------------

def cuenta(filas):
    """Conteos de un grupo de nodos (dicts completos o compactados)."""
    def total(condicion):
        return sum(1 for r in filas if condicion(r))

    def email(estado):
        return total(lambda r: r["contacto"]["email_estado"] == estado)

    def titular(estado):
        return total(lambda r: r["titular_estado"] == estado)

    n = len(filas)
    con_titular = titular("verificado") + titular("fuente_secundaria")
    con_correo = n - email("pendiente_verificacion")
    con_foto = total(lambda r: r["foto"]["verificada"])
    con_cuenta = total(lambda r: r["contacto"]["cuenta_estado"] == "verificado")
    return {
        "nodos": n, "con_titular": con_titular,
        "titular_verificado": titular("verificado"),
        "titular_fuente_secundaria": titular("fuente_secundaria"),
        "titular_por_confirmar": titular("pendiente_confirmacion_oficial"),
        "titular_pendiente": n - con_titular,
        "con_correo_institucional": con_correo,
        "correo_verificado": email("verificado"),
        "correo_por_reverificar": email("por_reverificar"),
        "correo_publicado_sin_url": email("publicado_sin_url"),
        "correo_pendiente": n - con_correo,
        "con_foto_verificada": con_foto, "foto_pendiente": n - con_foto,
        "con_sitio": total(lambda r: r["contacto"].get("sitio")),
        "con_cuenta_publica_verificada": con_cuenta,
        "cuenta_pendiente": n - con_cuenta}


def faltantes(por_nivel):
    municipal = por_nivel["municipal"]
    cuentas = sum(x["con_cuenta_publica_verificada"] for x in por_nivel.values())
    return {
        "fase_1_federal": (
            f"{por_nivel['federal']['titular_pendiente']} nodos federales sin titular "
            "confirmado, y correos o cuentas que no constan en directorio oficial."),
        "fase_2_estatal": (
            "Secretarías estatales por tema del resto de entidades, correos, cuentas y "
            "fotos pendientes, y representantes legislativos locales por distrito cuando "
            "un dataset oficial lo permita."),
        "fase_3_municipal": (
            f"Titular de {municipal['titular_pendiente']} municipios y alcaldías, y su "
            "correo, foto y cuenta; primero capitales y municipios de 500 mil habitantes "
            "o más, luego el resto por población."),
        "fase_4_colonias": (
            f"Solo hay {por_nivel['colonia']['nodos']} colonias piloto de Nezahualcóyotl "
            "(SEPOMEX); falta el resto del país."),
        "cuentas_publicas": (
            f"{cuentas} instituciones tienen cuenta pública verificada en sitio oficial; "
            "las demás quedan vacías hasta verificarlas."),
        "legislativo_territorio": (
            "Diputado federal por sección INE→distrito; senadores por entidad; diputados "
            "locales por distrito local. Padrón completo 500+128 y distritos locales: "
            "datasets oficiales identificados, extracción completa pendiente; nunca "
            "inferir por municipio/colonia.")}


def cobertura(nodos, municipios, colonias, legislativo, fecha):
    todos = nodos + municipios + colonias
    por_nivel = {nivel: cuenta([r for r in todos if r["nivel"] == nivel])
                 for nivel in ("federal", "estatal", "municipal", "colonia")}
    return {
        "generado_en": fecha, "version_catalogo": VERSION,
        "total_nodos": len(todos), "por_nivel": por_nivel,
        "municipios_por_estado": {
            estado: {"clave": clave, **cuenta(
                [m for m in municipios if m["clave_entidad"] == clave])}
            for clave, estado in ESTADOS.items()},
        "significado_estados": {"titular_estado": ESTADOS_TITULAR,
                                "email_estado": ESTADOS_EMAIL},
        "legislativo": legislativo,
        "capitales_marcadas": sum(m["prioridad"] == "capital" for m in municipios),
        "grandes_500k": sum(m["prioridad"] == "grande_500k" for m in municipios),
        "faltantes_por_fase": faltantes(por_nivel),
        "reglas": ["Sin titulares, correos personales, fotos ni cuentas inventadas",
                   "Correo solo institucional; email_estado dice con qué evidencia",
                   "Cuenta pública solo institucional verificada; nunca personal",
                   "Acuse automático no cuenta como respuesta",
                   "No se envían mensajes a autoridades"]}


def sin_nulos(d):
    return {k: v for k, v in d.items() if v is not None}


def compacto(n):
    """Quita nulos y lo que catalogo.normalizar() repone al cargar."""
    n = {**n, "foto": sin_nulos(n["foto"]), "contacto": sin_nulos(n["contacto"])}
    # También en la raíz del nodo, donde estaban en versiones anteriores.
    for clave in ("email_fuente_url", "email_verificado_en"):
        n[clave] = n["contacto"].get(clave)
    if n["nivel"] in ("municipal", "colonia"):
        del n["temas"], n["palabras_clave"]
    if n["nivel"] == "municipal" and n["fuente_url"] == INEGI_DOC:
        n["fuente"] = n["fuente_url"] = n["nota"] = None
    return sin_nulos(n)


def construir(inegi, fecha=None):
    nodos = nodos_del_mapa(leer("mapa-overview-2026-12-24.json"))
    municipios = nodos_municipales(inegi)
    colonias = nodos_colonia(leer("mapa-colonias-neza-2026-12-24.json"))
    por_id = {n["id"]: n for n in nodos + municipios}
    for archivo, id_, ov in registros():
        if id_ not in por_id:
            por_id[id_] = nodo_nuevo(id_, ov)
            nodos.append(por_id[id_])
        try:
            aplicar(por_id[id_], ov)
        except ValueError as e:
            raise ValueError(f"{archivo}: {e}") from None
    todos = nodos + municipios + colonias
    for n in todos:
        fijar_estados(n)
    # Sin --fecha, el corte es la evidencia más reciente: mismas fuentes,
    # mismo resultado, sin importar el día en que se corra.
    fecha = fecha or max(n["verificado_en"] for n in todos if n["verificado_en"])
    legislativo = leer("fragmento_federal_legislativo.json")["legislativo"]
    return {
        "cobertura": cobertura(nodos, municipios, colonias, legislativo, fecha),
        "entidades": ESTADOS,
        "nodos_federales_estatales": [compacto(n) for n in nodos],
        "municipios": [compacto(n) for n in municipios],
        "colonias": [compacto(n) for n in colonias]}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sin-red", action="store_true",
                   help="usa data/inegi-mgem.json en vez de descargar del INEGI")
    p.add_argument("--fecha", type=lambda t: date.fromisoformat(t).isoformat(),
                   help="fecha de corte; por omisión, la de la evidencia más reciente")
    a = p.parse_args(argv)
    doc = construir(leer_inegi(a.sin_red, a.fecha), a.fecha)
    escribir(SALIDA, doc)
    print(json.dumps({"nodos": doc["cobertura"]["total_nodos"],
                      "generado_en": doc["cobertura"]["generado_en"]}))


if __name__ == "__main__":
    main()
