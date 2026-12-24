"""Cuando no publican lo que deben o no entregan lo que se les pidió.

Son dos caminos distintos: la denuncia, si algo no está publicado, y el
recurso de revisión, si ya se pidió y no contestaron, lo negaron o llegó
incompleto. Quién revisa cambió en 2025 y cada estado va a su paso: solo se
nombra a una autoridad estatal cuando consta en una fuente oficial.
"""

import re

from .casos import (
    PLAZO_INFORMACION_FEDERAL, PLAZO_RECURSO_FEDERAL, _fecha, _fecha_larga,
    _hoy, _opcion, _texto, sumar_habiles)
from .aprendizaje import deber_ser_transparencia_resumen
from .catalogo import leer_json
from .directorio import _SIN_OFICINA
from .errores import ErrorDominio
from .escritos import AVISO_LEYES
from .privacidad import avisos_privacidad
from .publicos import ENTIDADES
from .senales import no_conviene
from .territorio import ESTADOS, norm

_LEYES = {f["id"]: f for f in leer_json("reclamos.json")["fundamentos"]}
QUE_PASO = ("no_publican", "no_contestaron", "la_negaron", "incompleta")
PLATAFORMA = "https://www.plataformadetransparencia.org.mx"
DENUNCIA_EN_LINEA = (
    "https://consultapublicamx.plataformadetransparencia.org.mx/vut-web/"
    "faces/view/denuncia/denunciaCiudadana.xhtml")

# Artículo 65: (fracción, qué debe estar publicado, cómo lo dice la gente).
OBLIGACIONES = (
    ("VI", "el directorio, con cargo, teléfono y correo oficiales",
     r"directorio|correos? (?:oficial|institucional)|quien es el director"),
    ("VII", "los sueldos y prestaciones",
     r"sueldos?|salarios?|nomina|cuanto ganan?|remuneracion\w*|aguinaldo"),
    ("VIII", "los viáticos y gastos de representación",
     r"viaticos?|gastos? de representacion|viajes?"),
    ("XXVI", "los resultados de licitaciones y adjudicaciones",
     r"licitacion\w*|adjudicacion\w*|invitacion restringida"),
    ("XXV", "los contratos, concesiones, permisos y licencias",
     r"contratos?|concesion\w*|permisos?|licencias?|convenios?"),
    ("XXII", "los resultados de las auditorías", r"auditorias?"),
    ("XXI", "el gasto en publicidad oficial",
     r"publicidad|comunicacion social|propaganda"),
    ("XX", "la deuda pública", r"deuda"),
    ("XIV", "los programas y apoyos, con sus requisitos y montos",
     r"programas?(?: social\w*)?|apoyos?|subsidios?|becas?|beneficiari\w+|"
     r"reglas de operacion"),
    ("XIX", "el presupuesto y los informes de gasto",
     r"presupuestos?|gastos?|gast(?:o|aron|an)|cuenta publica"),
    ("XVIII", "los trámites y servicios, con sus requisitos", r"tramites?"),
    ("II", "la estructura orgánica completa",
     r"organigramas?|estructura organica"),
    ("I", "las leyes, reglamentos y manuales que aplica",
     r"reglamentos?|manual(?:es)?|bando|normativa|lineamientos"),
)

_PODER_FEDERAL = {
    **dict.fromkeys(("congreso-union", "diputados", "senado", "fed-diputados",
                     "fed-senado"),
                    "Contraloría interna"),
    **dict.fromkeys(("poder-judicial-federal", "scjn", "fed-scjn", "tepjf",
                     "tdj", "oaj", "ifdp"),
                    "Órgano de control y disciplina del Poder Judicial"),
    **dict.fromkeys(("ine", "fed-ine", "banxico", "fed-banxico", "cndh",
                     "fed-cndh", "inegi", "fgr", "autonomos"),
                    "Órgano interno de control"),
}
# No consta en la ley, con esas palabras, a quién le toca.
_SIN_CLASIFICAR = {"asf", "prodecon"}
# En unos estados son autónomas y en otros dependen del gobierno.
_AUTONOMIA_VARIA = ("-fiscalia", "-defensoria")


def obligacion(texto):
    """(fracción, qué es) de lo que debe estar publicado, o None."""
    limpio = norm(texto or "")
    return next(((fraccion, que) for fraccion, que, patron in OBLIGACIONES
                 if re.search(rf"\b(?:{patron})\b", limpio)), None)


def ley(id_):
    return {c: _LEYES[id_][c] for c in (
        "norma", "articulo", "que_dice", "cita", "fuente_url")}


def quien_revisa(ficha):
    """Quién revisa a esa institución y qué tan seguro es."""
    id_, clave = ficha["id"], ficha["clave_entidad"]
    if ficha["nivel"] == "federal":
        if id_ in _SIN_CLASIFICAR:
            return {"autoridad": None, "consta": False, "por_que":
                    "No confirmamos quién revisa a esta institución: "
                    "pregúntalo en su Unidad de Transparencia."}
        propio = _PODER_FEDERAL.get(id_)
        return {
            "autoridad": (f"{propio} ({ficha['nombre']})" if propio
                          else "Transparencia para el Pueblo"),
            "consta": True,
            "por_que": "Lo dice el artículo 3, fracciones III y V, de la Ley "
                       "General de Transparencia. El INAI ya no existe."}
    if id_.endswith(_AUTONOMIA_VARIA):
        return {"autoridad": None, "consta": False, "por_que":
                "Depende del estado: si esta institución es autónoma, la "
                "revisa su propio órgano interno de control; si depende del "
                "gobierno, la contraloría del estado. Pregúntalo en su Unidad "
                "de Transparencia."}
    estado = ESTADOS[clave]
    propia = next((nombre for final, nombre in (
        ("-congreso", f"Contraloría interna del Congreso ({estado})"),
        ("-judicial", f"Contraloría interna del Poder Judicial ({estado})"),
        # Las comisiones de derechos humanos son autónomas.
        ("-cedh", f"Órgano interno de control ({ficha['nombre']})"))
        if id_.endswith(final)), None)
    entidad = ENTIDADES.get(clave)
    nueva = (propia if propia
             else entidad["autoridad"] if entidad
             else f"Contraloría del gobierno del estado ({estado})")
    if entidad:
        return {
            "autoridad": nueva, "consta": True,
            "por_que": " ".join((
                entidad["ya_no"],
                "Lo dice el artículo 3, fracción V, de la Ley General de "
                "Transparencia. No confirmamos en qué ventanilla recibe "
                "estos reclamos." if propia else entidad["por_confirmar"])),
            "fuente": entidad["fuente"], "fuente_url": entidad["fuente_url"],
            "consultado_en": entidad["consultado_en"]}
    return {
        "autoridad": nueva, "consta": False,
        "por_que": "Depende de si tu estado ya cambió su ley. Si ya la "
                   "cambió, le toca a esta oficina. Si no, sigue a cargo el "
                   "instituto de transparencia del estado (transitorio "
                   "décimo noveno de la Ley General). Pregúntalo en la Unidad "
                   "de Transparencia."}


def _ruta(denuncia):
    pasos = [
        ("Búscalo", "Revisa el sitio oficial y la Plataforma Nacional de "
                    "Transparencia. Guarda captura y fecha."),
        ("Pídelo", "Presenta una solicitud de información y guarda el "
                   "folio. No tienes que decir para qué la quieres."),
        ("Reclama", "Si debía estar publicado y no está, denuncia. Si no "
                    "contestaron, lo negaron o llegó incompleto, presenta un "
                    "recurso de revisión."),
        ("Acude a un juez", "Si no te dan la razón, puedes pedir un amparo. "
                            "Tiene plazo: busca pronto a quien te asesore."),
    ]
    salida = [{"paso": i, "que": que, "como": como}
              for i, (que, como) in enumerate(pasos, 1)]
    salida[2]["aqui_vas"] = True
    if denuncia:
        salida[1]["como"] += (" Puedes hacerlo a la vez que la denuncia: son "
                              "trámites distintos.")
    return salida


def _plazo(que_paso, federal, solicitud, respuesta):
    """(último día estimado o None, explicación)."""
    if que_paso == "no_publican":
        return None, ("La denuncia se puede presentar en cualquier momento "
                      "(artículo 59).")
    base = ("La Ley General da 15 días, desde que te contestaron o desde que "
            "venció el plazo para contestarte (artículo 144). ")
    desde = respuesta
    if que_paso == "no_contestaron":
        # El plazo para contestar solo está verificado en lo federal.
        desde = federal and solicitud and sumar_habiles(
            solicitud, PLAZO_INFORMACION_FEDERAL)
        if desde and desde >= _hoy():
            return None, (
                "Todavía no vence el plazo para contestarte: termina el "
                f"{_fecha_larga(desde)} (fecha estimada). El recurso por "
                "falta de respuesta se presenta después.")
    if not desde:
        return None, base + ("Pregunta en la Unidad de Transparencia qué día "
                             "termina el tuyo y preséntalo cuanto antes.")
    limite = sumar_habiles(desde, PLAZO_RECURSO_FEDERAL)
    texto = (f"{base}Último día estimado, contando días hábiles: "
             f"{_fecha_larga(limite)}. ")
    return limite, texto + (
        "Ya pasó: pregunta si aún procede o presenta otra vez la solicitud."
        if limite < _hoy() else
        "No esperes a ese día y confírmalo en la Unidad de Transparencia.")


# Las herramientas las llama el asistente de la persona: aquí va su parte.
_BUSCA_TU = [
    "Búscala tú, si puedes abrir páginas: usa investigar_sitio_oficial y "
    "recorre las secciones que da, sus subpáginas y sus PDF. Revisa también la "
    "Plataforma Nacional de Transparencia.",
    "Si la encuentras, dásela a la persona con su enlace y fecha. Ya no hace "
    "falta denunciar.",
    "Si no está, repite reclamar_transparencia y di en «donde_busco» qué "
    "páginas abriste y qué día. No pongas las que no abrieron.",
    "Si no puedes abrir páginas, dale los enlaces a la persona y pregúntale "
    "dónde buscó.",
]
_ENTREGA = [
    "Enséñale el texto completo y pide su visto bueno. Pregúntale lo que falta "
    "entre [corchetes], de una en una. Su correo puede escribirlo al final.",
    "Dile con palabras sencillas quién lo revisa, dónde se presenta y hasta "
    "cuándo. Lo que no está confirmado, dilo así.",
    "No lo presentes ni llenes formularios por la persona: lo hace ella.",
]
_MEDIO = "[correo electrónico]"
_MOTIVOS = {
    "no_contestaron": "No recibí respuesta dentro del plazo.",
    "la_negaron": "Me negaron la información.",
    "incompleta": "La información llegó incompleta o no es la que pedí.",
}


def _redactar_denuncia(revisa, institucion, que, donde, debe, nombre):
    apoyo = (f"Es parte de lo que debe publicarse: {debe[1]} (artículo 65, "
             f"fracción {debe[0]}, de la Ley General de Transparencia)."
             if debe else None)
    return "\n\n".join(filter(None, (
        f"{revisa}\nAsunto: Denuncia por falta de publicación: {que}",
        f"Solicito su apoyo para que esta institución publique la "
        f"información que falta: {institucion}.",
        f"Qué falta: {que}.",
        f"Dónde la busqué: {donde}.",
        apoyo,
        "Publicarla le ahorra solicitudes a la institución y permite que "
        "cualquier persona la consulte.",
        "Pido:\n1. Que revisen si está publicada y completa.\n2. Que, si "
        "falta, le den un plazo para publicarla.\n3. Que me avisen lo que "
        "resuelvan.",
        "Me baso en los artículos 88 a 90 de la Ley General de Transparencia "
        "y Acceso a la Información Pública.",
        f"Medio para recibir notificaciones: {_MEDIO}",
        nombre)))


def _redactar_recurso(revisa, institucion, que, que_paso, detalle, folio,
                      solicitud, respuesta, nombre):
    def dia(fecha, falta):
        return _fecha_larga(fecha) if fecha else falta

    return "\n\n".join(filter(None, (
        f"{revisa}\nPor conducto de la Unidad de Transparencia: "
        f"{institucion}\nAsunto: Recurso de revisión por mi solicitud de "
        f"información {folio or '[folio]'}",
        "Presento un recurso de revisión para que se me entregue la "
        f"información que pedí: {que}.",
        f"Institución a la que la pedí: {institucion}\n"
        f"Folio: {folio or '[folio]'}\n"
        f"Fecha de la solicitud: {dia(solicitud, '[fecha]')}\n"
        "Fecha de la respuesta: " + (
            "no la hubo" if que_paso == "no_contestaron"
            else dia(respuesta, "[fecha]")),
        " ".join(filter(None, (f"Motivo: {_MOTIVOS[que_paso]}",
                               detalle and f"{detalle}."))),
        "Pido:\n1. Que se revise mi caso.\n2. Que se me entregue la "
        "información completa o, si una parte no puede darse, que me "
        "expliquen por qué y me den el resto.",
        "Me baso en los artículos 144 y 145 de la Ley General de "
        "Transparencia y Acceso a la Información Pública.",
        f"Medio para recibir notificaciones: {_MEDIO}",
        nombre or "[nombre]")))


def _una_linea(texto):
    return re.sub(r"\s+", " ", texto or "").strip(" .;") or None


class ReclamarMixin:
    def _a_quien_se_reclama(self, responsable_id, estado, municipio):
        """(ficha de la institución que responde, avisos)."""
        ficha = self._resolver_o_error(responsable_id, estado, municipio)
        avisos = []
        if not ficha:
            lugar = self.catalogo_nacional.ubicar(estado, municipio)
            if lugar["municipio"] and not lugar["contradice"]:
                ficha = self.resolver_responsable(lugar["municipio"]["id"])
            elif lugar["clave"] and not municipio:
                ficha = self.resolver_responsable(f"ent-{lugar['clave']}")
                avisos.append("Se dirige al gobierno del estado porque no "
                              "diste municipio ni otra institución.")
        if not ficha or ficha["id"] in _SIN_OFICINA or (
                ficha["nivel"] != "federal" and not ficha["clave_entidad"]):
            raise ErrorDominio(
                "Falta saber qué institución no publica o no contestó. Da su "
                "responsable_id, que devuelve buscar_responsable o "
                "identificar_competencia, o el municipio y el estado si es un "
                "ayuntamiento.")
        institucion, mas = self._quien_responde("informacion", ficha)
        return institucion, avisos + mas

    def reclamar_transparencia(self, que_paso, que_informacion,
                               responsable_id=None, estado=None,
                               municipio=None, donde_busco=None, detalle=None,
                               folio=None, fecha_solicitud=None,
                               fecha_respuesta=None, nombre_solicitante=None):
        """El reclamo que toca, a quién va, hasta cuándo y qué sigue."""
        _opcion(que_paso, "que_paso", QUE_PASO)
        que = _una_linea(_texto(que_informacion, "que_informacion", True))
        if not que:
            raise ErrorDominio("que_informacion es obligatorio.")
        donde, detalle, folio, nombre = (
            _una_linea(_texto(valor, campo)) for valor, campo in (
                (donde_busco, "donde_busco"), (detalle, "detalle"),
                (folio, "folio"), (nombre_solicitante, "nombre_solicitante")))
        solicitud = _fecha(fecha_solicitud, "fecha_solicitud")
        respuesta = _fecha(fecha_respuesta, "fecha_respuesta")
        if solicitud and respuesta and respuesta < solicitud:
            raise ErrorDominio("fecha_respuesta no puede ser anterior a "
                               "fecha_solicitud.")
        institucion, avisos = self._a_quien_se_reclama(
            responsable_id, estado, municipio)
        revisa = quien_revisa(institucion)
        denuncia = que_paso == "no_publican"
        comun = {"que_paso": que_paso, "institucion": institucion["nombre"],
                 "ruta": _ruta(denuncia)}
        malo = no_conviene(que, donde, detalle)
        if malo:
            return {**comun, "texto": None, "pregunta":
                    f"El texto trae {' y '.join(malo)}, y puede perjudicarte. "
                    "Quítalo y vuelve a intentarlo.",
                    "para_el_asistente": [
                        "Propón tú una versión con los hechos, sin esas "
                        "palabras, y pide su visto bueno."]}
        if denuncia and not donde:
            return {**comun, "texto": None, "pregunta":
                    "¿Dónde la buscaste y qué día? Primero revisa el sitio "
                    "oficial (investigar_sitio_oficial da las secciones) y la "
                    "Plataforma Nacional de Transparencia: si ya está "
                    "publicada, la tienes hoy mismo.",
                    "para_el_asistente": _BUSCA_TU}
        debe = obligacion(que) if denuncia else None
        if denuncia and not debe:
            avisos.append(
                "No reconozco esta información entre la que la ley obliga a "
                "publicar. Revísalo antes: si no es obligatoria, desechan la "
                "denuncia. En ese caso pídela con una solicitud "
                "(crear_borrador, tipo «informacion»).")
        # Sin certeza de quién revisa, se deja escrito para completarlo.
        titulo = (revisa["autoridad"] if revisa["consta"] else
                  "[autoridad que revisa la transparencia de esa institución]")
        federal = institucion["nivel"] == "federal"
        limite, plazo = _plazo(que_paso, federal, solicitud, respuesta)
        entidad = not federal and ENTIDADES.get(institucion["clave_entidad"])
        if entidad:
            avisos.append(entidad["plazos"])
        avisos += avisos_privacidad(que, donde, detalle)
        if denuncia:
            texto = _redactar_denuncia(
                titulo, institucion["nombre"], que, donde, debe, nombre)
            como = [
                {"que": "En línea, en el formulario de denuncias de la "
                        "Plataforma Nacional de Transparencia.",
                 "url": DENUNCIA_EN_LINEA},
                {"que": "Por escrito, en la Unidad de Transparencia de quien "
                        "revisa. Pide sello y fecha."}]
            tu_nombre = "Tu nombre es opcional."
            leyes = ["lgtaip-88", "lgtaip-90"]
        else:
            texto = _redactar_recurso(
                titulo, institucion["nombre"], que, que_paso, detalle, folio,
                solicitud, respuesta, nombre)
            como = [
                {"que": "En la misma Unidad de Transparencia a la que se lo "
                        "pediste. Está obligada a mandarlo a quien revisa a "
                        "más tardar al día siguiente. Pide sello y fecha."},
                {"que": "En línea, en la Plataforma Nacional de "
                        "Transparencia, si ahí hiciste la solicitud.",
                 "url": PLATAFORMA}]
            tu_nombre = ("El recurso pide un nombre, pero no te lo pueden "
                         "regresar por el nombre que des (artículo 147).")
            leyes = ["lgtaip-144", "lgtaip-145"]
        if not federal:
            leyes.append("lgtaip-3-iv")
        despues = [
            "Guarda el folio, la fecha y una copia de todo.",
            "Si no te dan la razón, puedes acudir a un juez especializado con "
            "un amparo. Busca pronto a quien te asesore, porque hay plazo."]
        leyes.append("lgtaip-161")
        if not (denuncia or federal):
            despues.append(
                "Si es información sobre dinero federal, también puedes "
                "inconformarte ante la autoridad federal, dentro de 15 días.")
            leyes.append("lgtaip-162")
        return {
            **comun,
            "tipo": "denuncia" if denuncia else "recurso",
            "para_el_asistente": _ENTREGA + ([
                "Ofrécele también pedir la información: crear_borrador con "
                "tipo «informacion». Son trámites distintos."]
                if denuncia else []),
            "texto": texto,
            "quien_revisa": revisa,
            "donde_presentarlo": como,
            "plazo": plazo,
            "limite_estimado": limite and limite.isoformat(),
            "tu_nombre": tu_nombre,
            "que_adjuntar": [
                "Captura de la página donde debería estar, con fecha."
            ] if denuncia else [
                "Tu solicitud, con su folio.",
                *([] if que_paso == "no_contestaron" else
                  ["La respuesta que te dieron."])],
            "avisos": avisos,
            "deber_ser": deber_ser_transparencia_resumen(
                institucion.get("clave_entidad")),
            "despues": despues,
            "por_que_estas_leyes": [ley(x) for x in leyes],
            "aviso_leyes": AVISO_LEYES,
            "no_es": "No es una denuncia penal ni sirve para pedir que "
                     "arreglen algo. Nada se envía solo: lo presentas tú."}
