#!/usr/bin/env python3
"""Genera catalogo_jev.json reproducible desde competencia + personas + nodos.

Jev (TypeSafe) vía OpenRouter solo decide tema/nivel/urgencia/riesgo con
opciones acotadas. Los hechos (funcionario, contacto, fuente) salen de este
catálogo, con su nivel de evidencia. Nunca inventa titulares, correos ni
cuentas. Los nodos no se repiten aquí: viven en catalogo_nacional.json.

Uso: python3 scripts/build_catalogo_jev.py (después de sync_personas.py)
"""
import json
import os
from collections import Counter

from build_catalogo_nacional import SALIDA as CATALOGO
from fuentes import SRC, norm
from mcp_ciudadano_mexico.competencia import TEMAS
from sync_personas import PERSONAS

VERSION = "0.5.0"
SALIDA = os.path.join(SRC, "catalogo_jev.json")

# Persona -> temas Jev (solo enlace de competencia, no inventa funciones nuevas)
PERSONA_TEMAS = {
    "anticorrupcion": ["corrupcion", "transparencia"], "atdt": [],
    "bienestar": ["programas_sociales"],
    "cfe": ["electricidad"], "cndh": ["derechos_humanos", "discriminacion"],
    "cofepris": ["salubridad"], "conagua": ["agua_federal", "medio_ambiente"],
    "conamed": ["salud"], "condusef": ["servicios_financieros"],
    "crt": ["telecom"], "diputados": ["transparencia"],
    "fgr": ["justicia", "extorsion", "hidrocarburos", "corrupcion"],
    "ifdp": ["justicia"], "imss": ["salud", "seguridad_social"],
    "ine": ["elecciones"], "inegi": ["transparencia"],
    "issste": ["salud", "seguridad_social"],
    "mujeres": ["violencia_familiar"], "prodecon": ["impuestos_federales"],
    "profeco": ["consumo", "telecom", "gas"],
    "profedet": ["laboral", "seguridad_social"],
    "profepa": ["medio_ambiente"], "renapo": ["curp"], "salud": ["salud"],
    "scjn": ["derechos_humanos", "justicia"], "sedatu": [],
    "segob": ["derechos_humanos"], "semarnat": ["medio_ambiente"],
    "senado": ["transparencia"], "sener": ["electricidad", "hidrocarburos"],
    "sep": ["escuela"], "shcp": ["impuestos_federales"],
    "sict": ["carreteras_federales"], "sre": ["pasaporte"],
    "sspc": ["extorsion"], "stps": ["laboral"],
    "transparencia-pueblo": ["transparencia"],
}
MUNICIPAL_TEMAS = [
    "agua_municipal", "drenaje", "alumbrado", "baches", "basura",
    "seguridad_local", "licencias_locales", "ruido", "poda", "predial",
    "parques_mercados", "transparencia", "vialidad", "fauna",
    "proteccion_civil", "gas"]
# Ids "mun-CVEGEO-area-<clave>".
AREA_TEMAS = {
    "odapas": ["agua_municipal", "drenaje"],
    "servicios-publicos": ["alumbrado", "basura", "parques_mercados"],
    "obras-publicas": ["baches"], "seguridad": ["seguridad_local"],
    "movilidad": ["transporte", "vialidad"], "desarrollo-urbano": ["licencias_locales"],
    "medio-ambiente": ["ruido", "poda", "medio_ambiente"],
    "contraloria": ["corrupcion"],
    "transparencia": ["transparencia"], "tesoreria": ["predial"],
    "educacion": ["escuela"], "derechos-humanos": ["derechos_humanos"]}
# Ids "ent-CLAVE-<organo>"; el gobierno estatal no lleva órgano.
ESTATAL_TEMAS = {
    "": ["escuela", "salud", "transporte", "registro_civil",
         "carreteras_estatales"],
    "congreso": ["transparencia"], "judicial": ["justicia"],
    "seceducacion": ["escuela"],
    "secsalud": ["salud", "salud_mental", "salubridad"],
    "secseguridad": ["seguridad_local"], "secmovilidad": ["transporte"],
    "contraloria": ["corrupcion", "transparencia"]}


def slug(t):
    return norm(t).replace(" ", "-") or "sin-rol"


def temas_de_persona(p):
    propios = [t for t in p.get("temas") or [] if t in TEMAS]
    if p["nivel"] == "federal":
        return PERSONA_TEMAS.get(p["id"], propios)
    if p["nivel"] == "estatal":
        return ESTATAL_TEMAS.get(p["id"][7:], propios)
    _, area, clave = p["id"].partition("-area-")
    return AREA_TEMAS.get(clave, []) if area else MUNICIPAL_TEMAS


def contacto_norm(c):
    cuenta = c.get("cuenta_publica_institucional")
    return {"email_institucional": c.get("email"),
            "email_estado": c["email_estado"],
            "email_uso": c.get("email_uso"),
            "email_fuente_url": c.get("email_fuente_url"),
            "email_verificado_en": c.get("email_verificado_en"),
            "telefono_institucional": c.get("telefono"),
            "sitio_oficial": c.get("sitio"),
            "formulario_oficial": c.get("formulario"),
            "cuenta_publica_institucional": cuenta,
            "cuenta_estado": "verificado" if cuenta else "pendiente_verificacion",
            "nota": c.get("nota")}


def funcionario(p, ids_nodos):
    return {
        "id": p["id"], "nombre": p["nombre"],
        "titular_estado": p["titular_estado"],
        "rol": p["rol"], "rol_id": slug(p["rol"]),
        "institucion": p["institucion"], "nivel": p["nivel"],
        "poder": p.get("poder"), "territorio": p.get("territorio"),
        "tema_catalogo": p.get("tema"), "temas_jev": temas_de_persona(p),
        "nodo_id": p["id"] if p["id"] in ids_nodos else None,
        "en_personas_json": True, "desde": p.get("desde"),
        "vigente_hasta": p.get("vigente_hasta"),
        "en_funciones": p.get("en_funciones"),
        "foto": p.get("foto"), "contacto": contacto_norm(p["contacto"]),
        "fuente": p.get("fuente"), "fuente_url": p.get("fuente_url"),
        "verificado_en": p.get("verificado_en"), "origen": p.get("origen")}


def tema_jev(tid, funcionarios):
    t = TEMAS[tid]
    enlazados = [f["id"] for f in funcionarios if tid in f["temas_jev"]]
    return {
        "id": tid, "nivel": t["nivel"], "rol_directo": t["rol"],
        "rol_directo_id": slug(t["rol"]),
        "institucion_tipo": t["institucion"],
        "competencias": t["competencias"], "fundamento": t["fundamento"],
        "palabras_clave": [
            {"frase": frase, "peso": peso}
            for peso, frases in t["claves"].items() for frase in frases],
        "ejemplos_ciudadano": t["ejemplos"],
        "anti_ejemplos": t["anti_ejemplos"],
        "ruta": {"directo": t["rol"], "coadyuvante": t["coadyuvante"],
                 "control_escalamiento": t["control"]},
        "datos_faltan": t["datos_faltan"],
        "siguiente_paso": t["siguiente_paso"],
        "territorio_requerido": (
            ["estado", "municipio"] if t["nivel"] != "federal" else []),
        "funcionarios_enlazados_ids": enlazados,
        "funcionarios_enlazados": len(enlazados)}


def lista_roles(temas, funcionarios, nodos):
    roles = {}

    def agregar(nombre, tipo, nivel, tema=None, funcionario_id=None, nodos=0):
        if not nombre:
            return
        r = roles.setdefault(slug(nombre), {
            "id": slug(nombre), "nombre": nombre, "tipos": set(),
            "niveles": set(), "temas_jev": set(), "nodos": 0,
            "funcionarios_ids": set()})
        r["tipos"].add(tipo)
        r["niveles"].add(nivel)
        r["nodos"] += nodos
        if tema:
            r["temas_jev"].add(tema)
        if funcionario_id:
            r["funcionarios_ids"].add(funcionario_id)

    for t in temas:
        agregar(t["rol_directo"], "directo_tema", t["nivel"], t["id"])
        for tipo in ("coadyuvante", "control_escalamiento"):
            agregar(t["ruta"][tipo], tipo, t["nivel"], t["id"])
    for f in funcionarios:
        for tid in f["temas_jev"] or [None]:
            agregar(f["rol"], "funcionario", f["nivel"], tid, f["id"])
    for n in nodos:
        agregar(n.get("rol"), "nodo_nacional", n["nivel"], nodos=1)
    return [{k: sorted(v) if isinstance(v, set) else v for k, v in r.items()}
            for _, r in sorted(roles.items())]


def cobertura_jev(temas, roles, funcionarios, nacional):
    """Los conteos de nodos se toman de la cobertura nacional: una sola cuenta."""
    origen = nacional["cobertura"]
    niveles = origen["por_nivel"]
    pendientes = {f"{nivel}_{campo}": c[campo]
                  for nivel, c in sorted(niveles.items())
                  for campo in ("correo_pendiente", "cuenta_pendiente",
                                "titular_pendiente") if c[campo]}
    return {
        "version_catalogo_jev": VERSION, "generado_en": origen["generado_en"],
        "temas": len(temas), "roles": len(roles),
        "palabras_clave": sum(len(t["palabras_clave"]) for t in temas),
        "ejemplos_ciudadano": sum(len(t["ejemplos_ciudadano"]) for t in temas),
        "anti_ejemplos": sum(len(t["anti_ejemplos"]) for t in temas),
        "funcionarios_enlazados": len(funcionarios),
        "funcionarios_en_personas_json": len(funcionarios),
        "funcionarios_solo_en_nodo_nacional": 0,
        "funcionarios_por_evidencia": dict(sorted(
            Counter(f["titular_estado"] for f in funcionarios).items())),
        "funcionarios_con_correo_institucional": sum(
            bool(f["contacto"]["email_institucional"]) for f in funcionarios),
        "nodos_nacionales": origen["total_nodos"],
        "nodos_por_nivel": {k: c["nodos"] for k, c in niveles.items()},
        "nodos_con_titular": sum(c["con_titular"] for c in niveles.values()),
        "nodos_titular_pendiente": sum(
            c["titular_pendiente"] for c in niveles.values()),
        "pendientes": pendientes, "cobertura_nacional_origen": origen,
        "nota": "Completo en estructura y territorio. titular_estado y email_estado "
                "dicen con qué evidencia consta cada nombre y correo; lo que falta "
                "queda pendiente_verificacion. Nunca inventado."}


def preguntas_jev(temas):
    tema_criteria = {t["id"]: (
        f"{t['rol_directo']}. Competencias: {'; '.join(t['competencias'])}. "
        f"Palabras: {', '.join(p['frase'] for p in t['palabras_clave'][:14])}. "
        f"Ejemplo: {t['ejemplos_ciudadano'][0]} "
        f"No usar si: {t['anti_ejemplos'][0]}") for t in temas}
    tema_criteria["otro_no_claro"] = (
        "El problema no encaja en ningún tema o falta información para "
        "clasificar. No adivinar.")
    return {
      "proveedor": {"via": "OpenRouter", "modelo": "typesafe/jev-1.16",
        "endpoint_principal": "https://openrouter.ai/api/v1/decisions",
        "endpoint_alternativo_systemone": "https://openrouter.ai/api/v1/systemone",
        "llave_env": "OPENROUTER_API_KEY",
        "nota_llave": "Solo variable de entorno local o Vercel. Nunca en repo, chat ni cliente público."},
      "limites": {"choice_max_opciones": 255, "score_niveles": [2, 10],
        "estrategia_dos_etapas": [
          "Etapa 1: Choice tema (<=255), nivel, tipo_caso + Score urgencia + Noul riesgo/falta_territorio/corrupcion.",
          "Etapa 2: con tema+territorio, Choice rol/funcionario solo entre candidatos del catálogo para ese tema y territorio.",
          "Si candidatos >255 (ej. municipios de Oaxaca 570): partir por estado y luego por bloques alfabéticos/de población <=255, o filtrar primero por estado/municipio declarado; nunca mandar 2,478 municipios en un Choice.",
          "Si confianza Choice <0.60 o tema=otro_no_claro: fallback palabras clave + pedir territorio/dato faltante. Jev no inventa funcionario: el id sale del catálogo."]},
      "etapa1": {
        "state_plantilla": {"descripcion_ciudadano": "<texto>", "estado": "<o null>",
          "municipio": "<o null>", "colonia": "<o null>", "codigo_postal": "<o null>"},
        "questions": {
          "tema": {"type": "choice",
            "instructions": "Clasifica el problema ciudadano de México en UN tema según la competencia que lo resuelve, no según la palabra suelta. Usa anti-ejemplos para desambiguar. Si no encaja o falta información, elige otro_no_claro.",
            "criteria": tema_criteria},
          "nivel": {"type": "choice",
            "instructions": "Nivel de gobierno competente principal para resolverlo.",
            "criteria": {"municipal": "Ayuntamiento/alcaldía u organismo local: agua local, drenaje, alumbrado, baches, basura, licencias, ruido, poda, predial, parques/mercados.",
                         "estatal": "Gobierno/secretaría estatal: educación básica, salud estatal, transporte estatal, registro civil, derechos humanos estatal.",
                         "federal": "Federación: carreteras federales, CFE, telecom, aguas nacionales, transparencia federal.",
                         "compartido_no_claro": "Competencia compartida o falta territorio/institución concreta para decidir."}},
          "tipo_caso": {"type": "choice",
            "instructions": "Qué quiere hacer la persona ciudadana.",
            "criteria": {"arreglar": "Que se repare/resuelva un servicio o daño.", "proponer": "Proponer un proyecto o mejora.",
                         "reportar": "Reportar una falta, delito o irregularidad.", "sugerir": "Sugerencia general.",
                         "informacion": "Pedir información/documentos públicos.", "audiencia": "Pedir audiencia/reunión."}},
          "urgencia": {"type": "score",
            "instructions": "Urgencia práctica del caso para la persona y terceros.",
            "criteria": ["Sin urgencia: trámite o mejora sin daño actual.", "Baja: molestia menor, puede esperar semanas.",
                         "Media: servicio afectado, conviene resolver en días.", "Alta: daño activo, servicio esencial caído o riesgo probable.",
                         "Crítica: peligro inmediato para vida, salud o patrimonio; orientar 911."]},
          "riesgo_inmediato": {"type": "noul",
            "instructions": "Hay peligro inmediato para personas (violencia en curso, cable eléctrico, incendio, emergencia médica, inundación peligrosa).",
            "criteria": {"true": "Peligro ocurriendo o inminente.", "false": "Sin peligro inmediato descrito."}},
          "falta_territorio": {"type": "noul",
            "instructions": "Falta estado/municipio/colonia necesarios para identificar al responsable concreto.",
            "criteria": {"true": "Sin territorio suficiente.", "false": "Territorio suficiente en el state."}},
          "hay_corrupcion": {"type": "noul",
            "instructions": "Se describe soborno, mordida, desvío o abuso de un servidor público.",
            "criteria": {"true": "Corrupción de servidor público descrita.", "false": "No se describe corrupción."}}}},
      "etapa2_plantilla": {
        "descripcion": "Choice de rol/funcionario generado desde catalogo_jev.json filtrando por tema_jev y territorio; opciones = id del catálogo, criteria = rol + institución + territorio + temas. Máximo 255; si excede, dos etapas por estado/bloque.",
        "question": {"type": "choice",
          "instructions": "Elige el responsable directo óptimo SOLO entre estas opciones del catálogo verificado. Si ninguna encaja, elige sin_candidato_verificado.",
          "criteria": {"<funcionario_o_rol_id>": "<rol> — <institucion>, <territorio>. Temas: <temas_jev>.",
                       "sin_candidato_verificado": "No hay candidato verificado en el catálogo para este tema/territorio; usar rol tipo y oficialía de partes, titular pendiente."}}},
      "ejemplo_request_sin_llave": {
        "model": "typesafe/jev-1.16",
        "state": {"descripcion_ciudadano": "La luminaria de mi calle en Prados de Aragón lleva una semana apagada",
                  "estado": "Estado de México", "municipio": "Nezahualcóyotl",
                  "colonia": "Prados de Aragón", "codigo_postal": "57179"},
        "questions": "<etapa1.questions>"}
    }


def construir(nacional, personas):
    nodos = (nacional["nodos_federales_estatales"] + nacional["municipios"]
             + nacional["colonias"])
    ids_nodos = {n["id"] for n in nodos}
    funcionarios = [funcionario(p, ids_nodos) for p in personas]
    temas = [tema_jev(tid, funcionarios) for tid in TEMAS]
    roles = lista_roles(temas, funcionarios, nodos)
    cobertura = cobertura_jev(temas, roles, funcionarios, nacional)
    return {
        "version": VERSION, "generado_en": cobertura["generado_en"],
        "fuentes": {
            "ontologia": "src/mcp_ciudadano_mexico/temas.py",
            "personas": "src/mcp_ciudadano_mexico/personas.json",
            "nacional": "src/mcp_ciudadano_mexico/catalogo_nacional.json"},
        "principios": [
            "Jev decide tema/nivel/urgencia/riesgo; el catálogo pone "
            "funcionario/contacto/fuente.",
            "Sin titulares, correos ni cuentas inventadas; pendiente_verificacion honesto.",
            "Fallback palabras clave si no hay llave, hay error o baja confianza.",
            "No enviar mensajes a autoridades sin aprobación humana del texto exacto."],
        "cobertura": cobertura, "temas": temas, "roles": roles,
        "funcionarios": funcionarios,
        "nodos_referencia": "catalogo_nacional.json",
        "preguntas_jev": preguntas_jev(temas)}


def main(argv=None):
    with open(CATALOGO, encoding="utf-8") as f:
        nacional = json.load(f)
    with open(PERSONAS, encoding="utf-8") as f:
        personas = json.load(f)["personas"]
    doc = construir(nacional, personas)
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(json.dumps({k: doc["cobertura"][k] for k in (
        "temas", "roles", "palabras_clave", "funcionarios_enlazados",
        "nodos_nacionales")}))


if __name__ == "__main__":
    main()
