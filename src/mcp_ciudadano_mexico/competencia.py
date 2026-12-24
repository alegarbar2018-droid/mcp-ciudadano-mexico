"""Qué tema describe la persona y qué institución nombra.

El puntaje es transparente: cada tema suma el peso de las frases reconocidas,
sin contar dos veces las mismas palabras. No decide personas ni correos: eso
vive en el catálogo, con fuente y fecha.
"""

import re
from functools import lru_cache

from .emergencias import detectar_emergencia, sin_negar, tipo_emergencia
from .temas import TEMAS
from .territorio import norm

__all__ = ["TEMAS", "canon_tema", "confianza_tema", "detectar_emergencia",
           "empleo_publico", "institucion_nombrada", "norm", "palabras",
           "peor_confianza", "puntuar", "sin_nombres_de_lugar"]

PUNTOS_MINIMOS = 5
PUNTOS_ORIENTA = 8
PALABRAS_INTERMEDIAS = 2
CASTIGO_NEGACION = 6

# ---------- palabras ----------
_VACIAS = {"a", "al", "de", "del", "el", "en", "esta", "estan", "la", "las",
           "lo", "los", "mi", "mis", "su", "sus", "un", "una", "unos", "unas",
           "y", "muy", "toda", "todo", "todos", "todas"}
_NUMERO = (r"(?:\d+|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|"
           r"medio|varios|unos|pocos)")
# "Metro" es transporte solo si no es una medida.
_MEDIDAS = (
    (re.compile(r"\bmetros? cubicos?\b"), "m3"),
    (re.compile(r"\bmetros? cuadrados?\b"), "m2"),
    (re.compile(rf"\b{_NUMERO} metros?\b"), "medida"),
    (re.compile(r"\bmetros\b"), "medida"),
)


def _singular(palabra):
    if len(palabra) > 4 and palabra.endswith("ces"):
        return palabra[:-3] + "z"
    if len(palabra) > 4 and re.search(r"[rlnd]es$", palabra):
        return palabra[:-2]
    if len(palabra) > 3 and palabra.endswith("s"):
        return palabra[:-1]
    return palabra


def palabras(texto):
    """Palabras del texto en singular, sin acentos ni palabras vacías."""
    limpio = norm(texto)
    for patron, medida in _MEDIDAS:
        limpio = patron.sub(medida, limpio)
    return [_singular(p) for p in limpio.split() if p not in _VACIAS]


def _patron(frase):
    """Frase clave -> [(palabra, es_prefijo)]."""
    patron = []
    for trozo in frase.split():
        prefijo = trozo.endswith("*")
        for p in palabras(trozo) if not prefijo else [norm(trozo)]:
            patron.append((p, prefijo))
    return patron


def _coincide(clave, palabra):
    texto, prefijo = clave
    return palabra.startswith(texto) if prefijo else palabra == texto


def _tramos(patron, texto):
    """(inicio, fin) de cada aparición del patrón, en orden."""
    hallados = []
    for inicio, palabra in enumerate(texto):
        if not _coincide(patron[0], palabra):
            continue
        fin = inicio
        for clave in patron[1:]:
            tope = min(len(texto), fin + 2 + PALABRAS_INTERMEDIAS)
            fin = next((i for i in range(fin + 1, tope)
                        if _coincide(clave, texto[i])), None)
            if fin is None:
                break
        if fin is not None:
            hallados.append((inicio, fin))
    return hallados


@lru_cache(maxsize=1)
def _claves_por_tema():
    return {tema: [(frase, peso, _patron(frase))
                   for peso, frases in datos["claves"].items()
                   for frase in frases]
            for tema, datos in TEMAS.items()}


# ---------- instituciones ----------
# (referencia, nivel, nombre, expresiones). Si dos empiezan en el mismo punto,
# gana la que va antes aquí.
# En lo federal la referencia es el id del catálogo; en lo estatal, el órgano
# (ver ruteo.py). None: no está en el catálogo.
_CARGO_PUBLICO = (r"(?:funcionari[oa]|servidor(?:a)?(?: public[oa])?|"
                  r"emplead[oa]|trabajador(?:a)?|maestr[oa]|enfermer[oa]|"
                  r"medic[oa]|doctor(?:a)?)")
_INSTITUCIONES = (
    (None, "federal", "IMSS-Bienestar", r"imss bienestar"),
    ("imss", "federal", "IMSS",
     r"imss|(?:instituto mexicano del )?seguro social"),
    ("issste", "federal", "ISSSTE", r"issste"),
    (None, "federal", "INFONAVIT", r"infonavit"),
    (None, "federal", "FOVISSSTE", r"fovissste"),
    ("sat", "federal", "SAT", r"sat"),
    ("cfe", "federal", "CFE", r"cfe|comision federal de electricidad"),
    ("conagua", "federal", "CONAGUA", r"conagua"),
    ("pemex", "federal", "Pemex", r"pemex|petroleos mexicanos"),
    ("profeco", "federal", "PROFECO", r"profeco"),
    ("condusef", "federal", "CONDUSEF", r"condusef"),
    # "Mi INE" es la credencial, no el instituto.
    ("ine", "autonomo_federal", "INE",
     r"(?<!\bmi )(?<!\bsu )(?<!\bla )(?<!credencial del )ine"),
    ("fgr", "autonomo_federal", "FGR",
     r"fgr|fiscalia general de la republica"),
    ("guardia-nacional", "federal", "Guardia Nacional", r"guardia nacional"),
    ("sedena", "federal", "Ejército (SEDENA)",
     r"sedena|ejercito|soldados?|militar(?:es)?"),
    ("semar", "federal", "Marina", r"semar|marina|marinos?"),
    ("inm", "federal", "Instituto Nacional de Migración",
     r"inm|(?:instituto|agentes?|oficiales) (?:nacional )?de migracion"),
    ("capufe", "federal", "CAPUFE", r"capufe"),
    ("sep", "federal", "SEP", r"sep"),
    ("sre", "federal", "SRE", r"sre|relaciones exteriores"),
    ("bienestar", "federal", "Secretaría de Bienestar",
     r"secretaria del? bienestar|servidor(?:es)? de la nacion"),
    ("correos", "federal", "Correos de México",
     r"correos de mexico|servicio postal(?: mexicano)?"),
    (None, "federal", "Gobierno federal",
     r"gobierno (?:federal|de mexico|de la republica)|"
     r"presidencia de la republica|(?:dependencia|funcionari[oa]|servidor"
     r"(?:a)?(?: public[oa])?|policia) federal"),
    ("judicial", "judicial", "Poder Judicial",
     r"juez|jueza|juzgado|magistrad[oa]|tribunal|poder judicial"),
    ("fiscalia", "estatal", "Fiscalía del estado",
     r"fiscalia|ministerio publico|policia ministerial"),
    ("agua", "estatal", "Comisión estatal de agua", r"cea|cespt"),
    ("congreso", "estatal", "Congreso del estado",
     r"congreso (?:del estado|local|estatal)|diputad[oa] local"),
    ("", "estatal", "Gobierno del estado",
     r"gobierno (?:del estado|estatal)|gobernador(?:a)?|"
     rf"(?:policia|transito|dependencia|secretaria|{_CARGO_PUBLICO}) "
     r"(?:estatal|del estado)"),
    ("", "municipal", "Ayuntamiento o alcaldía",
     r"ayuntamiento|municipio|alcaldia|alcaldes?a?|president[ea] municipal|"
     r"(?:policias?|transitos?) municipal(?:es)?|regidor(?:a)?|"
     r"sindic[oa] municipal|japam|"
     rf"cabildo|(?:inspector(?:a)?|{_CARGO_PUBLICO}|tesoreria|gobierno|"
     r"obras?) municipal"),
)
_NOMBRES = "|".join(patron for *_, patron in _INSTITUCIONES)
# Quien trabaja aquí sí va a PROFEDET. Su página de preguntas frecuentes
# (profedet.gob.mx/micrositio/index.php/preguntas-frecuentes, vista en
# búsqueda el 2026-12-24) nombra a IMSS, Pemex, INFONAVIT y Servicio Postal
# como competencia federal; profedet.gob.mx/profedet/info/manual_1.pdf pone a
# CFE como ejemplo de la industria eléctrica.
_CON_PROFEDET = {"IMSS", "Pemex", "INFONAVIT", "Correos de México", "CFE"}
_NOMBRES_CON_PROFEDET = "|".join(
    patron for _, _, nombre, patron in _INSTITUCIONES
    if nombre in _CON_PROFEDET)
_NOMBRES_DE_GOBIERNO = "|".join(
    patron for _, _, nombre, patron in _INSTITUCIONES
    if nombre not in _CON_PROFEDET)
_INSTITUCIONES = tuple(
    (*datos, re.compile(rf"\b(?:{patron})\b"))
    for *datos, patron in _INSTITUCIONES)

# ---------- nombres de lugar ----------
_VIA = (r"(?:calles?|avenida|av|colonia|col|fraccionamiento|fracc|calzada|"
        r"boulevard|bulevar|blvd|privada|cerrada|callejon|glorieta|metro|"
        r"estacion|barrio)")
# "Calle Río Lerma" o "colonia Marina" son lugares, no el río ni la Marina.
# Sin "la" suelto: "en la calle la marina me detuvo" sí habla de la Marina.
_NOMBRE_DE_LUGAR = re.compile(
    rf"\b({_VIA}(?: (?:de (?:la|las|los)|del?|lomas|villas?|jardines|"
    r"paseos?|valle))*)"
    r" (?:rios?|arroyos?|lagunas?|bosques?|marina|ejercito|militar|"
    r"gobernador|congreso|municipio)\b|"
    r"\b(?:ejercito|marina) nacional\b")
# Tala, Jalisco: "vecinos de Tala" es un lugar; "tala de árboles", no.
_MUNICIPIO_DE_TALA = re.compile(
    r"\b(en|(?:municipio|ayuntamiento|gobierno|alcaldes?a?|policias?|"
    r"president[ea](?: municipal)?|municipal|centro|pueblo|calles?|"
    r"vecin[oa]s?|habitantes?|gente|soy|somos|vivo|vivimos|hospital|"
    r"escuela|clinica) de) tala\b"
    r"(?! (?:de|ilegal|clandestina|inmoderada|excesiva|forestal)\b)|"
    r"\btala(?= jalisco\b)")
# Palabras que van entre la frase y la institución: "la clínica 25 del IMSS".
_OFICINA = (r"(?:(?:el|la|los|las|un|una|del?|hospital|clinica|escuela|"
            r"oficinas?|edificio|cuartel|area|direccion|secretaria|"
            r"departamento|obras|general|regional|zona|\d+) )*")
_JUNTO_A = (
    r"(?:afuera|fuera|enfrente|frente|cerca|junto|atras|detras|al? lado|"
    r"a un lado|a espaldas|a (?:una|dos|tres|\d+) cuadras?) "
    rf"(?:del?|al?) {_OFICINA}")
# "Afuera del IMSS" y "avenida Pemex 20" dicen dónde fue, no quién. El nombre
# de la calle debe cerrar la frase: "en mi colonia Pemex tiene una fuga".
_INSTITUCION_QUE_UBICA = re.compile(
    rf"\b(?:{_JUNTO_A}(?:{_NOMBRES})|"
    rf"({_VIA}|unidad habitacional) (?:imss|issste|infonavit|fovissste|"
    r"pemex|cfe|fiscalia|soldados?)(?= \d| esq| entre |$))\b")
_ABREVIATURA = re.compile(
    r"\b(av|col|fracc|blvd|calz|priv)\.", re.IGNORECASE)
_SIGNOS = re.compile(r"([.,;:!?¿¡\n]+)")
_MUNICIPIO_COMO_LUGAR = re.compile(
    r"\ben (?:el|la) (?:municipio|alcaldia)(?= de\b)")


def sin_nombres_de_lugar(limpio):
    """Quita de un texto normalizado los nombres de calles y colonias."""
    limpio = _MUNICIPIO_DE_TALA.sub(
        lambda m: f"{m[1] or ''} aqui".strip(), limpio)
    return _NOMBRE_DE_LUGAR.sub(r"\1", limpio)


def _quitar(patron, texto, queda=""):
    """Quita el patrón frase por frase, sin perder los signos."""
    trozos = _SIGNOS.split(_ABREVIATURA.sub(r"\1 ", str(texto or "")))
    trozos[::2] = [patron.sub(queda, norm(t)) for t in trozos[::2]]
    return " ".join(trozos)


def _sin_institucion_que_ubica(texto):
    return _quitar(_INSTITUCION_QUE_UBICA, texto, queda=r"\1")


# "En el Seguro no hay medicinas" es el IMSS; el seguro del coche, no.
_EL_SEGURO = re.compile(
    r"\b(el|al|del) seguro\b(?! (?:social|popular|del?|contra|escolar|"
    r"facultativo|m[eé]dico|bienestar|para|que)\b)", re.IGNORECASE)
_ATIENDE_LA_SALUD = re.compile(
    r"\b(?:citas?|consultas?|clinicas?|doctor(?:a|es)?|medic\w+|enferm\w+|"
    r"especialistas?|receta\w*|cirugias?|oper(?:ar|aron|acion)|vacunas?|"
    r"farmacia|incapacidad|derechohabiente|atend\w+|atiend\w+|embaraz\w+)\b")
_SEGURO_PRIVADO = re.compile(
    r"\b(?:coches?|carros?|autos?|motos?|camionetas?|choque|poliza|"
    r"aseguradora|deducible|siniestro|reembols\w+|gastos medicos|banco|"
    r"tarjeta|cobertura|robo|ajustador|privad[oa])\b|"
    r"^(?!.*\bincapacidad\b).*\bpag(?:a|an|ar|aron|o|ue)\b")


def _nombrar_al_seguro(texto):
    """«El Seguro» -> «el seguro social», si se habla de atención médica."""
    texto, limpio = str(texto or ""), norm(texto)
    if _ATIENDE_LA_SALUD.search(limpio) and not (
            _SEGURO_PRIVADO.search(limpio)):
        return _EL_SEGURO.sub(r"\1 seguro social", texto)
    return texto


# ---------- quién hizo qué ----------
_SOY = (r"(?:soy|somos|era|fui|mis? (?:espos[oa]|marido|pareja|pap[ai]|"
        r"mam[ai]|padre|madre|hij[oa]|herman[oa]|abuel[oa]|ti[oa]) "
        r"(?:es|era|fue))")
_TRABAJA_EN = rf"trabaj\w+ (?:como \w+ )?(?:en|para|con) {_OFICINA}"
# La institución de la víctima, o a la que avisó, no es la señalada.
_SEGUNDO_PLANO = re.compile(
    rf"\b(?:{_TRABAJA_EN}|"
    rf"{_SOY} (?:una? )?(?:(?:(?!y )\w+ ){{0,2}}(?:del?|en) {_OFICINA})?|"
    r"(?:credencial|identificacion|tarjeta|carnet|cartilla) "
    rf"(?:del?|en) {_OFICINA}|"
    rf"(?:avis\w+|dije|conte) (?:\w+ )?al? {_OFICINA}|"
    rf"(?:denunci|report|quej)\w+ (?:\w+ )?(?:ante|en|con) {_OFICINA})$")
# "Saliendo del IMSS un policía municipal…": importa quien actuó.
_DE_PASO = re.compile(
    r"\b(?:saliendo|sali|salia|salimos|iba|ibamos|fui|fuimos|voy|estaba|"
    rf"estabamos) (?:del?|al?|en) {_OFICINA}$")
_AGENTE = re.compile(
    r"(?:polic|inspector|agente|oficial|guardia|soldad|militar|marin|"
    r"funcionari|servidor|juez|magistrad|alcaldes?a?\b|regidor|president)")

def _menciones(texto):
    """Instituciones del texto, en orden, con lo que va antes y después."""
    limpio = sin_nombres_de_lugar(norm(_sin_institucion_que_ubica(
        _nombrar_al_seguro(texto))))
    lugares = {m.end() for m in _MUNICIPIO_COMO_LUGAR.finditer(limpio)}
    return sorted((
        {"ref": ref, "nivel": nivel, "nombre": nombre,
         "solo_lugar": m.end() in lugares, "dicho": m[0],
         "antes": limpio[:m.start()], "despues": limpio[m.end():]}
        for ref, nivel, nombre, patron in _INSTITUCIONES
        for m in patron.finditer(limpio)), key=lambda x: len(x["antes"]))


def institucion_nombrada(texto, la_propia=False):
    """{ref, nivel, nombre, solo_lugar} de la institución señalada, o None.

    Es la primera que se menciona; la que solo es de la víctima, o donde
    estaba, cede ante otra. Con `la_propia` se queda la primera: en salud y
    seguridad social importa justo la de la persona. `solo_lugar`: quizá «en
    el municipio de X» solo dice dónde fue.
    """
    def cede(m):
        return bool(_SEGUNDO_PLANO.search(m["antes"]))

    menciones = _menciones(texto)
    if not menciones:
        return None
    if not la_propia:
        hay_agente = any(_AGENTE.match(m["dicho"]) and not cede(m)
                         for m in menciones)
        menciones.sort(key=lambda m: cede(m) or (
            hay_agente and bool(_DE_PASO.search(m["antes"]))))
    elegida = min(menciones, key=lambda m: m["solo_lugar"])
    return {k: elegida[k] for k in ("ref", "nivel", "nombre", "solo_lugar")}


# ---------- para quién trabaja ----------
_PUBLICO = (
    rf"(?:{_NOMBRES_DE_GOBIERNO}|gobierno|municipal(?:es)?|estatal(?:es)?|"
    r"(?<!distrito )federal(?:es)?|del estado(?! de\b)|dif|burocrat\w+|"
    r"policias?|bomber[oa]s?|(?:la|en|de) secretaria del? (?:la )?"
    r"(?!una?\b|mi\b)\w+|presidencia|palacio de (?:gobierno|justicia)|"
    r"universidad (?:publica|autonoma|nacional)|centro de salud|"
    r"(?:hospital|escuela) (?:general|civil|regional|public[oa]))")
_COSA_DE_EMPRESA = (
    r"(?:empresas?|fabricas?|maquil\w+|taller(?:es)?|tiendas?|negocios?|"
    r"albanil(?:es)?|restaurantes?|fondas?|hotel(?:es)?|bar|agencia|"
    r"constructoras?|despacho|farmacia|gasolinera|oxxo|super\w*|privad[oa]s?|"
    r"(?<!secretari[oa] )particular(?:es)?|domestic[oa]s?|"
    r"(?!tesor|consej|enferm|ingeni)\w+eria)")
_EMPRESA = re.compile(rf"\b{_COSA_DE_EMPRESA}\b")
# "El taller municipal" y "la tienda del ISSSTE" no son de una empresa. "Una
# tienda de la alcaldía Tlalpan" sí: ahí la alcaldía solo dice dónde está.
_EMPRESA_DEL_GOBIERNO = re.compile(
    rf"\b{_COSA_DE_EMPRESA} (?:public[oa]|municipal|estatal|federal|"
    r"del? (?:la )?(?:ayuntamiento|alcaldia(?! (?!y\b)\w)|gobierno|dif|"
    r"issste))\b")
_JUNTO_A_ALGO_PUBLICO = re.compile(
    rf"\b{_JUNTO_A}(?:{_PUBLICO}|{_NOMBRES_CON_PROFEDET})\b")
# "El hospital general del IMSS" es el IMSS.
_TRABAJO_CON_PROFEDET = re.compile(
    r"\b(?:(?:hospital|clinica|oficinas?|escuela|centro)(?: (?!y )\w+){0,4}? "
    rf"(?:del?|en) (?:la |el )?)?(?:{_NOMBRES_CON_PROFEDET})\b"
    r"(?! bienestar)")
_CON_PROFEDET_O_PUBLICO = re.compile(rf"\b(?:{_PUBLICO}|paraestatal)\b")
# "Soy vecina del municipio" o "soy pensionado del IMSS" no es un empleo.
_NO_ES_OFICIO = (
    r"(?:al?|del?|en|con|vecin\w+|habitante|residente|originari\w+|"
    r"ciudadan\w+|ama|client\w+|usuari\w+|pacient\w+|beneficiari\w+|"
    r"derechohabiente|asegurad\w+|pensionad\w+|jubilad\w+)\b")
_SOY_OFICIO = rf"{_SOY} (?!(?:una? )?{_NO_ES_OFICIO})"
_DICE_SU_EMPLEO = re.compile(
    rf"\b(?:(?:trabaj|labor|emplead|burocrat)\w*|patron es\b|{_SOY_OFICIO}|"
    r"(?:despid\w+|corri\w+|renunci\w+|de baja) (?:del?|al?|en)\b)")
_AQUI_ACABA = re.compile(
    r"\b(?:pero|porque|por (?!contrato|honorarios|hora|obra|tiempo)|que|"
    r"donde|cuando|me|nos|les?|y (?:no|ya|se|el|la|los|"
    r"las|mis?|en|a|hace|hay|una?|quiero|desde|ni|nunca|nadie|tampoco|"
    r"viv[oe]))\b")
LETRAS_DEL_EMPLEO = 150
_HAY_PATRON = re.compile(r"\bpatrona?\b(?! es\b)")
_TRABAJA_EN_UN = re.compile(r"\b(?:en|para|con|de) una? ")
_EL_GOBIERNO_NO_PAGA = re.compile(
    rf"\b{_PUBLICO}(?: de(?: (?!y )\w+){{1,3}}?)? (?:ya |todavia )?(?:no )?"
    r"(?:me|nos|les?) (?:han? |quieren? )?(?:pag|deb|despid|corri)")
# "Me despidieron por embarazarme en la alcaldía", sin decir cuál, es de ahí.
_DESPIDO_EN_LO_PUBLICO = re.compile(
    rf"\b(?:despid|corrieron|rescind)\w*\b.*\ben (?:el|la) {_PUBLICO}$|"
    r"\b(?:sueldos?|salarios?|quincenas?|aguinaldo) en (?:el |la )??"
    rf"(?!(?:la )?alcaldia \w)(?:\w+ )?{_PUBLICO}\b")
# "Trabajo en la CFE y me despidieron" trata del despido, no de la luz.
_DONDE_TRABAJA = re.compile(
    rf"\b(?:trabaj\w+ |{_SOY_OFICIO})(?:(?!y |que |no |me )\w+ ){{0,6}}?"
    rf"(?:{_PUBLICO}|{_NOMBRES_CON_PROFEDET})"
    r"(?: (?:municipal|estatal|federal|del estado|de tala))?\b")


def empleo_publico(texto):
    """Si quien emplea a la persona parece ser un gobierno o algo público.

    Solo mira las palabras que dicen dónde trabaja. Una fábrica, tienda o
    taller gana sobre el municipio, que entonces solo dice dónde está. No
    cuentan las instituciones que PROFEDET sí atiende (_CON_PROFEDET).
    """
    frases = [_TRABAJO_CON_PROFEDET.sub(
                  "paraestatal", _JUNTO_A_ALGO_PUBLICO.sub("", norm(t)))
              for t in _SIGNOS.split(str(texto or ""))[::2]]
    empleos = []
    for frase in frases:
        for m in _DICE_SU_EMPLEO.finditer(frase):
            resto = _AQUI_ACABA.split(
                frase[m.end():m.end() + LETRAS_DEL_EMPLEO], maxsplit=1)[0]
            empleos.append(_EMPRESA_DEL_GOBIERNO.sub("gobierno",
                                                     m[0] + resto))
    if any(_EMPRESA.search(e) for e in empleos):
        return False
    hay_patron = any(_HAY_PATRON.search(f) for f in frases)
    for empleo in empleos:
        if (hay_patron or "paraestatal" in empleo
                or _TRABAJA_EN_UN.search(empleo)):
            empleo = _MUNICIPIO_COMO_LUGAR.sub("", empleo)
        # Si nombra varias, trabaja en la primera.
        primera = _CON_PROFEDET_O_PUBLICO.search(empleo)
        if primera:
            return primera[0] != "paraestatal"
    return not hay_patron and any(
        _EL_GOBIERNO_NO_PAGA.search(f) or (
            _DESPIDO_EN_LO_PUBLICO.search(f) and not _EMPRESA.search(f))
        for f in frases)


# ---------- puntaje ----------
# Un peligro reconocido señala también el tema del trámite posterior.
_TEMA_DE_EMERGENCIA = {
    "crisis_emocional": ("salud_mental", 14),
    "gas": ("gas", 14),
    "incendio": ("proteccion_civil", 9),
    "violencia_familiar": ("violencia_familiar", 12),
    "ninez": ("ninez", 12),
    "desaparicion": ("personas_desaparecidas", 12),
    "extorsion": ("extorsion", 12),
    "violencia_en_curso": ("seguridad_local", 8),
    "riesgo_electrico": ("electricidad", 10),
    "derrumbe": ("proteccion_civil", 9),
    "humo_encerrado": ("proteccion_civil", 14),
    # Con 8, una presa que se desborda sigue siendo de agua_federal (12).
    "desborde": ("proteccion_civil", 8),
    "quimico": ("proteccion_civil", 9),
    # Va a la misma fiscalía que «extorsion», sin su consejo de colgar.
    "secuestro": ("justicia", 14),
}
# "Mi esposo quiere quitarme la vida" es una agresión, no una crisis propia.
_AGRESIONES = {"violencia_familiar", "violencia_en_curso"}
_SUICIDIO = {"suicid*", "quitarme la vida", "quitarse la vida"}
# Lo que se cayó o se quemó hace tiempo es una reparación, no un peligro.
_DANO_DE_UNA_VEZ = {"derrumbe", "incendio", "riesgo_electrico"}
_HACE_TIEMPO = re.compile(
    r"\b(?<!desde )hace (?:\w+ ){0,2}(?:ano|mes|semana)(?:e?s)?\b|"
    r"\b(?:ano|mes|semana) pasad[oa]\b")
# Si nadie lo ha quitado y no trata de otra cosa, sigue siendo ese problema.
_SIGUE_AHI = re.compile(
    r"\b(?:ahi siguen?|siguen? (?:ahi|asi|tirad|caid)|"
    r"(?:no|nadie) (?:l[oa]s? |han? |vienen a )+"
    r"(?:quit|recog|levant|retir)\w+)")
# "Estar al corriente" y la corriente de un río no son electricidad.
_OTRA_CORRIENTE = re.compile(
    r"\b(?:al|agua|cuenta|mes) corriente\b|"
    r"\bcorriente (?:de agua|del rio)\b|"
    r"\b(?:se (?:me |nos |l[oa]s? )?llev\w+|(?:me |nos |l[oa]s? )?arrastr\w+) "
    r"la corriente\b(?! electrica)|"
    r"\bla corriente (?=(?:me |nos |se |l[oa]s? |esta )*(?:llev|arrastr))")
# ---------- asuntos que mandan sobre el lugar ----------
# "Trabajo en Pemex y me rescindieron" trata del trabajo, no del petróleo.
_ASUNTO_DE_TRABAJO = re.compile(
    r"\b(?:me|nos|l[oa]s?) (?:quieren |van a )?despid\w+|"
    r"\bdespid\w+ a mis? |\b(?:fui|fuimos|mi \w+ fue) despedid|"
    r"\b(?:mi|por|un) despido\b|\bdespido injust|\bfiniquito\b|"
    r"\b(?:corri(?:eron|o)|echaron) (?:de(?:l| mi| la)?) (?:trabajo|empleo|"
    r"chamba)\b|"
    r"\b(?:pag|deb|adeud|descont|descuent|baja)\w* (?:\w+ ){0,5}?"
    r"(?:sueldos?|salarios?|quincenas?|aguinaldo)\b|\bmi aguinaldo\b|"
    r"\bsin (?:sueldo|salario|aguinaldo)\b|"
    r"\b(?:empresa|patrona?|jef[ea]) (?:me |nos |le )?debe\w* (?:\w+ ){1,2}"
    r"(?:dias|semanas|mes(?:es)?)\b")
# Esto solo cuenta si la persona dice dónde trabaja.
_FALTA_EL_EMPLEADOR = re.compile(
    r"\brescind\w+\b|\b(?:no (?:me |nos |le )?renov\w+|terminaron) (?:el |mi |"
    r"su )?contrato\b|\bme (?:corrieron|dieron de baja)\b|"
    r"\bno (?:me|nos) (?:pagan|han pagado)\b")
_ME_CORRIO = re.compile(
    rf"\bme corrieron del? (?:la |el )?(?:{_NOMBRES})\b")
# Aquí el dinero no lo debe quien emplea.
_NO_ES_DEL_EMPLEO = re.compile(
    r"\b(?:robaron|asaltaron|asalto|banco|embarg\w+)\b|"
    r"\b(?:pension\w*|jubila\w*|infonavit me descuent\w*|credito)\b")
_CEDEN_ANTE_EL_TRABAJO = {
    "basura", "ninez", "escuela", "salud", "seguridad_social",
    "electricidad", "hidrocarburos", "correos", "consumo",
    "discriminacion"}
# La cuota de una escuela no es un cobro de piso, salvo que haya amenaza.
_CUOTA_ESCOLAR = re.compile(
    r"^(?=.*\bcuotas?\b)(?=.*\b(?:escuela|primaria|secundaria|kinder|"
    r"preescolar|prepa\w*|colegio|guarderia|inscri\w+|sociedad de padres|"
    r"padres de familia)\b)")
_HAY_AMENAZA = re.compile(
    r"\b(?:amenaz\w+|extorsi\w+|piso|matar\w*|dano|encapuchad\w+|"
    r"sicarios?|cartel|maleantes?|delincuentes?|(?:un[oa]s|esos) (?:tipos|"
    r"sujetos|hombres|senores)|dejar(?:me|nos)? (?:trabajar|vender))\b")
_FOTOS = r"(?:fotos?|fotografias?|videos?|imagenes|pack)"
_MIS_FOTOS = rf"(?:\w+ ){{0,3}}{_FOTOS}"
_PUBLICAR = r"(?:public|sub|difund|compart|mostr|envi|mand|exhib|pas)\w+"
# Amenazar con publicar fotos es un delito, no una mordida.
_AMENAZA_CON_FOTOS = re.compile(
    rf"\b(?:amenaz|chantaj|extorsion)\w+ .{{0,40}}\b{_PUBLICAR} "
    rf"{_MIS_FOTOS}\b|"
    r"\b(?:dinero|deposit\w+|pag\w+|transf\w+) .{0,20}\b(?:o|no) "
    rf"(?:\w+ ){{0,3}}{_PUBLICAR} {_MIS_FOTOS}\b|"
    rf"\b{_PUBLICAR} {_MIS_FOTOS}\b.{{0,60}}"
    r"\b(?:si no|dinero|a cambio)\b|"
    rf"\b{_FOTOS} (?:\w+ ){{0,2}}(?:intim|desnud|sexual)\w*\b.{{0,60}}"
    r"\b(?:si no|dinero|amenaz\w+|chantaj\w+)\b")
_MARCA_TEMA = re.compile(r"\btema\s*:", re.IGNORECASE)
PALABRAS_DE_UN_TEMA = 4
PUNTOS_TEMA_INDICADO = 40
# "Mordida en el IMSS" trata de la mordida, por más que se nombre al IMSS.
_PREVALECEN = {"corrupcion", "transparencia"}
# "No hay bache" lo descarta; "no hay luz" es justo la queja.
_SE_NIEGAN_CON_HAY = {"baches", "basura", "ruido", "drenaje", "alumbrado"}
_NO_HAY = re.compile(r"\bno hay(?: problema)?$")
_NO_ES = re.compile(r"\bno (?:es|son|se trata)(?: \w+)?$")
_YA_RESUELTO = re.compile(
    r"\bya (?:arreglaron|repararon|quitaron|taparon|recogieron)$")
_SIGUE = re.compile(
    r"\b(?:sigue|siguen|volvio|volvieron|otra vez|de nuevo|quedo mal)\b")


def _negada(tema, texto, inicio, sigue):
    previas = " ".join(texto[max(0, inicio - 4):inicio])
    if _YA_RESUELTO.search(previas):
        return not sigue
    if _NO_ES.search(previas):
        return True
    return tema in _SE_NIEGAN_CON_HAY and bool(_NO_HAY.search(previas))


def _sin_traslapes(aciertos):
    """Las frases de mayor peso que no comparten palabras entre sí."""
    elegidos = []
    for a in sorted(aciertos, key=lambda a: (-a["puntos"], a["tramo"])):
        inicio, fin = a["tramo"]
        if all(fin < e["tramo"][0] or inicio > e["tramo"][1]
               for e in elegidos):
            elegidos.append(a)
    return elegidos


def _aciertos(tema, claves, texto, sigue):
    aciertos = [
        {"palabra_clave": frase, "puntos": peso, "tramo": tramo,
         "negada": _negada(tema, texto, tramo[0], sigue)}
        for frase, peso, patron in claves
        for tramo in _tramos(patron, texto)]
    return _sin_traslapes(aciertos)


def _con_negaciones(aciertos_por_tema):
    """Resta lo negado solo si otro tema queda en pie sin negar."""
    firmes = {tema for tema, aciertos in aciertos_por_tema.items()
              if sum(a["puntos"] for a in aciertos if not a["negada"])
              >= PUNTOS_MINIMOS}
    for tema, aciertos in aciertos_por_tema.items():
        if firmes - {tema}:
            for a in aciertos:
                if a["negada"]:
                    a["puntos"] = max(0, a["puntos"] - CASTIGO_NEGACION)


def _tema_indicado(descripcion):
    """El último tema escrito a propósito: «tema: fauna», «tema: agua federal».

    Un nombre puede traer espacios o guiones, y seguir más texto: se toma el
    más largo que exista.
    """
    for trozo in reversed(_MARCA_TEMA.split(str(descripcion or ""))[1:]):
        nombre = norm(re.split(r"[.,;:!?\n]", trozo.strip())[0]).split()
        for largo in range(PALABRAS_DE_UN_TEMA, 0, -1):
            tema = canon_tema(" ".join(nombre[:largo]))
            if tema:
                return tema
    return None


def _reconocidos(texto, sigue):
    """{tema: aciertos} de un texto normalizado."""
    texto = palabras(texto)
    return {tema: _aciertos(tema, claves, texto, sigue)
            for tema, claves in _claves_por_tema().items()}


def _orienta(por_tema, menos=None):
    """Si algún tema, `menos` ese, tiene una frase que no sea ambigua."""
    return any(a["puntos"] >= PUNTOS_ORIENTA and not a["negada"]
               for tema, aciertos in por_tema.items() if tema != menos
               for a in aciertos)


def _senalar(por_tema, tema, puntos, senal):
    """Da al tema al menos esos puntos, con el motivo a la vista."""
    if sum(a["puntos"] for a in por_tema[tema]) < puntos:
        por_tema[tema] = [{"palabra_clave": senal, "puntos": puntos,
                           "negada": False}]


def _ceder(por_tema, temas):
    """Los deja como alternativa, sin competir con el tema principal."""
    for tema in temas:
        por_tema[tema] = [{**a, "puntos": PUNTOS_MINIMOS}
                          for a in por_tema[tema][:1]]


def _aplicar_asuntos(por_tema, limpio, hay_peligro):
    """Lo que pasó manda sobre el lugar o la institución que se nombra."""
    del_trabajo = (
        _ASUNTO_DE_TRABAJO.search(limpio) or _ME_CORRIO.search(limpio)
        or (_FALTA_EL_EMPLEADOR.search(limpio)
            and _DONDE_TRABAJA.search(limpio)))
    if del_trabajo and not (hay_peligro or _NO_ES_DEL_EMPLEO.search(limpio)):
        _senalar(por_tema, "laboral", 10, "asunto de trabajo")
        _ceder(por_tema, _CEDEN_ANTE_EL_TRABAJO)
    if _CUOTA_ESCOLAR.search(limpio):
        if _HAY_AMENAZA.search(limpio):
            _senalar(por_tema, "extorsion", 11, "cuota con amenaza")
            _ceder(por_tema, {"escuela"})
        else:
            _senalar(por_tema, "escuela", 10, "cuota escolar")
            por_tema["extorsion"] = []
    if _AMENAZA_CON_FOTOS.search(limpio):
        por_tema["corrupcion"] = []
        if por_tema["violencia_familiar"]:
            por_tema["extorsion"] = []
        else:
            _senalar(por_tema, "extorsion", 12, "amenaza con publicar fotos")
    # En una clínica del IMSS o ISSSTE, «salud» es el mismo asunto.
    social, salud = (sum(a["puntos"] for a in por_tema[t])
                     for t in ("seguridad_social", "salud"))
    if social >= salud:
        _ceder(por_tema, {"salud"})


def puntuar(descripcion, tema_indicado=None):
    """Temas reconocidos, del más probable al menos.

    `tema_indicado` va primero, igual que «tema: X» en el texto, y pesa más
    que este. Si no existe, no cuenta.

    [{tema, score, peso_mayor, palabras_clave_detectadas}]
    """
    descripcion = _nombrar_al_seguro(descripcion)
    limpio = norm(descripcion)
    sigue = bool(_SIGUE.search(limpio))
    # "Bache en la avenida IMSS" trata del bache, y "trabajo en la CFE y me
    # despidieron", del despido. Si sin ese nombre no queda un problema claro,
    # el nombre sí cuenta.
    for texto in (_quitar(_DONDE_TRABAJA, _sin_institucion_que_ubica(
            descripcion)), descripcion):
        # Un peligro que se niega no cuenta: "no huele a gas, huele a caño".
        por_tema = _reconocidos(
            _OTRA_CORRIENTE.sub("", sin_nombres_de_lugar(sin_negar(texto))),
            sigue)
        if _orienta(por_tema):
            break
    tipo = tipo_emergencia(descripcion)
    if tipo in _TEMA_DE_EMERGENCIA:
        tema, puntos = _TEMA_DE_EMERGENCIA[tipo]
        if (tipo in _DANO_DE_UNA_VEZ and _HACE_TIEMPO.search(limpio)
                and not (_SIGUE_AHI.search(limpio)
                         and not _orienta(por_tema, menos=tema))):
            puntos = PUNTOS_MINIMOS
        _senalar(por_tema, tema, puntos, f"señal de peligro: {tipo}")
    _aplicar_asuntos(por_tema, limpio, bool(tipo))
    if tipo in _AGRESIONES:
        por_tema["salud_mental"] = [
            a for a in por_tema["salud_mental"]
            if a["palabra_clave"] not in _SUICIDIO]
    indicado = canon_tema(tema_indicado) or _tema_indicado(descripcion)
    if indicado:
        por_tema[indicado].append(
            {"palabra_clave": f"tema: {indicado}",
             "puntos": PUNTOS_TEMA_INDICADO, "negada": False})
    _con_negaciones(por_tema)
    resultados = []
    for tema, aciertos in por_tema.items():
        score = sum(a["puntos"] for a in aciertos)
        if score >= PUNTOS_MINIMOS:
            resultados.append({
                "tema": tema, "score": score,
                "peso_mayor": max(a["puntos"] for a in aciertos),
                "palabras_clave_detectadas": [
                    {"palabra_clave": a["palabra_clave"],
                     "puntos": a["puntos"]} for a in aciertos]})
    # Lo que la persona eligió va primero, pase lo que pase.
    resultados.sort(key=lambda r: (
        r["tema"] != indicado,
        not (r["tema"] in _PREVALECEN and r["peso_mayor"] >= 9),
        -r["score"], r["tema"]))
    return resultados


# ---------- confianza ----------
_ORDEN_CONFIANZA = ("sin_coincidencia", "baja", "media", "alta")


def confianza_tema(resultados):
    """Alta exige una frase inequívoca y ventaja sobre el segundo tema."""
    if not resultados:
        return "sin_coincidencia"
    primero = resultados[0]
    segundo = resultados[1]["score"] if len(resultados) > 1 else 0
    if primero["peso_mayor"] >= 9 and primero["score"] - segundo >= 4:
        return "alta"
    return "media" if primero["peso_mayor"] >= PUNTOS_ORIENTA else "baja"


def peor_confianza(*valores):
    return min(valores, key=_ORDEN_CONFIANZA.index)


# ---------- nombres de tema ----------
# Temas guardados con nombres anteriores o de uso común.
ALIAS_TEMA = {
    "agua": "agua_municipal", "fuga": "agua_municipal", "bache": "baches",
    "bacheo": "baches", "luz": "electricidad",
    "seguridad": "seguridad_local", "licencias": "licencias_locales",
    "parques": "parques_mercados", "mercados": "parques_mercados",
    "educacion": "escuela", "movilidad": "transporte",
    "medio ambiente": "medio_ambiente", "ambiente": "medio_ambiente",
    "violencia mujeres": "violencia_familiar",
    "violencia de genero": "violencia_familiar",
    "desaparecidos": "personas_desaparecidas", "trabajo": "laboral",
    "impuestos": "impuestos_federales", "semaforos": "vialidad",
    "transito": "vialidad", "imss": "seguridad_social",
    "issste": "seguridad_social", "animales": "fauna",
}


def canon_tema(texto):
    """Id de tema de la ontología o None. No interpreta texto libre largo."""
    t = norm(texto)
    if not t:
        return None
    if t.replace(" ", "_") in TEMAS:
        return t.replace(" ", "_")
    return ALIAS_TEMA.get(t)
