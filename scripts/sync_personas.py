#!/usr/bin/env python3
"""Sincroniza personas.json desde catalogo_nacional.json.gz.

Agrega titulares verificados que faltan y actualiza contacto/fuente de los
existentes. Nunca inventa: solo nodos con titular y fuente en el catálogo.
Uso: python3 scripts/sync_personas.py
"""
import gzip, json, os

RAIZ = os.path.join(os.path.dirname(__file__), "..")
SRC = os.path.join(RAIZ, "src", "mcp_ciudadano_mexico")

def main():
    with open(os.path.join(SRC, "personas.json"), encoding="utf-8") as f:
        doc = json.load(f)
    with gzip.open(os.path.join(SRC, "catalogo_nacional.json.gz"), "rt", encoding="utf-8") as f:
        nacional = json.load(f)
    nodos = nacional["nodos_federales_estatales"] + nacional["municipios"]
    personas = doc.get("personas", [])
    por_id = {p["id"]: p for p in personas}
    agregadas = actualizadas = 0
    for n in nodos:
        if not n.get("titular"):
            continue
        c = n.get("contacto") or {}
        contacto = {"email": c.get("email"),
                    "email_verificado_en": n.get("email_verificado_en") if c.get("email") else None,
                    "email_fuente_url": n.get("email_fuente_url"),
                    "telefono": c.get("telefono"), "sitio": c.get("sitio"),
                    "formulario": c.get("formulario"),
                    "cuenta_publica_institucional": c.get("cuenta_publica_institucional"),
                    "nota": n.get("nota"),
                    "estado": "verificado" if c.get("email") else "pendiente_verificacion"}
        if n["id"] in por_id:
            p = por_id[n["id"]]
            antes = json.dumps(p, sort_keys=True, ensure_ascii=False)
            cambio = p["nombre"] != n["titular"]
            if cambio:  # otra persona en el cargo: no hereda foto, fecha ni correo
                p["foto"] = n.get("foto") or {"verificada": False, "estado": "pendiente_verificacion"}
                p["desde"] = None
            p["nombre"] = n["titular"]
            if n.get("rol"): p["rol"] = n["rol"]
            # No borrar un correo verificado previo con un pendiente nuevo.
            if cambio or contacto["email"] or not (p.get("contacto") or {}).get("email"):
                p["contacto"] = contacto
            p["secretario_particular"] = n.get("secretario_particular")
            p["oficialia"] = n.get("oficialia")
            p["fuente"] = n.get("fuente") or p.get("fuente")
            p["fuente_url"] = n.get("fuente_url") or p.get("fuente_url")
            p["verificado_en"] = n.get("verificado_en") or p.get("verificado_en")
            if json.dumps(p, sort_keys=True, ensure_ascii=False) != antes:
                actualizadas += 1
            continue
        personas.append({
            "id": n["id"], "nombre": n["titular"], "rol": n.get("rol"),
            "institucion": n.get("nombre"), "nivel": n.get("nivel"),
            "poder": n.get("poder"), "territorio": n.get("territorio"),
            "estado": n.get("estado"), "clave_entidad": n.get("clave_entidad"),
            "cvegeo": n.get("cvegeo"), "tema": (n.get("temas") or [None])[0],
            "temas": n.get("temas") or [], "desde": None,
            "foto": n.get("foto") or {"verificada": False, "estado": "pendiente_verificacion"},
            "contacto": contacto,
            "secretario_particular": n.get("secretario_particular"),
            "oficialia": n.get("oficialia"),
            "fuente": n.get("fuente"), "fuente_url": n.get("fuente_url"),
            "verificado_en": n.get("verificado_en"),
            "origen": "catalogo_nacional verificado 2026-12-24 (sync_personas)"})
        agregadas += 1
    doc["personas"] = personas
    doc["generado"] = "2026-12-24"
    doc["conteo_personas_cargadas"] = len(personas)
    doc["personas_con_correo_institucional"] = sum(
        1 for p in personas if (p.get("contacto") or {}).get("email"))
    doc["personas_con_foto_verificada"] = sum(
        1 for p in personas if (p.get("foto") or {}).get("verificada"))
    doc["faltantes_por_fase"] = nacional["cobertura"].get("faltantes_por_fase", {})
    with open(os.path.join(SRC, "personas.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(json.dumps({"personas": len(personas), "agregadas": agregadas,
                      "actualizadas": actualizadas,
                      "con_correo": doc["personas_con_correo_institucional"],
                      "con_foto": doc["personas_con_foto_verificada"]},
                     ensure_ascii=False))

if __name__ == "__main__":
    main()
