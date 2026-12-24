"""Clasificación con Jev (TypeSafe) vía OpenRouter, con respaldo local.

La llave vive solo en OPENROUTER_API_KEY; nunca en el repositorio, el chat ni
la respuesta. Sin llave, con error o con poca confianza decide el mismo
puntaje por palabras de competencia.py. Jev solo elige tema, nivel y
urgencia: funcionario, contacto y fuente salen siempre del catálogo.
"""

import json
import os
import urllib.error
import urllib.request

from .catalogo import catalogo_compartido, leer_json
from .competencia import TEMAS, confianza_tema, puntuar

MODELO = "typesafe/jev-1.16"
ENDPOINT = "https://openrouter.ai/api/v1/decisions"
ENDPOINT_ALT = "https://openrouter.ai/api/v1/systemone"
UMBRAL_CONFIANZA = 0.60

_RESUMEN = (
    "version_catalogo_jev", "generado_en", "temas", "roles",
    "palabras_clave", "ejemplos_ciudadano", "anti_ejemplos",
    "funcionarios_enlazados", "funcionarios_en_personas_json",
    "funcionarios_solo_en_nodo_nacional",
    "funcionarios_con_correo_institucional", "nodos_nacionales",
    "nodos_por_nivel", "nodos_con_titular", "nodos_titular_pendiente",
    "pendientes", "nota")


def cargar_catalogo_jev():
    return leer_json("catalogo_jev.json")


def resumen_catalogo_jev():
    doc = cargar_catalogo_jev()
    return {**{k: doc["cobertura"][k] for k in _RESUMEN},
            "proveedor_jev": doc["preguntas_jev"]["proveedor"],
            "llave_configurada": bool(os.environ.get("OPENROUTER_API_KEY")),
            "jev_habilitado": os.environ.get("MCP_JEV_ENABLED") == "1"}


def construir_request(descripcion, estado=None, municipio=None, colonia=None,
                      codigo_postal=None):
    """Petición lista para OpenRouter. No incluye la llave ni la envía."""
    etapa1 = cargar_catalogo_jev()["preguntas_jev"]["etapa1"]
    return {"model": MODELO,
            "state": {"descripcion_ciudadano": descripcion, "estado": estado,
                      "municipio": municipio, "colonia": colonia,
                      "codigo_postal": codigo_postal},
            "questions": etapa1["questions"]}


def _cercania(id_, clave, cvegeo):
    """3 mismo municipio, 2 mismo estado, 1 federal, 0 otro territorio."""
    if id_.startswith("mun-"):
        return 3 if cvegeo and id_[4:9] == cvegeo else 0
    if id_.startswith("ent-"):
        return 2 if clave and id_[4:6] == clave else 0
    return 1


def candidatos_etapa2(tema, estado=None, municipio=None, limite=255):
    """Opciones del catálogo para ese tema y lugar, máximo 255.

    El lugar se compara por clave INEGI, nunca por parecido de nombres.
    """
    lugar = catalogo_compartido().ubicar(estado, municipio)
    clave = lugar["clave"]
    cvegeo = lugar["municipio"] and lugar["municipio"]["cvegeo"]
    candidatos = []
    for f in cargar_catalogo_jev()["funcionarios"]:
        cercania = _cercania(f["id"], clave, cvegeo)
        if tema in f["temas_jev"] and cercania:
            candidatos.append((-cercania, f["id"], f))
    candidatos.sort(key=lambda c: c[:2])
    criteria = {
        id_: f"{f['rol']} — {f['institucion']}, {f.get('territorio')}. "
             f"Temas: {', '.join(f['temas_jev'])}."
        for _, id_, f in candidatos[:limite - 1]}
    criteria["sin_candidato_verificado"] = (
        "No hay candidato en el catálogo para este tema y lugar; usar el rol "
        "y la oficialía de partes, con titular pendiente_verificacion.")
    return {"type": "choice",
            "instructions": "Elige el responsable directo SOLO entre estas "
                            "opciones del catálogo.",
            "criteria": criteria, "total_candidatos": len(candidatos),
            "opciones_enviadas": len(criteria)}


def _tema_con_ruta(resultado):
    datos = TEMAS[resultado["tema"]]
    return {"tema": resultado["tema"], "nivel": datos["nivel"],
            "score": resultado["score"],
            "palabras_clave_detectadas":
                resultado["palabras_clave_detectadas"],
            "rol_directo": datos["rol"],
            "ruta": {"directo": datos["rol"],
                     "coadyuvante": datos["coadyuvante"],
                     "control_escalamiento": datos["control"]},
            "datos_faltan": datos["datos_faltan"],
            "siguiente_paso": datos["siguiente_paso"]}


def fallback_palabras_clave(descripcion):
    """El mismo puntaje que usa identificar_competencia."""
    resultados = puntuar(descripcion)
    return {"fuente_decision": "fallback_palabras_clave_catalogo_jev",
            "principal": (_tema_con_ruta(resultados[0]) if resultados
                          else None),
            "alternativas": [
                {"tema": r["tema"], "score": r["score"]}
                for r in resultados[1:4]],
            "confianza": confianza_tema(resultados)}


def _consultar(peticion, llave, timeout):
    req = urllib.request.Request(
        os.environ.get("OPENROUTER_JEV_ENDPOINT", ENDPOINT),
        data=json.dumps(peticion).encode(),
        headers={"Authorization": f"Bearer {llave}",
                 "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def clasificar_con_jev(descripcion, estado=None, municipio=None, colonia=None,
                       codigo_postal=None, timeout=20):
    """Pregunta a OpenRouter solo con llave y MCP_JEV_ENABLED=1.

    En cualquier otro caso, o si la respuesta no sirve, decide el respaldo.
    """
    respaldo = fallback_palabras_clave(descripcion)

    def sin_jev(motivo, **extra):
        return {**respaldo, "jev": {"usado": False, "motivo": motivo, **extra}}

    llave = os.environ.get("OPENROUTER_API_KEY")
    if not llave:
        return sin_jev("sin OPENROUTER_API_KEY en entorno")
    if os.environ.get("MCP_JEV_ENABLED") != "1":
        return sin_jev("MCP_JEV_ENABLED != 1 (evita gasto en remoto público)")
    peticion = construir_request(descripcion, estado, municipio, colonia,
                                 codigo_postal)
    try:
        datos = _consultar(peticion, llave, timeout)
        respuestas = datos.get("answers") or {}
        tema = respuestas.get("tema") or {}
        eleccion, confianza = tema.get("choice"), tema.get("confidence")
    except Exception as e:  # solo el tipo: el mensaje podría traer la llave
        return sin_jev(f"error OpenRouter: {type(e).__name__}")
    valida = isinstance(eleccion, str) and eleccion in TEMAS
    if (not valida or not isinstance(confianza, (int, float))
            or confianza < UMBRAL_CONFIANZA):
        return sin_jev("baja confianza o tema no válido", choice=eleccion,
                       confidence=confianza,
                       modelo_reportado=datos.get("model"))
    return {"fuente_decision": "jev_openrouter", "tema": eleccion,
            "confianza_jev": confianza, "answers": respuestas,
            "modelo_reportado": datos.get("model"),
            "usage": datos.get("usage"), "fallback_comparacion": respaldo,
            "nota": "Funcionario y contacto salen del catálogo, no de Jev."}
