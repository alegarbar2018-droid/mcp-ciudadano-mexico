"""Datos personales que no hacen falta en un escrito.

Se avisa del tipo de dato, nunca se repite. Lo que identifica a una niña, un
niño o adolescente se quita, o no se copia si no se puede quitar con certeza.
"""

import re

from .territorio import norm

_PATRONES = {
    "CURP": r"\b[A-Z]{4}\d{6}[HMX][A-Z]{5}[A-Z0-9]\d\b",
    "clave de elector": r"\b[A-Z]{6}\d{8}[HM]\d{3}\b",
    "RFC": r"\b[A-ZÑ&]{4}\d{6}[A-Z0-9]{3}\b",
    "número de credencial para votar": r"\bINE\b\D{0,20}(?:\d[ -]?){13}(?!\d)",
    "correo electrónico": r"[\w.+-]+@(?![\w.-]*\bGOB\.MX\b)[\w-]+\.[\w.-]+",
    # Exige contexto para no confundirlo con folios o números de servicio.
    "teléfono": r"\b(?:TEL|CEL|WHATS|MI N[UÚ]MERO)\w*\D{0,15}"
                r"(?:\d[\s.-]?){10}(?!\d)",
    "número de tarjeta o cuenta":
        r"\b(?:CUENTA|TARJETA|CLABE)\b\D{0,30}(?:\d[ -]?){16,18}(?!\d)",
    "número de seguro social o de servicio":
        r"\b(?:NSS|SEGURO|IMSS|AFILIACI[OÓ]N|SERVICIO)\b\D{0,20}"
        r"(?:\d[ -]?){11,12}(?!\d)",
    "domicilio":
        r"\b(?:VECIN|SEÑOR|DUEÑ|FAMILIA)\w*\b[^.\n]{0,60}\bCASA "
        r"(?:N[UÚ]M(?:ERO)?\.? |NO\. |#)?\d+|"
        # «Vive en Violetas 45», «mi casa en Rosales 128 interior 3»
        r"\b(?:VIV(?:O|E|EN|IMOS)|(?:MI|SU) CASA)\b EN (?:LA |EL )?"
        r"(?:CALLE |AVENIDA |AV\.? )?(?:[A-ZÁÉÍÓÚÑ]{3,} ){1,4}"
        r"(?:N[UÚ]M(?:ERO)?\.? |NO\. |#)?\d+\b|"
        r"\b\d+,? (?:INTERIOR|INT\.?|DEPARTAMENTO|DEPTO\.?) \w+",
    "salud de una persona":
        r"\bVIH\b|\bSIDA\b|\bSEROPOSITIV\w+|\bESQUIZOFREN\w+|\b(?:TIENE|"
        r"PADECE|ENFERM[OA] DE(?:L)?) (?:DIABETES|C[AÁ]NCER|EPILEPSIA)\b",
    "antecedentes de alguien":
        r"\bEN LA C[AÁ]RCEL\b|\bEXPRESIDIARI\w+|\bANTECEDENTES PENALES\b",
    "cuándo hay alguien solo en casa":
        r"\bME QUEDO SOL[OA]\b|\bVIVO SOL[OA]\b|\bESTOY SOL[OA] "
        r"(?:EN (?:MI |LA )?CASA|CON MIS HIJ)|\bSE QUEDAN? SOL[OA]S? EN",
}
# «mi hijo Luis», «el vecino Pedro Ramírez»: necesita las mayúsculas.
_NOMBRE_DE_ALGUIEN = re.compile(
    r"\b(?:[Hh]ij|[Nn]iet|[Ss]obrin|[Ee]spos|[Vv]ecin|[Hh]erman|[Aa]lumn|"
    r"[Nn]iñ|[Cc]uñad|[Ss]uegr)[oa]s? (?:don |doña |se llama )?"
    r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,}|"
    r"\b(?:[Dd]on|[Dd]oña|[Ss]eñora?) [A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,}")

# Nombres de pila frecuentes que no son también una palabra común.
_NOMBRES = (
    "abigail|adriana|alejandra|alejandro|alfredo|alicia|ana|andrea|"
    "andres|antonio|araceli|armando|arturo|beatriz|brenda|camila|"
    "carla|carlos|carmen|carolina|cecilia|claudia|cristina|daniel|daniela|"
    "david|diana|diego|eduardo|elena|elizabeth|emiliano|emilio|enrique|"
    "erika|ernesto|esteban|fatima|felipe|fernanda|fernando|francisco|"
    "gabriel|gabriela|gerardo|graciela|guillermo|gustavo|"
    "hector|ignacio|irma|isabel|jaime|javier|jessica|jesus|jimena|joaquin|"
    "jorge|jose|josefina|juan|juana|julia|karen|karla|laura|leonardo|"
    "leticia|lorena|lucia|luis|luisa|lupita|manuel|marcela|marco|margarita|"
    "maria|mariana|mario|marta|martha|martin|mateo|mauricio|mayra|miguel|"
    "monica|natalia|nicolas|oscar|pablo|patricia|paola|paula|pedro|"
    "rafael|ramon|raul|rebeca|regina|renata|ricardo|roberto|rocio|rodrigo|"
    "ruben|sandra|sara|sebastian|sergio|silvia|sofia|"
    "teresa|valentina|valeria|vanessa|veronica|victor|ximena|yolanda")
_CON_NOMBRE = re.compile(rf"\b(?:{_NOMBRES})\b")
_NOMBRE_Y_APELLIDO = re.compile(
    r"\b([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+) (?:[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+ )?"
    r"(?:de (?:la |los )?|del )?[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,}")
# Calles, escuelas y cargos públicos llevan nombre propio sin ser un secreto.
_ES_PUBLICO = re.compile(
    r"\b(?:calles?|playa|av|avenida|colonia|col|escuela|primaria|secundaria|"
    r"preparatoria|kinder|jardin|hospital|clinica|parque|plaza|mercado|"
    r"municipio|alcaldia|barrio|unidad|fraccionamiento|fracc|boulevard|blvd|"
    r"calzada|carretera|puente|estadio|deportivo|biblioteca|ciudad|villa|"
    r"entre|esquina|esq|president[ea]|gobernador\w*|alcalde\w*|diputad\w+|"
    r"senador\w*|regidor\w*|director\w* general|secretari[oa]|en|y|con)"
    r"(?: \w+){0,2} ?$")
_PROCERES = re.compile(
    r"\b(?:benito juarez|miguel hidalgo|jose maria (?:morelos|pino)|"
    r"emiliano zapata|francisco (?:villa|i madero|madero|sarabia|marquez)|"
    r"lazaro cardenas|ignacio (?:zaragoza|allende|ramirez|lopez)|"
    r"miguel aleman|juan escutia|vicente guerrero|jesus maria|"
    r"jose lopez portillo|josefa ortiz|guadalupe victoria|felipe angeles|"
    r"gustavo (?:diaz|a madero)|luis donaldo|san \w+|santa \w+|"
    r"juan aldama|jose (?:azueta|vasconcelos)|santiago \w+)\b")


def _pasa_luhn(digitos):
    suma = 0
    for i, digito in enumerate(reversed(digitos)):
        valor = int(digito) * (1 + i % 2)
        suma += valor - 9 if valor > 9 else valor
    return suma % 10 == 0


def _nombra_a_alguien(texto):
    if _NOMBRE_DE_ALGUIEN.search(texto):
        return True
    return any(
        _CON_NOMBRE.fullmatch(norm(m[1]))
        and not _PROCERES.search(norm(m[0]))
        and not _ES_PUBLICO.search(norm(texto[:m.start()]))
        for m in _NOMBRE_Y_APELLIDO.finditer(texto))


def avisos_privacidad(*textos):
    """Tipos de dato personal detectados; nunca repite el dato."""
    originales = [t for t in textos if t]
    texto = " ".join(originales).upper()
    hallados = [tipo for tipo, patron in _PATRONES.items()
                if re.search(patron, texto)]
    numeros = re.findall(r"\b(?:\d[ -]?){15,16}\b", texto)
    if any(_pasa_luhn(re.sub(r"\D", "", n)) for n in numeros):
        hallados.append("número de tarjeta o cuenta")
    if any(_nombra_a_alguien(t) for t in originales):
        hallados.append("nombre de otra persona")
    return [f"El texto parece incluir un dato personal ({tipo}). Quítalo si "
            "el trámite no lo exige." for tipo in dict.fromkeys(hallados)]


# ---------- niñas, niños y adolescentes ----------
_RELACION = (r"(?:[Hh]ij|[Nn]iet|[Ss]obrin|[Aa]lumn|[Nn]iñ|[Hh]erman|[Pp]rim|"
             r"[Mm]enor|[Bb]ebé)\w*")
_PROPIO = (r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,}"
           r"(?: (?:de |del |la )*[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,})*")
_MENOR_CON_NOMBRE = re.compile(
    rf"\b({_RELACION})"
    r"(?:,? (?:se llama|que se llama|llamad[oa]|de nombre)|,)? " + _PROPIO)
# «Sofía, mi hija», «Sofía Ramírez es mi hija»
_NOMBRE_Y_MENOR = re.compile(
    rf"\b{_PROPIO}(?:,| es) ((?:mi|su|una?) {_RELACION}\b)")
_IDENTIFICA = re.compile(
    r"\b(?:\d{1,2}|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|"
    r"doce|trece|catorce|quince|dieciseis|diecisiete) an(?:os|itos)\b"
    r"(?! (?:trabajando|dando clases|pidiendo|despues|esperando))|"
    r"\bse llama\b|\b(?:nin[oa]|hij[oa]) de \d{1,2}\b|"
    r"\b\d (?:o|er|do|ro|to)? ?(?:ano )?(?:grado )?[a-f]\b|"
    r"\b\d(?:o|er|do|ro|to)\b(?! constitucional)|"
    r"\b(?:primer|segund|tercer|cuart|quint|sext)(?:o|a|ro)? "
    r"(?:de (?:primaria|secundaria|kinder|preescolar)|grado|ano|[a-f]\b)|"
    r"\bgrupo [a-f]\b|\b(?:casa|departamento) (?:numero )?\d+\b")
_ADULTO_CON_NOMBRE = re.compile(
    r"\b(?:[Mm]aestr|[Pp]rofesor|[Dd]irector|[Cc]onserje|[Ee]ntrenador|"
    r"[Vv]ecin|[Dd]octor|[Cc]hofer|[Pp]refect|[Ss]eñor)\w* " + _PROPIO)
_LUGAR_CON_NOMBRE = re.compile(
    r"\b(?:[Ee]scuela|[Pp]rimaria|[Ss]ecundaria|[Pp]reparatoria|[Kk][ií]nder|"
    r"[Jj]ard[ií]n(?: de niños)?|[Cc]olonia|[Cc]alle|[Mm]unicipio)(?: de)? "
    + _PROPIO)


def sin_nombre_de_menor(texto):
    """«mi hija Ana López» y «Ana, mi hija» quedan en «mi hija»."""
    if not texto:
        return texto
    return _NOMBRE_Y_MENOR.sub(r"\1", _MENOR_CON_NOMBRE.sub(r"\1", texto))


def identifica_a_un_menor(texto):
    """Si queda un nombre, la edad, el grado, el grupo o el domicilio."""
    resto = _LUGAR_CON_NOMBRE.sub(
        "la escuela", _ADULTO_CON_NOMBRE.sub("el adulto", texto or ""))
    limpio = norm(resto)
    return bool(_IDENTIFICA.search(limpio) or _CON_NOMBRE.search(limpio))
