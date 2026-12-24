#!/usr/bin/env python3
"""Valida representantes.json y distritos_ine.json antes de publicarlos.

Error: dato sin fuente oficial, conteos imposibles, ids repetidos o campos que
no deben publicarse. Aviso: lugares vacantes. Uso: python3 scripts/validar_padron.py
"""
import json, os, re, sys
from collections import Counter
from urllib.parse import urlsplit

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from mcp_ciudadano_mexico.representacion import (DISTRITOS, PADRON,
                                                 organo_de_representante)
from mcp_ciudadano_mexico.territorio import ESTADOS

CAMPOS = {"id", "nombre", "principio", "clave_entidad", "distrito", "circunscripcion",
          "email", "email_fuente_url", "email_estado", "telefono", "fuente_url", "verificado_en", "nota"}
LISTAS = {"senadurias": ("sen", {"mayoria", "primera_minoria", "proporcional"}),
          "diputaciones_federales": ("dip", {"mayoria", "proporcional"}),
          "diputaciones_locales": ("loc", {"mayoria", "proporcional"})}
FECHA = re.compile(r"\d{4}-\d\d-\d\d")


def oficial(url):
    u = urlsplit(url or "")
    h = u.hostname or ""
    return u.scheme in ("http", "https") and " " not in url and (
        h == "gob.mx" or h.endswith(".gob.mx") or h == "ine.mx" or h.endswith(".ine.mx"))


def validar(padron, distritos=None):
    errores, avisos = [], []
    ids = Counter(p.get("id") for l in LISTAS for p in padron.get(l, []))
    errores += [f"id repetido: {i}" for i, n in ids.items() if n > 1]
    for lista, (prefijo, principios) in LISTAS.items():
        for p in padron.get(lista, []):
            quien = f"{lista} {p.get('id')}"
            if set(p) - CAMPOS:
                errores.append(f"{quien}: campos no permitidos {sorted(set(p) - CAMPOS)}")
            if not (str(p.get("id")).startswith(prefijo + "-")
                    and organo_de_representante(p["id"])):
                errores.append(f"{quien}: falta id o tiene otra forma")
            if not (p.get("nombre") or "").strip():
                errores.append(f"{quien}: falta nombre")
            if p.get("principio") not in principios:
                errores.append(f"{quien}: principio inválido")
            nacional = p.get("principio") == "proporcional" and lista != "diputaciones_locales"
            clave = p.get("clave_entidad")
            if clave not in ESTADOS and not (nacional and clave is None):
                errores.append(f"{quien}: clave_entidad inválida")
            if lista != "senadurias" and p.get("principio") == "mayoria" and not isinstance(p.get("distrito"), int):
                errores.append(f"{quien}: falta distrito (número)")
            if not oficial(p.get("fuente_url")) or not FECHA.fullmatch(p.get("verificado_en") or ""):
                errores.append(f"{quien}: falta fuente oficial o fecha")
            if p.get("email") and not oficial(p.get("email_fuente_url")):
                errores.append(f"{quien}: correo sin página oficial que lo muestre")
            if "email_estado" in p and not (
                    p.get("email") and p["email_estado"] == "por_reverificar"):
                errores.append(f"{quien}: email_estado solo admite por_reverificar, con correo")
            if p.get("email") and not re.fullmatch(r"[^@\s]+@([\w-]+\.)*gob\.mx", p["email"]):
                errores.append(f"{quien}: correo no institucional")
    for lista in ("diputaciones_federales", "diputaciones_locales"):
        lugares = Counter((p.get("clave_entidad"), p.get("distrito"))
                          for p in padron.get(lista, [])
                          if p.get("principio") == "mayoria")
        errores += [f"{lista}: dos personas en {k}" for k, n in lugares.items() if n > 1]
    for lista, principio, total in (("diputaciones_federales", "mayoria", 300),
                                    ("diputaciones_federales", "proporcional", 200),
                                    ("senadurias", "mayoria", 64),
                                    ("senadurias", "primera_minoria", 32),
                                    ("senadurias", "proporcional", 32)):
        n = sum(p.get("principio") == principio for p in padron.get(lista, []))
        if n > total:
            errores.append(f"{lista} {principio}: {n}, máximo {total}")
        elif n < total:
            avisos.append(f"{lista} {principio}: {n} de {total}")
    if distritos:
        reales = {(k[:2], d) for k, m in distritos["municipios"].items() for d in m["federal"]}
        if len(reales) != 300:
            errores.append(f"distritos federales en la tabla INE: {len(reales)}, deben ser 300")
        errores += [f"{p.get('id')}: ese distrito no existe en la tabla INE"
                    for p in padron.get("diputaciones_federales", [])
                    if p.get("principio") == "mayoria"
                    and (p.get("clave_entidad"), p.get("distrito")) not in reales]
    return errores, avisos


def main():
    def leer(ruta):
        if not os.path.exists(ruta):
            return None
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    errores, avisos = validar(leer(PADRON) or {}, leer(DISTRITOS))
    for a in avisos:
        print("aviso:", a)
    for e in errores:
        print("ERROR:", e)
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
