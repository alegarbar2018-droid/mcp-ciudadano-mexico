"""Servidor MCP (JSON-RPC 2.0) por stdio y base del servidor remoto.

Sin dependencias externas: solo biblioteca estándar de Python.
No envía mensajes reales a autoridades; prepara borradores y registra
envíos y respuestas que la persona ciudadana confirma.
"""

import argparse
import json
import math
import sqlite3
import sys
import traceback

from . import __version__
from .emergencias import MAX_INDICADOS, TIPOS_EMERGENCIA
from .errores import ErrorDominio
from .escritos import INTENSIDADES
from .store import Almacen
from .temas import TEMAS

# De la más nueva a la más antigua. La primera es la que se ofrece cuando el
# cliente pide una que no está aquí.
VERSIONES_PROTOCOLO = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_MENSAJES_POR_LOTE = 20

JSON_INVALIDO = -32700
SOLICITUD_INVALIDA = -32600
METODO_DESCONOCIDO = -32601
PARAMETROS_INVALIDOS = -32602
ERROR_INTERNO = -32603


# --- Esquemas de las herramientas -----------------------------------------

def _texto(descripcion, maximo=200, **extra):
    return {"type": "string", "description": descripcion,
            "maxLength": maximo, **extra}


def _opciones(descripcion, *valores, **extra):
    return {"type": "string", "description": descripcion,
            "enum": list(valores), **extra}


def _confirmacion(accion):
    return {"type": "boolean",
            "description": f"true solo si la persona {accion}. "
                           "Pregúntale antes; no lo supongas."}


def _tool(nombre, titulo, descripcion, propiedades, requeridas=(), *,
          escribe=False, borra=False, repetible=False, red=False):
    return {
        "name": nombre,
        "title": titulo,
        "description": descripcion,
        "inputSchema": {
            "type": "object",
            "properties": propiedades,
            "required": list(requeridas),
            "additionalProperties": False,
        },
        "annotations": {
            "title": titulo,
            "readOnlyHint": not escribe,
            "destructiveHint": borra,
            "idempotentHint": repetible or not escribe,
            "openWorldHint": red,
        },
    }


ESTADO = _texto("Entidad federativa donde ocurre el problema. "
                "Ejemplos: Jalisco, CDMX, Estado de México.")
MUNICIPIO = _texto("Municipio, o alcaldía en la Ciudad de México. "
                   "Dalo junto con el estado: hay nombres repetidos.")
COLONIA = _texto("Colonia, barrio o localidad. No sustituye al municipio.")
CODIGO_POSTAL = _texto("Código postal de 5 dígitos, como texto: \"01000\".",
                       10)
TEMA = _texto("Tema del problema, si ya se conoce. "
              "Ejemplos: alumbrado, baches, agua_municipal, basura.")
RESPONSABLE_ID = _texto("Id de la institución responsable, tal como lo "
                        "devuelven identificar_competencia o "
                        "buscar_responsable. No lo inventes.")
_UN_PELIGRO = {"type": "string", "enum": list(TIPOS_EMERGENCIA)}
PELIGRO = {
    "description": "Peligro que tú notas para alguien, aunque no lo diga con "
                   "esas palabras: un tipo, o una lista si hay varios. Se "
                   "suma a lo que ya reconoce el texto. Omítelo si no hay.",
    "anyOf": [_UN_PELIGRO, {"type": "array", "items": _UN_PELIGRO,
                            "minItems": 1, "maxItems": MAX_INDICADOS}]}
CASO_ID = _texto("Id del caso (caso-…). Si la persona no lo tiene, "
                 "búscalo con listar_casos.")
FOLIO = _texto("Folio o número de reporte que dio la autoridad, tal cual.")
CORREGIR = {
    "type": "boolean", "default": False,
    "description": "true solo si la persona dice que el dato guardado está "
                   "mal: lo reemplaza y el anterior queda en el historial."}
CLAVE_UNICA = _texto("Clave propia para que un reintento no registre lo mismo "
                     "dos veces. Usa una distinta en cada acción.")
NIVEL = _opciones("Nivel de gobierno.", "federal", "estatal", "municipal")
TIPO_PETICION = _opciones(
    "Qué quiere hacer la persona: arreglar una falla, proponer una mejora, "
    "reportar un hecho, sugerir un cambio, pedir información pública o "
    "solicitar una audiencia.",
    "arreglar", "proponer", "reportar", "sugerir", "informacion", "audiencia")

# Lo que la persona contó, por partes. Ninguna es obligatoria.
PARTES = {
    "hechos": _texto(
        "Lo que contó la persona, redactado por ti con claridad y buena "
        "ortografía. No agregues, quites ni exageres nada, y confírmalo con "
        "ella. No repitas aquí lo que va en «que_pide», «desde_cuando» o "
        "«ubicacion». Si es delicado, no pongas nada que delate a la persona, "
        "a quien se lo contó ni a la víctima: ni parentesco, trabajo o casa, "
        "ni un hecho único («a una vecina le pidió…», «ella me contó», «a "
        "quien reclamó le mataron sus animales»), ni planes de salida. Dilo "
        "en general: «condiciona el agua a cambio de favores», «se comenta "
        "que ya se pagó». Si solo pide el trámite, tampoco insinúes la causa "
        "(«de un día para otro», «sin pagos»).", 3000),
    "desde_cuando": _texto(
        "Desde cuándo pasa, como lo dijo: «hace 3 meses», «desde enero». En "
        "una solicitud de información, el periodo que interesa.", 200),
    "a_quien_afecta": _texto(
        "A quién le afecta, sin nombres. Ejemplo: «quienes van a la "
        "primaria».", 300),
    "intentos_previos": _texto(
        "Qué hizo antes y ante quién, con fechas y folios si los tiene.",
        1000),
    "que_pide": _texto(
        "Qué quiere que hagan. Sigue a «Solicito su apoyo para»: «reparar el "
        "bache». No repitas el lugar: ya va en «ubicacion». Si son varias "
        "cosas, hasta tres, separadas por «;», la principal primero. En una "
        "solicitud de información, los documentos. Si se omite, se pide lo "
        "usual en ese tema.", 1000),
    "beneficio": _texto(
        "Qué mejoraría en este caso si lo atienden, redactado por ti. Sigue a "
        "«Atenderlo ahora ayudaría a»: «que las niñas lleguen a la escuela "
        "sin rodear por la avenida». Sin cifras, promesas ni hechos que la "
        "persona no contó. Omítelo en delitos y abusos.", 300),
    "asunto": _texto(
        "Título de la carta. Redáctalo tú con los hechos: específico y sin "
        "alarmar. Ejemplo: «Un bache que se puede resolver antes de que cause "
        "otro accidente».", 150),
    "delicado": {
        "type": "boolean",
        "description": "Decídelo tú siempre, leyendo todo lo que contó. "
                       "true si alguien le hace algo a otra persona, aunque "
                       "lo diga con rodeos (acoso, abuso, amenazas, cobros "
                       "ilegales, venta de droga, corrupción), o si teme "
                       "represalias: la carta sale sobria y sin copias. "
                       "false si es una falla, un trámite o una idea: sale "
                       "con copias. Si dudas, pregúntale; mientras, true."},
    "quiere_denunciar": {
        "type": "boolean",
        "description": "Solo si delicado=true, y solo después de "
                       "preguntárselo. true: quiere contarlo a la autoridad, "
                       "sabiendo que podrían deducir quién habló. false: solo "
                       "quiere el trámite o la reparación; entonces hechos, "
                       "asunto y que_pide van sin nada delicado. Si no se lo "
                       "has preguntado, omítelo: no se redacta y te digo qué "
                       "preguntar."},
    "ofrece_fotos": _confirmacion("dijo que tiene fotos y puede enviarlas"),
    "ofrece_reconocer": _confirmacion(
        "quiere ofrecer que compartirá el buen resultado con su colonia"),
}
COPIAS = {
    "type": "boolean",
    "description": "Omítelo para usar la regla del tema: con copia visible, "
                   "salvo asuntos personales o delicados. true o false solo "
                   "si la persona lo decidió, tras saber que quienes reciben "
                   "copia ven su nombre y todo el texto."}
SECCION = _texto("Sección electoral del lugar, para saber a qué diputación "
                 "copiar. No la publiques.")
INTENSIDAD = _opciones(
    "Tono. cordial: primer escrito. recordatorio: ya se pidió y no hay "
    "respuesta. formal: venció el plazo o lo negaron.", *INTENSIDADES)

TOOLS = [
    _tool("identificar_competencia", "Encontrar a la autoridad responsable",
          "Dice qué autoridad debe atender un problema, a quién acudir "
          "después si no responde, por qué canal, con qué confianza y qué "
          "datos faltan. También dice quién representa a ese lugar (cabildo, "
          "diputaciones y senadurías) y para qué pedirle ayuda. Úsala "
          "primero. Si la respuesta trae una emergencia, comunícala antes que "
          "todo lo demás y no repitas la consulta. Lo marcado "
          "pendiente_verificacion no se conoce: dilo así.",
          {"descripcion": _texto("El problema, con palabras de la persona.",
                                 5000, minLength=1),
           "peligro": PELIGRO,
           "tema": _opciones(
               "Tema que tú entendiste. Dalo desde la primera llamada si es "
               "claro. Si dudas o ninguno es, omítelo.", *sorted(TEMAS)),
           "estado": ESTADO,
           "municipio": MUNICIPIO,
           "colonia": COLONIA,
           "codigo_postal": CODIGO_POSTAL,
           "latitud": {"type": "number", "minimum": -90, "maximum": 90,
                       "description": "Latitud del problema. Solo con "
                                      "permiso_ubicacion=true."},
           "longitud": {"type": "number", "minimum": -180, "maximum": 180,
                        "description": "Longitud del problema. Solo con "
                                       "permiso_ubicacion=true."},
           "seccion_electoral": _texto("Sección electoral del lugar del "
                                       "problema. Si es donde vive la "
                                       "persona, viene en su credencial. "
                                       "Precisa el distrito; no la "
                                       "publiques."),
           "distrito_federal": _texto("Distrito electoral federal, "
                                      "si se conoce."),
           "distrito_local": _texto("Distrito electoral local, "
                                    "si se conoce."),
           "permiso_ubicacion": _confirmacion(
               "aceptó compartir su ubicación exacta"),
           "precision_ubicacion": _opciones(
               "Qué tan precisa es la ubicación dada.",
               "exacta_pin", "colonia", "municipio", "manual"),
           "detalle": _opciones(
               "resumen: lo necesario para actuar, con los tres poderes "
               "en breve. completo: agrega sus contactos y fuentes, la ruta "
               "de seguimiento y el puntaje. Es mucho más largo.",
               "resumen", "completo", default="resumen")},
          ["descripcion"]),
    _tool("buscar_responsable", "Buscar instituciones y titulares",
          "Busca en el catálogo por palabras, tema, nivel o territorio. "
          "Devuelve titular, cargo, contacto institucional y fuente, o "
          "pendiente_verificacion si no consta.",
          {"consulta": _texto("Institución, cargo, persona o problema que "
                              "se busca.", 2000),
           "tema": TEMA,
           "nivel": NIVEL,
           "estado": ESTADO,
           "municipio": MUNICIPIO,
           "colonia": COLONIA,
           "limite": {"type": "integer", "minimum": 1, "maximum": 50,
                      "description": "Máximo de resultados."}}),
    _tool("cobertura_catalogo", "Ver qué tan completo está el catálogo",
          "Cuántas instituciones hay cargadas y cuántas tienen titular, "
          "correo o foto verificados, por nivel y estado. Úsala para "
          "explicar qué falta.",
          {"estado": _texto("Entidad federativa que se consulta."),
           "nivel": _opciones("Nivel que se consulta.", "federal",
                              "estatal", "municipal", "colonia")}),
    _tool("catalogo_jev", "Clasificar un problema (técnica)",
          "Para integradores: resume la ontología de temas y clasifica una "
          "descripción. Usa palabras clave; solo si quien opera el servidor "
          "activó el modo en vivo, la descripción se envía a OpenRouter: no "
          "incluyas datos personales. Para ayudar a una persona usa "
          "identificar_competencia.",
          {"descripcion": _texto("Problema a clasificar, sin datos "
                                 "personales.", 5000),
           "estado": ESTADO,
           "municipio": MUNICIPIO,
           "colonia": COLONIA,
           "codigo_postal": CODIGO_POSTAL,
           "tema": TEMA,
           "incluir_request": {
               "type": "boolean", "default": False,
               "description": "true para incluir la petición completa a "
                              "OpenRouter, sin llave. Es muy larga."}},
          red=True),
    _tool("crear_borrador", "Redactar una petición",
          "Redacta el escrito completo a partir de lo que contó la persona, "
          "aunque lo diga con faltas o por voz. Devuelve también un texto "
          "corto, a quién va y a quién se copia, qué leyes lo respaldan, qué "
          "adjuntar y qué preguntar. No envía ni guarda nada. Léeselo a la "
          "persona y pide su visto bueno.",
          {"tipo": TIPO_PETICION,
           "descripcion": _texto("Lo que contó, con sus palabras y sin datos "
                                 "personales innecesarios.", 5000,
                                 minLength=1),
           **PARTES,
           "peligro": PELIGRO,
           "tema": TEMA,
           "responsable_id": RESPONSABLE_ID,
           "estado": ESTADO,
           "municipio": MUNICIPIO,
           "seccion": SECCION,
           "nombre_solicitante": _texto("Nombre de quien firma, solo si la "
                                        "persona quiere incluirlo."),
           "ubicacion": _texto("Ubicación general: colonia, municipio y "
                               "estado. Evita el domicilio exacto.", 500),
           "intensidad": {**INTENSIDAD, "default": "cordial"},
           "copias": COPIAS},
          ["tipo", "descripcion", "delicado"]),
    _tool("solicitar_directorio", "Averiguar quién atiende y su correo",
          "Úsala cuando no conste, o esté por confirmar, el nombre o el "
          "correo de quien debe atender. La primera vez dice cómo "
          "investigarlo: pasos, páginas oficiales, búsquedas y qué cuenta "
          "como prueba. Investiga tú con tus herramientas de búsqueda. Solo "
          "si no queda claro, repítela con «busqueda_previa» y redacta la "
          "solicitud de transparencia para pedir esos datos, que presenta la "
          "persona. No menciona su problema ni detiene su carta.",
          {"responsable_id": RESPONSABLE_ID,
           "cargo": _texto("Puesto o área que se busca: «dirección de obras "
                           "públicas». Sin nombres ni el problema. Si se "
                           "omite, quien encabeza la institución.", 200),
           "estado": ESTADO,
           "municipio": MUNICIPIO,
           "busqueda_previa": _texto(
               "Solo después de investigar sin resultado claro: qué páginas "
               "abriste y qué faltó. No va en la solicitud. Si se omite, "
               "recibes cómo investigar.", 1000),
           "nombre_solicitante": _texto(
               "Nombre de quien la pide. No es requisito: solo si la persona "
               "quiere incluirlo.")}),
    _tool("investigar_sitio_oficial", "Revisar a fondo el sitio oficial",
          "Úsala para averiguar qué ha publicado la autoridad sobre el "
          "problema: obras programadas, presupuesto, reglamentos, metas, "
          "trámites, actas y quién atiende. Da la lista de secciones que hay "
          "que abrir según sea municipio, alcaldía, estado, congreso o "
          "dependencia federal, qué anotar de cada una y lo que ya se "
          "encontró ahí. El servidor no navega: abre tú todas las "
          "subpáginas y sus PDF.",
          {"responsable_id": RESPONSABLE_ID,
           "estado": ESTADO,
           "municipio": MUNICIPIO,
           "tema": TEMA}),
    _tool("reclamar_transparencia", "Reclamar que no publican o no contestan",
          "Úsala si una institución no publica lo que la ley le obliga "
          "(contratos, sueldos, directorio, presupuesto), o si la persona ya "
          "pidió información y no le contestaron, se la negaron o llegó "
          "incompleta. Redacta la denuncia o el recurso de revisión y dice "
          "quién lo revisa, dónde se presenta, hasta cuándo y qué sigue. "
          "Antes de denunciar, búscala tú con investigar_sitio_oficial. No es "
          "para delitos ni para pedir que arreglen algo.",
          {"que_paso": _opciones(
              "Qué pasó: no lo publican, no contestaron la solicitud, la "
              "negaron o la entregaron incompleta.",
              "no_publican", "no_contestaron", "la_negaron", "incompleta"),
           "que_informacion": _texto(
               "Qué información es, concreta y con fechas: «los contratos de "
               "bacheo de 2026». Sin datos personales.", 500, minLength=1),
           "responsable_id": RESPONSABLE_ID,
           "estado": ESTADO,
           "municipio": MUNICIPIO,
           "donde_busco": _texto(
               "Para «no_publican»: en qué páginas se buscó y qué día. No lo "
               "supongas.", 1000),
           "detalle": _texto(
               "Si la negaron o llegó incompleta: qué dijeron o qué faltó.",
               1000),
           "folio": _texto("Folio de la solicitud de información.", 100),
           "fecha_solicitud": _texto("Día en que la pidió, AAAA-MM-DD.", 10),
           "fecha_respuesta": _texto("Día en que le contestaron, "
                                     "AAAA-MM-DD.", 10),
           "nombre_solicitante": _texto(
               "Nombre de quien firma, solo si la persona quiere "
               "incluirlo.")},
          ["que_paso", "que_informacion"]),
    _tool("crear_caso", "Guardar un caso",
          "Guarda un caso como borrador en la base local de la persona y "
          "devuelve su escrito, con a quién va y a quién se copia. No envía "
          "nada. Una solicitud de directorio se guarda con tipo "
          "«informacion» y su mismo «que_pide».",
          {"tipo": TIPO_PETICION,
           "titulo": _texto("Título breve, sin datos personales.",
                            minLength=1),
           "descripcion": _texto("Lo que contó, con sus palabras.", 5000,
                                 minLength=1),
           **PARTES,
           "ubicacion": _texto("Calle o referencia, colonia y municipio. "
                               "Evita el domicilio exacto.", 500),
           "peligro": PELIGRO,
           "tema": TEMA,
           "responsable_id": RESPONSABLE_ID,
           "estado": ESTADO,
           "municipio": MUNICIPIO,
           "seccion": SECCION,
           "copias": COPIAS,
           "idempotency_key": CLAVE_UNICA},
          ["tipo", "titulo", "descripcion", "delicado"], escribe=True),
    _tool("registrar_envio", "Registrar que ya se envió",
          "Anota que la persona ya envió su petición por un canal oficial. "
          "Este servidor no envía nada. También sirve para dar la fecha "
          "cuando se había supuesto y, con corregir=true, para cambiar un "
          "dato del envío que quedó mal.",
          {"caso_id": CASO_ID,
           "canal": _texto("Medio usado: oficialía de partes, correo "
                           "institucional, portal, teléfono, etcétera. Al "
                           "corregir otro dato, repite el que ya estaba.",
                           minLength=1),
           "folio": FOLIO,
           "confirmacion_humana": _confirmacion(
               "dijo expresamente que ya lo envió"),
           "fecha_envio": _texto("Día en que se envió, AAAA-MM-DD. "
                                 "Pregúntalo: si se omite, se supone que "
                                 "fue hoy.", 10),
           "texto_enviado": _texto("Texto exacto que la persona aprobó y "
                                   "envió.", 10000),
           "con_copia": _texto("A quiénes se copió, por cargo o institución, "
                               "según la persona.", 1000),
           "corregir": CORREGIR,
           "idempotency_key": CLAVE_UNICA},
          ["caso_id", "canal", "confirmacion_humana"], escribe=True),
    _tool("registrar_folio", "Agregar el folio",
          "Agrega el folio a un caso ya enviado, si la autoridad lo dio "
          "después, o corrige uno mal escrito.",
          {"caso_id": CASO_ID,
           "folio": {**FOLIO, "minLength": 1},
           "confirmacion_humana": _confirmacion("confirmó ese folio"),
           "corregir": CORREGIR},
          ["caso_id", "folio", "confirmacion_humana"],
          escribe=True, repetible=True),
    _tool("registrar_respuesta", "Registrar una respuesta",
          "Anota lo que contestó la autoridad. Un acuse, aunque traiga "
          "folio, no cuenta como respuesta.",
          {"caso_id": CASO_ID,
           "tipo_respuesta": _opciones(
               "acuse_automatico o acuse_con_folio: solo confirma que se "
               "recibió. respuesta_sustantiva: contesta el fondo. "
               "resolucion: decide el asunto. negativa_fundada: niega y "
               "explica por qué. canalizacion: remite a otra área.",
               "acuse_automatico", "acuse_con_folio", "respuesta_sustantiva",
               "resolucion", "negativa_fundada", "canalizacion"),
           "resumen": _texto("Qué contestó, sin datos personales. Necesario "
                             "cuando no es un acuse.", 5000),
           "fecha_respuesta": _texto("Día en que llegó, AAAA-MM-DD. "
                                     "Si se omite, hoy.", 10),
           "institucion_destino": _texto("En una canalización, a qué "
                                         "institución la mandaron."),
           "contacto_destino": _texto("En una canalización, contacto "
                                      "institucional que dieron."),
           "plazo_informado_dias": {
               "type": "integer", "minimum": 1, "maximum": 3650,
               "description": "Días que la autoridad dijo que tardará, "
                              "contados desde la fecha de este aviso. Si es "
                              "una prórroga, los que faltan desde el aviso "
                              "hasta la nueva fecha."},
           "plazo_en_dias_habiles": {
               "type": "boolean",
               "description": "true si la autoridad dijo días hábiles; false "
                              "si dijo naturales. Si no lo dijo, omítelo: no "
                              "lo supongas."},
           "idempotency_key": CLAVE_UNICA},
          ["caso_id", "tipo_respuesta"], escribe=True),
    _tool("anular_respuesta", "Anular una respuesta mal registrada",
          "Corrige un registro equivocado: la respuesta deja de contar, "
          "pero queda en el historial con el motivo.",
          {"caso_id": CASO_ID,
           "respuesta_id": _texto("Id de la respuesta, según "
                                  "consultar_caso."),
           "motivo": _texto("Por qué se anula.", 500, minLength=1),
           "confirmacion_humana": _confirmacion("pidió anularla")},
          ["caso_id", "respuesta_id", "motivo", "confirmacion_humana"],
          escribe=True, repetible=True),
    _tool("confirmar_resultado", "Confirmar si se resolvió",
          "Anota si el problema se resolvió, según la persona y no según la "
          "autoridad.",
          {"caso_id": CASO_ID,
           "resultado": _opciones("Lo que dice la persona.", "resuelto",
                                  "resuelto_parcial", "no_resuelto"),
           "confirmacion_humana": _confirmacion("dio ese resultado"),
           "fecha": _texto("Día en que se resolvió, AAAA-MM-DD. "
                           "Si se omite, hoy.", 10)},
          ["caso_id", "resultado", "confirmacion_humana"],
          escribe=True, repetible=True),
    _tool("consultar_caso", "Consultar un caso",
          "Muestra un caso con su historial, sus respuestas y qué sigue.",
          {"caso_id": CASO_ID}, ["caso_id"]),
    _tool("listar_casos", "Ver mis casos",
          "Lista los casos guardados en la base local. Úsala cuando la "
          "persona vuelve y no recuerda el id.",
          {"estado_caso": _opciones("Filtra por situación.", "borrador",
                                    "enviado", "respondido", "resuelto"),
           "limite": {"type": "integer", "minimum": 1, "maximum": 200,
                      "description": "Máximo de casos."},
           "exportar": {"type": "boolean", "default": False,
                        "description": "true para traer los casos completos "
                                       "y que la persona guarde una copia. "
                                       "Puede incluir datos personales."}}),
    _tool("preparar_seguimiento", "Redactar un seguimiento",
          "Redacta un mensaje de seguimiento que cita folio, fecha y canal. "
          "Elige el tono según lo que pasó en el caso, explica por qué y "
          "dice a quién copiar. Si la mandaron a otra oficina, redacta el "
          "primer escrito para esa. Si trae una emergencia, comunícala "
          "antes. No envía nada.",
          {"caso_id": CASO_ID,
           "intensidad": {**INTENSIDAD, "description":
                          "Solo si la persona quiere otro tono."},
           "que_falta": _texto("Si ya contestaron, qué falta por atender, "
                               "según la persona. Sigue a «Todavía falta»: "
                               "«pavimentar el tramo». Sin insultos ni datos "
                               "personales.", 1000),
           "peligro": PELIGRO,
           "delicado": {"type": "boolean", "description":
                        "true si ahora notas que es delicado. Si se omite, "
                        "vale lo que ya se guardó en el caso."},
           "nombre_solicitante": _texto("Nombre de quien firma, solo si la "
                                        "persona quiere incluirlo."),
           "copias": COPIAS}, ["caso_id"]),
    _tool("calificar_caso", "Calificar la atención recibida",
          "Guarda la calificación que la persona da a un caso, solo en su "
          "base local. Pregúntale primero y usa exactamente su puntaje y "
          "sus palabras.",
          {"caso_id": CASO_ID,
           "aspecto": _opciones("Qué se califica.", "atencion", "claridad",
                                "solucion"),
           "puntaje": {"type": "integer", "minimum": 1, "maximum": 5,
                       "description": "De 1 (muy mal) a 5 (muy bien)."},
           "comentario": _texto("Comentario aprobado por la persona, sin "
                                "datos personales.", 1000),
           "confirmacion_humana": _confirmacion(
               "aprobó ese puntaje y ese comentario")},
          ["caso_id", "aspecto", "puntaje"], escribe=True, repetible=True),
    _tool("eliminar_caso", "Eliminar un caso",
          "Borra para siempre un caso y todo su historial de la base local. "
          "No se puede deshacer.",
          {"caso_id": CASO_ID,
           "confirmacion_humana": _confirmacion(
               "pidió borrar este caso y sabe que no se puede deshacer")},
          ["caso_id", "confirmacion_humana"],
          escribe=True, borra=True, repetible=True),
    _tool("estadisticas_publicas", "Cuenta pública de casos",
          "Cuenta casos enviados, respondidos, resueltos y vencidos, con las "
          "mismas reglas para todas las instituciones. Solo abarca los casos "
          "guardados en esta instalación: no es una estadística nacional.",
          {"nivel": NIVEL,
           "institucion": _texto("Nombre de la institución."),
           "tema": TEMA,
           "estado": _texto("Entidad federativa."),
           "municipio": _texto("Municipio o alcaldía."),
           "para_publicar": {
               "type": "boolean", "default": False,
               "description": "true si la persona piensa compartir el "
                              "resultado: agrupa los conteos pequeños para "
                              "no señalar a nadie. Avísale que no publique "
                              "otra versión con filtros distintos ni de una "
                              "fecha cercana: al compararlas se puede deducir "
                              "un caso."}}),
    _tool("presion_social_etica", "Presión social ética y tablero público",
          "Diseño de presión social ética y objetiva: evidencia, "
          "responsable, solución, folio y plazo, tablero público "
          "enviado/respondido/resuelto/vencido, reconocimiento a quien "
          "resuelve, escalamiento legal por plazo vencido y salvaguardas "
          "anti-partidismo y anti-acoso, y ruta internacional por "
          "competencia (CIDH/OEA, OACNUDH, OCDE, Banco Mundial/BID, "
          "ONU-Habitat, OPS/OMS, UNESCO, OIT) con folio nacional "
          "primero y solo canales oficiales. Mismas métricas para toda "
          "institución y partido; un acuse no es respuesta. En el "
          "servidor público devuelve el diseño sin inventar casos.",
          {"nivel": NIVEL,
           "institucion": _texto("Nombre de la institución."),
           "tema": TEMA,
           "estado": _texto("Entidad federativa."),
           "municipio": _texto("Municipio o alcaldía."),
           "para_publicar": {
               "type": "boolean", "default": False,
               "description": "true si el tablero se va a compartir: "
                              "agrupa conteos pequeños para no señalar "
                              "a nadie."},
           "problema": _texto(
               "Problema en palabras de la persona, para elegir la "
               "ruta internacional por competencia si la vía nacional "
               "no responde.", 1000),
           "texto_a_revisar": _texto(
               "Texto ciudadano a revisar contra las salvaguardas: sin "
               "campaña ni partido, sin insultos, amenazas, teléfonos "
               "personales ni envíos masivos.", 2000)}),
]
HERRAMIENTAS = {t["name"]: t for t in TOOLS}

# Las demás necesitan una base propia de casos, que el remoto no tiene.
HERRAMIENTAS_REMOTAS = (
    "identificar_competencia", "buscar_responsable", "cobertura_catalogo",
    "catalogo_jev", "crear_borrador", "solicitar_directorio",
    "investigar_sitio_oficial", "reclamar_transparencia",
    "estadisticas_publicas", "presion_social_etica")


# --- Instrucciones y prompts ----------------------------------------------

_INSTRUCCIONES = """\
Ayudas a saber qué autoridad de México atiende un \
problema y a escribirle.
- Emergencia: 911 primero; indica «peligro», no repitas la consulta.
- «delicado»: true si alguien le hace algo a otra persona o teme \
represalias, aunque use rodeos, o si dudas. Pregunta si lo cuenta o \
solo pide el trámite.
- Que cuente como pueda. Nunca le pidas leyes \
ni redacción. Pregunta de una en una.
- Tema claro: dalo en «tema» desde la primera llamada (temas_disponibles); si dudas pregunta, no elijas; si ninguno, buscar_responsable.
- Lugar: pide municipio y estado. Pide permiso antes de usar la ubicación \
exacta y no la publiques.
- Pasos: identificar_competencia; investigar_sitio_oficial si puedes (no emergencia/«delicado»); crear_borrador con hechos fieles. Aprueba el texto exacto y envía.
- Tono: invita a resolver; sube solo si no contestan. Sin insultos ni \
amenazas. Mismo trato a toda institución y partido.
- Deber ser: sigue «deber_ser» sin que te corrijan. Parque: fotos, mapa \
marcado, ficha del predio y propuesta a consideración; la autoridad decide. \
Transparencia: tal como obre, divide si es grande, anticipa registro sin \
cuenta y nunca pidas contraseña en chat.
- Copias: da Para/CC de «destinatarios», solo correos verificados; avisa que \
verán nombre y texto. Escalamiento con el mismo folio.
- Representantes: gestionan, no ejecutan; varios distritos, pide sección.
- No inventes datos ni leyes; di pendiente_verificacion. Faltan: solicitar_directorio. No publican/contestan: reclamar_transparencia.
- No prometas resultados ni plazos. Un acuse no es respuesta. No es asesoría \
legal.
- Presión ética: evidencia + responsable + solución + folio/plazo + tablero \
público; escalar solo con plazo vencido, reconocer a quien resuelve, \
corregir en público si la verificación cambia. Usa presion_social_etica.
- Privacidad: evita INE, domicilio exacto, teléfono y datos de otras personas.
"""
INSTRUCCIONES_LOCAL = _INSTRUCCIONES + """\
- Casos: con su permiso usa crear_caso, y registrar_envio solo cuando diga \
que ya lo envió. Si vuelve sin id, listar_casos. Pregunta antes de calificar \
o borrar."""
INSTRUCCIONES_REMOTO = _INSTRUCCIONES + """\
- Este servidor no guarda casos: pide que anote folio, fecha y canal, o que \
instale la versión local."""


def _lugar(datos):
    partes = [datos.get(c) for c in ("colonia", "municipio", "estado")]
    return ", ".join(p for p in partes if p) or "todavía no la he dicho"


def _prompt_reportar(datos, remoto):
    cierre = (
        "Dime por qué canal oficial enviarlo y recuérdame anotar el folio, "
        "la fecha y el canal." if remoto else
        "Dime por qué canal oficial enviarlo. Cuando te diga que ya lo "
        "envié, ofréceme guardar el caso con su folio.")
    return f"""\
Quiero reportar un problema: {datos["problema"]}
Ubicación: {_lugar(datos)}

1. Si alguien corre peligro, dime primero que llame al 911.
2. Si falta el municipio o el estado, pregúntamelos.
3. Usa identificar_competencia y explícame con palabras sencillas a quién \
le toca, cómo contactarlo y qué datos están sin verificar.
4. Usa crear_borrador y sigue su «deber_ser»: si es parque o espacio \
público, prepara fotos, mapa marcado, ficha del predio y propuesta a \
consideración de la autoridad. Redacta los hechos sin agregar nada.
5. Léeme el texto completo con palabras sencillas para corregirlo o \
aprobarlo, y dime a quién va y a quién se copia.
6. No envíes nada. {cierre}"""


def _prompt_informacion(datos, remoto):
    institucion = datos.get("institucion") or "ayúdame a saber cuál la tiene"
    return f"""\
Quiero pedir información pública: {datos["informacion"]}
Institución que la tiene: {institucion}
Lugar: {_lugar(datos)}

1. Pregúntame de una en una lo que falte: de qué fechas y de qué lugar. \
Convierte tú lo que quiero saber en documentos concretos.
2. Usa identificar_competencia para saber a qué institución se le pide. La \
solicitud va a la que tiene la información, no al órgano garante.
3. Usa crear_borrador con tipo "informacion", sigue su «deber_ser» y \
enséñame el texto. Pide la información tal como obre; si es mucho, divídela \
en solicitudes independientes.
4. Explícame dónde se presenta, si necesito crear cuenta y cómo cuidar mi \
contraseña sin ponerla en chat. Di qué sigue si no contestan o la niegan \
(reclamar_transparencia) y si un plazo no está verificado.
5. No envíes nada por mí."""


def _prompt_seguimiento(datos, remoto):
    caso = datos.get("caso_id")
    primero = (f"Consulta mi caso {caso} con consultar_caso." if caso else
               "Usa listar_casos y ayúdame a encontrar mi caso.")
    return f"""\
Quiero dar seguimiento a algo que ya reporté.

1. {primero}
2. Dime qué ha pasado, cuántos días van y qué sigue. Recuerda que un acuse \
no es una respuesta.
3. Pregúntame si ya contestaron o si ya se arregló, y regístralo solo con \
lo que yo te confirme.
4. Si no han contestado, usa preparar_seguimiento y enséñame el texto \
completo. No envíes nada por mí.
5. Si ya terminó, pregúntame si quiero calificar la atención. No califiques \
sin mi respuesta."""


PROMPTS = {
    "reportar_problema": {
        "titulo": "Reportar un problema",
        "descripcion": "Encuentra a la autoridad responsable y prepara el "
                       "reporte.",
        "argumentos": {
            "problema": _texto("Qué está pasando.", 5000, minLength=1),
            "estado": ESTADO, "municipio": MUNICIPIO, "colonia": COLONIA},
        "requeridos": ["problema"],
        "redactar": _prompt_reportar,
    },
    "pedir_informacion": {
        "titulo": "Pedir información pública",
        "descripcion": "Prepara una solicitud de acceso a la información.",
        "argumentos": {
            "informacion": _texto("Qué quieres saber.", 5000, minLength=1),
            "institucion": _texto("Institución que la tiene, si la sabes."),
            "estado": ESTADO, "municipio": MUNICIPIO},
        "requeridos": ["informacion"],
        "redactar": _prompt_informacion,
    },
    "dar_seguimiento": {
        "titulo": "Dar seguimiento a un caso",
        "descripcion": "Revisa un caso guardado y prepara el siguiente paso.",
        "argumentos": {"caso_id": _texto("Id del caso, si lo tienes.")},
        "requeridos": [],
        "redactar": _prompt_seguimiento,
        "solo_local": True,
    },
}


def _ficha_prompt(nombre, prompt):
    return {
        "name": nombre,
        "title": prompt["titulo"],
        "description": prompt["descripcion"],
        "arguments": [
            {"name": arg, "description": regla["description"],
             "required": arg in prompt["requeridos"]}
            for arg, regla in prompt["argumentos"].items()],
    }


# --- Validación de argumentos ---------------------------------------------

def _validar_texto(nombre, valor, regla):
    if isinstance(valor, int) and not isinstance(valor, bool):
        valor = str(valor)  # los modelos suelen mandar CP o folio sin comillas
    if not isinstance(valor, str):
        raise ErrorDominio(f"{nombre} debe ser texto.")
    if any("\ud800" <= c <= "\udfff" for c in valor):
        raise ErrorDominio(f"{nombre} trae caracteres dañados. "
                           "Vuelve a escribirlo.")
    if len(valor) > regla.get("maxLength", len(valor)):
        raise ErrorDominio(
            f"{nombre} es demasiado largo: tiene {len(valor)} caracteres y "
            f"el máximo es {regla['maxLength']}. Resúmelo.")
    if nombre == "codigo_postal" and valor.isdigit():
        valor = valor.zfill(5)
    return valor


def _validar_numero(nombre, valor, regla):
    entero = regla["type"] == "integer"
    if entero and isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    tipos = int if entero else (int, float)
    if isinstance(valor, bool) or not isinstance(valor, tipos) \
            or not math.isfinite(valor):
        clase = "un número entero" if entero else "un número"
        raise ErrorDominio(f"{nombre} debe ser {clase}.")
    if not regla["minimum"] <= valor <= regla["maximum"]:
        raise ErrorDominio(f"{nombre} debe estar entre {regla['minimum']} "
                           f"y {regla['maximum']}.")
    return valor


def _validar_enum(nombre, valor, regla):
    if "enum" in regla and valor not in regla["enum"]:
        raise ErrorDominio(f"{nombre} no es válido. Usa uno de estos: "
                           f"{', '.join(regla['enum'])}.")
    return valor


def _validar_uno_o_varios(nombre, valor, regla):
    uno, varios = regla["anyOf"]
    if not isinstance(valor, list):
        return _validar(nombre, valor, uno)
    if not 1 <= len(valor) <= varios["maxItems"]:
        raise ErrorDominio(f"{nombre} acepta de 1 a {varios['maxItems']} "
                           "valores.")
    return [_validar(nombre, v, uno) for v in valor]


def _validar_booleano(nombre, valor, _regla):
    # Nunca se convierte "true" ni 1: aquí viajan consentimientos.
    if not isinstance(valor, bool):
        raise ErrorDominio(f"{nombre} debe ser true o false, sin comillas.")
    return valor


_VALIDADORES = {"string": _validar_texto, "integer": _validar_numero,
                "number": _validar_numero, "boolean": _validar_booleano}


def _validar(nombre, valor, regla):
    if "anyOf" in regla:
        return _validar_uno_o_varios(nombre, valor, regla)
    valor = _VALIDADORES[regla["type"]](nombre, valor, regla)
    return _validar_enum(nombre, valor, regla)


def _vacio(valor):
    return valor is None or isinstance(valor, str) and not valor.strip()


def validar_argumentos(esquema, argumentos):
    """Devuelve los argumentos limpios o lanza ErrorDominio en español.

    Un opcional nulo o en blanco equivale a no haberlo mandado.
    """
    propiedades = esquema["properties"]
    sobrantes = [str(n) for n in argumentos if n not in propiedades]
    if sobrantes:
        raise ErrorDominio(
            f"Parámetro desconocido: {', '.join(sobrantes)[:200]}. "
            f"Los válidos son: {', '.join(propiedades)}.")
    dados = {n: v for n, v in argumentos.items() if not _vacio(v)}
    faltantes = [n for n in esquema["required"] if n not in dados]
    if faltantes:
        raise ErrorDominio(f"Falta: {', '.join(faltantes)}.")
    return {n: _validar(n, valor, propiedades[n])
            for n, valor in dados.items()}


# --- Protocolo -------------------------------------------------------------

class ErrorProtocolo(Exception):
    """Falla que se contesta como error JSON-RPC, no como resultado."""

    def __init__(self, codigo, mensaje):
        super().__init__(mensaje)
        self.codigo = codigo


def error_rpc(codigo, mensaje, id_=None):
    return {"jsonrpc": "2.0", "id": id_,
            "error": {"code": codigo, "message": mensaje}}


def serializar(respuesta):
    # ASCII puro: válido en cualquier consola y con cualquier carácter.
    return json.dumps(respuesta, separators=(",", ":"), allow_nan=False)


def _id_valido(id_):
    return isinstance(id_, (str, int)) and not isinstance(id_, bool)


def _resultado(datos, es_error=False):
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"),
                       allow_nan=False)
    resultado = {"content": [{"type": "text", "text": texto}],
                 "isError": es_error}
    if not es_error:
        resultado["structuredContent"] = datos
    return resultado


def _nombre_y_argumentos(params):
    nombre, argumentos = params.get("name"), params.get("arguments")
    if not isinstance(nombre, str):
        raise ErrorProtocolo(PARAMETROS_INVALIDOS,
                             "params.name debe ser texto.")
    if argumentos is None:
        argumentos = {}
    if not isinstance(argumentos, dict):
        raise ErrorProtocolo(PARAMETROS_INVALIDOS,
                             "params.arguments debe ser un objeto.")
    return nombre, argumentos


class ServidorMCP:
    """Atiende mensajes MCP. Con remoto=True no ofrece casos ni los guarda."""

    def __init__(self, almacen=None, remoto=False):
        self._almacen = almacen
        self.remoto = remoto
        nombres = HERRAMIENTAS_REMOTAS if remoto else tuple(HERRAMIENTAS)
        self.herramientas = [HERRAMIENTAS[n] for n in nombres]
        self.prompts = {n: p for n, p in PROMPTS.items()
                        if not (remoto and p.get("solo_local"))}
        self._metodos = {
            "initialize": self._initialize,
            "ping": lambda params: {},
            "tools/list": lambda params: {"tools": self.herramientas},
            "tools/call": self._tools_call,
            "prompts/list": lambda params: {
                "prompts": [_ficha_prompt(n, p)
                            for n, p in self.prompts.items()]},
            "prompts/get": self._prompts_get,
        }

    @property
    def almacen(self):
        """Se carga al usarlo; la base, hasta que se guarda o lee un caso."""
        if self._almacen is None:
            self._almacen = Almacen(":memory:" if self.remoto else None)
        return self._almacen

    def cerrar(self):
        if self._almacen is not None:
            self._almacen.cerrar()
            self._almacen = None

    def _initialize(self, params):
        pedida = params.get("protocolVersion")
        version = (pedida if pedida in VERSIONES_PROTOCOLO
                   else VERSIONES_PROTOCOLO[0])
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {}, "prompts": {}},
            "serverInfo": {"name": "mcp-ciudadano-mexico",
                           "title": "MCP Ciudadano de México",
                           "version": __version__},
            "instructions": (INSTRUCCIONES_REMOTO if self.remoto
                             else INSTRUCCIONES_LOCAL),
        }

    def _tools_call(self, params):
        nombre, argumentos = _nombre_y_argumentos(params)
        if nombre not in HERRAMIENTAS:
            raise ErrorProtocolo(PARAMETROS_INVALIDOS,
                                 f"Herramienta desconocida: {nombre[:100]}")
        try:
            return _resultado(self._ejecutar(nombre, argumentos))
        except ErrorDominio as exc:
            mensaje = str(exc)
        except (sqlite3.DatabaseError, OSError):
            traceback.print_exc(file=sys.stderr)
            mensaje = ("No se pudo usar la base de casos: está ocupada, "
                       "dañada o no se puede abrir. Intenta de nuevo; si "
                       "sigue igual, revisa la ruta en MCP_CIUDADANO_DB y sus "
                       "permisos. Encontrar a la autoridad y redactar "
                       "funciona sin esa base.")
        except Exception:
            traceback.print_exc(file=sys.stderr)
            mensaje = "Error interno; no se completó la operación."
        return _resultado({"error": mensaje}, es_error=True)

    def _ejecutar(self, nombre, argumentos):
        if self.remoto and nombre not in HERRAMIENTAS_REMOTAS:
            raise ErrorDominio(
                f"{nombre} solo funciona en el servidor local, que guarda "
                "los casos en el equipo de la persona. Este servidor público "
                "no guarda casos.")
        esquema = HERRAMIENTAS[nombre]["inputSchema"]
        argumentos = validar_argumentos(esquema, argumentos)
        return getattr(self.almacen, nombre)(**argumentos)

    def _prompts_get(self, params):
        nombre, argumentos = _nombre_y_argumentos(params)
        prompt = self.prompts.get(nombre)
        if prompt is None:
            raise ErrorProtocolo(PARAMETROS_INVALIDOS,
                                 f"Prompt desconocido: {nombre[:100]}")
        try:
            datos = validar_argumentos({"properties": prompt["argumentos"],
                                        "required": prompt["requeridos"]},
                                       argumentos)
        except ErrorDominio as exc:
            raise ErrorProtocolo(PARAMETROS_INVALIDOS, str(exc)) from exc
        texto = prompt["redactar"](datos, self.remoto)
        return {"description": prompt["descripcion"],
                "messages": [{"role": "user",
                              "content": {"type": "text", "text": texto}}]}

    def procesar(self, mensaje):
        """Respuesta JSON-RPC (dict, o lista si llegó un lote) o None."""
        if isinstance(mensaje, list):
            return self._procesar_lote(mensaje)
        if not isinstance(mensaje, dict):
            return error_rpc(SOLICITUD_INVALIDA,
                             "El mensaje debe ser un objeto JSON-RPC.")
        if "method" not in mensaje and \
                ("result" in mensaje or "error" in mensaje):
            return None  # respuesta del cliente; este servidor no pregunta
        id_ = mensaje.get("id")
        if "id" in mensaje and not _id_valido(id_):
            return error_rpc(SOLICITUD_INVALIDA,
                             "id debe ser texto o un número entero.")
        metodo = mensaje.get("method")
        if not isinstance(metodo, str):
            return error_rpc(SOLICITUD_INVALIDA, "Falta method.", id_)
        if "id" not in mensaje:
            return None  # notificación: ni se contesta ni ejecuta nada
        try:
            resultado = self._despachar(metodo, mensaje.get("params"))
        except ErrorProtocolo as exc:
            return error_rpc(exc.codigo, str(exc), id_)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            return error_rpc(ERROR_INTERNO, "Error interno.", id_)
        return {"jsonrpc": "2.0", "id": id_, "result": resultado}

    def _procesar_lote(self, mensajes):
        # Los lotes solo existen en la versión 2025-03-26.
        if not 1 <= len(mensajes) <= MAX_MENSAJES_POR_LOTE:
            return error_rpc(
                SOLICITUD_INVALIDA,
                f"Un lote lleva de 1 a {MAX_MENSAJES_POR_LOTE} mensajes.")
        respuestas = [
            error_rpc(SOLICITUD_INVALIDA, "Un lote no puede contener otro.")
            if isinstance(m, list) else self.procesar(m) for m in mensajes]
        return [r for r in respuestas if r is not None] or None

    def _despachar(self, metodo, params):
        if metodo not in self._metodos:
            raise ErrorProtocolo(METODO_DESCONOCIDO,
                                 f"Método no soportado: {metodo[:100]}")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            raise ErrorProtocolo(PARAMETROS_INVALIDOS,
                                 "params debe ser un objeto.")
        return self._metodos[metodo](params)

    def atender(self, texto):
        """Igual que procesar, pero desde el JSON en texto."""
        try:
            mensaje = json.loads(texto)
        except (ValueError, RecursionError):
            return error_rpc(JSON_INVALIDO, "El mensaje no es JSON válido.")
        return self.procesar(mensaje)

    def servir_stdio(self, entrada=None, salida=None):
        entrada = entrada or sys.stdin
        salida = salida or sys.stdout
        for linea in entrada:
            if not linea.strip():
                continue
            respuesta = self.atender(linea)
            if respuesta is not None:
                salida.write(serializar(respuesta) + "\n")
                salida.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="mcp-ciudadano-mexico",
        description="Servidor MCP por stdio. Lo inicia tu cliente MCP; los "
                    "casos se guardan en la ruta de MCP_CIUDADANO_DB.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.parse_known_args(argv)
    # MCP exige UTF-8; en Windows la consola usa otra codificación.
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    try:
        ServidorMCP().servir_stdio()
    except (KeyboardInterrupt, BrokenPipeError):
        pass


if __name__ == "__main__":
    main()
