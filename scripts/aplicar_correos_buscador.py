#!/usr/bin/env python3
"""Guarda correos vistos en el buscador, sin haber abierto la página oficial.

Sirve cuando el sitio no deja entrar. Cada correo debe haber salido igual en
dos búsquedas independientes y en una página oficial. Entra como
por_reverificar: el escrito lo muestra aparte, con su enlace, y nunca lo pone
en «Para» ni en «CC». No reemplaza un correo verificado. No usa la red.

ARCHIVO.json: {"diputaciones_federales": {"dip-15-29": {"email": "...",
"email_fuente_url": "..."}}, "municipios": {"mun-02004": {"email": "...",
"email_uso": "...", "email_fuente_url": "...", "nota": "..."}}}

Uso: python3 scripts/aplicar_correos_buscador.py ARCHIVO.json
Después: python3 scripts/pipeline.py --sin-red y scripts/validar_padron.py
"""
import json
import os
import sys

from fuentes import CORREO, CORREO_GRATUITO, DATA, SRC

PADRON = os.path.join(SRC, "representantes.json")
CATALOGO = os.path.join(SRC, "catalogo_nacional.json")
FRAGMENTO = os.path.join(DATA, "fragmento_correos_buscador.json")
ESTADO = "por_reverificar"


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def revisar(id_, dato):
    correo = dato.get("email") or ""
    if not CORREO.fullmatch(correo) or CORREO_GRATUITO.search(correo):
        raise ValueError(f"{id_}: correo no institucional o mal escrito")
    if not (dato.get("email_fuente_url") or "").startswith(("https://", "http://")):
        raise ValueError(f"{id_}: falta la página oficial que lo muestra")


def en_padron(padron, nuevos):
    """Cuántos correos agregó. Los verificados no se tocan."""
    personas = {p["id"]: p for p in padron["diputaciones_federales"]}
    n = 0
    for id_, dato in nuevos.items():
        revisar(id_, dato)
        p = personas[id_]
        if p.get("email") and p.get("email_estado") != ESTADO:
            continue
        p.update(email=dato["email"], email_estado=ESTADO,
                 email_fuente_url=dato["email_fuente_url"])
        n += 1
    return n


def en_fragmento(registros, catalogo, nuevos):
    municipios = {m["id"]: m for m in catalogo["municipios"]}
    n = 0
    for id_, dato in nuevos.items():
        revisar(id_, dato)
        if municipios[id_]["contacto"].get("email_estado") == "verificado":
            continue
        registros[id_] = {
            "contacto": {"email": dato["email"], "email_uso": dato["email_uso"],
                         "email_fuente_url": dato["email_fuente_url"],
                         "email_estado": ESTADO},
            "nota": dato["nota"]}
        n += 1
    return n


def escribir(ruta, doc, **formato):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, **formato)
        f.write("\n")


def main(argv=None):
    ruta, = argv or sys.argv[1:]
    nuevos, padron = leer(ruta), leer(PADRON)
    registros = (leer(FRAGMENTO)["registros"]
                 if os.path.exists(FRAGMENTO) else {})
    d = en_padron(padron, nuevos.get("diputaciones_federales", {}))
    m = en_fragmento(registros, leer(CATALOGO), nuevos.get("municipios", {}))
    escribir(PADRON, padron, indent=1)
    escribir(FRAGMENTO, {"registros": dict(sorted(registros.items()))}, indent=2)
    print(f"{d} diputaciones y {m} municipios, por confirmar")


if __name__ == "__main__":
    main()
