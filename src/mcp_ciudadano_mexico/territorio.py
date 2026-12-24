"""Nombres de territorio: una sola forma de reconocer entidades y municipios.

Se compara siempre por clave INEGI (entidad de 2 dígitos, cvegeo de 5), nunca
por texto: "mexico" está contenido en "ciudad de mexico".
"""

import re
import unicodedata


def norm(texto):
    """Minúsculas, sin acentos ni signos, espacios colapsados."""
    t = unicodedata.normalize("NFKD", str(texto or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


ESTADOS = {
    "01": "Aguascalientes", "02": "Baja California", "03": "Baja California Sur",
    "04": "Campeche", "05": "Coahuila", "06": "Colima", "07": "Chiapas",
    "08": "Chihuahua", "09": "Ciudad de México", "10": "Durango",
    "11": "Guanajuato", "12": "Guerrero", "13": "Hidalgo", "14": "Jalisco",
    "15": "Estado de México", "16": "Michoacán", "17": "Morelos",
    "18": "Nayarit", "19": "Nuevo León", "20": "Oaxaca", "21": "Puebla",
    "22": "Querétaro", "23": "Quintana Roo", "24": "San Luis Potosí",
    "25": "Sinaloa", "26": "Sonora", "27": "Tabasco", "28": "Tamaulipas",
    "29": "Tlaxcala", "30": "Veracruz", "31": "Yucatán", "32": "Zacatecas",
}
_ALIAS_ESTADO = {
    "01": ["ags"], "02": ["bc"], "03": ["bcs"], "04": ["camp"],
    "05": ["coahuila de zaragoza", "coah"], "06": ["col"], "07": ["chis"],
    "08": ["chih"], "09": ["cdmx", "df", "distrito federal", "d f", "mexico df", "mexico city"],
    "10": ["dgo"], "11": ["gto"], "12": ["gro"], "13": ["hgo"], "14": ["jal"],
    "15": ["mexico", "edomex", "edo mex", "edo de mexico", "estado mexico", "edo mexico"],
    "16": ["michoacan de ocampo", "mich"], "17": ["mor"], "18": ["nay"],
    "19": ["nl", "n l"], "20": ["oax"], "21": ["pue"],
    "22": ["qro", "queretaro de arteaga"], "23": ["q roo", "qroo"],
    "24": ["slp", "s l p"], "25": ["sin"], "26": ["son"], "27": ["tab"],
    "28": ["tamps"], "29": ["tlax"],
    "30": ["veracruz de ignacio de la llave", "veracruz llave", "ver"],
    "31": ["yuc"], "32": ["zac"],
}
_CLAVE = {norm(n): c for c, n in ESTADOS.items()}
_CLAVE.update({a: c for c, lista in _ALIAS_ESTADO.items() for a in lista})
_CLAVE.update({c: c for c in ESTADOS})

# Nombres de uso común -> (clave de entidad, nombre oficial INEGI del municipio)
ALIAS_MUNICIPIO = {
    "gam": ("09", "Gustavo A. Madero"),
    "neza": ("15", "Nezahualcóyotl"),
    "ciudad neza": ("15", "Nezahualcóyotl"),
    "ciudad nezahualcoyotl": ("15", "Nezahualcóyotl"),
    "ecatepec": ("15", "Ecatepec de Morelos"),
    "ciudad juarez": ("08", "Juárez"),
    "cancun": ("23", "Benito Juárez"),
    "solidaridad": ("23", "Playa del Carmen"),
    "cabo san lucas": ("03", "Los Cabos"),
    "san jose del cabo": ("03", "Los Cabos"),
    "acapulco": ("12", "Acapulco de Juárez"),
}


def canon_estado(texto):
    """Clave INEGI de la entidad ('01'..'32') o None si no se reconoce."""
    return _CLAVE.get(norm(texto)) if texto else None
