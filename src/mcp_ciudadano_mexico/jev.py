"""Jev (TypeSafe) vía OpenRouter + fallback por palabras clave.

Modelo: typesafe/jev-1.16. Endpoint principal OpenRouter decisions,
alternativo systemone. La llave vive SOLO en OPENROUTER_API_KEY
(entorno local o Vercel); nunca en repo, chat ni cliente público.
Sin llave, con error o baja confianza: fallback determinista por
palabras clave del catalogo_jev.json. Jev decide tema/nivel/urgencia;
funcionario/contacto/fuente salen del catálogo verificado.
"""
import gzip, json, os, re, unicodedata, urllib.error, urllib.request

MODELO = "typesafe/jev-1.16"
ENDPOINT = "https://openrouter.ai/api/v1/decisions"
ENDPOINT_ALT = "https://openrouter.ai/api/v1/systemone"
UMBRAL_CONFIANZA = 0.60
_cache = None

def _norm(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", t).strip()

def cargar_catalogo_jev():
    global _cache
    if _cache is None:
        base = os.path.join(os.path.dirname(__file__), "catalogo_jev.json")
        ruta = base + ".gz" if os.path.exists(base + ".gz") else base
        opener = gzip.open if ruta.endswith(".gz") else open
        with opener(ruta, "rt", encoding="utf-8") as f:
            _cache = json.load(f)
    return _cache

def resumen_catalogo_jev():
    c = cargar_catalogo_jev()["cobertura"]
    return {k: c[k] for k in ("version_catalogo_jev", "generado_en", "temas", "roles",
            "palabras_clave", "ejemplos_ciudadano", "anti_ejemplos",
            "funcionarios_enlazados", "funcionarios_en_personas_json",
            "funcionarios_solo_en_nodo_nacional", "funcionarios_con_correo_institucional",
            "nodos_nacionales", "nodos_por_nivel", "nodos_con_titular",
            "nodos_titular_pendiente", "pendientes", "nota")} | {
            "proveedor_jev": cargar_catalogo_jev()["preguntas_jev"]["proveedor"],
            "llave_configurada": bool(os.environ.get("OPENROUTER_API_KEY")),
            "jev_habilitado": os.environ.get("MCP_JEV_ENABLED") == "1"}

def construir_request(descripcion, estado=None, municipio=None, colonia=None, codigo_postal=None):
    """Request listo para OpenRouter. No incluye llave ni hace la llamada."""
    preguntas = cargar_catalogo_jev()["preguntas_jev"]["etapa1"]["questions"]
    return {"model": MODELO,
            "state": {"descripcion_ciudadano": descripcion, "estado": estado,
                      "municipio": municipio, "colonia": colonia,
                      "codigo_postal": codigo_postal},
            "questions": preguntas}

def candidatos_etapa2(tema, estado=None, municipio=None, limite=255):
    """Choice etapa 2 acotado <=255 desde funcionarios/roles del catálogo."""
    doc = cargar_catalogo_jev()
    cands = []
    for f in doc["funcionarios"]:
        if tema not in f["temas_jev"]:
            continue
        terr = _norm(f.get("territorio"))
        if municipio and _norm(municipio) in terr:
            score = 3
        elif estado and _norm(estado) in terr:
            score = 2
        elif f["nivel"] == "federal":
            score = 1
        else:
            continue
        cands.append((score, f))
    cands.sort(key=lambda x: (-x[0], x[1]["id"]))
    criteria = {f["id"]: f"{f['rol']} — {f['institucion']}, {f.get('territorio')}. Temas: {', '.join(f['temas_jev'])}."
                for _, f in cands[:limite - 1]}
    criteria["sin_candidato_verificado"] = ("No hay candidato verificado para este tema/territorio; "
        "usar rol tipo y oficialía de partes, titular pendiente_verificacion.")
    return {"type": "choice",
            "instructions": "Elige el responsable directo óptimo SOLO entre estas opciones del catálogo verificado.",
            "criteria": criteria, "total_candidatos": len(cands),
            "opciones_enviadas": len(criteria),
            "estrategia_si_excede_255": "Filtrar por estado/municipio y partir en bloques <=255; nunca enviar todos los municipios en un Choice."}

def fallback_palabras_clave(descripcion, estado=None, municipio=None, colonia=None):
    """Scoring determinista con las 492 palabras del catálogo Jev."""
    texto = " " + _norm(descripcion) + " "
    resultados = []
    for t in cargar_catalogo_jev()["temas"]:
        score, hits = 0, []
        for p in t["palabras_clave"]:
            if _norm(p["frase"]) in texto:
                score += p["peso"]; hits.append(p)
        if score:
            resultados.append({"tema": t["id"], "nivel": t["nivel"], "score": score,
                               "palabras_clave_detectadas": hits, "rol_directo": t["rol_directo"],
                               "ruta": t["ruta"], "datos_faltan": t["datos_faltan"],
                               "siguiente_paso": t["siguiente_paso"]})
    resultados.sort(key=lambda x: (-x["score"], x["tema"]))
    principal = resultados[0] if resultados else None
    segundo = resultados[1]["score"] if len(resultados) > 1 else 0
    confianza = ("alta" if principal and principal["score"] >= 12 and principal["score"] - segundo >= 4
                 else "media" if principal and principal["score"] >= 8
                 else "baja" if principal else "sin_coincidencia")
    return {"fuente_decision": "fallback_palabras_clave_catalogo_jev",
            "principal": principal, "alternativas": resultados[1:4], "confianza": confianza}

def clasificar_con_jev(descripcion, estado=None, municipio=None, colonia=None,
                       codigo_postal=None, timeout=20):
    """Llama OpenRouter solo si hay llave en entorno y MCP_JEV_ENABLED=1.

    En cualquier otro caso (sin llave, deshabilitado, error HTTP/red,
    respuesta inválida o confianza < umbral) devuelve fallback.
    Nunca expone la llave en el resultado ni en errores.
    """
    fallback = fallback_palabras_clave(descripcion, estado, municipio, colonia)
    llave = os.environ.get("OPENROUTER_API_KEY")
    if not llave:
        return {**fallback, "jev": {"usado": False, "motivo": "sin OPENROUTER_API_KEY en entorno"}}
    if os.environ.get("MCP_JEV_ENABLED") != "1":
        return {**fallback, "jev": {"usado": False, "motivo": "MCP_JEV_ENABLED != 1 (evita gasto en remoto público)"}}
    req = urllib.request.Request(
        os.environ.get("OPENROUTER_JEV_ENDPOINT", ENDPOINT),
        data=json.dumps(construir_request(descripcion, estado, municipio, colonia, codigo_postal)).encode(),
        headers={"Authorization": f"Bearer {llave}", "Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            datos = json.loads(r.read().decode("utf-8"))
    except Exception as e:  # sin filtrar llave ni headers
        return {**fallback, "jev": {"usado": False, "motivo": f"error OpenRouter: {type(e).__name__}"}}
    answers = datos.get("answers") or {}
    tema = answers.get("tema") or {}
    eleccion, confianza = tema.get("choice"), tema.get("confidence")
    temas_validos = {t["id"] for t in cargar_catalogo_jev()["temas"]}
    if eleccion not in temas_validos or not isinstance(confianza, (int, float)) or confianza < UMBRAL_CONFIANZA:
        return {**fallback, "jev": {"usado": False, "motivo": "baja confianza o tema no válido",
                                     "choice": eleccion, "confidence": confianza,
                                     "modelo_reportado": datos.get("model")}}
    return {"fuente_decision": "jev_openrouter", "tema": eleccion, "confianza_jev": confianza,
            "answers": answers, "modelo_reportado": datos.get("model"),
            "usage": datos.get("usage"), "fallback_comparacion": fallback,
            "nota": "Funcionario/contacto se resuelven desde catalogo_jev.json, no desde Jev."}
