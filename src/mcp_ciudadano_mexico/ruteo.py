"""Qué institución atiende cada tema, según el lugar y lo que se cuenta.

Devuelve ids. Cuando el catálogo no tiene la dependencia exacta se usa un
órgano "por rol": dice qué oficina buscar, sin titular ni contacto y con el
nombre oficial por confirmar.
"""

import re

from .catalogo import de_estado, leer_json
from .competencia import (
    TEMAS, empleo_publico, institucion_nombrada, sin_nombres_de_lugar)
from .territorio import ESTADOS, norm

TEMAS_FEDERALES = {
    "electricidad": "cfe", "agua_federal": "conagua",
    "carreteras_federales": "sict", "consumo": "profeco",
    "servicios_financieros": "condusef", "elecciones": "ine",
    "telecom": "profeco", "hidrocarburos": "pemex",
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
# Donde el reglamento del ayuntamiento reparte de otra forma, con su artículo.
REPARTO_LOCAL = leer_json("reparto_local.json")["municipios"]
# Temas en los que importa la institución de la propia persona.
_TEMAS_DE_AFILIACION = {"salud", "seguridad_social"}
# Servicios locales que en esa entidad no presta el municipio, o no consta.
EXCEPCIONES = {
    ("09", "agua_municipal"): "agua", ("09", "drenaje"): "agua",
    ("09", "predial"): "finanzas", ("09", "seguridad_local"): "seguridad",
    ("09", "vialidad"): "",
    ("19", "agua_municipal"): "agua", ("19", "drenaje"): "agua",
    ("02", "agua_municipal"): "agua", ("02", "drenaje"): "agua",
    ("22", "agua_municipal"): "agua", ("22", "drenaje"): "agua",
}
# Donde el organismo conocido solo atiende algunos municipios; en los demás de
# esa entidad no consta quién da el servicio y se pide el dato.
_SOLO_ATIENDE = {"02": {"mun-02004", "mun-02005"}}
# Siglas del organismo, que valen solo en su estado.
_SIGLAS_DE_AGUA = {("02", "cespt"): "ent-02-agua",
                   ("22", "cea"): "ent-22-agua",
                   ("22", "japam"): "mun-22016-area-odapas"}
_FALTA_EL_ORGANISMO = ("el nombre del organismo que aparece en tu recibo de "
                       "agua")
_FUNDAMENTO_AGUA = (
    "Empieza por tu ayuntamiento, pero revisa en tu recibo qué organismo da "
    "el servicio de agua y drenaje: puede ser municipal, estatal, "
    "intermunicipal o una empresa concesionaria. Aquí no consta cuál es en "
    "tu municipio.")
_FUNDAMENTO_EXCEPCION = {
    "09": "En la Ciudad de México este servicio está a cargo del Gobierno "
          "de la Ciudad, no de la alcaldía.",
    "19": "En Monterrey y su zona metropolitana el agua y el drenaje los "
          "presta un organismo del estado, no el ayuntamiento. En otro "
          "municipio, confirma en tu recibo quién da el servicio.",
    "02": "En Tijuana y Playas de Rosarito atiende la Comisión Estatal de "
          "Servicios Públicos de Tijuana, según fuentes no oficiales: "
          "confírmalo en tu recibo. En los demás municipios de Baja "
          "California no consta si el servicio es estatal o municipal: "
          "tu recibo trae el nombre del organismo.",
    "22": "La ley de Querétaro encarga los servicios de agua a la Comisión "
          "Estatal de Aguas, salvo en San Juan del Río, que tiene su propio "
          "organismo. Confirma en tu recibo quién te da el servicio, también "
          "el de drenaje.",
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
_LEY_AGUA_QRO = {
    "fuente_url": "https://aguaysaneamiento.cndh.org.mx/Content/doc/"
                  "Normatividad/Ley_RPSAPASE_Qro.pdf",
    "nota": "Consta en la ley estatal de servicios de agua, vista en "
            "resultados de búsqueda el 2026-12-24; falta abrir el documento. "
            "Confirma el nombre en tu recibo, y la persona titular y el "
            "canal en el sitio oficial."}
# Organismos con nombre propio conocido.
_ORGANOS_CONOCIDOS = {
    "ent-09-agua": {
        "nombre": "Secretaría de Gestión Integral del Agua (SEGIAGUA)",
        "contacto": {"telefono": "*426 (H2O)", "sitio": _SEGIAGUA},
        "fuente": "Gobierno de la Ciudad de México",
        "fuente_url": _SEGIAGUA, "verificado_en": "2026-12-24",
        "nota": "Falta confirmar quién es titular."},
    "ent-19-agua": {"nombre": "Servicios de Agua y Drenaje de Monterrey"},
    "ent-02-agua": {
        "nombre": "Comisión Estatal de Servicios Públicos de Tijuana "
                  "(CESPT)",
        "nota": "Por confirmar: solo consta en fuentes no oficiales que "
                "atiende Tijuana y Playas de Rosarito. Revisa el nombre en "
                "tu recibo."},
    "ent-22-agua": {
        "nombre": "Comisión Estatal de Aguas (CEA) de Querétaro",
        **_LEY_AGUA_QRO},
    "mun-22016-area-odapas": {
        "nombre": "Junta de Agua Potable y Alcantarillado Municipal (JAPAM) "
                  "de San Juan del Río",
        **_LEY_AGUA_QRO},
}
_QUEMA_BASURA = re.compile(
    r"\bquem\w* (?:\w+ ){0,3}(?:basura|llantas?|plasticos?|cables?)\b")
_HUMO = re.compile(r"\b(?:humo|humareda|hollin|el aire en)\b")
_DANO_NATURAL = re.compile(
    r"\b(?:tir[aeo]|descarg|desech|viert|verti|tala|desmont|quem)\w*|"
    r"\bcontamin\w+ (?:el|la|los|las) (?:rio|arroyo|laguna|bosque)")
# ---------- delito ya ocurrido o falta de vigilancia ----------
_YA_PASO = re.compile(
    r"\b(?:robaron|asaltaron|despojaron|arrebataron|amenazaron|"
    r"cristalearon|balearon|"
    r"(?:me|nos|les?) (?:robo|asalto|despojo|arrebato|amenazo|quito|"
    r"quitaron|han? (?:robado|asaltado|amenazado))|"
    r"(?:entr|met)\w+ a robar|(?:entraron|metieron) a (?:mi|la|su) \w+|"
    r"abrieron (?:el|la|mi|su) \w+|(?:fui|fuimos|fue) victimas?|"
    r"(?:hubo|sufri|sufrimos|reportar) (?:un |el )?(?:robo|asalto))\b")
_EN_CURSO = re.compile(
    r"\b(?:ahorita|ahora mismo|en este momento|"
    r"estan? (?:rob|asalt|amenaz|golpe|dispar|entr|met|persig)\w+ndo|"
    r"siguen? (?:aqui|ahi|adentro|afuera))\b")
_DENUNCIA = re.compile(r"\bdenunci")
_FALTA_VIGILANCIA = re.compile(
    r"\b(?:mas|faltan?|sin|no hay|queremos|quiero|necesitamos|pedimos) "
    r"(?:\w+ ){0,2}(?:vigilancia|policias?|patrull\w+|rondin(?:es)?)\b|"
    r"\b(?:patrulla|policia)s? (?:casi )?(?:nunca|no) (?:pasa|viene|llega)|"
    r"\b(?:nunca|no) (?:pasa|viene|llega)n? (?:las? |una )?"
    r"(?:patrulla|policia)")
_DESALOJO = re.compile(
    r"\bdesaloj|\b(?:sacar|sacarme|sacarnos|echar|echarme|echarnos|correr|"
    r"correrme|corrernos) de (?:la|mi|nuestra|esta) (?:casa|vivienda)\b|"
    r"\bsin orden (?:de|del) (?:un )?juez")
# ---------- quien denuncia una obra o un negocio, no quien pide permiso ----
_SIN_PERMISO = re.compile(
    r"\b(?:sin|no (?:tienen?|cuentan? con)) (?:\w+ )?(?:permisos?|licencias?)|"
    r"\b(?:obra|construccion) (?:ilegal|irregular)|"
    r"\bque l[oa]s? clausuren\b|\bvecin[oa] constru|"
    r"\b(?:levant|constru)\w+ (?:\w+ ){0,4}pisos\b")
_ES_MI_PERMISO = re.compile(
    r"\bmi (?:negocio|local|tienda|obra|construccion|puesto)\b|"
    r"\b(?:me|nos) (?:quieren |van a )?(?:clausur|mult|cerr|neg)|"
    r"\b(?:puedo|podemos|necesito|necesitamos|quiero (?:abrir|poner|"
    r"constru\w+|vender|sacar|tramitar))\b")
_PASO_INSPECCION = (
    "Pide por escrito al ayuntamiento o alcaldía una verificación o "
    "inspección, con folio. Di dónde es y qué viste; no hace falta que "
    "enfrentes a nadie.")
_PASO_CLINICA = (
    "Si es una urgencia médica, ve a urgencias o llama al 911. Si no, "
    "presenta tu queja en atención a derechohabientes y pide folio.")
# No están en el catálogo: solo consta el nombre.
_VIVIENDA = {
    "fed-infonavit": "Instituto del Fondo Nacional de la Vivienda para los "
                     "Trabajadores (INFONAVIT)",
    "fed-fovissste": "Fondo de la Vivienda del ISSSTE (FOVISSSTE)",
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
    """Oficina que no está en el catálogo, o None."""
    if id_ in _VIVIENDA:
        return _por_rol(id_, _VIVIENDA[id_], "federal", None, "México")
    estatal = re.fullmatch(r"ent-(\d\d)-(.+)", id_ or "")
    if estatal and estatal[1] in ESTADOS and estatal[2] in ORGANOS_ESTATALES:
        clave, organo = estatal.groups()
        return _por_rol(
            id_, f"{ORGANOS_ESTATALES[organo]} {de_estado(clave)}",
            "estatal", clave, ESTADOS[clave], _ORGANOS_CONOCIDOS.get(id_))
    area = re.fullmatch(r"(mun-\d{5})-area-(.+)", id_ or "")
    municipio = area and catalogo.nodo(area[1])
    conocido = _ORGANOS_CONOCIDOS.get(id_)
    if municipio and (conocido or area[2] in _AREAS_POR_ROL):
        clave = municipio["clave_entidad"]
        nombre = conocido["nombre"] if conocido else (
            _AREAS_POR_ROL[area[2]][clave == "09"].format(
                municipio["nombre"]))
        return _por_rol(id_, nombre, "municipal", clave,
                        municipio["territorio"], conocido)
    return None


_PASO_DIF = ("Pide en el DIF la respuesta por escrito, con folio, y qué "
             "requisito falta.")
# Con un riesgo para alguien, va a la procuraduría de protección.
_RIESGO_DE_NINEZ = re.compile(
    r"\b(?:maltrat|golpe|peg(?:a|o|ue)|abus|viol|abandon|encerr|amarr|explot|"
    r"descuid|omision|adopci|adoptar|quit(?:o|aron|ar)|toc(?:o|a|aron)\b|"
    r"acos|amenaz|pidiendo|trabajando|peligro|sol(?:o|a|os|as|it[oa]s?)\b)")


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
        if (id_ in self.ids_de_areas or area in _AREAS_POR_ROL
                or id_ in _ORGANOS_CONOCIDOS):
            return id_
        return municipio["id"]

    def _segun_su_reglamento(self, tema, texto, municipio):
        """A qué área se lo encarga el reglamento de ese ayuntamiento."""
        suyo = REPARTO_LOCAL.get(municipio["id"]) if municipio else None
        for regla in suyo["reglas"] if suyo else ():
            if (tema in regla["temas"]
                    and re.search(regla.get("dice", ""), texto)
                    and not ("salvo" in regla
                             and re.search(regla["salvo"], texto))):
                return {
                    "id": f"{municipio['id']}-area-{regla['area']}",
                    "nivel": "municipal", "atiende": regla["atiende"],
                    **({"siguiente_paso": _PASO_DIF}
                       if regla["area"] == "dif" else {}),
                    "fundamento":
                        "Lo dice el "
                        f"{regla.get('reglamento') or suyo['reglamento']}, "
                        f"artículo {regla['articulo']}."}
        return None

    # ---------- reglas ----------
    def rutear(self, tema, descripcion, clave=None, municipio=None):
        """{id, nivel} y, si hace falta: institucion, rol, falta, opciones,
        fundamento, siguiente_paso. id None: no basta lo dicho para saber a
        quién dirigirse.
        """
        if tema == "laboral":
            return self._laboral(descripcion)
        texto = sin_nombres_de_lugar(norm(descripcion))
        regla = getattr(self, f"_{tema}", None)
        if regla:
            inst = institucion_nombrada(
                descripcion, la_propia=tema in _TEMAS_DE_AFILIACION)
            return regla(inst, texto, clave, municipio)
        if tema in TEMAS_FEDERALES:
            return {"id": TEMAS_FEDERALES[tema], "nivel": "federal"}
        if tema in TEMAS_ESTATALES:
            return self._en_estado(clave, TEMAS_ESTATALES[tema])
        if TEMAS[tema]["nivel"] != "municipal":
            return {"id": None, "nivel": TEMAS[tema]["nivel"]}
        return self._en_lo_local(tema, clave, municipio, texto)

    def _en_lo_local(self, tema, clave, municipio, texto):
        """Servicio del ayuntamiento, salvo donde lo da alguien más."""
        if (clave, tema) in EXCEPCIONES:
            return {**self._excepcion(clave, tema, municipio, texto),
                    "fundamento": _FUNDAMENTO_EXCEPCION[clave]}
        destino = self._segun_su_reglamento(tema, texto, municipio) or {
            "id": self.municipal(municipio, tema), "nivel": "municipal"}
        # Solo hay certeza si el organismo está en el catálogo, con fuente.
        if AREAS_POR_TEMA.get(tema) == "odapas" and (
                destino["id"] not in self.ids_de_areas):
            destino.update(falta=_FALTA_EL_ORGANISMO,
                           fundamento=_FUNDAMENTO_AGUA)
        return destino

    def _licencias_locales(self, _inst, texto, clave, municipio):
        """La misma oficina, pero denunciar no es lo mismo que tramitar."""
        destino = self._en_lo_local(
            "licencias_locales", clave, municipio, texto)
        if _SIN_PERMISO.search(texto) and not _ES_MI_PERMISO.search(texto):
            destino["siguiente_paso"] = _PASO_INSPECCION
        return destino

    def _en_estado(self, clave, organo):
        return {"id": self.estatal(clave, organo), "nivel": "estatal"}

    def _excepcion(self, clave, tema, municipio, texto):
        """Quién da el servicio donde no lo da el ayuntamiento."""
        if AREAS_POR_TEMA.get(tema) == "odapas":
            for (entidad, siglas), id_ in _SIGLAS_DE_AGUA.items():
                if entidad == clave and siglas in texto.split():
                    return {"id": id_, "nivel": "estatal" if
                            id_.startswith("ent-") else "municipal"}
        local = self.municipal(municipio, tema)
        if local in _ORGANOS_CONOCIDOS:
            return {"id": local, "nivel": "municipal"}
        atiende = _SOLO_ATIENDE.get(clave)
        if atiende and (not municipio or municipio["id"] not in atiende):
            return {"id": None, "nivel": "por_confirmar",
                    "institucion": "El organismo que aparece en tu recibo de "
                                   "agua",
                    "falta": _FALTA_EL_ORGANISMO,
                    "opciones": {"si el recibo es del ayuntamiento": local}}
        return self._en_estado(clave, EXCEPCIONES[clave, tema])

    def _seguridad_local(self, _inst, texto, clave, municipio):
        """Un delito ya ocurrido se denuncia; la vigilancia es municipal."""
        policia = self._en_lo_local(
            "seguridad_local", clave, municipio, texto)
        ocurrio, denuncia = _YA_PASO.search(texto), _DENUNCIA.search(texto)
        if _EN_CURSO.search(texto) or not (ocurrio or denuncia):
            return policia
        fiscalia = self._en_estado(clave, "fiscalia")
        if _FALTA_VIGILANCIA.search(texto) and not (ocurrio and denuncia):
            return {**policia, "opciones": {
                "para denunciar un delito": fiscalia["id"]}}
        return {**fiscalia, "institucion": "Fiscalía del estado",
                "coadyuvante": "Policía municipal, para vigilancia y apoyo",
                "opciones": {"para pedir vigilancia": policia["id"]},
                "fundamento": "Un delito que ya ocurrió se denuncia en la "
                              "fiscalía del estado. La policía municipal "
                              "apoya con vigilancia y prevención."}

    @staticmethod
    def _laboral(descripcion):
        """PROFEDET, salvo si el patrón es un gobierno o algo público."""
        if not empleo_publico(descripcion):
            return {"id": "profedet", "nivel": "federal"}
        return {"id": None, "nivel": "por_confirmar",
                "institucion": "La autoridad laboral para quienes trabajan "
                               "en el gobierno, por confirmar",
                "rol": "Atiende los conflictos de trabajo con un gobierno o "
                       "una institución pública",
                "falta": TEMAS["laboral"]["datos_faltan"][0],
                "opciones": {
                    "si trabajas para una empresa (orientación)": "profedet"},
                "fundamento": "Si trabajas para un gobierno o una "
                              "institución pública, sea municipal, estatal o "
                              "federal, no consta en fuente oficial qué "
                              "autoridad atiende tu caso: confírmalo cuanto "
                              "antes. PROFEDET puede orientarte si trabajas "
                              "para una empresa."}

    def _ninez(self, _inst, texto, clave, municipio):
        return (self._del_dif("ninez", texto, clave, municipio)
                or self._en_estado(clave, "proteccion-ninez"))

    def _programas_sociales(self, _inst, texto, clave, municipio):
        return (self._del_dif("programas_sociales", texto, clave, municipio)
                or {"id": "bienestar", "nivel": "federal"})

    def _del_dif(self, tema, texto, clave, municipio):
        """Un servicio del DIF lo resuelve el DIF; un riesgo, no."""
        if (not re.search(r"\bdif\b", texto) or _RIESGO_DE_NINEZ.search(texto)
                or re.search(r"\bdif (?:del )?(?:estado|estatal|nacional)\b",
                             texto)):
            return None
        return self._segun_su_reglamento(tema, texto, municipio) or {
            "id": None, "nivel": "estatal" if clave == "09" else "municipal",
            "institucion": "DIF de la Ciudad de México" if clave == "09"
                           else "DIF de tu municipio",
            "rol": "Da asistencia social: despensas, terapias, consultas y "
                   "apoyo a familias",
            "fundamento": "Lo que se pide en el DIF lo resuelve el DIF que da "
                          "el servicio.",
            "siguiente_paso": _PASO_DIF}

    def _salud(self, inst, _texto, clave, _municipio):
        if inst and inst["ref"] in ("imss", "issste"):
            return {"id": inst["ref"], "nivel": "federal"}
        if inst and inst["nombre"] == "IMSS-Bienestar":
            return {"id": None, "nivel": "federal",
                    "institucion": "IMSS-Bienestar"}
        return self._en_estado(clave, "salud")

    def _seguridad_social(self, inst, _texto, _clave, _municipio):
        nombre = inst and inst["nombre"]
        if nombre in ("IMSS", "ISSSTE", "IMSS-Bienestar"):
            return {"id": inst["ref"], "nivel": "federal",
                    "institucion": nombre, "siguiente_paso": _PASO_CLINICA}
        if nombre in ("INFONAVIT", "FOVISSSTE"):
            return {"id": f"fed-{nombre.lower()}", "nivel": "federal",
                    "rol": "Atiende créditos de vivienda"}
        return {"id": None, "nivel": "federal",
                "falta": "si es IMSS, ISSSTE, INFONAVIT o FOVISSSTE",
                "opciones": {"IMSS": "imss", "ISSSTE": "issste"}}

    def _corrupcion(self, inst, _texto, clave, municipio):
        """Al órgano de control; nunca a la oficina de la persona acusada."""
        # "En el municipio de Tala" no dice para quién trabaja quien pidió.
        nivel = inst and not inst["solo_lugar"] and inst["nivel"]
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
        # Con un juicio ya abierto toca el juzgado; si no, primero defensa.
        if _DESALOJO.search(texto) and not re.search(
                r"(?<!sin )\b(?:juicio|demand|juzgado|expediente)", texto):
            return {**self._en_estado(clave, "defensoria"),
                    "opciones": {
                        "si ya hay un juicio": self.estatal(
                            clave, "judicial"),
                        "si te amenazan o te sacan por la fuerza":
                            self.estatal(clave, "fiscalia")},
                    "fundamento": "La defensoría pública orienta gratis sobre "
                                  "cómo defenderte. Si te amenazan o te sacan "
                                  "por la fuerza, también puedes denunciar en "
                                  "la fiscalía."}
        if re.search(r"\b(?:juici|juzgad|juez|divorci|custodia|sentencia|"
                     r"pension|demand|testament|herencia|desalojo)", texto):
            return self._en_estado(clave, "judicial")
        return self._en_estado(clave, "fiscalia")

    def _medio_ambiente(self, _inst, texto, _clave, municipio):
        al_municipio = {"id": self.municipal(municipio, "ruido"),
                        "nivel": "municipal"}
        if _QUEMA_BASURA.search(texto):
            return al_municipio
        # Si el daño es humo, un río o un bosque quizá solo dice dónde es.
        if not _HUMO.search(texto) or _DANO_NATURAL.search(texto):
            if re.search(r"\b(?:rios?|arroyos?|lagunas?|descargas?)\b",
                         texto):
                return {"id": "conagua", "nivel": "federal"}
            if re.search(r"\b(?:tala\w*|bosques?|silvestres?|manglar\w*|"
                         r"trafico de animales|profepa|forestal\w*|"
                         r"desmont\w*|deforest\w*)\b|"
                         r"\b(?:cort|tumb)\w+ (?:\w+ ){0,3}arbol\w* "
                         r"(?:\w+ ){0,3}(?:cerros?|montes?)\b", texto):
                return {"id": "profepa", "nivel": "federal"}
        if re.search(r"\bquem", texto):
            return al_municipio
        return {"id": None, "nivel": "por_confirmar",
                "falta": "qué contamina: fábrica, quema, tala o descarga",
                "opciones": {
                    "tala, fauna silvestre o industria de alto riesgo":
                        "profepa",
                    "ríos y descargas": "conagua",
                    "quema de basura o humo de un comercio":
                        al_municipio["id"]}}
