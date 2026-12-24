#!/usr/bin/env python3
"""Valida catalogo_jev.json contra personas, nodos nacionales y ontología."""
import json
import re

from build_catalogo_jev import SALIDA, TEMAS, construir
from build_catalogo_nacional import SALIDA as CATALOGO
from sync_personas import PERSONAS

PROVEEDOR = {
    "modelo": "typesafe/jev-1.16",
    "endpoint_principal": "https://openrouter.ai/api/v1/decisions",
    "endpoint_alternativo_systemone": "https://openrouter.ai/api/v1/systemone"}


def cargar(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def errores_temas(temas, ids):
    if {t["id"] for t in temas} != set(TEMAS):
        yield "temas Jev no coinciden con ontología competencia.TEMAS"
    for t in temas:
        if len(t["palabras_clave"]) < 15:
            yield f"tema {t['id']} pocas palabras"
        if not t["ejemplos_ciudadano"] or not t["anti_ejemplos"]:
            yield f"tema {t['id']} sin ejemplos/anti"
        if not set(t["funcionarios_enlazados_ids"]) <= ids:
            yield f"tema {t['id']} enlaza funcionario inexistente"
        if not all(t["ruta"].values()):
            yield f"tema {t['id']} ruta incompleta"


def errores_preguntas(preguntas):
    for campo, valor in PROVEEDOR.items():
        if preguntas["proveedor"][campo] != valor:
            yield f"proveedor.{campo} incorrecto"
    limites = {"choice": (2, 255), "score": (2, 10), "noul": (0, 2)}
    for nombre, pregunta in preguntas["etapa1"]["questions"].items():
        if pregunta["type"] not in limites:
            yield f"pregunta {nombre} tipo inválido"
            continue
        minimo, maximo = limites[pregunta["type"]]
        if not minimo <= len(pregunta["criteria"]) <= maximo:
            yield f"pregunta {nombre} fuera de {minimo}..{maximo} opciones"


def revisar(doc, nacional, personas):
    ids = {f["id"] for f in doc["funcionarios"]}
    errores = [*errores_temas(doc["temas"], ids),
               *errores_preguntas(doc["preguntas_jev"])]
    if not personas or ids != {p["id"] for p in personas}:
        errores.append("funcionarios Jev no coinciden con personas.json")
    if re.search(r"sk-or-[A-Za-z0-9]", json.dumps(doc)):
        errores.append("posible llave en catálogo")
    if doc != construir(nacional, personas):
        errores.append("catalogo_jev.json desactualizado: corre scripts/pipeline.py --sin-red")
    return errores


def main():
    doc = cargar(SALIDA)
    errores = revisar(doc, cargar(CATALOGO), cargar(PERSONAS)["personas"])
    print(json.dumps({"ok": not errores, "errores": errores,
                      "funcionarios": len(doc["funcionarios"]),
                      "pendientes": doc["cobertura"]["pendientes"]},
                     ensure_ascii=False, indent=1))
    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
