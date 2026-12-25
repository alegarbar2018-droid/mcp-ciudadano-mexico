"""Deber ser aprendido de casos reales, como salida estructurada.

La persona promedio no debe corregir el proceso: el asistente ya sabe
preparar evidencia, proponer sin decidir por la autoridad, copiar a quien
ayuda, dividir una solicitud grande de transparencia y dar seguimiento con
folio. Nada de esto envía mensajes ni promete resultados.
"""

TEMAS_ESPACIO_PUBLICO = {
    "parques_mercados", "alumbrado", "baches", "basura",
}


def _cuenta_publica():
    return {
        "regla": "Un acuse automático o con folio confirma recepción; no "
                 "cuenta como respuesta sustantiva.",
        "registrar": ["folio", "fecha", "canal", "Para/CC usados",
                      "fecha límite informada", "respuesta sustantiva",
                      "resultado confirmado por la persona"],
        "publicar": "Solo agregados por institución, tema y territorio; "
                    "nunca nombre, domicilio exacto ni datos personales.",
    }


def deber_ser_espacio_publico():
    """Parque o espacio público: evidencia + propuesta a consideración."""
    return {
        "tipo": "solicitud_ciudadana_con_evidencia_y_propuesta",
        "principio": "La ciudadanía aporta evidencia y una posible "
                     "solución; la autoridad valida técnicamente, decide "
                     "obras, fases y presupuesto oficial, y responde.",
        "evidencia_que_preparar": [
            "Fotos actuales del estado, con fecha y sin personas "
            "identificables si no hace falta.",
            "Imagen de mapa con el predio o tramo marcado.",
            "Ficha del punto o predio: coordenadas, colonia, municipio, "
            "calles de referencia, medidas o superficie estimada y fuente; "
            "si la clave catastral o el propietario no constan en datos "
            "abiertos, decirlo y no inventarlos.",
            "Hechos verificables: qué está roto, desde cuándo se observa y "
            "a quién afecta, sin insultos ni acusaciones sin prueba.",
        ],
        "propuesta": [
            "Presentar investigación breve y una ruta posible «a "
            "consideración de la autoridad», no como fases ya decididas.",
            "Si hay estimación de costo, marcarla como estimación "
            "ciudadana y pedir validación técnica y presupuestal oficial.",
            "Pedir inspección, folio, área responsable, programa o fecha "
            "estimada y respuesta por escrito.",
        ],
        "encabezado_correo": {
            "para": "Área directamente responsable, con correo "
                    "institucional verificado.",
            "cc": "Coadyuvantes o áreas técnicas y representantes que "
                  "puedan ayudar, solo con correo institucional "
                  "verificado; pocas copias y relevantes.",
            "escalamiento": "Control o contraloría si no hay respuesta "
                            "sustantiva, citando el mismo folio.",
            "sin_correo_verificado": "pendiente_verificacion; no deducir "
                                     "correos ni usar correos personales.",
        },
        "cuenta_publica": _cuenta_publica(),
    }


def deber_ser_transparencia(clave_entidad=None):
    """Información pública sin bloqueo por pedir demasiado de una vez."""
    salida = {
        "tipo": "solicitud_de_informacion_publica",
        "principio": "Pedir documentos que ya obran en archivos o sistemas; "
                     "no exigir tablas hechas a la medida.",
        "redaccion": [
            "Decir «tal como obre en sus archivos o sistemas» y pedir "
            "formato abierto CSV/XLSX o PDF cuando exista.",
            "Delimitar institución, tema, lugar y periodo, con fecha de "
            "corte expresa.",
            "Si ya está publicado, pedir la liga directa específica, no "
            "solo la portada de un portal.",
            "Si dicen que no existe, pedir áreas y archivos buscados y el "
            "acuerdo de inexistencia del Comité de Transparencia cuando "
            "aplique.",
            "No explicar motivo ni acreditar interés para información "
            "pública; datos personales propios van por otra vía.",
        ],
        "dividir_si_es_grande": {
            "cuando": "Varios años, varias áreas, cientos de expedientes o "
                      "facturas de todos los contratos.",
            "por_que": "Evita que lo manden a consulta directa o lo "
                       "retrasen por capacidad técnica.",
            "solicitudes_independientes": [
                "Un expediente o contrato específico, con sus documentos.",
                "Presupuesto aprobado y gasto ejercido, estados analíticos "
                "tal como obren.",
                "Planeación: presupuesto participativo, cartera de obras o "
                "programas.",
                "Primero la relación o lista de contratos y copia de los "
                "contratos; después, solicitudes puntuales de facturas, "
                "estimaciones o entregables de los contratos relevantes.",
            ],
        },
        "presentacion": [
            "Anticipar que la persona puede no tener cuenta en el portal: "
            "explicar registro antes de pedirle que entre.",
            "La contraseña la establece la persona en el flujo seguro del "
            "portal o de su asistente; nunca pedirla en chat.",
            "Pedir solo el correo de notificación que la persona elija y "
            "explicar el aviso de privacidad: qué datos se registran, para "
            "qué y que no se promete anonimato si el flujo guarda su "
            "nombre real.",
            "Seudónimo solo si el portal realmente lo permite en ese "
            "trámite; verificarlo en pantalla, no suponerlo.",
            "Guardar acuse con folio, fecha de recepción oficial, fecha "
            "límite y canal. El acuse no es respuesta.",
        ],
        "plazos_y_escalamiento": [
            "Confirmar días hábiles, días inhábiles y suspensiones "
            "transitorias antes de contar un plazo.",
            "Si piden aclaración o prevención, responder dentro del plazo "
            "que informe el acuse o la Unidad de Transparencia.",
            "Una prórroga debe avisarse antes del vencimiento; registrar "
            "la nueva fecha.",
            "Si no contestan, niegan o entregan incompleto: recurso de "
            "revisión dentro del plazo aplicable, citando folio.",
            "Si persiste el incumplimiento de obligaciones de "
            "transparencia, valorar denuncia ante la autoridad garante y, "
            "cuando aplique en el estado, denuncia por incumplimiento "
            "ante la fiscalía, con folios y fechas como evidencia.",
        ],
        "cuenta_publica": _cuenta_publica(),
    }
    if str(clave_entidad or "") == "15":
        salida["estado_de_mexico_saimex"] = {
            "canal": "SAIMEX, seleccionando al sujeto obligado que tiene "
                     "la información.",
            "cuenta": "Puede no tener cuenta: registro nuevo, correo de "
                      "notificación elegido por la persona y contraseña "
                      "solo por flujo seguro.",
            "privacidad": "Explicar el aviso de privacidad antes de "
                          "aceptarlo; en el flujo real puede quedar su "
                          "nombre real, así que no prometer anonimato.",
            "seguimiento": "Guardar cada folio por separado si se "
                           "dividieron solicitudes; recepción oficial y "
                           "vencimiento salen del acuse, no del día en "
                           "que se capturó si era inhábil.",
            "escalamiento": "Recurso de revisión ante la autoridad "
                            "garante competente o por la Unidad de "
                            "Transparencia; incumplimiento persistente, "
                            "denuncia con evidencia de folios y plazos.",
        }
    return salida


def aprendizaje_para(e):
    """Salida que acompaña a crear_borrador según tipo y tema."""
    if getattr(e, "informacion", False):
        return deber_ser_transparencia(getattr(e, "clave", None))
    if getattr(e, "riesgo", False) or getattr(e, "anonimo", False):
        # Una copia puede llegar a quien está señalado.
        return {
            "tipo": "denuncia_o_asunto_delicado",
            "principio": "Hechos verificables y sin copias: va solo a quien "
                         "investiga. No pidas pruebas que la pongan en "
                         "riesgo.",
            "cuenta_publica": _cuenta_publica(),
        }
    if getattr(e, "tema", None) in TEMAS_ESPACIO_PUBLICO:
        return deber_ser_espacio_publico()
    return {
        "tipo": "solicitud_ciudadana",
        "principio": "Hechos verificables, petición concreta, Para/CC con "
                     "correos institucionales verificados y escalamiento "
                     "citando el mismo folio si no responden.",
        "cuenta_publica": _cuenta_publica(),
    }


def deber_ser_transparencia_resumen(clave_entidad=None):
    """Versión corta para reclamar, donde la respuesta ya es larga."""
    d = deber_ser_transparencia(clave_entidad)
    salida = {
        "tipo": d["tipo"],
        "principio": d["principio"],
        "dividir_si_es_grande": d["dividir_si_es_grande"]["cuando"] + " " +
        d["dividir_si_es_grande"]["por_que"],
        "presentacion": d["presentacion"][:3],
        "plazos_y_escalamiento": d["plazos_y_escalamiento"][-2:],
        "cuenta_publica": d["cuenta_publica"]["regla"],
    }
    if "estado_de_mexico_saimex" in d:
        salida["estado_de_mexico_saimex"] = d["estado_de_mexico_saimex"]
    return salida
