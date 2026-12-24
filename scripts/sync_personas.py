#!/usr/bin/env python3
"""Genera personas.json desde cero y completa los conteos de cobertura.

personas.json es solo salida: una persona por cada nodo con titular más las
áreas de Nezahualcóyotl de data/personas_mapa.json. Como no se lee la versión
anterior, un titular retirado o un correo borrado en data/ desaparece aquí.
Uso: python3 scripts/sync_personas.py (después de build_catalogo_nacional.py)
"""
import json
import os

from build_catalogo_nacional import SALIDA as CATALOGO, escribir, leer
from fuentes import ESTADOS, SRC, estado_email, estado_titular, norm

PERSONAS = os.path.join(SRC, "personas.json")


def contacto_persona(c, estado, nota):
    return {**{k: c.get(k) for k in (
                "email", "email_uso", "email_verificado_en", "email_fuente_url",
                "telefono", "sitio", "formulario", "cuenta_publica_institucional")},
            "nota": nota, "email_estado": estado,
            "estado": estado}  # nombre anterior de email_estado


def persona_de_nodo(n, del_mapa):
    """del_mapa: la misma ficha en personas_mapa.json, o None."""
    m = del_mapa or {}
    misma = norm(m.get("nombre")) == norm(n["titular"])
    temas = n.get("temas") or []
    return {
        "id": n["id"], "nombre": n["titular"],
        "titular_estado": n["titular_estado"], "rol": n.get("rol"),
        "institucion": m.get("institucion") or n["nombre"],
        "nivel": n["nivel"], "poder": m.get("poder") or n.get("poder"),
        "territorio": n.get("territorio"), "estado": n.get("estado"),
        "clave_entidad": n.get("clave_entidad"), "cvegeo": n.get("cvegeo"),
        "tema": m.get("tema") or (temas[0] if temas else None), "temas": temas,
        "desde": m.get("desde") if misma else None,
        "vigente_hasta": n.get("vigente_hasta"),
        "en_funciones": n.get("en_funciones"), "foto": n["foto"],
        "contacto": contacto_persona(
            n["contacto"], n["contacto"]["email_estado"], n.get("nota")),
        "secretario_particular": n.get("secretario_particular"),
        "oficialia": n.get("oficialia"),
        "fuente": n.get("fuente"), "fuente_url": n.get("fuente_url"),
        "verificado_en": n.get("verificado_en"),
        "origen": m.get("origen") or "catalogo_nacional"}


def persona_de_area(p):
    """Área municipal del piloto: no tiene nodo propio en el catálogo."""
    c, clave = p["contacto"], p["id"][4:6]
    estado = estado_email(c["email"], c.get("email_fuente_url"),
                          c.get("email_verificado_en"), c.get("email_estado"))
    return {**p, "titular_estado": estado_titular(p["nombre"], p["fuente_url"]),
            "estado": ESTADOS[clave], "clave_entidad": clave,
            "foto": {"verificada": False, "estado": "pendiente_verificacion"},
            "contacto": contacto_persona(c, estado, c.get("nota"))}


def generar_personas(nacional, mapa):
    """Primero las del mapa, en su orden; después los demás titulares."""
    nodos = {n["id"]: n for n in
             nacional["nodos_federales_estatales"] + nacional["municipios"]
             if n.get("titular")}
    personas = []
    for p in mapa:
        if "-area-" in p["id"]:
            personas.append(persona_de_area(p))
        elif p["id"] in nodos:
            personas.append(persona_de_nodo(nodos.pop(p["id"]), p))
    return personas + [persona_de_nodo(n, None) for n in nodos.values()]


def contar(personas, campo, valores):
    return {v: sum(campo(p) == v for p in personas) for v in valores}


def conteos(personas):
    """Lo que cobertura dice de personas.json; el validador lo recalcula."""
    correos = contar(personas, lambda p: p["contacto"]["email_estado"],
                     ("verificado", "por_reverificar", "publicado_sin_url"))
    con_correo = sum(correos.values())
    areas = sum("-area-" in p["id"] for p in personas)
    return {
        "personas_verificadas_personas_json": len(personas),
        "personas_por_evidencia": contar(
            personas, lambda p: p["titular_estado"],
            ("verificado", "fuente_secundaria", "pendiente_confirmacion_oficial")),
        "personas_con_correo_institucional": con_correo,
        "correos_por_evidencia": correos,
        "personas_con_foto_verificada": sum(
            p["foto"]["verificada"] for p in personas),
        "nota_correos": (
            f"por_nivel cuenta nodos. personas.json tiene {len(personas)} personas: "
            f"incluye {areas} áreas de Nezahualcóyotl que no son nodos. {con_correo} "
            f"tienen correo institucional y {correos['verificado']} de ellos constan "
            "con URL oficial y fecha."),
        "fuentes": [
            "INEGI Catálogo Único de Claves Geoestadísticas (API gaia)",
            "Space mapa-completo-de-mexico (nodos federales y estatales, colonias "
            "de Nezahualcóyotl con SEPOMEX)",
            f"personas.json ({len(personas)} personas; titular_estado dice con qué "
            "evidencia)",
            "Sitios oficiales citados en fuente_url y email_fuente_url de cada registro"]}


def main(argv=None):
    with open(CATALOGO, encoding="utf-8") as f:
        nacional = json.load(f)
    mapa = leer("personas_mapa.json")
    personas = generar_personas(nacional, mapa["personas"])
    cobertura = nacional["cobertura"]
    cobertura.update(conteos(personas))
    escribir(CATALOGO, nacional)
    doc = {"generado": cobertura["generado_en"],
           "origen": "Generado por scripts/sync_personas.py desde data/",
           "conteo_personas_cargadas": len(personas),
           "personas_con_correo_institucional":
               cobertura["personas_con_correo_institucional"],
           "personas_con_foto_verificada": cobertura["personas_con_foto_verificada"],
           "faltantes_por_fase": cobertura["faltantes_por_fase"],
           "personas": personas}
    with open(PERSONAS, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(json.dumps({k: cobertura[k] for k in (
        "personas_por_evidencia", "correos_por_evidencia",
        "personas_con_foto_verificada")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
