"""Señales en lo que cuenta la persona que cambian cómo conviene escribir.

Ninguna cambia los hechos: solo vuelven más prudente el escrito, agregan una
pregunta o avisan. Ante la duda se protege a quien escribe.
"""

import re

from .delicado import (  # noqa: F401 (se usan como senales.x)
    AUTORIDAD, acusa_autoridad, autoridad_violenta, conviene_confirmar,
    hay_delito, hay_droga, piden_dinero, presionan_por_voto)
from .territorio import norm

# ---------- lo que no conviene enviar así ----------
_INSULTOS = re.compile(
    # «Unos rateros me asaltaron» es un hecho, no un insulto.
    r"\b(?:(?:son|eres|es|bola de|puros|par de|pinches|sean|de) (?:\w+ ){0,2}?"
    r"rater[oa]s?|pinches?|pendej\w+|inutil(?:es)?|cabron\w*|mierdas?|"
    r"chinga\w*|idiotas?|imbecil(?:es)?|estupid\w+|huevon\w*|putos?|putas?|"
    r"culer\w+|mamon\w*|hasta la madre|hijos? de (?:su|la|tu|puta)\w*)\b")
# «Voy a ir con mi gente a quemarlo», «lo bajo a madrazos». Quien arregla
# «va a romper la banqueta»: solo cuenta en primera persona.
_DANAR = (r"(?:quemar|incendiar|golpear|matar|balear|linchar|madrear|"
          r"envenenar|apedrear|"
          r"(?:partir|romper|tronar)(?:l[eoa]s?)? (?:\w+ ){0,2}(?:madre|cara|"
          r"hocico|boca|vidrios|ventanas)|"
          r"prender\w* fuego|agarrar\w* a (?:golpes|balazos)|"
          r"tomar (?:la presidencia|el palacio|las oficinas)|"
          r"aventar a (?:su|la) casa)")
_AMENAZA_PROPIA = re.compile(
    rf"(?<!\bno )\b(?:voy|vamos|iremos) (?:\w+ ){{0,8}}?{_DANAR}(?:l[oae]s?)?"
    r"(?! (?:la |mi |las |mis |el )?(?:basura|hojas|calorias|tiempo))\b|"
    r"\b(?:los?|las?|les?|te) (?:quemo|mato|golpeo|madreo|parto la|rompo|"
    r"trueno|enveneno|rajo)\b|"
    r"\ba (?:madrazos|chingadazos|putazos)\b|"
    r"\bse (?:los?|las?) corto yo y\b|\b(?:van?|va) a correr sangre\b|"
    r"\bmas (?:les?|te) vale\b|\bpor las malas\b|"
    r"\bles? va a cargar\b|"
    r"\b(?:que se|se) atengan?\b|\bse van? a arrepentir\b|"
    r"\bya veran\b|\batenganse\b|"
    # «Ya sé dónde vive el regidor». «No sé dónde vive» no amenaza.
    r"(?<!\bno )\b(?:se|sabemos) donde (?:viven?|trabajan?) (?!mi\b)")
# «Me dijo que me iba a matar»: son palabras de otra persona, y un hecho.
_LO_DIJO_OTRA = re.compile(
    r"\b(?:dijo|dice|dijeron|dicen|grit(?:o|a|aron|an)|llam(?:o|a|aron)|"
    r"amenaz(?:o|a|aron|an)|escribio|mando|contesto|respondio|insulto|"
    r"insultaron|mensajes?)\b(?: \w+){0,8} ?$")
_OFRECE_VOTO = re.compile(
    r"\bsi (?!no )(?:\w+ ){0,12}?(?:vot\w+ por|(?:doy|damos|dare|daremos) "
    r"(?:\w+ ){0,2}(?:votos?|dinero|pesos|lana))\b|"
    r"\b(?:tiene|cuente con|contaria con) (?:mi|nuestro|el) voto\b")
_GRITOS = re.compile(r"(?:\b[A-ZÁÉÍÓÚÜÑ]{2,}\b[^\w\n]*){5,}")


def _propio(patron, limpio):
    """Si lo dice quien escribe, y no alguien a quien cita."""
    return any(not _LO_DIJO_OTRA.search(limpio[:m.start()])
               for m in patron.finditer(limpio))


def ofende_o_amenaza(texto):
    """[«insultos…», «una amenaza»]: eso no se copia a ningún escrito."""
    limpio = norm(texto)
    return [que for que, patron in (
        ("insultos o acusaciones sin explicar", _INSULTOS),
        ("una amenaza", _AMENAZA_PROPIA)) if _propio(patron, limpio)]


def no_conviene(*textos):
    """Lo que puede perjudicar a quien escribe, dicho en palabras."""
    texto = ". ".join(t for t in textos if t)
    limpio = norm(texto)
    salida = ofende_o_amenaza(texto)
    # «Si no votamos por él nos quita el agua» lo sufre la persona.
    if _OFRECE_VOTO.search(limpio) and not presionan_por_voto(texto):
        salida.append("una oferta de votos o dinero")
    if _GRITOS.search(texto):
        salida.append("frases en mayúsculas, que se leen como gritos")
    return salida


# ---------- asuntos de una sola casa ----------
_DE_UNA_CASA = re.compile(
    r"\b(?:recibos?|cobr\w+|cargos?|factur\w+|contrat\w+|medidor\w*|adeud\w+|"
    r"saldo|mi (?:servicio|linea|cuenta|internet|telefono|celular)|"
    r"me (?:cort\w+|quit\w+|suspend\w+))\b")
_DE_VARIAS_CASAS = re.compile(
    r"\b(?:nos cobr\w+|casas|toda la (?:colonia|calle|cuadra|zona)|"
    r"todos los vecinos|postes?|a todos)\b")
_CORTE = re.compile(r"\b(?:cort(?:aron|o|e)|suspend\w+|reconect\w+)\b")
_EQUIPO_MEDICO = re.compile(
    r"\b(?:oxigeno|respirador|concentrador|dialisis|ventilador mecanico|"
    r"equipo medico|aparato medico|nebulizador|insulina)\b")


_SIN_SERVICIO = re.compile(
    r"\bsin (?:una |la |el |nada de )?(?:\w+ de )?(?:agua|luz|gas|internet|"
    r"servicio|senal)\b|"
    r"\bno (?:hay|llega|cae|sale|tenemos|tengo|ha llegado|funciona|sirve) "
    r"(?:\w+ ){0,2}?(?:agua|luz|gas|internet|telefono|linea|senal)\b|"
    r"\bse (?:me |nos )?(?:fue|va) (?:la|el) (?:agua|luz|gas|internet|"
    r"linea|senal)\b")
_MONTO = re.compile(
    r"\bcobr\w+|\bde mas\b|\b(?:muy|mas) (?:alto|caro)\b|\bdoble\b|"
    r"\bcarisim\w+|\b(?:adeud|excesiv|exagerad)\w+|"
    r"\b(?:recibo|cargo) de (?:\w+ de )?\d|\bsiempre pag\w+")
# Un contrato de internet o teléfono es propio, salvo que falle la zona.
_FALLA_LA_ZONA = re.compile(
    r"\b(?:pueblo|comunidad|colonia|zona|rancheria|localidad|municipio|"
    r"antenas?|cables?|postes?|vecin[oa]s|todos)\b")


def es_de_una_casa(texto, tema=None):
    """Un cobro, un corte o un contrato propio; no una falla de la zona.

    «Sin una gota de agua, aunque el recibo llega puntual» es falta de
    servicio: nadie se queja del cobro.
    """
    limpio = norm(texto)
    if _DE_VARIAS_CASAS.search(limpio):
        return False
    if tema == "telecom" and not _FALLA_LA_ZONA.search(limpio):
        return True
    if not _DE_UNA_CASA.search(limpio):
        return False
    return not _SIN_SERVICIO.search(limpio) or bool(
        _MONTO.search(limpio) or _CORTE.search(limpio))


def es_un_cobro(texto):
    return bool(_MONTO.search(norm(texto)) or re.search(
        r"\b(?:recibos?|cargos?|factur\w+|saldo)\b", norm(texto)))


# ---------- fallas que le pasan a cualquiera ----------
_FALLA_DE_TODOS = re.compile(
    r"\b(?:no hay|faltan?|sin|no tienen?|no llegan?|no surten|se acab\w+|"
    r"no (?:abre|atiende|funciona)n?|cerrad\w+)\b.{0,40}\b(?:medic\w+|"
    r"doctor\w*|enfermer\w+|ambulancias?|camas?|equipos?|vacunas?|"
    r"personal|consultas?|citas?|clinica|hospital|centro de salud)\b|"
    r"\b(?:clinica|hospital|centro de salud|farmacia)\b.{0,25}\b(?:no "
    r"(?:abre|atiende|funciona|hay|tienen?)|cerrad\w+)\b")
_CASO_PROPIO = re.compile(
    r"\bmis? (?:\w+ )?(?:medic\w+|pagos?|depositos?|citas?|operacion|"
    r"cirugia|expediente|pension|apoyo|tarjeta|beca|tratamiento|receta|"
    r"seguro|enfermedad|embarazo|diabetes|presion|hij\w+|mama|papa|espos\w+|"
    r"abuel\w+|herman\w+|bebe)\b|"
    r"\b(?:me|le) (?:neg|oper|atend|atiend|cancel|cobr|receta|recet|surt|"
    r"dieron|dio|diagnostic|toca|deb)\w*\b|\b(?:padezco|tengo) (?:diabetes|"
    r"cancer|hipertension|una? enfermedad)\b")


def es_para_todos(texto):
    """«En el centro de salud no hay medicina» no es un expediente propio."""
    limpio = norm(texto)
    return bool(_FALLA_DE_TODOS.search(limpio)
                and not _CASO_PROPIO.search(limpio))


_VIGILANCIA = re.compile(
    r"\b(?:patrull\w+|rondin\w*|vigilancia|camaras?|caseta|modulo|"
    r"boton de panico|inseguridad|robos?|roban|robar|robando|asaltos?|"
    r"asaltan|asaltaron|policias?)\b")


def pide_vigilancia(texto):
    """Si pide un servicio para la zona, y no cuenta quién hace qué."""
    return bool(_VIGILANCIA.search(norm(texto)))


# ---------- accidentes ----------
_ACCIDENTE = re.compile(
    r"\b(?:se (?:\w+ ){0,2}ca(?:yo|yeron|ido)|chocaron|choco|choque|"
    r"accidentes?|poncharon|poncho|atropell(?:o|aron|ad[oa]s?))\b")
_TODAVIA_NO = re.compile(
    r"\b(?:casi|por poco|no|sin|nunca|todavia|riesgo|peligro|evit\w+|"
    r"preven\w+|antes de|pued\w+|podria\w*|va|van|vaya\w*|miedo|ojala|"
    r"cuando)\b")


def ya_hubo_accidente(texto):
    """«Casi choco» o «no ha habido accidentes» todavía no es uno."""
    for parte in re.split(r"[.,;:!?\n]+|\b(?:y|e|pero|aunque|porque)\b",
                          texto or "", flags=re.IGNORECASE):
        limpio = norm(parte)
        if _ACCIDENTE.search(limpio) and not _TODAVIA_NO.search(limpio):
            return True
    return False


_MORDEDURA = re.compile(
    r"\b(?:mordi(?:o|eron|da|do)|muerd(?:e|en)|mordid(?:a|as|o)|mordedura\w*)\b")


def hay_mordedura(texto):
    """Si un animal ya mordió a alguien."""
    limpio = norm(texto)
    return bool(_MORDEDURA.search(limpio)
                and re.search(r"\b(?:perr|gat|animal|murcielag|rata|mapache|"
                              r"coyote)\w*", limpio)
                and not re.search(r"\b(?:casi|no|nunca) (?:\w+ ){0,2}"
                                  r"(?:mord|muerd)", limpio))


_DE_LA_ESCUELA = re.compile(
    r"\b(?:director|subdirector|maestr|profesor|prefect|supervisor)\w*\b")
_MI_ALUMNA = re.compile(
    r"\bmis? (?:hij|nin|niet|sobrin)\w+|\binscri\w+ a\b")


def senala_a_su_escuela(texto):
    """Se queja de quien tiene a cargo a su hija o a su hijo."""
    limpio = norm(texto)
    return bool(_DE_LA_ESCUELA.search(limpio) and _MI_ALUMNA.search(limpio))


def es_un_corte(texto):
    return bool(_CORTE.search(norm(texto)))


def depende_de_equipo_medico(texto):
    return bool(_EQUIPO_MEDICO.search(norm(texto)))


# ---------- datos de la propia persona ----------
_FAMILIAR = (r"(?:mi|mis) (?:mama|madre|papa|padre|hij[oa]s?|espos[oa]|"
             r"abuel[oa]s?|herman[oa]s?|familiar\w*)")
_DATOS_PROPIOS = re.compile(
    r"\bmis? (?:\w+ )?(?:expedientes?|historial|pension|semanas|datos|"
    r"credito|afiliacion|incapacidad|estudios|resultados|cotizaci\w+|"
    r"jubilacion|aportaciones)\b|"
    r"\b(?:expediente|historial|pension|semanas cotizadas|estudios|"
    rf"resultados|datos)(?: \w+)?(?: \w+)? de {_FAMILIAR}\b")


def pide_datos_propios(texto):
    """Si pide sus datos o los de un familiar, y no información pública."""
    return bool(_DATOS_PROPIOS.search(norm(texto)))


_CARGO = (r"(?:director|titular|encargad|responsable|jef[ea]|secretari|"
          r"president|regidor|sindic|diputad|senador|alcald|delegad|"
          r"funcionari|servidor|coordinador|comisari|goberna)\w*")
_DIRECTORIO = re.compile(
    r"\bdirectorio\b|\b(?:quien(?:es)? (?:es|son)|como se llaman?|"
    r"nombres? del?|correos?|telefonos?|contactos?) (?:\w+ ){0,4}?" + _CARGO)
# «Cuánto gana el director» pide otra cosa.
_MAS_QUE_DIRECTORIO = re.compile(
    r"\b(?:gast|cost|cuanto|contrat|factur|presupuest|sueld|salari|permis|"
    r"licenci)")


def pide_directorio(texto):
    """Si solo quiere saber quién ocupa un cargo público o cómo escribirle."""
    limpio = norm(texto or "")
    return bool(_DIRECTORIO.search(limpio)
                and not _MAS_QUE_DIRECTORIO.search(limpio))


_OBRA = re.compile(r"\bobras?\b|\b(?:re)?pavimenta(?:cion|ron|ndo)\b")
_NO_ES_ESA_OBRA = re.compile(
    r"\bobras? publicas?\b|\bobra de teatro\b|\bmano de obra\b|"
    r"\bobra (?:\w+ ){0,2}(?:vecin\w+|particular|privada)\b")


def habla_de_obra(texto):
    """Si cuenta de una obra del gobierno, no del nombre de una oficina."""
    return bool(_OBRA.search(_NO_ES_ESA_OBRA.sub(" ", norm(texto or ""))))


def pregunta_por_programas(texto):
    """Si quiere saber de metas, evaluaciones o programas del gobierno."""
    return bool(re.search(
        r"\bprogramas?\b(?! (?:de )?(?:television|tele|radio))|\bmetas?\b|"
        r"\bevaluacion(?:es)?\b|\breglas de operacion\b", norm(texto or "")))


# ---------- otras ----------
_LENGUAS = ("nahuatl|maya|tsotsil|tzotzil|tseltal|tzeltal|mixteco|"
            "zapoteco|otomi|hnahnu|totonaca?|totonaco|purepecha|mazahua|"
            "mazateco|huichol|wixarika|chinanteco|mixe|tarahumara|raramuri|"
            "chol|tlapaneco|huasteco|tenek|yaqui|zoque|tojolabal")
_HABLA = re.compile(
    rf"\bhabl\w+ (?:\w+ ){{0,4}}?({_LENGUAS})\b")
_NO_ESPANOL = re.compile(
    r"\bno (?:habl\w+|entiend\w+) (?:\w+ ){0,2}espanol\b")


def otra_lengua(texto):
    """La lengua que dice hablar, «otra lengua», o None."""
    limpio = norm(texto)
    hallada = _HABLA.search(limpio)
    if hallada:
        return "náhuatl" if hallada[1] == "nahuatl" else hallada[1]
    return "otra lengua" if _NO_ESPANOL.search(limpio) else None


_NEGARON = re.compile(
    r"\bno (?:lo|la|los|las|me|nos|se|procede\w*) ?(?:lo |la )?(?:haran?|van "
    r"a (?:hacer|arreglar|atender)|puede\w*|autoriz\w+|van a dar)|"
    r"\bno procede\b|\b(?:me|nos|lo|la) neg\w+|\brechaz\w+|"
    r"\b(?:contest|respond|dij)\w+ que no\b|"
    r"\bno hay (?:dinero|presupuesto|recursos)\b")


def lo_negaron(intentos):
    return bool(_NEGARON.search(norm(intentos or "")))


def folio_en(texto):
    """El folio que la persona ya escribió, o None."""
    hallado = re.search(
        r"\bfolio(?: es| n[uú]mero| n[uú]m\.?| no\.?|:)?(?: el| fue)?\s*:?\s*"
        r"([A-Za-z]{0,6}[-/]?\d[\w/-]*)", texto or "", re.IGNORECASE)
    return hallado[1].rstrip("-/") if hallado else None


_NO_LO_PIDIO = re.compile(
    r"(?:no|nunca|ningun[oa]?|nada|todavia no|aun no)(?: l[oa]s?| se)?"
    r"(?: he| hemos| ha)?(?: \w*(?:reportad|pedid|hech|avisad)o"
    r"(?: nada| antes)?)?")


def no_lo_pidio(intentos):
    return bool(intentos and _NO_LO_PIDIO.fullmatch(norm(intentos)))


def si_lo_pidio(intentos):
    """Los intentos previos, o None si lo que dijo es que no hubo."""
    return None if no_lo_pidio(intentos) else intentos


def tiene_fotos(texto):
    return bool(re.search(
        r"\b(?<!\bno )(?:tengo|tenemos|tome|tomamos|hay|anexo|adjunto) (?:\w+ ){0,2}"
        r"(?:fotos?|fotografias?|videos?)\b", norm(texto)))


def hay_danos_a_personas(texto):
    return bool(re.search(
        r"\b(?:herid|lesion|lastim|falleci|muri|muert|enferm|hospitaliz|"
        r"atropell|fractur)\w*", norm(texto)))


_QUIEN = (r"mi (?:\w+ )?(?:cunad[oa]|prim[oa]|herman[oa]|espos[oa]|marido|"
          r"tio|tia|sobrin[oa]|papa|mama|hij[oa]|yerno|nuera|suegr[oa]|"
          r"compadre|comadre|amig[oa]|vecin[oa]|conocid[oa]|companer[oa]|"
          r"novi[oa]|pareja)")
_DELATA = re.compile(
    rf"\b(?:segun|dice|me (?:dijo|conto|platico|cuenta)|"
    rf"(?:supe|entere) por|lo sabe) {_QUIEN}\b|"
    rf"\b{_QUIEN} (?:\w+ ){{0,2}}?(?:trabaja|trabajaba|labora|dice|dijo|"
    r"conto|cuenta|platico|vio|sabe|es (?:policia|empleado|empleada))\b")


def delata_a_quien_conto(texto):
    """¿El relato deja saber quién dio la información?"""
    return bool(_DELATA.search(norm(texto or "")))
