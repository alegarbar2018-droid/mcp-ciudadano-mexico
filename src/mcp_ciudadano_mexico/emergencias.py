"""Señales de peligro en lo que cuenta la persona. Van antes que el trámite.

Ante la duda se prefiere avisar de más: el aviso no bloquea la respuesta
normal. El 911 siempre va primero.
"""

import re

from .territorio import norm

_FAMILIA = (r"(?:espos[oa]|marido|novi[oa]|pareja|concubin[oa]|mi ex|"
            r"ex (?:espos[oa]|marido|novi[oa]|pareja)|padrastro|madrastra|"
            r"suegr[oa]|cunad[oa]|hij[oa]s?|papa|mama|herman[oa])")
_MENOR = r"(?:nin[oa]s?|bebes?|menor(?:es)?|hij[oa]s?)"
_REGISTRO = (r"(?! en (?:(?:el|la|mi) )?"
             r"(?:padron|lista|sistema|acta|curp|registro))")

# Tipo -> expresiones sobre el texto sin acentos ni signos. Gana la primera.
_SENALES = {
    "crisis_emocional": (
        r"\bsuicid",
        r"\b(?:quiero|quiere|queria|voy a|va a|pienso|piensa|ganas de) "
        r"(?:matar|morir)(?:me|se)\b(?! de (?:risa|pena|verguenza|hambre))",
        r"\bme (?:quiero|voy a) matar\b",
        r"\bquitar(?:me|se) la vida\b",
        # "No quiero vivir junto a una cantina" es una queja, no una crisis.
        r"\bno (?:quiero|quiere|tengo ganas de) (?:seguir viviendo|vivir)\b"
        r"(?! (?:aqui|junto|cerca|al lado|con ruido|"
        r"en (?:esta|este|la|el) (?:casa|colonia|calle|barrio|edificio|zona)))",
        r"\bme quiero morir\b"
        r"(?! de (?:risa|pena|verguenza|hambre|calor|frio|sueno))",
        r"\bacabar con (?:todo|mi vida)\b",
    ),
    "gas": (
        r"\b(?:fuga|huele|olor|escape)\b.{0,12}\bgas\b",
    ),
    "incendio": (
        r"\b(?:hay|se) .{0,12}\b(?:incendi|fuego)",
        r"\bse (?:esta )?(?:quema|quemando|incendia|incendiando)\b",
    ),
    "medica": (
        r"\bno (?:respira|puede respirar|puedo respirar|despierta|reacciona)\b",
        r"\bse (?:desmayo|esta ahogando|esta desangrando|tomo unas pastillas)\b",
        r"\b(?:choque|accidente|atropell\w*)\b.{0,20}\bherid",
        r"\b(?:me|le) duele (?:mucho )?el pecho\b",
        r"\b(?:infarto|convulsion\w*|inconsciente)\b",
    ),
    "violencia_familiar": (
        rf"\b{_FAMILIA}\b.{{0,15}}\b"
        r"(?:golpe|peg[ao]\b|quiere matar|amenaz|encerr|viol[ao]\b|abus)",
        r"\b(?:golpe[ao]|pego|amenazo|violo)\b.{0,6}\b(?:mi )?"
        rf"{_FAMILIA}\b",
        r"\bme (?:violaron|abusaron|quiere matar)\b",
        r"\babusaron de mi\b",
        r"\bviolencia (?:familiar|domestica|de genero)\b",
    ),
    "ninez": (
        r"\b(?:pegan?|golpean?|maltratan?|abusan?|abusaron)\b.{0,15}"
        rf"\b{_MENOR}\b",
    ),
    "desaparicion": (
        r"\b(?:hij[oa]|herman[oa]|espos[oa]|mama|papa|prim[oa]|amig[oa]|"
        r"abuel[oa]|persona)\b.{0,20}"
        rf"\b(?:no aparece|desaparecio|desaparecid[oa])\b{_REGISTRO}",
        r"\b(?:secuestraron|levantaron|se llevaron) a (?:mi|un[oa]?)\b",
        r"\bme (?:secuestraron|tienen secuestrad)",
        r"\bdesaparecio mi (?:hij|herman|espos|mama|papa)",
        r"\bno encuentro a mi (?:hij|herman|espos|mama|papa)",
    ),
    "extorsion": (
        r"\bextorsion(?:an|aron|ando)",
        r"\bcobr(?:ar|o|an) (?:el |de |derecho de )?piso\b",
        r"\btienen secuestrad",
    ),
    "violencia_en_curso": (
        r"\b(?:balazos?|balacera|disparos|tiroteo)\b",
        r"\b(?:me|nos|lo|la) estan "
        r"(?:robando|asaltando|golpeando|siguiendo)\b",
        r"\bestan (?:robando|asaltando|golpeando)\b",
        r"\b(?:personas?|hombres?|sujetos?|tipos?) armad[oa]s?\b",
        r"\b(?:apunal\w+|le dispararon|me dispararon)\b",
    ),
    "riesgo_electrico": (
        r"\bcables?\b.{0,20}"
        r"\b(?:caidos?|tirados?|suelto|chispa\w*|en el piso)",
        r"\btransformador\b.{0,15}\b(?:explot|trono|chispa)",
        r"\bexplot.{0,6} un transformador",
    ),
    "desborde": (
        r"\b(?:presa|rio|dique|arroyo)\b.{0,20}\bdesbord",
        r"\b(?:gente|personas|familia|estamos|estoy) (?:\w+ )?atrapad",
    ),
}
_COMPILADAS = [(tipo, [re.compile(p) for p in patrones])
               for tipo, patrones in _SENALES.items()]

_ACCION = {
    "crisis_emocional": (
        "Llama al 911 si hay peligro ahora. Quédate con la persona, o pide a "
        "alguien de confianza que te acompañe, y aleja lo que pueda hacer "
        "daño. La Línea de la Vida escucha gratis, de día y de noche."),
    "gas": (
        "Sal ya y llama al 911 desde afuera. No enciendas fuego ni muevas "
        "apagadores. Cierra la llave del gas y abre ventanas solo si puedes "
        "hacerlo sin riesgo."),
    "incendio": "Aléjate, avisa a quienes estén cerca y llama al 911.",
    "medica": (
        "Llama al 911 ahora, di dónde estás y sigue sus indicaciones. No "
        "muevas a una persona herida, salvo que corra más peligro ahí."),
    "violencia_familiar": (
        "Si hay peligro ahora, ve a un lugar seguro y llama al 911. Lo que "
        "pasa no es culpa de quien lo sufre."),
    "ninez": (
        "Si está pasando ahora, llama al 911. No enfrentes a la persona "
        "agresora: describe dónde es y qué oyes o ves."),
    "desaparicion": (
        "Llama ya al 911 y presenta el reporte en la fiscalía. No hay que "
        "esperar 72 horas. Ten a la mano una foto reciente, la ropa que "
        "llevaba y el último lugar donde se le vio."),
    "extorsion": (
        "Si la amenaza es ahora o hay alguien retenido, llama al 911. Si es "
        "una llamada o mensaje, cuelga, no pagues, comprueba que tu familia "
        "está bien y repórtalo al 089."),
    "violencia_en_curso": (
        "Resguárdate, aléjate de ventanas y llama al 911 cuando sea seguro. "
        "No intervengas ni grabes si eso te expone."),
    "riesgo_electrico": (
        "No te acerques ni toques nada, tampoco el agua cercana. Aleja a la "
        "gente, llama al 911 y repórtalo a CFE en el 071."),
    "desborde": (
        "Ve a un lugar alto y llama al 911. No cruces a pie ni en coche una "
        "corriente de agua."),
}

_CONSULTADO = "2026-12-24"


def _telefono(numero, para, fuente_url):
    return {"numero": numero, "para": para, "fuente_url": fuente_url,
            "estado_fuente": "citado_por_institucion_oficial",
            "consultado_en": _CONSULTADO}


# Solo números que publica una institución. Confírmalos cada cierto tiempo.
_T911 = _telefono(
    "911", "Emergencias, a toda hora",
    "https://www.gob.mx/sict/prensa/326524")
_T089 = _telefono(
    "089", "Denuncia anónima y extorsión",
    "https://www.gob.mx/presidencia/prensa/operativo-especial-de-invierno-"
    "2026-brinda-apoyo-a-paisanas-y-paisanos-que-visitan-a-sus-familias-en-"
    "las-fiestas-decembrinas-presidenta")
_T079 = _telefono(
    "079, opción 1", "Línea de las Mujeres, a toda hora",
    "https://www.gob.mx/mujeres/prensa/si-vives-violencia-de-genero-no-estas-"
    "sola-llama-a-la-linea-de-las-mujeres-079-opcion-1-y-recibe-"
    "acompanamiento-integral")
_TVIDA = _telefono(
    "800 911 2000", "Línea de la Vida: crisis emocional y adicciones",
    "https://www.gob.mx/salud/prensa/239-linea-de-la-vida-celebra-25-anos-de-"
    "servicio-humano-para-poblacion-con-problemas-de-salud-mental")
_TCNB = _telefono(
    "800 028 7783", "Comisión Nacional de Búsqueda",
    "https://comisionacionaldebusqueda.segob.gob.mx/wp-content/uploads/2024/"
    "03/Aviso-de-Privacidad-Capacitacion_2024.pdf")
_T071 = _telefono(
    "071", "CFE, fallas y cables caídos",
    "https://www.cfe.gob.mx/cdn/2019/Archivos/Boletines/"
    "1%20-%20BOLE%20-%20ComparenciaDG%20vff.pdf")

_OTROS_TELEFONOS = {
    "crisis_emocional": [_TVIDA],
    "violencia_familiar": [_T079],
    "desaparicion": [_TCNB],
    "extorsion": [_T089],
    "riesgo_electrico": [_T071],
}


def tipo_emergencia(texto):
    """Tipo de peligro que describe el texto, o None."""
    limpio = norm(texto)
    return next((tipo for tipo, patrones in _COMPILADAS
                 if any(p.search(limpio) for p in patrones)), None)


def detectar_emergencia(texto):
    """{tipo, accion_inmediata, telefonos}, con el 911 primero, o None."""
    tipo = tipo_emergencia(texto)
    if not tipo:
        return None
    return {
        "tipo": tipo,
        "accion_inmediata": _ACCION[tipo],
        "telefonos": [dict(t) for t in (
            _T911, *_OTROS_TELEFONOS.get(tipo, []))],
    }
