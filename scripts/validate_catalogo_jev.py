#!/usr/bin/env python3
"""Valida catalogo_jev.json contra personas, nodos nacionales y ontología."""
import gzip, json, os, re, sys
RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "src"))
from mcp_ciudadano_mexico.competencia import TEMAS  # noqa: E402

def main():
    errores, avisos = [], []
    doc = json.load(open(os.path.join(RAIZ, "src/mcp_ciudadano_mexico/catalogo_jev.json"), encoding="utf-8"))
    personas = json.load(open(os.path.join(RAIZ, "src/mcp_ciudadano_mexico/personas.json"), encoding="utf-8"))["personas"]
    with gzip.open(os.path.join(RAIZ, "src/mcp_ciudadano_mexico/catalogo_nacional.json.gz"), "rt", encoding="utf-8") as f:
        nacional = json.load(f)
    nodos_origen = nacional["nodos_federales_estatales"] + nacional["municipios"] + nacional["colonias"]

    if len(doc["nodos"]) != 2753 or len(nodos_origen) != 2753:
        errores.append(f"nodos {len(doc['nodos'])} vs origen {len(nodos_origen)} (esperado 2753)")
    if {n["id"] for n in doc["nodos"]} != {n["id"] for n in nodos_origen}:
        errores.append("ids de nodos no coinciden con catálogo nacional")
    if len(personas) != 98:
        errores.append(f"personas.json {len(personas)} != 98")
    func_ids = {f["id"] for f in doc["funcionarios"]}
    if not {p["id"] for p in personas} <= func_ids:
        errores.append("faltan personas de personas.json en funcionarios Jev")
    if set(doc["temas"][0].keys()) < {"id"} or {t["id"] for t in doc["temas"]} != set(TEMAS):
        errores.append("temas Jev no coinciden con ontología competencia.TEMAS")
    for t in doc["temas"]:
        if len(t["palabras_clave"]) < 15: errores.append(f"tema {t['id']} pocas palabras")
        if not t["ejemplos_ciudadano"] or not t["anti_ejemplos"]: errores.append(f"tema {t['id']} sin ejemplos/anti")
        if not all(i in func_ids for i in t["funcionarios_enlazados_ids"]):
            errores.append(f"tema {t['id']} enlaza funcionario inexistente")
        if not t["ruta"]["directo"] or not t["ruta"]["coadyuvante"] or not t["ruta"]["control_escalamiento"]:
            errores.append(f"tema {t['id']} ruta incompleta")
    for f in doc["funcionarios"]:
        if not f["nombre"] or not f["rol"] or not f["fuente"] or not f["verificado_en"]:
            errores.append(f"funcionario {f['id']} sin nombre/rol/fuente/fecha")
        email = f["contacto"]["email_institucional"]
        if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            errores.append(f"funcionario {f['id']} email inválido")
        if f["contacto"]["cuenta_publica_institucional"]:
            avisos.append(f"cuenta pública cargada, verificar fuente oficial: {f['id']}")
    for n in doc["nodos"]:
        if n["titular"] and n["titular_id"] not in func_ids:
            errores.append(f"nodo {n['id']} titular sin funcionario enlazado")
        if not n["titular"] and n["titular_estado"] != "pendiente_verificacion":
            errores.append(f"nodo {n['id']} sin titular pero no pendiente")
    q = doc["preguntas_jev"]
    if q["proveedor"]["modelo"] != "typesafe/jev-1.16": errores.append("modelo Jev incorrecto")
    if q["proveedor"]["endpoint_principal"] != "https://openrouter.ai/api/v1/decisions": errores.append("endpoint principal incorrecto")
    if q["proveedor"]["endpoint_alternativo_systemone"] != "https://openrouter.ai/api/v1/systemone": errores.append("endpoint alternativo incorrecto")
    for nombre, pregunta in q["etapa1"]["questions"].items():
        if pregunta["type"] == "choice" and not (2 <= len(pregunta["criteria"]) <= 255):
            errores.append(f"Choice {nombre} fuera de 2..255 opciones")
        if pregunta["type"] == "score" and not (2 <= len(pregunta["criteria"]) <= 10):
            errores.append(f"Score {nombre} fuera de 2..10 niveles")
        if pregunta["type"] not in ("choice", "score", "noul"):
            errores.append(f"pregunta {nombre} tipo inválido")
    texto = json.dumps(doc, ensure_ascii=False)
    if re.search(r"sk-or-[A-Za-z0-9]", texto) or "OPENROUTER_API_KEY=" in texto.replace("OPENROUTER_API_KEY en", ""):
        errores.append("posible llave en catálogo")
    cob = doc["cobertura"]
    reales = {"temas": len(doc["temas"]), "roles": len(doc["roles"]),
              "palabras_clave": sum(len(t["palabras_clave"]) for t in doc["temas"]),
              "funcionarios_enlazados": len(doc["funcionarios"]),
              "nodos_nacionales": len(doc["nodos"]),
              "nodos_titular_pendiente": sum(1 for n in doc["nodos"] if not n["titular"])}
    for k, v in reales.items():
        if cob[k] != v: errores.append(f"cobertura {k} {cob[k]} != real {v}")
    print(json.dumps({"ok": not errores, "errores": errores, "avisos": avisos, **reales,
                      "funcionarios_personas_json": sum(1 for f in doc["funcionarios"] if f["en_personas_json"]),
                      "pendientes": cob["pendientes"]}, ensure_ascii=False, indent=1))
    return 1 if errores else 0

if __name__ == "__main__":
    raise SystemExit(main())
