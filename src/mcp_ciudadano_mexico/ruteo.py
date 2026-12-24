"""Qué institución atiende cada tema, según el lugar y lo que se cuenta.

Devuelve ids. Cuando el catálogo no tiene la dependencia exacta se usa un
órgano "por rol": dice qué oficina buscar, sin titular ni contacto y con el
nombre oficial por confirmar.
"""

import re

from .catalogo import de_estado
from .competencia import (
    TEMAS, institucion_nombrada, sin_nombres_de_lugar)
from .territorio import ESTADOS, norm

TEMAS_FEDERALES = {
    "electricidad": "cfe", "agua_federal": "conagua",
    "carreteras_federales": "sict", "consumo": "profeco",
    "servicios_financieros": "condusef", "elecciones": "ine",
    "telecom": "profeco", "hidrocarburos": "pemex", "laboral": "profedet",
    "impuestos_federales": "sat", "programas_sociales": "bienestar",
    "pasaporte": "sre", "correos": "correos", "curp": "renapo",
}
TEMAS_ESTATALES = {
    "escuela": "educacion", "transporte": "movilidad", "salud": "salud",
    "salud_mental": "salud", "salubridad": "salud",
    "registro_civil": "registro-civil", "ninez": "proteccion-ninez",
    "extorsion": "fiscalia", "personas_desaparecidas": "fiscalia",
    "violencia_familiar": "fiscalia", "carreteras_estatales": "obras",
}
# Área municipal que atiende el tema, si el catálogo la tiene.
AREAS_POR_TEMA = {
    "agua_municipal": "odapas", "drenaje": "odapas",
    "alumbrado": "servicios-publicos", "basura": "servicios-publicos",
    "parques_mercados": "servicios-publicos", "baches": "obras-publicas",
    "seguridad_local": "seguridad", "vialidad": "movilidad",
    "transporte": "movilidad", "licencias_locales": "desarrollo-urbano",
    "ruido": "medio-ambiente", "poda": "medio-ambiente",
    "predial": "tesoreria", "corrupcion": "contraloria",
    "transparencia": "transparencia",
}
# Servicios locales que en esa entidad no presta el municipio.
EXCEPCIONES = {
    ("09", "agua_municipal"): "agua", ("09", "drenaje"): "agua",
    ("09", "predial"): "finanzas", ("09", "seguridad_local"): "seguridad",
    ("09", "vialidad"): "",
    ("19", "agua_municipal"): "agua", ("19", "drenaje"): "agua",
}
_FUNDAMENTO_EXCEPCION = {
    "09": "En la Ciudad de México este servicio está a cargo del Gobierno "
          "de la Ciudad, no de la alcaldía.",
    "19": "En Monterrey y su zona metropolitana el agua y el drenaje los "
          "presta un organismo del estado, no el ayuntamiento. En otro "
          "municipio, confirma en tu recibo quién da el servicio.",
}

ORGANOS_ESTATALES = {
    "salud": "Secretaría de Salud", "educacion": "Secretaría de Educación",
    "movilidad": "Secretaría de Movilidad y Transporte",
    "seguridad": "Secretaría de Seguridad", "contraloria": "Contraloría",
    "agua": "Comisión del Agua", "fiscalia": "Fiscalía",
    "cedh": "Comisión de Derechos Humanos",
    "registro-civil": "Registro Civil", "defensoria": "Defensoría Pública",
    "proteccion-ninez":
        "Procuraduría de Protección de Niñas, Niños y Adolescentes",
    "obras": "Secretaría de Obras e Infraestructura",
    "finanzas": "Secretaría de Finanzas",
}
_AREAS_POR_ROL = {
    "contraloria": ("Contraloría del Ayuntamiento de {}",
                    "Órgano Interno de Control en la Alcaldía {}"),
}
_SEGIAGUA = "https://segiagua.cdmx.gob.mx"
# Organismos con nombre propio conocido.
_ORGANOS_CONOCIDOS = {
    "ent-09-agua": {
        "nombre": "Secretaría de Gestión Integral del Agua (SEGIAGUA)",
        "contacto": {"telefono": "*426 (H2O)", "sitio": _SEGIAGUA},
        "fuente": "Gobierno de la Ciudad de México",
        "fuente_url": _SEGIAGUA, "verificado_en": "2026-12-24",
        "nota": "Falta confirmar quién es titular."},
    "ent-19-agua": {"nombre": "Servicios de Agua y Drenaje de Monterrey"},
}
_NOTA_POR_ROL = ("Oficina identificada por su función. Confirma el nombre "
                 "oficial, la persona titular y el canal en el sitio de la "
                 "institución.")


def _por_rol(id_, nombre, nivel, clave, territorio, conocido=None):
    datos = {"id": id_, "nombre": nombre, "nivel": nivel,
             "clave_entidad": clave, "territorio": territorio,
             "titular": None, "titular_estado": "pendiente_verificacion",
             "rol": "Titular de la oficina", "contacto": {},
             "nota": _NOTA_POR_ROL}
    datos.update(conocido or {})
    return datos


def organo_por_rol(id_, catalogo):
    """Órgano estatal o área municipal que no está en el catálogo, o None."""
    estatal = re.fullmatch(r"ent-(\d\d)-(.+)", id_ or "")
    if estatal and estatal[1] in ESTADOS and estatal[2] in ORGANOS_ESTATALES:
        clave, organo = estatal.groups()
        return _por_rol(
            id_, f"{ORGANOS_ESTATALES[organo]} {de_estado(clave)}",
            "estatal", clave, ESTADOS[clave], _ORGANOS_CONOCIDOS.get(id_))
    area = re.fullmatch(r"(mun-\d{5})-area-(.+)", id_ or "")
    municipio = area and catalogo.nodo(area[1])
    if municipio and area[2] in _AREAS_POR_ROL:
        clave = municipio["clave_entidad"]
        nombre = _AREAS_POR_ROL[area[2]][clave == "09"]
        return _por_rol(id_, nombre.format(municipio["nombre"]), "municipal",
                        clave, municipio["territorio"])
    return None


class Ruteador:
    """Aplica las reglas con el catálogo y las áreas que hay cargadas."""

    def __init__(self, catalogo, ids_de_areas):
        self.catalogo = catalogo
        self.ids_de_areas = ids_de_areas

    # ---------- ids ----------
    def estatal(self, clave, organo):
        """Id del órgano estatal; el del catálogo si lo tiene."""
        if not clave:
            return None
        if not organo:
            return f"ent-{clave}"
        for id_ in (f"ent-{clave}-{organo}", f"ent-{clave}-sec{organo}"):
            if self.catalogo.nodo(id_):
                return id_
        return f"ent-{clave}-{organo}"

    def municipal(self, municipio, tema):
        """Id del área del ayuntamiento, o del ayuntamiento."""
        if not municipio:
            return None
        area = AREAS_POR_TEMA.get(tema)
        id_ = f"{municipio['id']}-area-{area}"
        if id_ in self.ids_de_areas or area in _AREAS_POR_ROL:
            return id_
        return municipio["id"]

    # ---------- reglas ----------
    def rutear(self, tema, descripcion, clave=None, municipio=None):
        """{id, nivel} y, si hace falta: institucion, rol, falta, opciones,
        fundamento. id None: no basta lo dicho para saber a quién dirigirse.
        """
        regla = getattr(self, f"_{tema}", None)
        if regla:
            return regla(institucion_nombrada(descripcion),
                         sin_nombres_de_lugar(norm(descripcion)),
                         clave, municipio)
        if tema in TEMAS_FEDERALES:
            return {"id": TEMAS_FEDERALES[tema], "nivel": "federal"}
        if tema in TEMAS_ESTATALES:
            return self._en_estado(clave, TEMAS_ESTATALES[tema])
        if (clave, tema) in EXCEPCIONES:
            return {**self._en_estado(clave, EXCEPCIONES[clave, tema]),
                    "fundamento": _FUNDAMENTO_EXCEPCION[clave]}
        if TEMAS[tema]["nivel"] == "municipal":
            return {"id": self.municipal(municipio, tema),
                    "nivel": "municipal"}
        return {"id": None, "nivel": TEMAS[tema]["nivel"]}

    def _en_estado(self, clave, organo):
        return {"id": self.estatal(clave, organo), "nivel": "estatal"}

    def _salud(self, inst, _texto, clave, _municipio):
        if inst and inst["ref"] in ("imss", "issste"):
            return {"id": inst["ref"], "nivel": "federal"}
        if inst and inst["nombre"] == "IMSS-Bienestar":
            return {"id": None, "nivel": "federal",
                    "institucion": "IMSS-Bienestar"}
        return self._en_estado(clave, "salud")

    def _seguridad_social(self, inst, _texto, _clave, _municipio):
        if inst and inst["nombre"] in ("IMSS", "ISSSTE", "INFONAVIT",
                                       "FOVISSSTE", "IMSS-Bienestar"):
            return {"id": inst["ref"], "nivel": "federal",
                    "institucion": inst["nombre"]}
        return {"id": None, "nivel": "federal",
                "falta": "si es IMSS, ISSSTE, INFONAVIT o FOVISSSTE",
                "opciones": {"IMSS": "imss", "ISSSTE": "issste"}}

    def _corrupcion(self, inst, _texto, clave, municipio):
        """Al órgano de control; nunca a la oficina de la persona acusada."""
        nivel = inst and inst["nivel"]
        if nivel == "federal":
            return {"id": "anticorrupcion", "nivel": "federal"}
        if nivel == "autonomo_federal":
            return {"id": None, "nivel": "federal", "institucion":
                    f"Órgano interno de control: {inst['nombre']}"}
        if nivel == "judicial" or (inst and inst["ref"] == "fiscalia"):
            return {"id": None, "nivel": "por_confirmar", "institucion":
                    f"Órgano interno de control: {inst['nombre']}",
                    "falta": "si es federal o del estado"}
        if nivel == "estatal":
            return self._en_estado(clave, "contraloria")
        if nivel == "municipal":
            return {"id": self.municipal(municipio, "corrupcion"),
                    "nivel": "municipal"}
        return {"id": None, "nivel": "por_confirmar",
                "falta": "en qué institución trabaja la persona señalada: "
                         "federal, estatal o municipal",
                "opciones": {
                    "federal": "anticorrupcion",
                    "estatal": self.estatal(clave, "contraloria"),
                    "municipal": self.municipal(municipio, "corrupcion")}}

    def _transparencia(self, inst, _texto, clave, municipio):
        """A quien tiene la información; la plataforma es solo el canal."""
        destino = {"rol": "Unidad de Transparencia"}
        if not inst or (inst["nivel"] == "federal" and not inst["ref"]):
            return {**destino, "id": "fed-transparencia",
                    "nivel": "por_confirmar",
                    "falta": "qué institución tiene la información"}
        if inst["nivel"] in ("federal", "autonomo_federal"):
            return {**destino, "id": inst["ref"], "nivel": "federal"}
        if inst["nivel"] == "municipal":
            return {**destino, "nivel": "municipal",
                    "id": self.municipal(municipio, "transparencia")}
        return {**destino, **self._en_estado(clave, inst["ref"])}

    def _derechos_humanos(self, inst, _texto, clave, _municipio):
        if inst and inst["nivel"] in ("federal", "autonomo_federal"):
            return {"id": "cndh", "nivel": "federal"}
        return self._en_estado(clave, "cedh")

    def _justicia(self, inst, texto, clave, _municipio):
        if inst and inst["ref"] == "fgr":
            return {"id": "fgr", "nivel": "federal"}
        if re.search(r"\b(?:abogad[oa]|defensor\w*) (?:\w+ )?"
                     r"(?:gratis|gratuit\w+|public\w+|de oficio)|"
                     r"\bdefensoria", texto):
            return self._en_estado(clave, "defensoria")
        if re.search(r"\b(?:juici|juzgad|juez|divorci|custodia|sentencia|"
                     r"pension|demand|testament|herencia|desalojo)", texto):
            return self._en_estado(clave, "judicial")
        return self._en_estado(clave, "fiscalia")

    def _medio_ambiente(self, _inst, texto, _clave, municipio):
        if re.search(r"\b(?:rios?|arroyos?|lagunas?|descargas?)\b", texto):
            return {"id": "conagua", "nivel": "federal"}
        if re.search(r"\b(?:tala\w*|bosques?|silvestres?|manglar\w*|"
                     r"trafico de animales|profepa|forestal\w*|desmont\w*|"
                     r"deforest\w*)\b", texto):
            return {"id": "profepa", "nivel": "federal"}
        if re.search(r"\bquem", texto):
            return {"id": self.municipal(municipio, "ruido"),
                    "nivel": "municipal"}
        return {"id": None, "nivel": "por_confirmar",
                "falta": "qué contamina: fábrica, quema, tala o descarga",
                "opciones": {
                    "tala, fauna silvestre o industria de alto riesgo":
                        "profepa",
                    "ríos y descargas": "conagua",
                    "quema de basura o humo de un comercio":
                        self.municipal(municipio, "ruido")}}
