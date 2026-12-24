#!/usr/bin/env python3
"""Comprueba las reglas de evidencia en los datos publicados.

Errores (salida 1): algo que haría que una persona reciba un dato falso o sin
respaldo. Avisos: lo que hay que revisar a mano, como un cargo vencido; no
fallan para que la suite no se rompa sola con el paso de los días.

Uso: python3 scripts/validate_datos.py [--fecha AAAA-MM-DD]
"""
import argparse
import json
import os
import re
from collections import Counter
from datetime import date

from build_catalogo_nacional import SALIDA as CATALOGO, construir, cuenta, leer_inegi
from fuentes import (CONGRESO, CORREO, CORREO_GRATUITO, ESTADOS, ESTADOS_EMAIL,
                     SRC, USOS_EMAIL, dominio_oficial, es_oficial,
                     estado_email, estado_titular, fuente_vieja, host)
from mcp_ciudadano_mexico.escritos import TIPOS_CASO as TIPOS
from mcp_ciudadano_mexico.temas import TEMAS
from sync_personas import PERSONAS, conteos

NIVELES = ("federal", "estatal", "municipal", "colonia")


def urls(dato, ruta=""):
    """(ruta, url) de cada campo de URL dentro de un registro."""
    for k, v in dato.items():
        if isinstance(v, dict):
            yield from urls(v, f"{ruta}{k}.")
        elif v and (k in ("url", "sitio", "formulario") or k.endswith("fuente_url")):
            yield ruta + k, v


def errores_registro(r, titular):
    """Reglas comunes a un nodo y a una persona."""
    c, email = r["contacto"], r["contacto"].get("email")
    declarado = estado_titular(titular, r.get("fuente_url"), r["titular_estado"])
    if r["titular_estado"] != declarado:
        yield f"titular_estado dice {r['titular_estado']} y su fuente da {declarado}"
    declarado = estado_email(email, c.get("email_fuente_url"),
                             c.get("email_verificado_en"), c["email_estado"])
    if c["email_estado"] != declarado or c["email_estado"] not in ESTADOS_EMAIL:
        yield f"email_estado dice {c['email_estado']} y su evidencia da {declarado}"
    if email and not CORREO.fullmatch(email):
        yield f"correo mal formado: {email}"
    if email and CORREO_GRATUITO.search(email):
        yield f"correo personal, no institucional: {email}"
    if c.get("email_uso") and (not email or c["email_uso"] not in USOS_EMAIL):
        yield f"email_uso inválido: {c['email_uso']}"
    if r["foto"]["verificada"] and not all(
            r["foto"].get(k) for k in ("url", "credito", "fuente_url")):
        yield "foto verificada sin imagen, crédito o página"
    if titular and not (r.get("rol") and r.get("fuente") and r.get("verificado_en")):
        yield "titular sin rol, fuente o fecha"
    for campo, url in urls(r):
        if not host(url):
            yield f"URL inválida en {campo}: {url}"


# Una mesa directiva que se elige por mes, sesión o periodo rota pronto.
ENCARGO_CORTO = re.compile(
    r"\b(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|"
    r"noviembre|diciembre|sesi[oó]n|periodo|receso|permanente)\b|"
    r"\d-\d\d-\d\d",
    re.I)


def avisos_evidencia(r, titular):
    """Lo que hoy pasa por verificado y conviene revisar a mano."""
    c = r["contacto"]
    for dato, estado, url, fecha in (
            ("titular", r["titular_estado"], r.get("fuente_url"),
             r.get("verificado_en")),
            ("correo", c["email_estado"], c.get("email_fuente_url"),
             c.get("email_verificado_en"))):
        anio = estado == "verificado" and fuente_vieja(url, fecha)
        if anio:
            yield f"{dato} verificado con una página que parece de {anio}"
    if (titular and r["titular_estado"] != "pendiente_confirmacion_oficial"
            and CONGRESO.fullmatch(r["id"])
            and ENCARGO_CORTO.search(r.get("rol") or "")
            and not r.get("vigente_hasta")):
        yield "encargo corto sin vigente_hasta: confirma cuándo termina"


def avisos_registro(r, titular, hoy):
    en_funciones = r.get("en_funciones") or {}
    nota = r.get("nota") or r["contacto"].get("nota") or ""
    if (r.get("vigente_hasta") or hoy) < hoy:
        yield f"el periodo de {titular} venció el {r['vigente_hasta']}"
    if (en_funciones.get("hasta") or hoy) < hoy:
        yield f"la suplencia de {en_funciones['nombre']} terminó el {en_funciones['hasta']}"
    if (r["titular_estado"] == "pendiente_confirmacion_oficial"
            or titular and re.search(r"pendiente confirmaci|reconfirm", nota, re.I)):
        yield "falta reconfirmar en fuente oficial"
    email = r["contacto"].get("email")
    if email and not dominio_oficial(email.rpartition("@")[2]):
        yield f"correo en un dominio que no está en la lista oficial: {email}"
    if email and not r["contacto"].get("email_uso"):
        yield "correo sin email_uso: revisa para qué sirve y clasifícalo"
    yield from avisos_evidencia(r, titular)


def errores_nodo_persona(n, p):
    """La persona es copia del nodo: cualquier diferencia es un dato viejo."""
    if n.get("titular") != p["nombre"]:
        yield f"el nodo dice {n.get('titular')} y personas.json {p['nombre']}"
    for campo in ("titular_estado", "fuente_url", "foto", "vigente_hasta",
                  "en_funciones"):
        if n.get(campo) != p.get(campo):
            yield f"{campo} distinto en el nodo y en personas.json"
    for campo in ("email", "email_estado", "email_uso", "telefono"):
        if n["contacto"].get(campo) != p["contacto"].get(campo):
            yield f"contacto.{campo} distinto en el nodo y en personas.json"


def errores_cobertura(cobertura, nodos, personas):
    for nivel in NIVELES:
        if cobertura["por_nivel"][nivel] != cuenta([n for n in nodos if n["nivel"] == nivel]):
            yield f"cobertura.por_nivel.{nivel} no coincide con los nodos"
    for clave, estado in ESTADOS.items():
        real = cuenta([n for n in nodos if n["nivel"] == "municipal"
                       and n["clave_entidad"] == clave])
        if cobertura["municipios_por_estado"].get(estado) != {"clave": clave, **real}:
            yield f"cobertura.municipios_por_estado de {estado} no coincide"
    if cobertura["total_nodos"] != len(nodos):
        yield "cobertura.total_nodos no coincide"
    for campo, real in conteos(personas).items():
        if cobertura.get(campo) != real:
            yield f"cobertura.{campo} no coincide con personas.json"


def revisar(nacional, personas, hoy):
    """(errores, avisos) como textos 'id: problema'."""
    nodos = (nacional["nodos_federales_estatales"] + nacional["municipios"]
             + nacional["colonias"])
    por_id = {n["id"]: n for n in nodos}
    personas_por_id = {p["id"]: p for p in personas}
    errores, avisos = [], []

    def anotar(lista, id_, problemas):
        lista.extend(f"{id_}: {x}" for x in problemas)

    for nombre, lista in (("nodos", nodos), ("personas", personas)):
        repetidos = [i for i, v in Counter(x["id"] for x in lista).items() if v > 1]
        anotar(errores, nombre, (f"id repetido {i}" for i in repetidos))
    for n in nodos:
        anotar(errores, n["id"], errores_registro(n, n.get("titular")))
        anotar(avisos, n["id"], avisos_registro(n, n.get("titular"), hoy))
        if n.get("titular") and n["id"] not in personas_por_id:
            errores.append(f"{n['id']}: tiene titular y falta en personas.json")
        if n.get("estado") and n["estado"] != ESTADOS.get(n["clave_entidad"]):
            errores.append(f"{n['id']}: estado desconocido {n['estado']}")
    for p in personas:
        if p["id"] in por_id:
            anotar(errores, p["id"], errores_nodo_persona(por_id[p["id"]], p))
        elif "-area-" in p["id"]:
            anotar(errores, p["id"], errores_registro(p, p["nombre"]))
            anotar(avisos, p["id"], avisos_registro(p, p["nombre"], hoy))
        else:
            errores.append(f"{p['id']}: persona sin nodo")
    anotar(errores, "cobertura", errores_cobertura(nacional["cobertura"], nodos, personas))
    return errores, avisos


FUNDAMENTOS = os.path.join(SRC, "fundamentos.json")
DE_UN_FUNDAMENTO = ("id", "norma", "articulo", "que_dice", "en_la_carta",
                    "cita", "fuente_url", "consultado_en", "temas", "niveles")


def errores_fundamentos(fundamentos, temas, hoy, ids=None):
    """Toda norma necesita cita, fuente oficial, fecha, tema y nivel."""
    vistos = Counter(f.get("id") for f in fundamentos)
    for f in fundamentos:
        quien = f"fundamento {f.get('id')}"
        faltan = [k for k in DE_UN_FUNDAMENTO if not f.get(k)]
        if faltan:
            yield f"{quien}: falta {', '.join(faltan)}"
            continue
        if vistos[f["id"]] > 1:
            yield f"{quien}: id repetido"
        for url in filter(None, (f["fuente_url"], f.get("otra_fuente_url"))):
            if not es_oficial(url):
                yield f"{quien}: la fuente no es oficial: {url}"
        if not fecha_valida(f["consultado_en"], hoy):
            yield f"{quien}: fecha de consulta inválida: {f['consultado_en']}"
        if f["temas"] != ["*"] and not set(f["temas"]) <= set(temas):
            yield f"{quien}: tema desconocido en {f['temas']}"
        if not set(f["niveles"]) <= set(NIVELES[:3]):
            yield f"{quien}: nivel desconocido en {f['niveles']}"
        if not set(f.get("excepto_entidades", [])) <= set(ESTADOS):
            yield f"{quien}: entidad desconocida"
        # Una errata aquí dejaría citar a quien no obliga la norma.
        if ids and not set(f.get("excepto_responsables", [])) <= ids:
            yield f"{quien}: responsable desconocido en excepto_responsables"
        tipos = {*f.get("solo_tipos", []), *f.get("excepto_tipos", [])}
        if not tipos <= TIPOS:
            yield f"{quien}: tipo de escrito desconocido"
        # El artículo 115 no rige a las alcaldías de la Ciudad de México.
        if "115" in f["articulo"] and (
                f["niveles"] != ["municipal"]
                or "09" not in f.get("excepto_entidades", [])):
            yield f"{quien}: el artículo 115 solo aplica a municipios"


def fecha_valida(texto, hoy):
    try:
        return date.fromisoformat(texto).isoformat() <= hoy
    except (TypeError, ValueError):
        return False


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fecha", default=date.today().isoformat(),
                   type=lambda t: date.fromisoformat(t).isoformat(),
                   help="día contra el que se revisan vencimientos (hoy)")
    a = p.parse_args(argv)
    with open(CATALOGO, encoding="utf-8") as f:
        nacional = json.load(f)
    with open(PERSONAS, encoding="utf-8") as f:
        personas = json.load(f)["personas"]
    with open(FUNDAMENTOS, encoding="utf-8") as f:
        fundamentos = json.load(f)["fundamentos"]
    errores, avisos = revisar(nacional, personas, a.fecha)
    ids = {n["id"] for n in nacional["nodos_federales_estatales"]}
    errores += errores_fundamentos(fundamentos, TEMAS, a.fecha, ids)
    try:
        # También detecta fragmentos con claves desconocidas o ids sin describir.
        fuente = construir(leer_inegi(sin_red=True, fecha=None))
    except ValueError as e:
        errores.append(f"data/: {e}")
    else:
        for grupo in ("nodos_federales_estatales", "municipios", "colonias"):
            if fuente[grupo] != nacional[grupo]:
                errores.append(f"{grupo}: no sale de data/; corre scripts/pipeline.py --sin-red")
    for viejo in sorted(x for x in os.listdir(SRC) if x.endswith(".json.gz")):
        errores.append(f"{viejo}: copia vieja que puede tapar al .json; bórrala")
    print(json.dumps({"ok": not errores, "errores": errores, "avisos": avisos},
                     ensure_ascii=False, indent=1))
    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
