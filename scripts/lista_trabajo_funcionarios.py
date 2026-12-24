#!/usr/bin/env python3
"""Genera los lotes por estado para verificar/completar el catálogo.

Cada lote es un JSON con lo que hoy dice el catálogo y lo que falta. Lo leen
los agentes de .claude/workflows/funcionarios-por-estado.js. No usa la red.

Uso: python3 scripts/lista_trabajo_funcionarios.py --salida DIR
         [--por-lote 14] [--pendientes 12] [--poblacion 100000]
"""
import argparse
import json
import os

from fuentes import SRC

CATALOGO = os.path.join(SRC, "catalogo_nacional.json")
DEPENDENCIAS = {
    "salud": "Secretaría de Salud estatal",
    "educacion": "Secretaría de Educación estatal",
    "movilidad": "Secretaría de Movilidad / Transporte estatal",
    "seguridad": "Secretaría de Seguridad Pública estatal",
    "contraloria": "Contraloría / Secretaría Anticorrupción estatal",
    "agua": "Comisión / Secretaría estatal del agua",
    "fiscalia": "Fiscalía General del Estado",
    "cedh": "Comisión estatal de derechos humanos",
}


def ficha(n):
    """Lo que hoy dice el catálogo, con su evidencia: así quien verifica sabe
    qué nombres solo constan en prensa y qué correos no tienen página."""
    c, titular = n["contacto"], n.get("titular")
    datos = {
        "id": n["id"], "nombre": n["nombre"], "rol": n.get("rol"),
        "titular_catalogo": titular,
        "titular_estado": n["titular_estado"] if titular else None,
        "fuente_url": n.get("fuente_url") if titular else None,
        "vigente_hasta": n.get("vigente_hasta"),
        "en_funciones": n.get("en_funciones"),
        "email_catalogo": c.get("email"),
        "email_estado": c["email_estado"] if c.get("email") else None,
        "sitio": c.get("sitio"), "poblacion": n.get("poblacion")}
    return {k: v for k, v in datos.items() if v}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--salida", required=True)
    p.add_argument("--por-lote", type=int, default=14)
    p.add_argument("--pendientes", type=int, default=12,
                   help="mínimo de municipios sin titular por estado")
    p.add_argument("--poblacion", type=int, default=100000,
                   help="incluye todos los pendientes con al menos esta población")
    a = p.parse_args()
    with open(CATALOGO, encoding="utf-8") as f:
        doc = json.load(f)
    os.makedirs(a.salida, exist_ok=True)
    indice, fuera = [], 0
    for clave, estado in sorted(doc["entidades"].items()):
        nodos = [n for n in doc["nodos_federales_estatales"]
                 if n["id"].startswith(f"ent-{clave}")]
        ids = {n["id"] for n in nodos}
        equivalentes = {"educacion": "seceducacion", "salud": "secsalud",
                        "seguridad": "secseguridad", "movilidad": "secmovilidad"}
        faltan = [{"id": f"ent-{clave}-{k}", "nombre": f"{v} ({estado})"}
                  for k, v in DEPENDENCIAS.items()
                  if f"ent-{clave}-{k}" not in ids
                  and f"ent-{clave}-{equivalentes.get(k)}" not in ids]
        lotes = [("estatal", [ficha(n) for n in nodos] + faltan)]
        muns = [m for m in doc["municipios"] if m["clave_entidad"] == clave]
        muns.sort(key=lambda m: -(m.get("poblacion") or 0))
        con = [m for m in muns if m.get("titular")]
        sin = [m for m in muns if not m.get("titular")]
        n = max(a.pendientes, sum((m.get("poblacion") or 0) >= a.poblacion for m in sin))
        fuera += len(sin[n:])
        elegidos = [ficha(m) for m in con + sin[:n]]
        for i in range(0, len(elegidos), a.por_lote):
            lotes.append((f"municipal-{i // a.por_lote + 1}", elegidos[i:i + a.por_lote]))
        for tipo, registros in lotes:
            nombre = f"{clave}-{tipo}"
            ruta = os.path.join(a.salida, nombre + ".json")
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump({"estado": estado, "clave": clave, "lote": nombre,
                           "registros": registros}, f, ensure_ascii=False, indent=1)
            indice.append({"lote": nombre, "estado": estado, "clave": clave,
                           "ruta": os.path.abspath(ruta), "registros": len(registros),
                           "ids": [r["id"] for r in registros]})
    with open(os.path.join(a.salida, "indice.json"), "w", encoding="utf-8") as f:
        json.dump(indice, f, ensure_ascii=False)
    print(f"{len(indice)} lotes, {sum(x['registros'] for x in indice)} registros; "
          f"{fuera} municipios sin titular quedan fuera de esta ronda")


if __name__ == "__main__":
    main()
