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
           "institucion_nombrada", "norm", "palabras", "peor_confianza",
           "puntuar", "sin_nombres_de_lugar",
           "trabaja_para_gobierno_local"]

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
    ("imss", "federal", "IMSS", r"imss|seguro social"),
    ("issste", "federal", "ISSSTE", r"issste"),
    (None, "federal", "INFONAVIT", r"infonavit"),
    (None, "federal", "FOVISSSTE", r"fovissste"),
    ("sat", "federal", "SAT", r"sat"),
    ("cfe", "federal", "CFE", r"cfe"),
    ("conagua", "federal", "CONAGUA", r"conagua"),
    ("pemex", "federal", "Pemex", r"pemex"),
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
    ("correos", "federal", "Correos de México", r"correos de mexico"),
    (None, "federal", "Gobierno federal",
     r"gobierno (?:federal|de mexico|de la republica)|"
     r"presidencia de la republica|(?:dependencia|funcionari[oa]|servidor"
     r"(?:a)?(?: public[oa])?|policia) federal"),
    ("judicial", "judicial", "Poder Judicial",
     r"juez|jueza|juzgado|magistrad[oa]|tribunal|poder judicial"),
    ("fiscalia", "estatal", "Fiscalía del estado",
     r"fiscalia|ministerio publico|policia ministerial"),
    ("congreso", "estatal", "Congreso del estado",
     r"congreso (?:del estado|local|estatal)|diputad[oa] local"),
    ("", "estatal", "Gobierno del estado",
     r"gobierno (?:del estado|estatal)|gobernador(?:a)?|"
     rf"(?:policia|dependencia|secretaria|{_CARGO_PUBLICO}) "
     r"(?:estatal|del estado)"),
    ("", "municipal", "Ayuntamiento o alcaldía",
     r"ayuntamiento|municipio|alcaldia|alcaldes?a?|president[ea] municipal|"
     r"policias? municipal(?:es)?|regidor(?:a)?|sindic[oa] municipal|"
     rf"cabildo|(?:inspector(?:a)?|{_CARGO_PUBLICO}|tesoreria|gobierno|"
     r"obras?) municipal"),
)
_NOMBRES = "|".join(patron for *_, patron in _INSTITUCIONES)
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
    return _NOMBRE_DE_LUGAR.sub(r"\1", limpio)


def _quitar(patron, texto, queda=""):
    """Quita el patrón frase por frase, sin perder los signos."""
    trozos = _SIGNOS.split(_ABREVIATURA.sub(r"\1 ", str(texto or "")))
    trozos[::2] = [patron.sub(queda, norm(t)) for t in trozos[::2]]
    return " ".join(trozos)


def _sin_institucion_que_ubica(texto):
    return _quitar(_INSTITUCION_QUE_UBICA, texto, queda=r"\1")


# ---------- quién hizo qué ----------
_SOY = (r"(?:soy|somos|era|fui|mis? (?:espos[oa]|marido|pareja|pap[ai]|"
        r"mam[ai]|padre|madre|hij[oa]|herman[oa]|abuel[oa]|ti[oa]) "
        r"(?:es|era|fue))")
_TRABAJA_EN = rf"trabaj\w+ (?:como \w+ )?(?:en|para|con) {_OFICINA}"
_DONDE_TRABAJA = re.compile(rf"\b{_TRABAJA_EN}(?:{_NOMBRES})\b")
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

_EMPLEO = re.compile(
    rf"\b(?:{_TRABAJA_EN}|patron es {_OFICINA})$")
_SOY_EMPLEADO = re.compile(
    rf"\b{_SOY} (?:una? )?(?:(?!vecin|habitante|residente|originari|"
    r"ciudadan)\w{3,} (?:de (?:base|confianza) )?(?:del?|en) "
    rf"{_OFICINA})?$|\b(?:despid|corri)\w+ (?:del?|en) {_OFICINA}$")
_NO_ME_PAGA = re.compile(
    r"(?: de(?: (?!y )\w+){1,3}?)? (?:ya |todavia )?(?:no )?(?:me|nos|le) "
    r"(?:pag|debe|despidi|corri)")


def _menciones(texto):
    """Instituciones del texto, en orden, con lo que va antes y después."""
    limpio = sin_nombres_de_lugar(norm(_sin_institucion_que_ubica(texto)))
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


def trabaja_para_gobierno_local(texto):
    """Si el patrón parece ser un gobierno estatal o municipal."""
    return any(
        _EMPLEO.search(m["antes"]) or not m["solo_lugar"] and (
            _SOY_EMPLEADO.search(m["antes"])
            or _NO_ME_PAGA.match(m["despues"]))
        for m in _menciones(texto) if m["nivel"] in ("estatal", "municipal"))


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
}
# Lo que se cayó o se quemó hace tiempo es una reparación, no un peligro.
_DANO_DE_UNA_VEZ = {"derrumbe", "incendio", "riesgo_electrico"}
_HACE_TIEMPO = re.compile(
    r"\b(?<!desde )hace (?:\w+ ){0,2}(?:ano|mes|semana)(?:e?s)?\b|"
    r"\b(?:ano|mes|semana) pasad[oa]\b")
_TEMA_INDICADO = re.compile(r"\btema:\s*([^\W\d]+)", re.IGNORECASE)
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
    """Tema que quien llama escribió a propósito: «tema: fauna»."""
    indicado = _TEMA_INDICADO.search(descripcion or "")
    return canon_tema(indicado[1]) if indicado else None


def _reconocidos(texto, sigue):
    """{tema: aciertos} de un texto normalizado."""
    texto = palabras(texto)
    return {tema: _aciertos(tema, claves, texto, sigue)
            for tema, claves in _claves_por_tema().items()}


def _orienta(por_tema):
    """Si algún tema tiene al menos una frase que no sea ambigua."""
    return any(a["puntos"] >= PUNTOS_ORIENTA and not a["negada"]
               for aciertos in por_tema.values() for a in aciertos)


def puntuar(descripcion):
    """Temas reconocidos, del más probable al menos.

    [{tema, score, peso_mayor, palabras_clave_detectadas}]
    """
    limpio = norm(descripcion)
    sigue = bool(_SIGUE.search(limpio))
    # "Bache en la avenida IMSS" trata del bache, y "trabajo en la CFE y me
    # despidieron", del despido. Si sin ese nombre no queda un problema claro,
    # el nombre sí cuenta.
    for texto in (_quitar(_DONDE_TRABAJA, _sin_institucion_que_ubica(
            descripcion)), descripcion):
        # Un peligro que se niega no cuenta: "no huele a gas, huele a caño".
        por_tema = _reconocidos(
            sin_nombres_de_lugar(sin_negar(texto)), sigue)
        if _orienta(por_tema):
            break
    tipo = tipo_emergencia(descripcion)
    if tipo in _TEMA_DE_EMERGENCIA:
        tema, puntos = _TEMA_DE_EMERGENCIA[tipo]
        if tipo in _DANO_DE_UNA_VEZ and _HACE_TIEMPO.search(limpio):
            puntos = PUNTOS_MINIMOS
        if sum(a["puntos"] for a in por_tema[tema]) < puntos:
            por_tema[tema] = [{"palabra_clave": f"señal de peligro: {tipo}",
                               "puntos": puntos, "negada": False}]
    indicado = _tema_indicado(descripcion)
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
