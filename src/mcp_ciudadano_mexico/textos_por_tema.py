"""Lo que cambia de un tema a otro en los escritos: solo textos.

escritos.py arma la carta; aquí se corrige cómo se dice cada tema.
"""

from dataclasses import dataclass

NOMBRE_TEMA = {
    "agua_municipal": "agua potable", "drenaje": "drenaje",
    "alumbrado": "alumbrado público", "baches": "baches o daños en la calle",
    "basura": "basura y limpieza", "seguridad_local": "seguridad",
    "escuela": "educación", "salud": "atención médica",
    "transporte": "transporte público", "corrupcion": "posible corrupción",
    "licencias_locales": "permisos o licencias", "ruido": "ruido",
    "poda": "árboles que hay que atender", "predial": "predial",
    "registro_civil": "Registro Civil",
    "carreteras_federales": "carretera federal",
    "carreteras_estatales": "carretera estatal",
    "electricidad": "servicio de luz", "telecom": "telefonía o internet",
    "agua_federal": "ríos, presas o canales",
    "derechos_humanos": "derechos humanos",
    "transparencia": "información pública",
    "parques_mercados": "parques, jardines o mercados",
    "consumo": "compra o servicio",
    "servicios_financieros": "servicios financieros",
    "elecciones": "trámites electorales", "justicia": "justicia",
    "gas": "servicio de gas", "proteccion_civil": "protección civil",
    "hidrocarburos": "ductos o combustibles", "extorsion": "extorsión",
    "personas_desaparecidas": "búsqueda de una persona",
    "violencia_familiar": "violencia familiar",
    "salud_mental": "salud mental",
    "ninez": "protección de niñas, niños o adolescentes",
    "seguridad_social": "seguridad social", "laboral": "trabajo",
    "medio_ambiente": "medio ambiente", "fauna": "cuidado de animales",
    "vialidad": "vialidad", "salubridad": "salubridad", "curp": "CURP",
    "impuestos_federales": "impuestos",
    "programas_sociales": "programas sociales", "pasaporte": "pasaporte",
    "correos": "servicio postal", "discriminacion": "discriminación",
}


# Sigue a «Solicito su apoyo para» si la persona no dijo qué quiere.
PARA = {
    "agua_municipal": "resolver un problema de agua potable",
    "drenaje": "resolver un problema de drenaje",
    "alumbrado": "reparar el alumbrado público",
    "baches": "reparar una calle o banqueta dañada",
    "basura": "atender un problema de basura",
    "seguridad_local": "atender un problema de seguridad",
    "escuela": "atender un problema en una escuela",
    "salud": "que se revise un caso de atención médica",
    "transporte": "resolver un problema con el transporte público",
    "corrupcion": "que se investigue un caso de posible corrupción",
    "licencias_locales": "que se revise un asunto de permisos o licencias",
    "ruido": "atender un problema de ruido",
    "poda": "que se revisen y atiendan unos árboles",
    "predial": "resolver un problema con el predial",
    "registro_civil": "resolver un trámite del Registro Civil",
    "carreteras_federales": "atender un problema en una carretera federal",
    "carreteras_estatales": "atender un problema en una carretera estatal",
    "electricidad": "corregir una falla en el servicio de luz",
    "telecom": "corregir una falla en el servicio de telefonía o internet",
    "agua_federal": "atender un problema en un río, una presa o un canal",
    "derechos_humanos": "que se revise una posible violación a derechos "
                        "humanos",
    "transparencia": "resolver un problema con una solicitud de información",
    "parques_mercados": "mejorar un parque, un jardín o un mercado",
    "consumo": "resolver un problema con una compra o un servicio",
    "servicios_financieros": "resolver un problema con un servicio "
                             "financiero",
    "elecciones": "resolver un trámite electoral",
    "justicia": "que se atienda un asunto de justicia",
    "gas": "resolver un problema con el servicio de gas",
    "proteccion_civil": "que se revise un riesgo de protección civil",
    "hidrocarburos": "que se revise un problema con ductos o combustibles",
    "extorsion": "recibir protección por un caso de extorsión",
    "personas_desaparecidas": "que se busque a una persona desaparecida",
    "violencia_familiar": "recibir protección por violencia familiar",
    "salud_mental": "recibir atención de salud mental",
    "ninez": "proteger a una niña, un niño o adolescente",
    "seguridad_social": "resolver un problema con mi seguridad social",
    "laboral": "resolver un problema en mi trabajo",
    "medio_ambiente": "atender un posible daño al medio ambiente",
    "fauna": "atender un problema con animales",
    "vialidad": "resolver un problema de vialidad",
    "salubridad": "atender un problema de salubridad",
    "curp": "corregir un problema con mi CURP",
    "impuestos_federales": "resolver un problema con mis impuestos",
    "programas_sociales": "resolver un problema con un programa social",
    "pasaporte": "resolver el trámite de mi pasaporte",
    "correos": "resolver un problema con el servicio postal",
    "discriminacion": "que se atienda un caso de discriminación",
}
PARA_GENERAL = {"arreglar": "resolver un problema",
                 "reportar": "que se revise un problema"}
# (tema, si el texto lo dice, pedido más preciso). Gana el primero.
PARA_SI_DICE = (
    ("baches", r"\b(?:no|sin|falta) (?:\w+ ){0,3}paviment",
     "que se revise si la calle se puede pavimentar"),
    ("baches", r"\b(?:un|el|este|ese) baches?\b|\bbache\b",
     "reparar un bache"),
    ("baches", r"\bbaches\b", "reparar unos baches"),
    ("agua_municipal", r"\bfuga\b", "reparar una fuga de agua"),
    ("drenaje", r"\b(?:sin|falta|robaron|no tiene) (?:\w+ ){0,3}tapa\b",
     "poner la tapa de una coladera"),
)
MI_SERVICIO = {
    "agua_municipal": "agua", "electricidad": "luz", "gas": "gas",
    "telecom": "telefonía o internet"}
# Reciben quejas contra una empresa y abren una conciliación.
CONTRA_EMPRESA = {"profeco": "la empresa",
                   "condusef": "la institución financiera"}

# Completa «Atenderlo ahora ayudaría a». Lo delicado y los trámites no llevan.
_CUADRA = "y sería una mejora que toda la cuadra notaría"
AYUDA = {
    "baches": f"prevenir accidentes {_CUADRA}",
    "vialidad": "prevenir accidentes y a que todas las personas pasen con "
                "más seguridad",
    "carreteras_federales": "prevenir accidentes y cuidar a quienes pasan "
                            "por ahí",
    "carreteras_estatales": "prevenir accidentes y cuidar a quienes pasan "
                            "por ahí",
    "alumbrado": f"caminar con más seguridad de noche {_CUADRA}",
    "agua_municipal": "evitar que el problema crezca y afecte a más hogares",
    "drenaje": "evitar que el problema crezca y afecte a más hogares",
    "agua_federal": "evitar que el problema crezca y afecte a más personas",
    "basura": "tener un espacio más limpio y sano para todas las personas",
    "salubridad": "tener un espacio más limpio y seguro",
    "parques_mercados": "tener un espacio en buen estado para todas las "
                        "personas",
    "poda": "prevenir accidentes y cuidar los árboles",
    "fauna": "evitar accidentes y cuidar a los animales",
    "seguridad_local": "prevenir un incidente y dar más tranquilidad a la "
                       "colonia",
    "proteccion_civil": "prevenir un accidente y dar más tranquilidad a la "
                        "colonia",
    "gas": "prevenir un accidente y dar más tranquilidad a las familias",
    "hidrocarburos": "prevenir un accidente",
    "ruido": "que las familias puedan descansar",
    "licencias_locales": "dar certeza a todas las partes",
    "medio_ambiente": "evitar un daño mayor",
    "escuela": "que el alumnado estudie en mejores condiciones",
    "transporte": "que el servicio sea más seguro para quienes lo usan",
    "electricidad": "evitar más fallas en la zona",
    "telecom": "evitar más fallas en la zona",
    "correos": "que la correspondencia llegue a tiempo",
}
# (tema, si el texto lo dice, qué mejoraría). Gana el primero.
AYUDA_SI_DICE = (
    ("baches", r"\b(?:banquetas?|rampas?|andador|silla de ruedas)\b",
     "que todas las personas puedan pasar con seguridad"),
    ("drenaje", r"\btapa\b|\b(?:coladera|alcantarilla) (?:\w+ )?abiert",
     "evitar una caída"),
    ("drenaje", r"\b(?:casas?|se (?:nos |me )?mete)\b",
     "que el agua sucia deje de entrar a las casas"),
    ("agua_municipal", r"\b(?:fuga|desperdici\w+|tirando agua)\b",
     "dejar de desperdiciar agua"),
    ("agua_municipal", r"\b(?:cafe|turbia|sucia|amarilla|huele)\b",
     "que el agua vuelva a llegar limpia a las casas"),
    ("agua_municipal", r"\b(?:sin (?:\w+ ){0,3}agua|no (?:\w+ ){1,3}agua)\b",
     "que las familias vuelvan a tener agua en su casa"),
    ("fauna", r"\b(?:mord|muerd|ataca)\w*",
     "evitar que muerdan a alguien más"),
    ("escuela", r"\b(?:cuotas?|cobr\w+|inscri\w+)\b",
     "que nadie se quede sin clases por un pago"),
    ("escuela", r"\bagua\b", "que las niñas y los niños tengan agua para "
     "beber en la escuela"),
    ("salud", r"\b(?:medicinas?|medicamentos?|vacunas?)\b",
     "que nadie interrumpa su tratamiento"),
    ("salud", r"\b(?:medicos?|doctor\w*|enfermer\w+|personal)\b",
     "que haya atención cuando alguien la necesite"),
    ("salud", r"\bambulancias?\b", "que la ayuda llegue a tiempo"),
)
# Una idea se explica sola; aquí la frase del tema vale para cualquiera.
AYUDA_A_IDEAS = {"parques_mercados", "alumbrado", "vialidad", "basura"}
# Lugares que el pedido ya puede nombrar: «los perros de la colonia».
TIPOS_DE_LUGAR = (
    "calle avenida colonia barrio carretera autopista camino rio arroyo "
    "canal presa laguna parque jardin plaza mercado malecon escuela primaria "
    "secundaria preparatoria kinder hospital clinica unidad fraccionamiento "
    "privada pueblo comunidad sierra puente banqueta esquina terreno "
    "deportivo panteon").split()


# ---------- qué se pregunta, se adjunta y, en lo delicado, se pide ----------
@dataclass(frozen=True)
class Grupo:
    temas: tuple = ()
    pregunta: str = ""
    adjunta: tuple = ()
    contestada: str = ""    # si el texto ya lo dice, no se pregunta
    pide: tuple = ()        # solo en lo delicado, que pide varias cosas


_FOTOS = "Fotos del lugar, si puedes tomarlas sin riesgo."
DAR_NOMBRE = "¿Quieres que sepan que fuiste tú, o prefieres no dar tu nombre?"
_A_QUE_HORA = "¿En qué días y horas pasa?"

GRUPOS = (
    Grupo(("baches", "vialidad", "carreteras_estatales",
           "carreteras_federales"),
          "¿Ya causó algún accidente o daño?",
          (_FOTOS, "Referencia del punto: calle y entre qué calles."),
          r"cayo|cayeron|caid[ao]s?|choqu|choc|accident|ponch|atropell|"
          r"lastim"),
    Grupo(("alumbrado",),
          "¿Cuántas lámparas fallan y qué número tiene el poste?",
          (_FOTOS, "Número del poste, si se ve."),
          r"(?:\d+|un|una|dos|tres|cuatro|cinco|seis) (?:lampara|poste|foco|"
          r"luminaria|farol)"),
    Grupo(("agua_municipal", "drenaje", "agua_federal"),
          "¿Es una fuga, falta de agua o un drenaje tapado?",
          (_FOTOS, "Recibo de agua, sin mostrar datos que no hagan falta."),
          r"fuga|tapad|tapa|drenaje|aguas negras|sin (?:\w+ ){0,3}agua|"
          r"agua cae|no (?:\w+ ){0,3}agua|cafe|turbia|sucia|huele|olor"),
    Grupo(("basura", "parques_mercados", "poda", "fauna", "salubridad"),
          "¿Pone a alguien en riesgo o estorba el paso?",
          (_FOTOS, "Fechas en que ha ocurrido."),
          r"\d+ (?:dia|semana|mes)|cada"),
    Grupo(("seguridad_local", "proteccion_civil", "gas", "hidrocarburos"),
          _A_QUE_HORA,
          ("Días, horas y lugar. No tomes fotos si te pone en riesgo.",),
          r"noche|diario|madrugada|manana|tarde|\d+ horas"),
    Grupo(("ruido", "licencias_locales", "medio_ambiente"), _A_QUE_HORA,
          ("Días y horarios en que ocurre.", _FOTOS),
          r"noche|diario|madrugada|manana|tarde|domingo|sabado"),
    Grupo(("escuela",),
          "¿Cómo se llama la escuela y es pública o particular?",
          ("Avisos o recibos de la escuela, si los hay.",),
          r"(?:escuela|primaria|secundaria|kinder) (?:publica|particular)"),
    Grupo(("transporte",), "¿Qué ruta y qué número de unidad es?",
          ("Ruta, número de unidad, día y hora.",), r"ruta \w*\d|unidad \d"),
    Grupo(("electricidad", "telecom", "correos"),
          "¿Qué número de servicio o de reporte tienes?",
          ("Recibo o número de servicio.",)),
    Grupo(("predial", "registro_civil", "curp", "pasaporte", "elecciones",
           "impuestos_federales", "programas_sociales", "transparencia",
           "consumo", "servicios_financieros"),
          "¿Qué trámite es y qué te contestaron?",
          ("Comprobante del trámite. Tapa los datos que no hagan falta.",)),
    # ---------- sobrios ----------
    Grupo(("corrupcion",), DAR_NOMBRE,
          ("Fechas, lugar, área y pruebas que ya tengas. No te arriesgues "
           "para conseguir más.",),
          pide=("Que se investigue si estos hechos constituyen una falta "
                "administrativa.",
                "Que se mantengan confidenciales mis datos.",
                "Que me informen qué área lleva el caso y cómo puedo aportar "
                "más información.")),
    Grupo(("derechos_humanos", "discriminacion", "justicia"),
          "¿Qué día fue, en qué lugar y quién intervino?",
          ("Documentos o testigos que ya tengas.",),
          pide=("Que se revisen los hechos y se tomen las medidas que "
                "correspondan.",
                "Que me informen qué área atiende el caso y qué sigue.",
                "Que se cuiden mis datos personales.")),
    Grupo(("violencia_familiar", "ninez", "extorsion"),
          "¿Hay alguien en peligro en este momento?",
          ("Solo lo que ya tengas a salvo. No pongas nombres de menores de "
           "edad.",),
          pide=("Que se tomen pronto las medidas de protección que "
                "correspondan.",
                "Que me informen qué área atiende el caso y qué sigue.",
                "Que se cuiden los datos de las personas afectadas.")),
    Grupo(("personas_desaparecidas",),
          "¿Ya hay reporte o carpeta, y qué número tiene?",
          ("Número de reporte o carpeta, si lo hay.",),
          pide=("Que se inicien o continúen de inmediato las acciones de "
                "búsqueda.",
                "Que me informen qué se ha hecho y quién está a cargo.")),
    Grupo(("salud", "salud_mental", "seguridad_social"),
          "¿En qué clínica u hospital fue?",
          ("Receta, cita o pase, si lo pide el trámite. Son datos delicados: "
           "envíalos solo a la institución.",),
          r"clinica|hospital|centro de salud|umf",
          pide=("Que se revise el caso y se dé la atención que corresponda.",
                "Que me informen la fecha y el área que lo atenderá.")),
    Grupo(("laboral",), "¿En qué fecha fue y para quién trabajas?",
          ("Contrato, recibos o mensajes que tengas.",),
          pide=("Que se atienda mi caso y me orienten sobre mis opciones.",
                "Que me digan qué documentos necesito y qué sigue.")),
)
GENERAL = Grupo(
    pregunta="¿Qué quieres que haga la autoridad?",
    adjunta=("Fotos o documentos que muestren lo que cuentas.",))
POR_TEMA = {tema: grupo for grupo in GRUPOS for tema in grupo.temas}
# Aunque el tema sea otro, un delito o una amenaza cambian lo que se pide.
DELICADO = Grupo(
    pregunta="¿Hay alguien en peligro en este momento?",
    adjunta=("Solo lo que ya tengas. No te arriesgues para conseguir más.",),
    pide=("Que se revisen los hechos y se tomen las medidas que "
          "correspondan.",
          "Que se cuiden mis datos y no se revele quién dio aviso.",
          "Que me informen qué área atiende el caso y qué sigue."))
MI_COBRO = Grupo(
    pregunta="¿De qué fecha es el recibo, qué número de servicio tienes y "
             "cuánto pagas normalmente?",
    adjunta=("El recibo o contrato. Tapa los datos que no hagan falta.",))
MI_CORTE = Grupo(
    pregunta="¿Qué día lo cortaron y qué número de servicio tienes?",
    adjunta=("El último recibo y el aviso de corte, si te lo dieron.",))
MI_FALLA = Grupo(
    pregunta="¿Qué número de contrato o de reporte tienes?",
    adjunta=("Los números de reporte y el recibo o contrato. Tapa los datos "
             "que no hagan falta.",))
# Para no preguntar por la empresa si ya la nombró.
EMPRESAS = (
    r"\b(?:telmex|telcel|izzi|totalplay|megacable|movistar|at t|sky|dish|"
    r"coppel|elektra|liverpool|walmart|bodega aurrera|soriana|chedraui|"
    r"oxxo|amazon|mercado libre|shein|uber|didi|rappi|bbva|banamex|"
    r"citibanamex|santander|banorte|hsbc|scotiabank|azteca|aeromexico|"
    r"volaris|vivaaerobus)\b")
