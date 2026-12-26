"""Presión social ética y objetiva: diseño ejecutable del MCP ciudadano.

La presión no es gritar ni atacar un partido. Es hacer imposible ignorar
un problema bien probado: evidencia verificable + responsable por
competencia + propuesta de solución + canal institucional + folio y
plazo + tablero público + escalamiento legal + reconocimiento cuando
resuelven. Las mismas reglas y métricas para toda institución, nivel y
partido; sin acoso, sin inventar y sin datos personales en lo público.
"""

import re

FORMULA = ("evidencia verificable + responsable por competencia + "
           "propuesta de solución + canal institucional + folio y plazo "
           "+ tablero público + escalamiento legal + reconocimiento "
           "cuando resuelven")

PRINCIPIOS = [
    "Imparcialidad radical: mismas métricas para todos; si responden "
    "rápido se reconoce, si no responden se muestra, sin adjetivos "
    "partidistas.",
    "Hechos antes que opinión: foto actual, fecha, ubicación agregada, "
    "medición o documento oficial. Lo no probado se marca reporte "
    "ciudadano o pendiente de verificar.",
    "Solución, no solo queja: ruta posible y estimación a consideración "
    "de la autoridad, que valida técnica y presupuesto y decide.",
    "Responsable óptimo: Para quien debe actuar, CC coadyuvante técnico "
    "o jefe inmediato, escalamiento solo si no hay respuesta sustantiva.",
    "Función clara de cada etiquetado: un representante gestiona y "
    "presiona, no ejecuta; la dependencia inspecciona y programa.",
    "Aprobación humana exacta: nada se envía a una autoridad sin que la "
    "persona apruebe texto, destinatarios y anexos.",
    "Privacidad por diseño: ubicación exacta solo con permiso, "
    "publicación agregada, nombre opcional cuando el sistema lo "
    "permite, nunca datos de terceros.",
    "Acuse no es respuesta: registro, folio, respuesta sustantiva y "
    "resolución son estados distintos.",
    "Corrección pública: si una verificación cambia el reclamo, se "
    "corrige con la misma visibilidad.",
    "Open source y auditable: catálogo, reglas de ruteo, conteos y "
    "metodología abiertos.",
]

# Registro, folio, respuesta y resolución nunca se mezclan en el tablero.
ESTADOS = {
    "creado": "Caso guardado, aún sin enviar.",
    "enviado": "La persona confirmó que lo envió por el canal "
               "institucional.",
    "con_folio": "La autoridad asignó folio. Un acuse de registro no es "
                 "folio.",
    "respondido": "Respuesta sustantiva, resolución, negativa fundada o "
                  "canalización. Un acuse automático NO cuenta.",
    "resuelto": "La persona confirmó que se resolvió; una resolución "
                "de la autoridad se cuenta aparte.",
    "vencido_sin_respuesta": "Pasó el plazo sin respuesta sustantiva. "
                             "Solo entonces se escala.",
}

ESCALAMIENTO = [
    {"paso": 1, "accion": "Recordatorio amable citando folio y plazo.",
     "cuando": "Venció el plazo sin respuesta sustantiva."},
    {"paso": 2, "accion": "Jefe inmediato o coadyuvante, con el mismo "
                           "expediente y folio.",
     "cuando": "El recordatorio no tuvo respuesta sustantiva."},
    {"paso": 3, "accion": "Contraloría u órgano de control interno por "
                           "no respuesta.",
     "cuando": "Sigue el silencio documentado."},
    {"paso": 4, "accion": "Transparencia: solicitud separada por "
                           "custodio y tema, pidiendo los registros tal "
                           "como obran.",
     "cuando": "Falta información para saber qué pasó con el caso."},
    {"paso": 5, "accion": "Denuncia por incumplimiento de obligaciones "
                           "de transparencia.",
     "cuando": "La verificación en vivo del mismo día lo prueba: "
               "ausencia en la plataforma o campos en blanco."},
    {"paso": 6, "accion": "Representantes (regidores, diputaciones, "
                           "senadurías) para gestión y control político.",
     "cuando": "Se necesita gestión; no ejecutan directamente."},
    {"paso": 7, "accion": "Recurso de revisión, queja ante la instancia "
                           "competente o denuncia formal.",
     "cuando": "Solo con evidencia y, cuando aplique, asesoría."},
    {"paso": 8, "accion": "Ruta internacional por competencia (CIDH/OEA, "
                           "OACNUDH/ONU, OCDE, Banco Mundial/BID, "
                           "ONU-Habitat, OPS/OMS, UNESCO u OIT), con el "
                           "expediente y folio nacional primero.",
     "cuando": "La vía nacional no respondió o no resolvió y el tema "
               "entra en el mandato internacional. No sustituye a la "
               "autoridad nacional ni ejecuta la obra."},
]

SALVAGUARDAS = {
    "anti_partidismo": "Prohibido usar el MCP para campaña, propaganda, "
                       "ataques a candidatos o selección sesgada de "
                       "casos. La distribución por nivel o partido "
                       "gobernante solo se audita para detectar sesgo "
                       "del sistema, no para atacar.",
    "anti_acoso": "Un caso, un expediente, recordatorios por plazo. No "
                  "mensajes masivos, insultos, amenazas ni doxxing. Se "
                  "mide a la oficina y al rol, no se persigue a la "
                  "persona: sin fotos privadas, teléfonos personales, "
                  "domicilios ni familia.",
    "anti_desinformacion": "Fuente, fecha y método en cada afirmación. "
                           "Lo estimado se etiqueta estimado, lo "
                           "ciudadano se etiqueta reporte y lo oficial "
                           "se cita. Si no consta responsable o canal, "
                           "se dice pendiente_verificacion.",
    "anti_captura": "Reglas públicas, código abierto, bitácora de "
                    "cambios y conflictos de interés declarados si hay "
                    "financiamiento.",
    "seguridad_ciudadana": "Nombre opcional cuando procede, correo de "
                           "notificaciones y mínimos datos. Riesgo bajo "
                           "no es cero y nunca se promete anonimato "
                           "absoluto ni un resultado.",
    "derecho_de_replica": "La institución puede aportar folio, fecha y "
                          "evidencia de resolución; el tablero se "
                          "actualiza y el reconocimiento se publica.",
    "comunidad": "Vecinos se adhieren a un caso existente en vez de "
                 "mandar correos iguales; la adhesión cuenta como "
                 "respaldo, no como spam. Calificar ideas o resultados "
                 "solo con aprobación de la persona y texto exacto.",
}

METRICAS_BIENESTAR = [
    "% de casos con folio",
    "% de respuesta sustantiva en plazo",
    "tiempo mediano a folio, a respuesta y a resolución",
    "problemas recurrentes por colonia agregada",
    "obra recibida con acta y garantía, no solo inaugurada",
    "mantenimiento cumplido a 90 y 180 días",
    "fracciones de transparencia completas, no solo actualizadas con "
    "campos vacíos",
    "confianza ciudadana: ¿volverías a reportar?, ¿te respondieron?",
]


# Ruta internacional: solo canales oficiales verificados el 2026-12-26.
# Primero el folio y la vía nacional; lo internacional presiona, observa
# o media según su mandato, no ejecuta obra ni sustituye al responsable.
RUTA_INTERNACIONAL = [
    {"temas": ["derechos_humanos", "seguridad", "justicia", "salud",
               "vivienda", "agua", "medio_ambiente", "educacion"],
     "institucion": "CIDH / OEA",
     "mecanismo": "Petición individual y medidas cautelares ante la "
                  "Comisión Interamericana de Derechos Humanos",
     "canal_oficial": "https://www.oas.org/ipsp/default.aspx?lang=es",
     "correo_oficial": "cidhdenuncias@oas.org",
     "requisito": "Regla general: agotar los recursos internos y "
                  "presentar dentro del plazo del sistema (6 meses de "
                  "la decisión final, con excepciones). Guardar folio "
                  "y respuestas nacionales.",
     "limite": "Determina responsabilidad internacional del Estado; no "
               "repara directamente el problema local."},
    {"temas": ["derechos_humanos", "seguridad", "justicia", "salud",
               "vivienda", "agua", "medio_ambiente", "trabajo",
               "educacion"],
     "institucion": "OACNUDH / ONU",
     "mecanismo": "Comunicaciones a Procedimientos Especiales "
                  "(relatorías y grupos de trabajo) y órganos de "
                  "tratados cuando aplique",
     "canal_oficial":
         "https://www.ohchr.org/es/special-procedures-human-rights-council",
     "correo_oficial": None,
     "requisito": "Hechos, fecha, lugar, presuntas víctimas y autores; "
                  "lenguaje sin abuso ni motivación política evidente. "
                  "No exige agotar recursos internos.",
     "limite": "Expertos independientes: piden información y recomiendan; "
               "no son tribunal ni pueden obligar."},
    {"temas": ["empresa", "multinacional", "corrupcion_empresarial",
               "medio_ambiente", "trabajo", "derechos_humanos"],
     "institucion": "OCDE — Punto Nacional de Contacto de México",
     "mecanismo": "Instancia específica por posible incumplimiento de "
                  "las Líneas Directrices OCDE por una empresa "
                  "multinacional, con mediación",
     "canal_oficial": "https://ventanillaunica.economia.gob.mx/objective/1882?l=es",
     "correo_oficial": "pnc.mexico@economia.gob.mx",
     "requisito": "Identificar empresa multinacional, directriz "
                  "incumplida, daño y gestión nacional previa si la hay.",
     "limite": "Media y declara; no sanciona como un juez ni sustituye "
               "a la autoridad mexicana."},
    {"temas": ["proyecto_banco_mundial", "obra_financiada", "medio_ambiente",
               "vivienda"],
     "institucion": "Banco Mundial — Mecanismo de Rendición de Cuentas",
     "mecanismo": "Solicitud de inspección al Panel de Inspección / "
                  "resolución de disputas por proyecto financiado",
     "canal_oficial":
         "https://www.inspectionpanel.org/sites/default/files/publications/Accountability-Mechanism-Brochure-Spanish.pdf",
     "correo_oficial": "accountability@worldbank.org",
     "requisito": "Dos o más personas afectadas por un proyecto "
                  "financiado por el Banco Mundial; nombrar proyecto y "
                  "daño. Sin proyecto del Banco, no aplica.",
     "limite": "Revisa si el Banco cumplió sus políticas; no juzga al "
               "municipio en general."},
    {"temas": ["proyecto_bid", "obra_financiada", "medio_ambiente",
               "vivienda"],
     "institucion": "BID — MICI",
     "mecanismo": "Mecanismo Independiente de Consulta e Investigación "
                  "del Grupo BID, último recurso",
     "canal_oficial":
         "https://www.iadb.org/es/quienes-somos/buzon-de-quejas/portal-de-quejas",
     "correo_oficial": "mecanismo@iadb.org",
     "requisito": "Comunidad afectada por proyecto del Grupo BID y "
                  "contacto previo con la oficina del BID en el país. "
                  "Sin proyecto BID, no aplica.",
     "limite": "Consulta e investigación sobre políticas del Grupo BID; "
               "no ejecuta obra municipal."},
    {"temas": ["ciudad", "vivienda", "parque", "espacio_publico",
               "urbano", "agua"],
     "institucion": "ONU-Habitat México",
     "mecanismo": "Colaboración técnica y seguimiento de Nueva Agenda "
                  "Urbana / ODS 11 con la oficina en México",
     "canal_oficial": "https://mexico.un.org/es/contact-us",
     "correo_oficial": "unhabitat-mexico@un.org",
     "requisito": "Expediente nacional primero: folio, evidencia, "
                  "indicadores urbanos y propuesta. Es ruta de "
                  "acompañamiento y visibilidad técnica.",
     "limite": "No es mecanismo de queja individual ni ejecuta obra; "
               "no prometer que intervendrá en un parque concreto."},
    {"temas": ["salud"],
     "institucion": "OPS/OMS",
     "mecanismo": "Sin queja individual contra el sistema nacional de "
                  "salud; su portal es para faltas de conducta de la "
                  "propia OPS. El derecho a la salud se escala por "
                  "CIDH/OACNUDH según el caso",
     "canal_oficial": "https://www.paho.org/es/denuncia-las-faltas-de-conducta",
     "correo_oficial": "investigations@paho.org",
     "requisito": "Solo usar ese correo si la falta es de personal o "
                  "programas de la OPS; para atención nacional, folio "
                  "nacional y ruta de derechos humanos.",
     "limite": "No sustituye a la autoridad de salud ni resuelve un "
               "caso clínico individual."},
    {"temas": ["educacion", "cultura", "patrimonio", "ciencia"],
     "institucion": "UNESCO",
     "mecanismo": "Comunicaciones relativas a derechos humanos en "
                  "educación, ciencia y cultura ante el Comité de "
                  "Convenciones y Recomendaciones",
     "canal_oficial": "https://www.unesco.org/es/node/164789",
     "correo_oficial": None,
     "requisito": "Carta firmada en inglés o francés al Director de la "
                  "Oficina de Normas Internacionales y Asuntos "
                  "Jurídicos, con hechos breves; luego se llena el "
                  "formulario que remite la Secretaría.",
     "limite": "Procedimiento confidencial de examen; no es tribunal "
               "ni ordena directamente a la autoridad local."},
    {"temas": ["trabajo", "sindical", "laboral"],
     "institucion": "OIT",
     "mecanismo": "Reclamaciones (art. 24) y quejas de libertad "
                  "sindical ante el Comité de Libertad Sindical",
     "canal_oficial":
         "https://www.ilo.org/es/normas-internacionales-del-trabajo/aplicacion-y-promocion-de-las-normas-internacionales-del-trabajo-comprender/sistema-de-control-de-la-oit-procedimientos-especiales/reclamaciones",
     "correo_oficial": None,
     "requisito": "La reclamación la presenta una organización de "
                  "trabajadores o empleadores, no una persona sola; "
                  "citar convenio ratificado y gestión nacional.",
     "limite": "Examina y recomienda al gobierno; no sustituye al "
               "tribunal laboral ni a la inspección nacional."},
]

_PALABRAS_TEMA = {
    "derechos_humanos": ("derecho", "discrimin", "desaparec", "tortura",
                         "abuso", "represalia"),
    "seguridad": ("policía", "policia", "seguridad", "detención",
                  "detencion"),
    "justicia": ("fiscalía", "fiscalia", "juez", "justicia", "impunidad"),
    "salud": ("salud", "hospital", "médico", "medico", "medicamento",
              "clínica", "clinica"),
    "vivienda": ("vivienda", "desalojo", "casa", "habitat", "hábitat"),
    "agua": ("agua", "drenaje", "saneamiento"),
    "medio_ambiente": ("ambiente", "contamin", "río", "rio", "basura",
                       "árbol", "arbol"),
    "educacion": ("educación", "educacion", "escuela", "maestro"),
    "cultura": ("cultura", "patrimonio", "museo"),
    "patrimonio": ("patrimonio", "histórico", "historico"),
    "ciencia": ("ciencia", "investigador"),
    "trabajo": ("trabajo", "laboral", "despido", "salario"),
    "sindical": ("sindicato", "sindical", "huelga"),
    "empresa": ("empresa", "multinacional", "fábrica", "fabrica",
                "planta"),
    "ciudad": ("ciudad", "urbano", "colonia", "municipio"),
    "parque": ("parque", "juegos", "cancha", "espacio público",
               "espacio publico"),
    "espacio_publico": ("parque", "plaza", "espacio público",
                        "espacio publico"),
    "urbano": ("urbano", "ciudad", "movilidad", "transporte"),
    "proyecto_banco_mundial": ("banco mundial",),
    "proyecto_bid": ("bid", "banco interamericano"),
    "obra_financiada": ("proyecto financiado", "obra financiada"),
}


def ruta_internacional(tema=None, problema=None):
    """Instituciones internacionales por competencia, sin inventar.

    Primero folio y vía nacional. Solo canales oficiales verificados;
    cada ruta dice su requisito y su límite para no prometer de más.
    """
    texto = f"{tema or ''} {problema or ''}".lower()
    temas = {t for t, palabras in _PALABRAS_TEMA.items()
             if t in texto or any(p in texto for p in palabras)}
    if tema:
        temas.add(str(tema).strip().lower())
    rutas = [dict(r, verificado_en="2026-12-26")
             for r in RUTA_INTERNACIONAL if temas & set(r["temas"])]
    return {
        "regla": "Primero folio y vía nacional documentada; lo "
                 "internacional es escalamiento por competencia, con "
                 "las mismas reglas para todo gobierno y partido. "
                 "Ninguna institución internacional ejecuta la obra "
                 "local ni sustituye al responsable nacional.",
        "temas_detectados": sorted(temas),
        "rutas": rutas,
        "sin_ruta": None if rutas else (
            "Sin tema internacional claro: no se inventa una ruta; "
            "seguir la vía nacional y revisar el mandato antes de "
            "escribir fuera."),
    }


def diseno():
    """El diseño completo, para que cualquier Muse lo aplique igual."""
    return {
        "formula": FORMULA,
        "frase": "No buscamos culpables para linchar; buscamos "
                 "responsables para resolver, con evidencia, plazo y "
                 "memoria pública.",
        "principios": PRINCIPIOS,
        "estados": ESTADOS,
        "escalamiento": ESCALAMIENTO,
        "salvaguardas": SALVAGUARDAS,
        "metricas_de_bienestar": METRICAS_BIENESTAR,
        "ruta_internacional": ruta_internacional(),
        "imparcialidad": "Las mismas definiciones y métricas para todas "
                         "las instituciones, niveles y partidos. No es "
                         "una muestra representativa ni una "
                         "clasificación de peores personas.",
    }


def clasificar_acuse(tipo):
    """Registro, folio, respuesta y resolución son estados distintos."""
    tabla = {
        "registro": ("recibido", False,
                     "Correo o acuse de registro: solo prueba que se "
                     "recibió. No es folio ni respuesta."),
        "acuse_automatico": ("recibido", False,
                             "Acuse automático: no cuenta como "
                             "respuesta sustantiva."),
        "folio": ("con_folio", False,
                  "Hay folio para dar seguimiento; todavía no hay "
                  "respuesta."),
        "respuesta": ("respondido", True,
                      "Respuesta sustantiva, negativa fundada o "
                      "canalización: sí cuenta como respondido."),
        "resolucion": ("respondido", True,
                       "Resolución de la autoridad: cuenta como "
                       "respuesta y se cuenta aparte de resuelto, "
                       "porque también puede negar lo pedido."),
        "resuelto_confirmado": ("resuelto", True,
                                "La persona confirmó que se resolvió."),
    }
    clave = str(tipo or "").strip().lower()
    if clave not in tabla:
        return {"estado": "sin_clasificar",
                "cuenta_como_respuesta": False,
                "nota": "No se sabe qué es; no se cuenta como respuesta "
                        "hasta clasificarlo."}
    estado, cuenta, nota = tabla[clave]
    return {"estado": estado, "cuenta_como_respuesta": cuenta,
            "nota": nota}


def siguiente_escalamiento(estado, vencido=False, recordatorios=0):
    """Escalar por plazo vencido y silencio documentado, nunca por enojo."""
    estado = str(estado or "").strip().lower()
    if estado in ("resuelto", "resuelto_confirmado"):
        return {"escalar": False,
                "accion": "Reconocer públicamente que se resolvió y "
                          "vigilar el mantenimiento a 90 y 180 días."}
    if estado in ("respondido", "respuesta", "resolucion"):
        return {"escalar": False,
                "accion": "Hay respuesta sustantiva: reconocerla en el "
                          "tablero y dar seguimiento a lo que prometió, "
                          "con su fecha."}
    if not vencido:
        return {"escalar": False,
                "accion": "Esperar el plazo. Sin plazo vencido no se "
                          "escala; se guarda el folio y la fecha."}
    paso = min(1 + max(int(recordatorios or 0), 0), len(ESCALAMIENTO))
    elegido = ESCALAMIENTO[paso - 1]
    return {"escalar": True, "paso": elegido["paso"],
            "accion": elegido["accion"], "cuando": elegido["cuando"],
            "regla": "Citar el mismo folio y el mismo expediente; un "
                     "caso, un expediente, sin mensajes masivos."}


def correccion_publica(antes, ahora, decision):
    """Tres frases claras: qué cambió, qué sigue cierto, qué se decide."""
    return {
        "que_cambio": str(antes or "").strip(),
        "que_sigue_cierto": str(ahora or "").strip(),
        "decision": str(decision or "").strip(),
        "regla": "Corregir con la misma visibilidad del reclamo "
                 "original; no denunciar lo que la verificación en "
                 "vivo ya desmintió.",
    }


_CAMPANA = re.compile(
    r"\b(vota|voten|votar)\s+por\b|\bcampa[ñn]a\b|\bcandidat[oa]s?\b|"
    r"\bpropaganda\b", re.IGNORECASE)
_INSULTO = re.compile(
    r"\b(pendejo|idiota|imb[ée]cil|corrupto\s+de\s+mierda|rata|"
    r"chingada|maldito)\b", re.IGNORECASE)
_AMENAZA = re.compile(
    r"\b(te\s+voy\s+a|los\s+vamos\s+a|van\s+a\s+ver|amenaz)", re.IGNORECASE)
_TELEFONO = re.compile(r"(?<!\d)(?:\+?52[\s-]?)?(?:\d[\s-]?){10}(?!\d)")
_MASIVO = re.compile(
    r"\b(manden|env[íi]en|reenv[íi]en)\b.{0,40}\b(todos|masivo|"
    r"cadena)\b", re.IGNORECASE)


def revisar_texto(texto):
    """Salvaguardas antes de enviar: sin partido, acoso ni datos ajenos."""
    texto = str(texto or "")
    observaciones = []
    if _CAMPANA.search(texto):
        observaciones.append(
            "Suena a campaña o propaganda: el MCP no se usa para "
            "partidos ni candidatos; deja solo el hecho y la solución.")
    if _INSULTO.search(texto):
        observaciones.append(
            "Hay un insulto: se quita. Firme y profesional presiona "
            "más que insultar.")
    if _AMENAZA.search(texto):
        observaciones.append(
            "Suena a amenaza: se quita. Se escala por plazo vencido, "
            "no por enojo.")
    if _TELEFONO.search(texto):
        observaciones.append(
            "Parece un teléfono: no se publican teléfonos personales; "
            "solo canales institucionales verificados.")
    if _MASIVO.search(texto):
        observaciones.append(
            "Pide envío masivo: un caso, un expediente. La comunidad "
            "se adhiere al caso, no manda correos iguales.")
    return {"apto": not observaciones, "observaciones": observaciones,
            "regla": "Mismo trato a toda institución y partido; "
                     "evidencia, solución, folio y plazo."}


def _reconocimiento(por_institucion):
    """Reconocer a quien responde y resuelve; nunca linchar personas."""
    reconocidas, sin_respuesta = [], []
    for id_, m in (por_institucion or {}).items():
        if id_ == "otros_agrupados" or not isinstance(m, dict):
            continue
        nombre = m.get("institucion") or id_
        if m.get("resueltos") or m.get("respondidos_en_plazo"):
            reconocidas.append({
                "institucion": nombre,
                "resueltos": m.get("resueltos", 0),
                "respondidos_en_plazo": m.get("respondidos_en_plazo", 0),
                "dias_medianos_respuesta":
                    m.get("dias_medianos_respuesta"),
                "nota": "Reconocimiento por responder o resolver con "
                        "la misma regla que se aplica a todas."})
        if m.get("vencidos_sin_respuesta"):
            sin_respuesta.append({
                "institucion": nombre,
                "vencidos_sin_respuesta": m["vencidos_sin_respuesta"],
                "nota": "Sin respuesta sustantiva en plazo; toca "
                        "escalar citando el folio, no atacar a una "
                        "persona."})
    reconocidas.sort(key=lambda r: (-(r["resueltos"] or 0),
                                    -(r["respondidos_en_plazo"] or 0)))
    sin_respuesta.sort(key=lambda r: -r["vencidos_sin_respuesta"])
    return reconocidas, sin_respuesta


def tablero_desde_cuenta(cuenta):
    """Tablero público enviado/respondido/resuelto/vencido, agregado."""
    if not isinstance(cuenta, dict) or not cuenta.get(
            "datos_disponibles") or not cuenta.get("totales"):
        return {
            "datos_disponibles": False,
            "alcance": (cuenta or {}).get(
                "alcance",
                "Este servidor no guarda casos; sin datos no se "
                "inventan ceros ni una cuenta nacional."),
            "tablero": None,
        }
    t = cuenta["totales"]
    reconocidas, sin_respuesta = _reconocimiento(
        cuenta.get("por_institucion"))
    return {
        "datos_disponibles": True,
        "alcance": cuenta.get("alcance"),
        "tablero": {
            "creados": t.get("casos"),
            "borradores": t.get("borradores"),
            "enviados": t.get("enviados"),
            "con_folio": t.get("con_folio"),
            "respondidos": t.get("respondidos_validos"),
            "respondidos_en_plazo": t.get("respondidos_en_plazo"),
            "resueltos": t.get("resueltos"),
            "vencidos_sin_respuesta": t.get("vencidos_sin_respuesta"),
            "tasa_respuesta": t.get("tasa_respuesta"),
            "tasa_respuesta_en_plazo":
                t.get("tasa_respuesta_en_plazo"),
            "dias_medianos_respuesta":
                t.get("dias_medianos_respuesta"),
            "acuse_no_es_respuesta": True,
            "definiciones": cuenta.get("definiciones"),
        },
        "reconocimiento": reconocidas,
        "sin_respuesta_en_plazo": sin_respuesta,
        "desglose": {k: cuenta.get(k) for k in (
            "por_institucion", "por_nivel", "por_tema", "por_estado",
            "por_municipio") if k in cuenta},
        "privacidad": "Solo agregados por institución, nivel, tema y "
                      "territorio; sin nombres ni datos personales.",
    }


class PresionSocialMixin:
    """Herramienta `presion_social_etica`: diseño + tablero + revisión."""

    def presion_social_etica(self, nivel=None, institucion=None,
                             tema=None, estado=None, municipio=None,
                             para_publicar=False, texto_a_revisar=None, problema=None):
        cuenta = self.estadisticas_publicas(
            nivel=nivel, institucion=institucion, tema=tema,
            estado=estado, municipio=municipio,
            para_publicar=para_publicar)
        resultado = {
            "diseno": diseno(),
            **tablero_desde_cuenta(cuenta),
            "siguiente_paso_general": (
                "Evidencia + responsable + solución + folio/plazo; si "
                "vence sin respuesta sustantiva, escalar un paso "
                "citando el mismo folio; si resuelven, reconocerlo."),
        }
        resultado["ruta_internacional"] = ruta_internacional(
            tema=tema, problema=problema)
        if texto_a_revisar:
            resultado["revision_texto"] = revisar_texto(texto_a_revisar)
        return resultado
