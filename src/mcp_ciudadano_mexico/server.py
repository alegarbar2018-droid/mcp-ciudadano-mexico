"""Servidor MCP (stdio, JSON-RPC 2.0, mensajes delimitados por línea).

Sin dependencias externas: solo biblioteca estándar de Python.
No envía mensajes reales a autoridades; prepara borradores y registra
envíos/respuestas que la persona ciudadana confirma.
"""

import json
import sys

from . import __version__
from .store import Almacen, ErrorDominio

PROTOCOL_VERSION = "2024-11-05"


def _tool(nombre, descripcion, propiedades, requeridas=None):
    return {
        "name": nombre,
        "description": descripcion,
        "inputSchema": {
            "type": "object",
            "properties": propiedades,
            "required": requeridas or [],
            "additionalProperties": False,
        },
    }


TOOLS = [
    _tool("buscar_responsable",
          "Busca personas/instituciones responsables por problema, palabras clave, tema, nivel o territorio. "
          "Devuelve titular verificado si consta, rol, contacto institucional o pendiente, score y fuente. Sin inventar.",
          {"consulta": {"type": "string"},
           "tema": {"type": "string"},
           "nivel": {"type": "string",
                     "enum": ["federal", "estatal", "municipal"]},
           "estado": {"type": "string"},
           "municipio": {"type": "string"},
           "colonia": {"type": "string"},
           "limite": {"type": "integer", "minimum": 1, "maximum": 50}}),
    _tool("identificar_competencia",
          "Si algo está mal, identifica responsable directo óptimo por palabras clave/sinónimos es-MX, "
          "con coadyuvante, órgano de control/escalamiento, ruta de presión institucional segura (solo etiquetas institucionales verificadas), canal verificado o pendiente, por qué, confianza, datos faltantes, siguiente paso y cobertura nacional.",
          {"descripcion": {"type": "string"},
           "estado": {"type": "string"},
           "municipio": {"type": "string"},
           "colonia": {"type": "string"},
           "codigo_postal": {"type": "string"},
           "latitud": {"type": "number"}, "longitud": {"type": "number"},
           "seccion_electoral": {"type": "string"},
           "distrito_federal": {"type": "string"},
           "distrito_local": {"type": "string"},
           "permiso_ubicacion": {"type": "boolean"},
           "precision_ubicacion": {"type": "string",
             "enum": ["exacta_pin", "colonia", "municipio", "manual"]}},
          ["descripcion"]),
    _tool("cobertura_catalogo",
          "Conteos honestos del catálogo nacional por nivel/estado: nodos cargados vs titular/correo/foto/cuenta pendientes, capitales/grandes prioritarios y faltantes por fase. Sin inventar.",
          {"estado": {"type": "string"},
           "nivel": {"type": "string",
                     "enum": ["federal", "estatal", "municipal", "colonia"]}}),
    _tool("catalogo_jev",
          "Catálogo Jev TypeSafe vía OpenRouter (typesafe/jev-1.16): resumen de temas/roles/palabras/funcionarios/nodos, request Choice/Score/Noul listo sin llave y clasificación con fallback palabras clave si no hay OPENROUTER_API_KEY en entorno, está deshabilitado, hay error o baja confianza. No expone llave.",
          {"descripcion": {"type": "string"}, "estado": {"type": "string"},
           "municipio": {"type": "string"}, "colonia": {"type": "string"},
           "codigo_postal": {"type": "string"}, "tema": {"type": "string"}}),
    _tool("crear_borrador",
          "Crea un borrador de petición/propuesta/reporte/sugerencia para "
          "revisión humana. No envía nada.",
          {"tipo": {"type": "string",
                    "enum": ["arreglar", "proponer", "reportar", "sugerir",
                             "informacion", "audiencia"]},
           "descripcion": {"type": "string"},
           "responsable_id": {"type": "string"},
           "nombre_solicitante": {"type": "string"},
           "ubicacion": {"type": "string"}},
          ["tipo", "descripcion"]),
    _tool("crear_caso",
          "Crea un caso ciudadano en estado borrador. Acepta "
          "idempotency_key para evitar duplicados.",
          {"tipo": {"type": "string",
                    "enum": ["arreglar", "proponer", "reportar", "sugerir",
                             "informacion", "audiencia"]},
           "titulo": {"type": "string"},
           "descripcion": {"type": "string"},
           "tema": {"type": "string"},
           "responsable_id": {"type": "string"},
           "estado": {"type": "string"},
           "municipio": {"type": "string"},
           "seccion": {"type": "string"},
           "idempotency_key": {"type": "string"}},
          ["tipo", "titulo", "descripcion"]),
    _tool("registrar_envio",
          "Registra que la persona ciudadana envió el caso por un canal "
          "oficial. Requiere confirmacion_humana=true. El servidor no "
          "envía mensajes reales.",
          {"caso_id": {"type": "string"},
           "canal": {"type": "string"},
           "folio": {"type": "string"},
           "confirmacion_humana": {"type": "boolean"},
           "idempotency_key": {"type": "string"}},
          ["caso_id", "canal", "confirmacion_humana"]),
    _tool("registrar_respuesta",
          "Registra una respuesta recibida. Un acuse automático o acuse con "
          "folio NO cuenta como respuesta válida.",
          {"caso_id": {"type": "string"},
           "tipo_respuesta": {"type": "string",
                              "enum": ["acuse_automatico", "acuse_con_folio",
                                       "respuesta_sustantiva", "resolucion",
                                       "negativa_fundada", "canalizacion"]},
           "resumen": {"type": "string"},
           "idempotency_key": {"type": "string"}},
          ["caso_id", "tipo_respuesta"]),
    _tool("consultar_caso",
          "Consulta un caso con su historial de eventos y respuestas.",
          {"caso_id": {"type": "string"}}, ["caso_id"]),
    _tool("estadisticas_publicas",
          "Cuenta pública y transparente: casos enviados, respondidos, "
          "resueltos y vencidos, con las mismas métricas para todas las "
          "instituciones. Sin datos personales.",
          {"nivel": {"type": "string",
                     "enum": ["federal", "estatal", "municipal"]},
           "institucion": {"type": "string"},
           "tema": {"type": "string"},
           "estado": {"type": "string"},
           "municipio": {"type": "string"}}),
]


class ServidorMCP:
    def __init__(self, almacen=None):
        self.almacen = almacen or Almacen()

    def _llamar_herramienta(self, nombre, args):
        a = self.almacen
        metodos = {
            "buscar_responsable": a.buscar_responsable,
            "identificar_competencia": a.identificar_competencia,
            "cobertura_catalogo": a.cobertura_catalogo,
            "catalogo_jev": a.catalogo_jev,
            "crear_borrador": a.crear_borrador,
            "crear_caso": a.crear_caso,
            "registrar_envio": a.registrar_envio,
            "registrar_respuesta": a.registrar_respuesta,
            "consultar_caso": a.consultar_caso,
            "estadisticas_publicas": a.estadisticas_publicas,
        }
        if nombre not in metodos:
            raise ErrorDominio(f"herramienta no encontrada: {nombre}")
        return metodos[nombre](**args)

    def procesar(self, mensaje):
        metodo = mensaje.get("method")
        id_ = mensaje.get("id")
        params = mensaje.get("params") or {}
        if metodo == "initialize":
            resultado = {
                "protocolVersion": params.get("protocolVersion",
                                              PROTOCOL_VERSION),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "mcp-ciudadano-mexico",
                               "version": __version__},
            }
        elif metodo in ("notifications/initialized", "notifications/cancelled"):
            return None
        elif metodo == "ping":
            resultado = {}
        elif metodo == "tools/list":
            resultado = {"tools": TOOLS}
        elif metodo == "tools/call":
            try:
                datos = self._llamar_herramienta(
                    params.get("name"), params.get("arguments") or {})
                resultado = {
                    "content": [{"type": "text",
                                 "text": json.dumps(datos,
                                                    ensure_ascii=False,
                                                    indent=2)}],
                    "structuredContent": datos,
                    "isError": False,
                }
            except (ErrorDominio, TypeError) as exc:
                resultado = {
                    "content": [{"type": "text",
                                 "text": json.dumps(
                                     {"error": str(exc)},
                                     ensure_ascii=False)}],
                    "isError": True,
                }
        else:
            if id_ is None:
                return None
            return {"jsonrpc": "2.0", "id": id_,
                    "error": {"code": -32601,
                              "message": f"método no soportado: {metodo}"}}
        if id_ is None:
            return None
        return {"jsonrpc": "2.0", "id": id_, "result": resultado}

    def servir_stdio(self, entrada=None, salida=None):
        entrada = entrada or sys.stdin
        salida = salida or sys.stdout
        for linea in entrada:
            linea = linea.strip()
            if not linea:
                continue
            try:
                mensaje = json.loads(linea)
            except json.JSONDecodeError as exc:
                respuesta = {"jsonrpc": "2.0", "id": None,
                             "error": {"code": -32700,
                                       "message": f"JSON inválido: {exc}"}}
                salida.write(json.dumps(respuesta, ensure_ascii=False) + "\n")
                salida.flush()
                continue
            respuesta = self.procesar(mensaje)
            if respuesta is not None:
                salida.write(json.dumps(respuesta, ensure_ascii=False) + "\n")
                salida.flush()


def main():
    ServidorMCP().servir_stdio()


if __name__ == "__main__":
    main()
