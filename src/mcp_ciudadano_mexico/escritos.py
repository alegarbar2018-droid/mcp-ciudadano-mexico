"""Redacción de escritos ciudadanos: peticiones, solicitudes y seguimientos.

Reglas que este módulo hace cumplir:
- Los hechos son los de la persona. Aquí solo se limpian y se ordenan.
- Lo que no se sabe se omite. Solo quedan entre corchetes los datos sin los
  que el escrito no sirve: nombre, medio de respuesta y lugar.
- El primer escrito es una carta breve que invita a resolver: qué se pide,
  qué pasa, qué mejora y qué se agradece. Los asuntos delicados son sobrios.
- Solo se numera cuando hay varias cosas que pedir.
- Solo se citan normas de fundamentos.json que aplican a ese tema y nivel.
"""

import re
from dataclasses import dataclass, field, replace

from . import senales
from .catalogo import leer_json
from .territorio import norm
from .textos_por_tema import (  # noqa: F401 (GRUPOS se usa al probar)
    AYUDA, AYUDA_A_IDEAS, AYUDA_SI_DICE, CONTRA_EMPRESA, DAR_NOMBRE,
    DELICADO, EMPRESAS, GENERAL, GRUPOS, Grupo, MI_COBRO, MI_CORTE, MI_FALLA,
    MI_SERVICIO, NOMBRE_TEMA, PARA, PARA_GENERAL, PARA_SI_DICE, POR_TEMA,
    TIPOS_DE_LUGAR)

TIPOS_CASO = {"arreglar", "proponer", "reportar", "sugerir",
              "informacion", "audiencia"}
INTENSIDADES = ("cordial", "recordatorio", "formal")
IDEAS = ("proponer", "sugerir")  # no hay un reporte previo que citar
MAX_CORTO = 500
MAX_PREGUNTAS = 3
_HECHOS_LARGOS = 900  # más que esto ya no se lee en un minuto

# Delitos, abusos y casos personales: escrito sobrio, sin frase de beneficio.
SOBRIOS = {
    "corrupcion", "derechos_humanos", "discriminacion", "extorsion",
    "justicia", "laboral", "ninez", "personas_desaparecidas", "salud",
    "salud_mental", "seguridad_social", "violencia_familiar"}
# Aunque el tema sea otro («un bache»), esto vuelve delicado el escrito.
ABUSOS = {"corrupcion", "derechos_humanos", "discriminacion", "extorsion",
          "ninez", "personas_desaparecidas", "violencia_familiar"}
# Además de los sobrios, trámites con datos personales o de dinero.
PRIVADOS = SOBRIOS | {
    "consumo", "curp", "impuestos_federales", "pasaporte", "predial",
    "programas_sociales", "registro_civil", "servicios_financieros"}


# ---------- qué se escribe según el grupo de temas ----------
# Lo que se pide además del folio y de la respuesta por escrito.
_COMPARTA = {
    "arreglar": ("la fecha estimada",), "reportar": ("la fecha estimada",),
    "proponer": ("qué área la revisará", "cómo puedo participar"),
    "sugerir": ("si se adoptará y por qué",),
    "audiencia": ("la fecha, la hora y el lugar, o la liga si es a distancia",
                  "el cargo de quien me atenderá")}
AVISO_GESTIONA = ("Quien te representa puede gestionar, pero no ordenar ni "
                  "ejecutar.")
AVISO_REPORTA_PRIMERO = (" Reporta primero a la autoridad responsable y "
                         "agrega aquí ese folio.")

_LUGAR = "[colonia, municipio y estado]"
_PUNTO_EXACTO = "[calle y colonia]"
# Temas que pasan en un punto de la calle; un trámite no lo tiene.
CON_PUNTO = {
    "agua_municipal", "drenaje", "alumbrado", "baches", "basura",
    "seguridad_local", "ruido", "poda", "carreteras_federales",
    "carreteras_estatales", "electricidad", "agua_federal",
    "parques_mercados", "gas", "proteccion_civil", "hidrocarburos",
    "medio_ambiente", "fauna", "vialidad", "salubridad", "licencias_locales"}
_DICE_DONDE = re.compile(r"\b(?:calle|avenida|av|colonia|col|carretera|"
                         r"kilometro|km|esquina|barrio) \w+")
_NOMBRE = "[tu nombre]"
_MEDIO = "[correo o teléfono para recibir la respuesta]"
_NOMBRE_OPCIONAL = "[tu nombre, o quita esta línea si no quieres darlo]"
_MEDIO_OPCIONAL = ("[correo o teléfono que solo tú revises; es opcional, pero "
                   "sin él no te pueden contestar]")
_MEDIO_SEGURO = "[un correo o teléfono que solo tú revises]"
# Va en lugar de un relato con insultos o amenazas.
FALTA_RELATO = "[cuenta aquí qué pasó]"
FALTA_RELATO_MENOR = ("[cuenta aquí qué pasó, sin datos de la niña o el "
                      "niño]")
# Trámites que no pasan en un lugar: no se pide la colonia.
_SIN_LUGAR = {"curp", "impuestos_federales", "pasaporte", "elecciones",
              "registro_civil", "servicios_financieros", "consumo"}
_TITULAR = "A la persona titular o al área competente"


@dataclass
class Escrito:
    tipo: str
    institucion: str
    hechos: str
    redactado: bool = False      # el asistente ya escribió los hechos
    titulo: str = None
    lugar: str = None
    con_detalle: bool = False    # el lugar dice más que el municipio
    nombre: str = None
    desde_cuando: str = None     # en una solicitud de información, el periodo
    a_quien_afecta: str = None
    intentos_previos: str = None
    que_pide: str = None
    asunto: str = None           # lo redacta el asistente con los hechos
    ofrece_fotos: bool = None    # None: no se le preguntó
    tema: str = None
    nivel: str = None
    clave: str = None
    oficina: str = "operativa"   # o «titular» o «representante»
    gestion: bool = False        # se le pide gestionar, no ejecutar
    intensidad: str = "cordial"
    sobrio: bool = False
    ofrece_reconocer: bool = False
    con_copia: list = field(default_factory=list)
    responsable_id: str = None
    dirigido: str = _TITULAR     # la línea bajo la institución
    autoridad: str = None        # ante quién gestiona quien representa
    riesgo: bool = False         # cuenta un delito, un abuso o una amenaza
    corrupcion: bool = False     # piden dinero, sin importar el tema
    una_casa: bool = False       # un cobro o corte propio, no de la zona
    datos_propios: bool = False  # pide sus datos, no información pública
    directorio: bool = False     # quiere saber quién ocupa un cargo
    otro_tema: str = None        # si contó dos problemas
    por_corregir: bool = False   # traía un insulto o una amenaza
    menor: bool = False          # hay una niña, un niño o adolescente
    falta_institucion: str = None
    recurso: bool = False        # no contestaron su solicitud de información
    beneficio: str = None        # qué mejoraría aquí; lo redacta el asistente
    sin_reporte: bool = False    # dijo que no lo ha reportado
    sin_revisar: bool = False    # el asistente no dijo si es delicado
    por_confirmar: bool = False  # no queda claro si alguien le hizo algo
    mordedura: bool = False      # un animal ya mordió a alguien
    municipio_id: str = None     # donde ocurre, aunque no conste el área
    escuela_propia: bool = False  # señala a quien atiende a su hija o hijo
    datos_de_menor: bool = False  # el relato lo identificaba y no se copió
    va_aparte: str = None        # quién investiga lo que no es del servicio
    lo_recibe: str = None        # quién sí, si señala a esa misma oficina
    que_falta: str = None        # en un seguimiento, lo que sigue pendiente
    resumen: str = None          # lo que contestó la autoridad
    canalizado: str = None       # «El 3 de… me indicaron que a ustedes…»

    @property
    def problema(self):
        return self.tipo in ("arreglar", "reportar")

    @property
    def contra_empresa(self):
        return self.problema and CONTRA_EMPRESA.get(self.responsable_id)

    @property
    def grupo(self):
        if self.riesgo and self.tema not in SOBRIOS:
            return (POR_TEMA["corrupcion"] if self.corrupcion
                    else DELICADO)
        if self.contra_empresa:
            return Grupo(
                pregunta="¿Cuánto dinero es y qué folio te dieron?"
                if re.search(EMPRESAS, norm(self.hechos)) else
                f"¿Cómo se llama {self.contra_empresa}, cuánto dinero es y "
                "qué folio te dieron?",
                adjunta=("Contrato, recibo, estado de cuenta o mensajes. "
                         "Tapa los datos que no hagan falta.",))
        if self.una_casa:
            return {"corte": MI_CORTE, "cobro": MI_COBRO,
                    "falla": MI_FALLA}[self.asunto_propio]
        return POR_TEMA.get(self.tema, GENERAL)

    @property
    def asunto_propio(self):
        """Qué pasa con el servicio de su casa."""
        if senales.es_un_corte(self.hechos):
            return "corte"
        return "cobro" if senales.es_un_cobro(self.hechos) else "falla"

    @property
    def sin_lugar(self):
        """Si es un trámite o una cuenta, no algo que pasa en un punto."""
        return bool(self.contra_empresa or self.una_casa
                    or self.tema in _SIN_LUGAR)

    @property
    def anonimo(self):
        """Si puede ir sin nombre."""
        return self.problema and (
            self.riesgo or self.corrupcion or self.tema == "corrupcion")

    @property
    def insiste(self):
        """Si ya lo había pedido y ahora lo recuerda."""
        return bool(self.problema and self.intentos_previos
                    and self.intensidad != "cordial")

    @property
    def negaron(self):
        return self.problema and senales.lo_negaron(self.intentos_previos)

    @property
    def falta_punto(self):
        """Si a un reporte le falta la calle o la colonia para ubicarlo."""
        return (self.problema and not self.sobrio and not self.con_detalle
                and not self.sin_lugar
                and self.tema in {None, *CON_PUNTO}
                and not _DICE_DONDE.search(norm(self.hechos)))

    @property
    def informacion(self):
        return self.tipo == "informacion"

    @property
    def tono(self):
        if self.informacion:
            return "neutral"
        return "sobrio" if self.sobrio else self.intensidad

    @property
    def amable(self):
        return self.tono in ("cordial", "recordatorio")


# ---------- limpieza ----------
_SALUDO = re.compile(
    r"^\W*(?:hola+|ola(?=\s*,|\s+(?:pues|buen|oiga|disculp|soy|es que|mire)))"
    r"(?:\W+buen[ao]?s?\s+(?:d[ií]as?|tardes?|noches?))?\W*", re.IGNORECASE)


def limpiar(texto):
    """Espacios, saludo, mayúscula inicial y punto final. Nada más."""
    limpio = re.sub(r"[^\S\n]+", " ", texto or "")
    limpio = re.sub(r" ?\n ?", "\n", limpio)
    limpio = re.sub(r"\n{3,}", "\n\n", limpio).strip()
    limpio = _SALUDO.sub("", limpio, count=1) or limpio
    if limpio and limpio[-1] not in ".!?…:;)]\"»”":
        limpio += "."
    return limpio[:1].upper() + limpio[1:]


def _sin_punto(texto):
    return (texto or "").strip().rstrip(".;, ")


def _recortar(texto, maximo):
    """Hasta `maximo` caracteres, sin partir una palabra."""
    texto = " ".join(texto.split())
    if len(texto) <= maximo:
        return texto
    corte = texto[:maximo].rsplit(" ", 1)[0].rstrip(",;:. ")
    return f"{corte[:maximo - 1]}…"


_DIAS = "(?:lunes|martes|miercoles|jueves|viernes|sabados?|domingos?)"
_MESES = ("(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|"
          "octubre|noviembre|diciembre)")
_PERIODO = re.compile(
    r"(?:(?:como|unos|unas|casi|mas de) )?(?:\d+|un|una|dos|tres|cuatro|cinco|"
    r"seis|varios|varias|muchos|muchas) (?:horas?|dias?|semanas?|mes(?:es)?|"
    r"anos?)\b|(?:un|mucho|bastante|buen)\b.*\b(?:tiempo|rato)$")
_COSTUMBRE = re.compile(
    r"tod[oa]s? |cada |siempre|a? ?diario|cuando |a veces|seguido|"
    rf"(?:los|de) {_DIAS}|(?:en|por) las? (?:noche|manana|tarde|madrugada)")
_UN_DIA = re.compile(
    rf"ayer|antier|anteayer|anoche|hoy|\d+ de {_MESES}|en {_MESES}|"
    rf"el (?:pasado )?(?:\d+|{_DIAS}|mes|ano)|la semana")
_DIA_RELATIVO = re.compile(r"ayer|antier|anteayer|anoche|hoy|"
                           rf"el (?:pasado )?{_DIAS}|la semana")


def _minuscula(texto):
    """Baja la primera letra, salvo en siglas."""
    return texto if texto[1:2].isupper() else texto[:1].lower() + texto[1:]


def _desde(texto, sigue="Esto ocurre desde"):
    """Cuándo pasa, en una frase: una costumbre no es una fecha de inicio."""
    dicho = _minuscula(_sin_punto(texto))
    inicio = norm(dicho)
    if inicio.startswith("desde hace "):
        dicho, inicio = dicho[6:].strip(), inicio[6:]
    tiempo = dicho[5:] if inicio.startswith("hace ") else dicho
    if inicio.startswith("hace ") or _PERIODO.match(inicio):
        return (f"Lleva {tiempo}." if sigue.startswith("Está")
                else f"{sigue} hace {tiempo}.")
    if inicio.startswith("desde "):
        return f"{sigue}{dicho[5:]}."
    if re.match(_MESES, inicio):
        return f"{sigue} {dicho}."
    if _COSTUMBRE.match(inicio):
        return f"Pasa {dicho}."
    if _UN_DIA.match(inicio):
        return f"Ocurrió {dicho}."
    if inicio.startswith("ya "):
        return limpiar(dicho)
    return f"Sobre cuándo empezó: {dicho}."


_ES_FRASE = re.compile(
    r"(?:(?!que |quien|donde )\w+ ){1,6}?(?:no|ya|se|les?|nos|me|tienen?|"
    r"pueden?|estan?|van?)\b")


def _afecta(texto, idea=False):
    dicho = _minuscula(_sin_punto(texto))
    inicio = norm(dicho)
    if (inicio.startswith(("afecta", "nos afecta", "me afecta"))
            or _ES_FRASE.match(inicio)):
        return limpiar(dicho)
    verbo = "Beneficiaría" if idea else "Afecta"
    if inicio.startswith(("a ", "al ")):
        return f"{verbo} {dicho}."
    if inicio.startswith("el "):
        return f"{verbo} al {dicho[3:]}."
    return f"{verbo} a {dicho}."


_CON_ARTICULO = {
    "la": "calle|avenida|av|colonia|col|carretera|esquina|escuela|primaria|"
          "secundaria|preparatoria|prepa|clinica|plaza|unidad|alcaldia|"
          "comunidad|localidad|rancheria|zona|glorieta|privada|cerrada|"
          "autopista|calzada|sierra|unidad",
    "el": "barrio|parque|hospital|mercado|fraccionamiento|pueblo|camino|"
          "boulevard|bulevar|blvd|callejon|libramiento|ejido|centro|"
          "municipio|jardin|edificio|andador|periferico|kilometro|km|kinder|"
          "rio|malecon|puente|cruce|terreno|panteon|deportivo|arroyo|canal"}
_YA_UBICA = re.compile(r"(?:en|frente|entre|junto|afuera|atras|detras|cerca|"
                       r"sobre|al?|por|dentro|fuera|desde)\b")


def _en(lugar):
    """« en la colonia Centro»: el lugar, listo para seguir una frase."""
    inicio = "" if lugar.startswith("[") else norm(lugar)
    if _YA_UBICA.match(inicio):
        return f" {_minuscula(lugar)}"
    for articulo, nombres in _CON_ARTICULO.items():
        if re.match(rf"(?:{nombres})\b", inicio):
            return f" en {articulo} {_minuscula(lugar)}"
    return f" en {lugar}"


def _lista_pedida(texto, maximo=3):
    """Lo que la persona pide, en pocos puntos y sin perder ninguno."""
    partes = [limpiar(re.sub(r"^\s*(?:\d+[.)]|[-•])\s*", "", p))
              for p in re.split(r"[;\n]+", texto or "") if p.strip()]
    if len(partes) <= maximo:
        return partes
    return [*partes[:maximo - 1], " ".join(partes[maximo - 1:])]


_PIDO = re.compile(
    r"^(?:(?:quiero|queremos|quisiera|quisi[eé]ramos|pido|pedimos|solicito|"
    r"solicitamos|necesito|necesitamos|me gustar[ií]a|les? pido|por favor)"
    r"[ ,]+)+", re.IGNORECASE)
_VERBO = re.compile(r"(?:no )?\w{2,}(?:ar|er|ir)(?:me|nos|se|l[oae]s?)*\b")
_NO_ES_VERBO = re.compile(r"(?:lugar|hogar|taller|mujer|primer|tercer|"
                          r"celular|familiar|telar|poder judicial)\b")
_QUE_HAGAN = re.compile(r"(?:(?:me|nos|l[oae]s?|se|ya) )*(?!orden|plan|examen|"
                        r"imagen|origen|volumen)\w{3,}[ae]n\b")


def _para(pedido):
    """El pedido de la persona, para seguir a «su apoyo para». O None."""
    dicho = _minuscula(_PIDO.sub("", _sin_punto(pedido)))
    inicio = norm(dicho)
    if re.match(r"(?:que|el|las?|los|una?|mis?|mas) ", inicio) or (
            _VERBO.match(inicio) and not _NO_ES_VERBO.match(inicio)):
        return dicho
    if re.match(r"\w+[cs]ion\b", inicio):
        return f"la {dicho}"
    return f"que {dicho}" if _QUE_HAGAN.match(inicio) else None


# ---------- fundamento ----------
_DATOS_LEYES = leer_json("fundamentos.json")
FUNDAMENTOS = _DATOS_LEYES["fundamentos"]
AVISO_LEYES = ("Citas cotejadas con el texto oficial de la Cámara de "
               "Diputados el 24 de diciembre de 2026. Las leyes cambian: abre "
               "el enlace si vas a apoyarte en una.")


def _dice(palabras, texto):
    """Si alguna está completa en el texto; «cobr*» vale para «cobran»."""
    return any(re.search(
        rf"\b{norm(p)}{'' if p.endswith('*') else chr(92) + 'b'}", texto)
        for p in palabras)


def _aplica(norma, e, texto):
    if norma.get("solo_vigilancia") or (
            norma.get("solo_directorio") and not e.directorio):
        return False
    if (e.tipo in norma.get("excepto_tipos", ())
            or e.responsable_id in norma.get("excepto_responsables", ())):
        return False
    if e.tipo not in norma.get("solo_tipos", TIPOS_CASO - {"informacion"}):
        return False
    if e.nivel not in norma["niveles"] and (
            e.nivel or len(norma["niveles"]) < 3):
        return False
    if "excepto_entidades" in norma and (
            not e.clave or e.clave in norma["excepto_entidades"]):
        return False
    # Todas las listas de lo que debe decir se cumplen, no solo una.
    if any(clave in norma and not _dice(norma[clave], texto)
           for clave in ("si_dice", "tambien_debe_decir")):
        return False
    return not _dice(norma.get("salvo_que_diga", ()), texto)


def fundamentos_de(e):
    """La norma general y, si la hay, una del tema. Dos como máximo."""
    if e.recurso:
        return []
    texto = norm(f"{e.titulo or ''} {e.hechos}")
    generales = [f for f in FUNDAMENTOS
                 if f["temas"] == ["*"] and _aplica(f, e, texto)]
    if e.directorio:
        return generales[:1] + [f for f in generales
                                if f.get("solo_directorio")]
    if e.informacion:
        # Para sus propios datos sí debe acreditar quién es.
        return generales[:1 if e.datos_propios else 2]
    # A quien solo gestiona no se le cita una obligación que no es suya.
    temas = [] if e.gestion else (
        ["corrupcion", e.tema] if e.corrupcion else [e.tema])
    propias = [f for tema in temas for f in FUNDAMENTOS
               if tema in f["temas"] and _aplica(f, e, texto)]
    return generales[:1] + propias[:1]


def explicar_leyes(normas):
    return [{"norma": f"{f['articulo']}, {f['norma']}",
             "que_dice": f["que_dice"],
             **({"cuidado": f["cuidado"]} if "cuidado" in f else {}),
             "cita": f["cita"], "fuente_url": f["fuente_url"],
             "consultado_en": f["consultado_en"]} for f in normas]


def _en_la_carta(e):
    """Las que se citan en el texto.

    Basta el derecho a pedir. Otra se suma si trae una regla concreta para
    este caso; de quién es la tarea solo se recuerda en el tono formal.
    """
    normas = fundamentos_de(e)
    if e.tono == "formal":
        return normas
    return normas[:1] + [f for f in normas[1:]
                         if not f["norma"].startswith("Constitución")]


def _base(e):
    """«el artículo 8o. constitucional», o nada si no consta ninguna."""
    return " y ".join(f["en_la_carta"] for f in _en_la_carta(e))


# ---------- partes de una petición ----------
_CABEN_JUNTOS = 110


def _primero_y_resto(e):
    """(lo que va en la primera frase, los puntos que siguen).

    La primera frase siempre es algo que la persona pidió: el texto general
    del tema podría reclamar otra cosa.
    """
    puntos = _lista_pedida(e.que_pide)
    primero = puntos and _para(puntos[0])
    if not primero:
        return None, puntos
    segundo = len(puntos) == 2 and _para(puntos[1])
    if (segundo and len(primero) + len(segundo) <= _CABEN_JUNTOS
            and primero.startswith("que ") == segundo.startswith("que ")
            and not re.search(r"\by\b|\be\b|,", primero + segundo)):
        y = "e" if re.match(r"h?i(?!e)", norm(segundo)) else "y"
        return f"{primero} {y} {segundo}", []
    return primero, puntos[1:]


def _lo_pedido(e):
    """(pedido para seguir a «su apoyo para», si lo dijo la persona)."""
    propio = _primero_y_resto(e)[0]
    if propio:
        return propio, True
    if e.riesgo and e.tema not in SOBRIOS:
        return "que se revisen los hechos que cuento", False
    if e.contra_empresa:
        return (f"que se reciba mi queja contra {e.contra_empresa} que "
                "menciono y se le pida responder"), False
    if e.una_casa:
        servicio = f"mi servicio de {MI_SERVICIO[e.tema]}"
        if e.asunto_propio == "falla":
            return f"que se corrija la falla en {servicio}", False
        if e.asunto_propio == "corte":
            return (f"que se revise por qué se cortó {servicio} y me digan "
                    "qué hace falta para reconectarlo"), False
        return (f"que se revise el cobro de {servicio}, me expliquen cómo se "
                "calculó y se corrija si está mal"), False
    texto = norm(e.hechos)
    preciso = next((para for tema, patron, para in PARA_SI_DICE
                    if tema == e.tema and re.search(patron, texto)), None)
    return (preciso or PARA.get(e.tema)
            or PARA_GENERAL.get(e.tipo, "atender este asunto")), False


def _lugar_de(e, dicho=""):
    """El lugar, sin lo que la frase ya dice. Vacío si no hace falta."""
    if not e.lugar:
        return "" if e.sin_lugar else _en(_LUGAR)
    lugar = _sin_punto(e.lugar)
    if e.falta_punto:
        return _en(f"{_PUNTO_EXACTO}, {lugar}")
    if norm(lugar) in norm(e.hechos):
        return ""
    ya = norm(dicho)
    faltan = [p for p in lugar.split(", ") if norm(p) not in ya]
    return _en(", ".join(faltan)) if faltan else ""


def _pedido_y_lugar(e):
    """«reparar un bache en la calle Norte 5», y el lugar si va aparte."""
    para, propio = _lo_pedido(e)
    lugar = _lugar_de(e, para)
    larga = e.sin_lugar or propio and (
        para.startswith("que ") or len(para) > _PEDIDO_CORTO
        or " y " in para or _repite_lugar(para, lugar)) or (
            para.startswith("que se revisen los hechos"))
    verbo = ("El servicio está" if e.una_casa else "El trámite es"
             if e.tema in _SIN_LUGAR and not e.contra_empresa
             else "Sería" if e.tipo in IDEAS else "Es")
    return (para, f"{verbo}{lugar}." if lugar else "") if larga else (
        para + lugar, "")


_PEDIDO_CORTO = 50


def _repite_lugar(para, lugar):
    """«La carretera en la carretera federal»: ya dijo qué lugar es."""
    comunes = set(norm(para).split()) & set(norm(lugar).split())
    return bool(comunes & set(TIPOS_DE_LUGAR))


_ASUNTOS = {
    "arreglar": "Solicitud de apoyo", "reportar": "Reporte para su atención",
    "proponer": "Propuesta ciudadana", "sugerir": "Sugerencia ciudadana",
    "audiencia": "Solicitud de audiencia",
    "informacion": "Solicitud de acceso a información pública"}


def _de_que(e):
    """La materia en pocas palabras. Nunca el relato de la persona."""
    if e.titulo:
        return _recortar(_sin_punto(e.titulo), 80)
    if e.informacion and e.que_pide:
        return _recortar(_sin_punto(documentos_pedidos(e)[0]), 60)
    if e.tipo in (*IDEAS, "audiencia") and _primero_y_resto(e)[0]:
        return _recortar(_primero_y_resto(e)[0], 80)
    tema = NOMBRE_TEMA.get(e.tema, "")
    if e.informacion and not e.datos_propios:
        return _tipo_de_documentos(e)[0] or (
            tema if e.tema != "transparencia" else "")
    return tema


def asunto(e):
    """El que redactó el asistente o, si falta, de qué trata y dónde."""
    folio = senales.folio_en(e.intentos_previos or e.hechos)
    if e.recurso:
        return "Recurso de revisión" + (f", folio {folio}" if folio else "")
    folio = f", folio {folio}" if folio and e.insiste else ""
    if e.asunto:
        return _recortar(_sin_punto(limpiar(e.asunto)), 120) + folio
    if e.problema and e.tono == "cordial" and not (
            e.gestion or e.sin_lugar) and (e.tema or not e.titulo):
        para, _ = _lo_pedido(e)
        lugar = "" if not e.lugar else _en(_recortar(_sin_punto(e.lugar), 70))
        return f"Apoyo para {_recortar(para, 80)}{lugar}"
    inicio = _ASUNTOS[e.tipo]
    if e.datos_propios:
        inicio = "Solicitud de acceso a datos personales"
    elif e.insiste:
        inicio = ("Solicitud de revisión" if e.negaron
                  else "Solicitud de respuesta" if e.intensidad == "formal"
                  else "Seguimiento")
    elif e.contra_empresa and not e.riesgo:
        inicio = "Queja"
    elif not (e.amable or e.gestion) and e.problema:
        inicio = "Solicitud de intervención"
    elif e.gestion and e.problema:
        inicio = "Solicitud de gestión"
    materia = _de_que(e)
    if e.una_casa and e.problema and not e.insiste:
        inicio = ("Solicitud de apoyo por una falla"
                  if e.asunto_propio == "falla" else
                  f"Solicitud de revisión de un {e.asunto_propio}")
        materia = f"servicio de {MI_SERVICIO[e.tema]}"
    lugar = f", {_recortar(_sin_punto(e.lugar), 70)}" if e.lugar else ""
    return f"{inicio}{': ' if materia else ''}{materia}{lugar}{folio}"


def _apertura(e):
    """La primera frase: qué se pide, dónde y ante quién."""
    if e.tipo in (*IDEAS, "audiencia") and _primero_y_resto(e)[0]:
        para, donde = _pedido_y_lugar(e)
        if e.tipo == "audiencia":
            frase = ("Solicito una audiencia para "
                     f"{'pedir' if para.startswith('que ') else 'hablar de'} "
                     f"{'' if para.startswith('que ') else 'cómo '}{para}."
                     if _VERBO.match(norm(para)) or para.startswith("que ")
                     else f"Solicito una audiencia sobre {para}.")
            donde = donde.replace("Sería ", "Es ", 1)
        else:
            verbo = "propongo" if e.tipo == "proponer" else "sugiero"
            frase = f"Le {verbo} {para}."
        return f"{frase} {donde}".strip()
    if e.tipo in (*IDEAS, "audiencia"):
        frase = {"proponer": "Le presento una propuesta",
                 "sugerir": "Le comparto una sugerencia",
                 "audiencia": "Solicito una audiencia"}[e.tipo]
        sobre = f" sobre {NOMBRE_TEMA[e.tema]}" if e.tema else ""
        lugar = _lugar_de(e)
        if lugar and not sobre:
            return f"{frase}. Es sobre algo que pasa{lugar}."
        return f"{frase}{sobre}{lugar}."
    para, donde = _pedido_y_lugar(e)
    if e.negaron:
        frase = ("Solicito que se revise la respuesta que recibí a mi "
                 f"petición para {para}.")
    elif e.gestion:
        ante = "la autoridad responsable" + (
            f" ({e.autoridad})" if e.autoridad else "")
        frase = f"Solicito su gestión ante {ante} para {para}."
    elif e.insiste and e.amable:
        frase = f"Le escribo de nuevo porque sigue pendiente {para}."
    elif e.contra_empresa and para.startswith("que se reciba"):
        frase = f"Solicito {para}."
    else:
        frase = f"olicito su {'apoyo' if e.amable else 'intervención'} para "
        base = _base(e) if e.tono == "formal" else ""
        frase = (f"Con base en {base}, s" if base else "S") + f"{frase}{para}."
    return f"{frase} {donde}".strip()


def _hechos(e):
    """Lo que pasa, en prosa: hechos, tiempo, a quién afecta y qué ya hizo."""
    frases = [e.hechos]
    if e.canalizado:
        frases.insert(0, e.canalizado)
    dicho = norm(e.hechos)
    tiempo = re.sub(r"^(?:desde )?(?:hace )?", "", norm(e.desde_cuando))
    if tiempo and tiempo not in dicho:
        if e.problema and e.tema in CON_PUNTO and not e.sobrio:
            # Va junto al pedido: «reparar un bache en… Lleva tres meses.»
            frase = _desde(e.desde_cuando, "Está así desde")
            if not re.match(r"reparar un(?:a fuga| bache)", _lo_pedido(e)[0]):
                frase = frase.replace("Lleva ", "El problema lleva ", 1)
            frases.insert(0, frase)
        else:
            frases.append(_desde(e.desde_cuando))
    if e.a_quien_afecta:
        frases.append(_afecta(e.a_quien_afecta, e.tipo in IDEAS))
    if e.intentos_previos and norm(e.intentos_previos) not in dicho:
        hecho = limpiar(e.intentos_previos)
        frases.append(hecho if len(hecho.split()) > 3
                      else f"Ya lo había pedido: {_minuscula(hecho)}")
    if e.problema and e.tema in MI_SERVICIO and (
            senales.depende_de_equipo_medico(e.hechos)):
        frases.append("Es urgente: hay equipo médico o medicina que depende "
                      "de este servicio.")
    return ("\n\n" if "\n" in e.hechos else " ").join(frases)


_CONDICIONAL = re.compile(r"\b\w+r(?:ia|ian)\b")


def _beneficio_dicho(e):
    """El que redactó el asistente para este caso, o "" si no sirve."""
    dicho = _minuscula(_sin_punto(e.beneficio))
    dicho = re.sub(r"^(?:atenderlo(?: ahora)?|llevarla a cabo|esto|as[ií]|"
                   r"resolverlo|hacerlo)(?=\W)\W*", "", dicho,
                   flags=re.IGNORECASE)
    dicho = re.sub(r"^(?:ayudar[ií]a|servir[ií]a) (?:a|para) ", "", dicho,
                   flags=re.IGNORECASE)
    contado = norm(f"{e.hechos} {e.desde_cuando or ''} {e.que_pide or ''} "
                   f"{e.a_quien_afecta or ''}").split()
    # Una cifra que la persona no dio sería inventada.
    if any(n not in contado for n in re.findall(r"\d+", norm(dicho))):
        return ""
    inicio = norm(dicho)
    if inicio.startswith("que ") or (
            _VERBO.match(inicio) and not _NO_ES_VERBO.match(inicio)):
        return dicho
    if not _CONDICIONAL.search(inicio):
        return ""
    if inicio.startswith(("si ", "asi ")):
        return limpiar(dicho)
    # «Evitaría caídas» sigue a la frase; «sería más fácil llegar», no.
    primera = inicio.split()[0]
    if _CONDICIONAL.match(primera) and primera not in {
            "seria", "serian", "habria", "podria", "podrian", "tendria",
            "tendrian"}:
        return (f"{'Llevarla a cabo' if e.tipo in IDEAS else 'Atenderlo ahora'}"
                f" {dicho}.")
    return f"Si se atiende, {dicho}."


def beneficio(e):
    """Una frase creíble sobre lo que se gana al resolver. Puede no haber."""
    if not e.amable or e.tipo == "audiencia":
        return ""
    ayuda = _beneficio_dicho(e) if e.beneficio else ""
    if ayuda.endswith("."):
        return ayuda
    if not ayuda:
        if e.sin_lugar or senales.hay_danos_a_personas(e.hechos):
            return ""
        texto = norm(f"{e.hechos} {e.que_pide or ''}")
        ayuda = next((dice for tema, patron, dice in AYUDA_SI_DICE
                      if tema == e.tema and re.search(patron, texto)), "")
        if not ayuda and (e.tipo not in IDEAS or e.tema in AYUDA_A_IDEAS):
            ayuda = AYUDA.get(e.tema, "")
        if senales.ya_hubo_accidente(e.hechos):
            ayuda = ayuda.replace("prevenir accidentes",
                                  "evitar otro accidente")
    inicio = "Llevarla a cabo" if e.tipo in IDEAS else "Atenderlo ahora"
    return f"{inicio} ayudaría a {ayuda}." if ayuda else ""


def _colaboracion(e):
    """Lo que ofrece la persona. Fotos, solo si dijo que las tiene."""
    if not e.amable:
        return ""
    ofrece = []
    if e.ofrece_fotos or (
            e.ofrece_fotos is None and senales.tiene_fotos(e.hechos)):
        ofrece.append("enviar fotos")
    if e.problema and e.tema in CON_PUNTO and not (e.una_casa or e.gestion):
        ofrece.append("confirmar cuando quede "
                      f"{'listo' if e.tema in _ES_OBRA else 'resuelto'}")
    frase = f"Puedo {' y '.join(ofrece)}." if ofrece else ""
    # A quien legisla no se le ofrece: parecería propaganda.
    if e.ofrece_reconocer and e.oficina != "representante":
        frase += (" Con gusto compartiré el resultado con mis vecinas y "
                  "vecinos.")
    return frase.strip()


_ES_OBRA = {"baches", "vialidad", "carreteras_federales", "alumbrado",
            "carreteras_estatales", "parques_mercados", "poda"}
_REVISAR = ("Que se revise la decisión y me expliquen por escrito sus razones "
            "y su fundamento.",
            "Que me digan qué recurso procede si no estoy de acuerdo, ante "
            "quién y hasta qué fecha.")
# Un delito no debe borrar el servicio que también se pide.
_TAMBIEN = {"agua_municipal", "drenaje", "alumbrado", "baches", "basura",
            "parques_mercados", "poda", "ruido", "vialidad"}


def _puntos(e):
    """Lo que va numerado: solo cuando hay varias cosas que pedir."""
    resto = _primero_y_resto(e)[1]
    if e.negaron and not e.gestion:
        return [*_REVISAR, *resto[:1]]
    if e.que_pide or (e.gestion and e.problema):
        return resto  # el primero ya va en la primera frase
    if not e.problema:
        return []
    puntos = e.grupo.pide
    if puntos and e.riesgo and e.tema in _TAMBIEN:
        return [*puntos[:2], "Que también se atienda lo que cuento sobre "
                f"{NOMBRE_TEMA[e.tema]}."]
    return list(puntos)


def _pide_aparte(e):
    """Lo que se pide fuera de la primera frase y de la lista."""
    pido = "Le pido" if e.amable else "Pido"
    if e.gestion:
        if e.tipo in IDEAS:
            return ("Le pido valorar si puede presentarla como iniciativa, "
                    "exhorto o propuesta de presupuesto.")
        if e.sobrio:
            return ("Le pido cuidar mis datos personales y los de las "
                    "personas afectadas.")
        return "Le pido también valorar un exhorto para que se atienda."
    if e.que_pide and e.tipo not in IDEAS:
        return ""
    if e.otro_tema and not e.sobrio and e.problema:
        return (f"{pido} que también se atienda lo que cuento sobre "
                f"{NOMBRE_TEMA[e.otro_tema]}. Si le toca a otra área, le "
                "agradeceré que me diga a cuál.")
    return {
        "proponer": f"{pido} que se revise si es viable y qué haría falta "
                    "para realizarla.",
        "sugerir": f"{pido} que se turne al área que puede tomarla en "
                   "cuenta.",
        "audiencia": "Si no es posible, le agradeceré que me ofrezca otra "
                     "forma de atención."}.get(e.tipo, "")


def _cierre(e):
    """Agradece o pide el folio, la fecha y la respuesta, con su base."""
    if e.gestion and e.problema:
        return ("Le agradeceré que me cuente qué gestiones hizo y con qué "
                "folios, y que me responda por escrito"
                f"{f', con base en {_base(e)}' if _base(e) else ''}.")
    comparta = _COMPARTA[e.tipo]
    if e.contra_empresa and not e.riesgo:
        comparta = ("la fecha de la conciliación",)
    elif e.sobrio and e.problema:
        comparta = ()
    folio = ("el estado de mi asunto" if e.insiste and senales.folio_en(
        e.intentos_previos) else "el folio")
    # Al formal la base ya le abre la carta.
    abre = e.tono == "formal" and e.problema and not e.negaron
    frase = _que_me_compartan(e, (folio, *comparta), "" if abre else _base(e))
    if e.amable or e.gestion or e.contra_empresa:
        return frase
    return (f"{frase} Si le corresponde a otra área, pido que se turne y me "
            "digan a cuál.")


def _que_me_compartan(e, cosas, base):
    pido = ("Le agradeceré que me comparta" if e.amable
            else "Pido que me compartan")
    return (f"{pido} {', '.join(cosas)} y una respuesta por escrito"
            f"{f', con base en {base}' if base else ''}.")


def _firma(e):
    nombre = e.nombre or (_NOMBRE_OPCIONAL if e.anonimo else _NOMBRE)
    medio = (_MEDIO_SEGURO if e.tema == "violencia_familiar"
             else _MEDIO_OPCIONAL if e.anonimo else _MEDIO)
    firma = f"Atentamente,\n{nombre}\n{medio}"
    if e.con_copia:
        fin = (", para su conocimiento y apoyo" if e.tono == "cordial"
               else "")
        firma += f"\n\nCon copia para: {'; '.join(e.con_copia)}{fin}."
    return firma


def _enumerar(puntos):
    return "\n".join(f"{i}. {p}" for i, p in enumerate(puntos, 1))


def _pedir(e, puntos):
    if not puntos:
        return ""
    inicio = "Le pido, por favor" if e.amable else "Pido"
    if _primero_y_resto(e)[0]:
        inicio = "También le pido" if e.amable else "También pido"
        solo = len(puntos) == 1 and _para(puntos[0])
        if solo:
            return f"{inicio} {solo}."
    if len(puntos) == 1:
        return f"{inicio}: {_minuscula(puntos[0])}"
    return f"{inicio}:\n{_enumerar(puntos)}"


def _unir(*partes, con="\n\n"):
    return con.join(p for p in partes if p)


def redactar(e):
    """El texto completo de cualquier escrito que no sea un seguimiento."""
    if e.informacion:
        return _redactar_informacion(e)
    if e.recurso:
        return _redactar_recurso(e)
    salto = "\n\n" if "\n" in e.hechos else " "
    return _unir(
        f"{e.institucion}\n{e.dirigido}\nAsunto: {asunto(e)}",
        f"{_apertura(e)}{salto}{_hechos(e)}",
        _pedir(e, _puntos(e)),
        _unir(_pide_aparte(e), beneficio(e), _colaboracion(e), con=" "),
        _cierre(e), _firma(e))


# ---------- solicitudes de información ----------
_DOCUMENTOS = (
    (r"\b(?:gast|cost|cuest|dinero|pag|presupuest|contrat|factur|invirti|"
     r"compr)\w*", "gasto y contratos",
     ("Contrato u orden de compra o de trabajo, con sus anexos y cambios.",
      "Monto autorizado, contratado y pagado.",
      "Facturas o comprobantes de pago.",
      "Fechas de inicio y término, programadas y reales.",
      "Área y cargo responsables.")),
    (r"\b(?:permis|licenci|autoriza|concesi)\w*", "permisos y licencias",
     ("Permiso, licencia o autorización, con su vigencia.",
      "Documentos con los que se aprobó.",
      "Visitas de inspección y su resultado, si las hay.",
      "Área y cargo responsables.")),
    (r"\b(?:sueld|salari|plaza|nomin|cuanto gana)\w*", "sueldos y puestos",
     ("Puesto, sueldo bruto y neto, y prestaciones.",
      "Funciones del puesto y área a la que pertenece.")),
    (r"\b(?:cuando|programa|calendario|cada cuanto|fecha|report|quej)\w*", "programas y reportes",
     ("Programa o calendario vigente.",
      "Reportes recibidos y atendidos, sin datos personales.",
      "Área y cargo responsables.")),
)
AVISO_BUSCA_ANTES = (
    "Este dato puede estar ya publicado. Antes de presentar la solicitud, "
    "investígalo: solicitar_directorio dice dónde.")
_DEL_DIRECTORIO = ("directorio", (
    "Nombre completo, cargo y fecha de alta de quien hoy ocupa ese puesto.",
    "Su teléfono, domicilio para recibir correspondencia y correo "
    "electrónico, todos oficiales.",
    "La dirección de internet del directorio completo."))
_DOCUMENTOS_GENERALES = ("", ("Los documentos donde conste esa información.",
                              "Área y cargo responsables."))


def _tipo_de_documentos(e):
    """(materia en pocas palabras, documentos que suelen existir)."""
    if e.directorio:
        return _DEL_DIRECTORIO
    # «Cuándo me van a pagar» no pide contratos.
    texto = re.sub(r"\bme (?:\w+ ){0,3}pag\w+", "", norm(e.hechos))
    return next(((materia, docs) for patron, materia, docs in _DOCUMENTOS
                 if re.search(patron, texto)), _DOCUMENTOS_GENERALES)


def documentos_pedidos(e):
    """Lo que la persona quiere saber, dicho como documentos que existen."""
    if e.que_pide:
        return [limpiar(p) for p in re.split(r"[;\n]+", e.que_pide)
                if p.strip()]
    return list(_tipo_de_documentos(e)[1])


def _redactar_datos_propios(e):
    """Pide sus datos o los de un familiar: eso no es información pública."""
    return _unir(
        f"Unidad de Transparencia\n{e.institucion}\nAsunto: {asunto(e)}",
        f"Solicito acceso a los siguientes datos personales:\n{e.hechos}",
        f"En particular, pido:\n{_enumerar(documentos_pedidos(e))}"
        if e.que_pide else "",
        f"Periodo: {_sin_punto(e.desde_cuando)}." if e.desde_cuando else "",
        "Pido el folio de esta solicitud, la fecha límite de respuesta y que "
        "me digan con qué documento acredito quién soy y, si los datos son "
        "de otra persona, cómo acredito que puedo pedirlos.",
        "Hago esta solicitud con fundamento en el artículo 6o. de la "
        "Constitución.",
        _firma(e))


def _basta_la_lista(e):
    return bool(e.que_pide and not e.redactado)


def _redactar_informacion(e):
    if e.datos_propios:
        return _redactar_datos_propios(e)
    ley = ("la Ley General de Transparencia y Acceso a la Información Pública"
           if e.nivel == "federal" else "la ley de transparencia aplicable")
    if e.directorio:
        # Obliga a los tres niveles: por eso aquí sí se cita en municipios.
        ley = ("el artículo 65, fracción VI, de la Ley General de "
               "Transparencia y Acceso a la Información Pública, que hace "
               "público el directorio con estos datos")
    detalles = [f"Lugar relacionado: {_sin_punto(e.lugar)}." if e.lugar
                else "",
                f"Periodo: {_sin_punto(e.desde_cuando)}."
                if e.desde_cuando else "",
                "Formato: electrónico, tal como obre en sus archivos o "
                "sistemas, con datos abiertos si existen. Si ya está "
                "publicado, pido la liga directa específica."]
    # El nombre no es requisito: solo va si la persona lo dio.
    firma = "\n".join(p for p in (
        f"Medio para recibir la respuesta: {_MEDIO}", e.nombre) if p)
    return _unir(
        f"Unidad de Transparencia\n{e.institucion}\nAsunto: {asunto(e)}",
        # El mensaje tal cual no va si ya se sabe qué documentos pide.
        "Solicito la siguiente información:\n" + (
            _enumerar(documentos_pedidos(e)) if _basta_la_lista(e)
            else e.hechos),
        "" if _basta_la_lista(e) else
        "En particular, pido:\n" + _enumerar(documentos_pedidos(e)),
        "\n".join(d for d in detalles if d),
        "No pido datos personales, solo los oficiales del cargo."
        if e.directorio else "",
        "Pido el folio de esta solicitud y la fecha límite de respuesta. Si "
        "la información la tiene otra institución, pido que me digan cuál. "
        "Si algo no es claro, pido que me lo pregunten. Si no existe, pido "
        "que me digan qué áreas y archivos se buscaron.",
        "Hago esta solicitud con fundamento en el artículo 6o. de la "
        f"Constitución y en {ley}.",
        firma)


# ---------- seguimiento ----------
def _idea_presentada(e, para):
    if _primero_y_resto(e)[0]:
        verbo = "Propuse" if e.tipo == "proponer" else "Sugerí"
        return f"{verbo} {para}."
    return f"Presenté esto: {_minuscula(_apertura(e))}"


def redactar_seguimiento(e, enviado, folio, canal, situacion, negaron=False):
    """Recuerda un escrito ya presentado y repite lo esencial.

    enviado: la fecha en palabras. situacion: qué se ha recibido.
    """
    referencia = f", folio {folio}" if folio else ""
    area = "Unidad de Transparencia" if e.informacion else e.dirigido
    base = ("el artículo 6o. de la Constitución" if e.informacion
            else _base(e))
    mio = (f"seguimiento a mi escrito del {enviado} "
           f"({_minuscula(_sin_punto(canal))}{referencia}).")
    if e.tono == "formal" and base:
        inicio, base = f"Con base en {base}, doy {mio}", ""
    else:
        inicio = f"{'Le escribo' if e.amable else 'Escribo'} para dar {mio}"
    if e.informacion:
        pedi = ("Pedí esto:" if _basta_la_lista(e) else
                f"Pedí esto: {_recortar(e.hechos, 400)}")
        if e.que_pide:
            pedi += " " + _recortar(" ".join(_lista_pedida(e.que_pide)), 300)
    else:
        para, donde = _pedido_y_lugar(e)
        pedi = _unir(
            (_idea_presentada(e, para)
             if e.tipo in IDEAS else "Pedí una audiencia."
             if e.tipo == "audiencia" else
             f"Pedí su {'apoyo' if e.amable else 'intervención'} para {para}."),
            donde, _recortar(_hechos(replace(e, intentos_previos=None,
                                             gestion=False)), 500), con=" ")
        puntos = _primero_y_resto(e)[1]
        if puntos:
            pedi += f" También pedí esto: {_recortar(' '.join(puntos), 300)}"
    if negaron:
        cierre = (f"Pido:\n{_enumerar(_REVISAR)}\n3. El nombre del área y el "
                  "cargo de quien decide.")
    else:
        cosas = ("el estado de mi asunto", "el área que lo atiende",
                 "la fecha estimada")
        cierre = _que_me_compartan(e, cosas if folio else (
            "el folio de mi escrito (no lo tengo)", *cosas), base)
    return _unir(
        f"{e.institucion}\n{area}\nAsunto: Seguimiento a mi escrito del "
        f"{enviado}{referencia}",
        f"{inicio} {pedi}", situacion,
        _unir(beneficio(e), _colaboracion(e), con=" "), cierre,
        "Adjunto copia de mi escrito y del comprobante de entrega.",
        _firma(e))


def lo_que_respondieron(e, dia, negaron=False):
    """Qué contestaron y qué falta, cada cosa en su frase."""
    dicho = _minuscula(_sin_punto(e.resumen))
    if dicho and len(dicho) <= 300:
        dicho = (f" Me respondieron {dicho}."
                 if norm(dicho).startswith("que ") else
                 f" Me respondieron que {dicho}."
                 if norm(dicho).startswith("no ") else
                 f" Esto me respondieron: {limpiar(dicho)}")
    else:
        dicho = ""
    falta = _sin_punto(e.que_falta)
    if negaron:
        frase = f"Recibí una respuesta negativa el {dia}.{dicho}"
        if falta:
            frase += (f" Todavía falta {_minuscula(falta)}."
                      if _VERBO.match(norm(falta))
                      or norm(falta).startswith("que ")
                      else f" {limpiar(falta)}")
        return f"{frase} Pido que se revise."
    if not falta:
        return (f"Recibí una respuesta el {dia}.{dicho} Falta atender lo "
                "siguiente: [explica qué falta].")
    return f"Recibí una respuesta el {dia}.{dicho} " + (
        f"Todavía falta {_minuscula(falta)}." if _para(falta) else
        f"El problema sigue: {_minuscula(falta)}.")


ADJUNTA_COPIA = ("Copia de tu escrito y del acuse, correo o folio que tengas. "
                 "Si no puedes adjuntarlos, quita esa línea del texto.")


# ---------- lo que acompaña al texto ----------
def texto_corto(e):
    """Para un formulario, un mensaje o decirlo por teléfono."""
    fin = " Pido folio."
    if e.datos_propios:
        inicio = "Solicito acceso a estos datos personales:"
    elif e.informacion:
        inicio = "Solicito esta información:"
    elif e.recurso:
        inicio = "Presento un recurso de revisión:"
        fin = " Pido que se me entregue la información y un folio."
    else:
        inicio = _recortar(_apertura(e), 260)
        cuando = (f" {_recortar(_desde(e.desde_cuando), 70)}"
                  if e.desde_cuando else "")
        fin = f"{cuando} Pido el folio y una respuesta por escrito."
    if (e.informacion or e.recurso) and e.lugar and (
            norm(e.lugar) not in norm(e.hechos)):
        fin = f" Lugar: {_recortar(_sin_punto(e.lugar), 90)}.{fin}"
    cabe = MAX_CORTO - len(inicio) - len(fin) - 1
    dicho = (" ".join(documentos_pedidos(e))
             if e.informacion and _basta_la_lista(e) else e.hechos)
    return f"{inicio} {_recortar(dicho, cabe)}{fin}"


_EN_PELIGRO = "¿Hay alguien en peligro en este momento?"
_ALGUIEN_LE_HIZO = ("¿Alguien está lastimando, tocando, amenazando o acosando "
                    "a otra persona?")
_LO_SABRA_LA_ESCUELA = ("Señalas a quien tiene a cargo a tu hija o hijo. "
                        "¿Quieres que más oficinas sepan quién lo pide, o "
                        "prefieres que vaya sin copias?")


def preguntas_de_cuidado(e):
    """Van primero: peligro, identidad y lengua."""
    lengua = senales.otra_lengua(e.hechos)
    equipo = (e.tema in MI_SERVICIO
              and senales.depende_de_equipo_medico(e.hechos))
    return [pregunta for pregunta, va in (
        (_ALGUIEN_LE_HIZO, e.por_confirmar),
        (_EN_PELIGRO, equipo or (e.riesgo and not e.corrupcion)),
        (_LO_SABRA_LA_ESCUELA, e.escuela_propia and not e.sobrio),
        (DAR_NOMBRE, e.riesgo and not e.gestion),
        (f"¿Quieres pedir que te contesten en {lengua} o con intérprete?"
         if lengua != "otra lengua" else
         "¿Quieres pedir que te contesten en tu lengua o con intérprete?",
         lengua)) if va]


def preguntas(e, falta_seccion=False, falta_institucion=None):
    """Hasta tres, y solo las que mejoran el escrito."""
    if e.recurso:
        return ["¿A qué institución le pediste la información, qué día y con "
                "qué folio?",
                "¿Te contestaron? ¿Qué día y qué te dijeron?"]
    posibles = preguntas_de_cuidado(e)
    if falta_institucion:
        cual = "¿Cuál es " if falta_institucion.startswith("el ") else "¿"
        posibles.append(
            f"Para saber a quién dirigirlo: {cual}{falta_institucion}?")
    if e.otro_tema:
        posibles.append(
            f"Parecen dos problemas: {NOMBRE_TEMA[e.tema]} y "
            f"{NOMBRE_TEMA[e.otro_tema]}. ¿Quieres un escrito para cada uno "
            "o uno solo?")
    pregunta = e.grupo.pregunta
    if e.grupo.contestada and re.search(
            rf"\b(?:{e.grupo.contestada})", norm(e.hechos)):
        pregunta = None
    if e.mordedura:
        pregunta = "¿El animal tiene dueño y se sabe si está vacunado?"
    if e.sobrio and pregunta:
        posibles.append(pregunta)
    if not e.lugar and not e.informacion and not e.sin_lugar:
        posibles.append("¿En qué colonia, municipio y estado pasa?")
    elif e.falta_punto:
        posibles.append("¿En qué calle y colonia es, o qué hay cerca?")
    if e.informacion:
        if not e.desde_cuando and not e.directorio:
            posibles.append("¿De qué fechas quieres la información?")
        if e.institucion.startswith("["):
            posibles.append("¿Qué oficina crees que hizo la obra o lleva ese "
                            "asunto?")
    elif e.problema:
        if e.intensidad != "cordial" and not e.intentos_previos:
            posibles.append("¿Cuándo lo pediste antes, por qué medio y qué "
                            "folio te dieron?")
        if e.una_casa or e.contra_empresa:
            posibles.append(pregunta)
        if not e.desde_cuando and not (pregunta or "").startswith("¿Qué día"):
            posibles.append("¿Qué día fue, o desde cuándo pasa?" if e.sobrio
                            else "¿Desde cuándo pasa?")
        elif _DIA_RELATIVO.match(norm(e.desde_cuando)):
            posibles.append("¿Qué fecha fue, con día y mes?")
        if e.intensidad == "cordial" and not (
                e.intentos_previos or e.sin_reporte or e.canalizado):
            posibles.append("¿Ya lo reportaste antes? ¿Te dieron folio?")
        if not e.sobrio and pregunta:
            posibles.append(pregunta)
        if not e.a_quien_afecta and e.tema in CON_PUNTO and not (
                e.sobrio or e.una_casa):
            posibles.append("¿A quién le afecta?")
    elif e.tipo == "audiencia":
        posibles.append("¿Qué días y horas puedes ir?")
    elif not e.que_pide:
        posibles.append("¿Qué resultado te gustaría lograr?")
    elif not beneficio(e):
        posibles.append("¿Qué mejoraría si se hace?")
    if falta_seccion:
        # Va al final: ayuda a sumar una copia, pero el escrito sirve sin ella.
        posibles.append("Si la sabes, ¿qué sección electoral es la del lugar? "
                        "Si es donde vives, viene en tu credencial. Si no, no "
                        "importa.")
    return list(dict.fromkeys(posibles))[:MAX_PREGUNTAS]


def que_adjuntar(e):
    if e.datos_propios:
        return ["Una identificación. Si los datos son de otra persona, "
                "pregunta con qué documento acreditas que puedes pedirlos."]
    if e.informacion:
        return ["No hace falta adjuntar nada ni explicar para qué la "
                "quieres."]
    if e.tipo in (*IDEAS, "audiencia"):
        return ["Una foto, un croquis o una hoja con la idea, si lo tienes."]
    if e.recurso:
        return ["Copia de tu solicitud, de su folio y de la respuesta, si la "
                "hubo."]
    salida = list(e.grupo.adjunta)
    if e.intentos_previos:
        salida.append("Folio o comprobante de tus reportes anteriores.")
    return salida


def estrategia(e, copias=""):
    """Una explicación para la persona de por qué el escrito es así."""
    if e.datos_propios:
        return ("Son datos personales, no información pública: va solo a la "
                "Unidad de Transparencia y te pedirán acreditar quién eres.")
    if e.directorio:
        return ("Estos datos son públicos: no tienes que decir quién eres ni "
                "para qué los quieres. La ley general da hasta cinco días "
                "para decirte dónde están si ya se publicaron, y hasta "
                "veinte, con una prórroga de diez, para contestar.")
    if e.informacion:
        return ("La solicitud es neutra y va solo a la Unidad de "
                "Transparencia. No tienes que explicar para qué la quieres.")
    if e.recurso:
        return ("Si no contestaron, la negaron o llegó incompleta, no va otra "
                "queja: va un recurso de revisión, y tiene un plazo.")
    if e.sobrio:
        frase = ("Es un asunto urgente o delicado: el escrito va directo a "
                 "los hechos y a lo que pides.")
    else:
        frase = {
            "cordial": "Empieza cordial para facilitar que lo atiendan; si "
                       "no contestan, el siguiente será más formal.",
            "recordatorio": "Recuerda el asunto con amabilidad y con los "
                            "datos a la mano; si tampoco contestan, el "
                            "siguiente será formal.",
            "formal": "Es directo y pone la ley al principio, sin dejar de "
                      "ser respetuoso. Sirve cuando ya hubo tiempo de "
                      "contestar o lo negaron.",
        }[e.intensidad]
    return f"{frase} {copias}".strip()


NO_ASI = "No lo envíes así: puede perjudicarte."


def aviso_no_asi(malo, quitado=False):
    """malo: lo que halló senales.no_conviene."""
    return (f"{NO_ASI} El relato trae {' y '.join(malo)}. " + (
        "Esa parte no se copió al escrito y las líneas para enviarlo van "
        "vacías. " if quitado else "") +
            "Cuenta solo lo que pasó y lo que pides; con eso basta.")


AVISO_NO_ES_DENUNCIA = (
    "Este escrito no es una denuncia penal ni detiene ningún plazo.")
_DENUNCIA = " Si es un delito, denúncialo también ante la fiscalía."
_DENUNCIA_AHI = " Pregunta en la misma fiscalía cómo presentar la denuncia."
AVISO_RECURSO = (
    "Si no estás de acuerdo con la respuesta, pregunta hoy mismo qué recurso "
    "procede y hasta cuándo: pedir que la revisen puede no detener ese plazo. "
    "Una defensoría pública o un abogado puede orientarte.")
AVISO_DATOS_PROPIOS = (
    "Pides datos personales, tuyos o de un familiar: no se entregan como "
    "información pública. Es una solicitud de acceso a datos personales y te "
    "pedirán acreditar quién eres. Si lo que quieres es que resuelvan un "
    "trámite o un pago, conviene un escrito de tipo «reportar».")
_CUIDAN = {
    "violencia_familiar":
        "Usa un correo o teléfono que la otra persona no pueda revisar. Si "
        "comparten el teléfono o la computadora, borra este texto al "
        "terminar.",
}


AVISO_MORDEDURA = (
    "Primero la salud: si la mordida es reciente, lava la herida con agua y "
    "jabón y ve hoy mismo a una unidad de salud, aunque se vea leve: la rabia "
    "se previene ahí. El escrito va después. Fuente: Secretaría de Salud, "
    "https://www.gob.mx/salud/cenaprece/documentos/cartel-prevencion-de-la-"
    "rabia")


def avisos_de_cuidado(e, copias, control=None):
    """Lo que protege a quien escribe. `control`: quién puede recibirlo."""
    avisos = []
    if e.mordedura:
        avisos.append(AVISO_MORDEDURA)
    if e.tema in _CUIDAN:
        avisos.append(_CUIDAN[e.tema])
    if e.anonimo or e.tema in {"violencia_familiar", "extorsion", "ninez",
                               "personas_desaparecidas"}:
        en_fiscalia = (e.responsable_id or "").endswith(("fiscalia", "fgr"))
        avisos.append(AVISO_NO_ES_DENUNCIA + (
            _DENUNCIA_AHI if en_fiscalia else _DENUNCIA))
    if e.anonimo and not e.gestion:
        avisos.append(
            "Puedes quitar tu nombre y tu medio de respuesta. Sin un medio no "
            "podrán contestarte ni pedirte más datos. Quita también de los "
            "hechos lo que te delate, como «vivo enfrente», y lo que señale a "
            "la víctima o a otra persona: algo que solo ella sabe, o que solo "
            "le pasó a ella.")
        if not e.menor and senales.delata_a_quien_conto(e.hechos):
            avisos.insert(
                0, "No lo envíes así: el texto deja saber quién te lo contó, "
                "y podrían tomar represalias. Escribe los hechos sin decir "
                "de dónde los supiste, por ejemplo «Se comenta que…».")
    if e.menor:
        avisos.insert(
            0, "Primero la seguridad; el escrito va después. No pongas en él "
            "nada que identifique a la niña, niño o adolescente: nombre, "
            "edad, grado, grupo ni fotos. Eso se dice solo en la fiscalía o "
            "en la procuraduría de protección.")
    if control:
        avisos.append(
            "Señalas a personal de una autoridad: no lo entregues en su misma "
            f"oficina. Lo puede recibir: {control}.")
    if copias is True and e.sobrio:
        avisos.append(
            "Con copias, más personas sabrán quién escribe y qué pasó: deja "
            "de ser confidencial. Quita antes los nombres y los detalles.")
    if e.gestion and e.sobrio:
        avisos.append(
            "Quien te representa no necesita los detalles: cuéntale solo que "
            "hay un caso y ante qué autoridad está.")
    if e.negaron:
        avisos.insert(0, AVISO_RECURSO)
    if e.datos_propios:
        avisos.insert(0, AVISO_DATOS_PROPIOS)
    return avisos


def aviso_redaccion(e, malo=()):
    """Para el asistente. None si los hechos ya vienen redactados."""
    if malo:
        return (f"{NO_ASI} Trae {' y '.join(malo)}. Explícaselo a la persona "
                "con respeto. Redacta tú en «hechos» lo que sí sirve (qué "
                "pasa, dónde y desde cuándo), sin eso, y vuelve a redactar.")
    if not e.redactado and not (e.directorio and e.que_pide):
        return ("Estos hechos van casi como los contó la persona. Redáctalos "
                "con claridad en «hechos», sin agregar ni quitar nada, y pon "
                "un «asunto» específico y lo que pide en «que_pide». "
                "Léeselos con palabras sencillas y pide su visto bueno.")
    if len(e.hechos) > _HECHOS_LARGOS:
        return ("Los hechos son largos: acórtalos, sin perder fechas, "
                "lugares ni folios, para que se lean en un minuto.")
    return None


# ---------- cuando no contestaron una solicitud de información ----------
AUTORIDAD_GARANTE = "[autoridad garante que corresponde a esa institución]"
DATOS_RECURSO = (
    "Folio de la solicitud e institución a la que se pidió.",
    "Fecha de la solicitud y de la respuesta, si la hubo.",
    "Qué se impugna y por qué.",
    "Medio para recibir notificaciones.",
    "Copia de la respuesta, si la hubo.")


def _redactar_recurso(e):
    """Los datos de un recurso de revisión: no va como queja a la Plataforma.

    Qué se impugna y cuándo lo dice la persona.
    """
    return _unir(
        f"{AUTORIDAD_GARANTE}\nAsunto: {asunto(e)}",
        "Presento un recurso de revisión por la respuesta, o la falta de "
        "respuesta, a mi solicitud de información.",
        e.hechos,
        "Institución a la que la pedí: [institución]\n"
        "Folio de la solicitud: "
        f"{senales.folio_en(e.intentos_previos or e.hechos) or '[folio]'}\n"
        "Fecha de la solicitud: [fecha]\n"
        "Fecha de la respuesta: [fecha, o «no la hubo»]",
        f"Pido:\n1. {_sin_punto(limpiar(e.que_pide))}." if e.que_pide else
        "Pido:\n1. Que se revise mi caso y se me entregue la información "
        "que pedí.",
        f"{e.nombre or _NOMBRE}\nMedio para recibir notificaciones: {_MEDIO}")
