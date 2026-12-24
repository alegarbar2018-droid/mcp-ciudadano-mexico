"""Cuando no se sabe quién atiende o cuál es su correo.

Primero se investiga: el servidor no navega, así que da al asistente dónde
buscar y qué cuenta como prueba. Solo si no queda claro se arma la solicitud
para la Unidad de Transparencia: el directorio de cada institución es público
por ley. Nada de esto menciona el problema de la persona ni detiene su carta,
que se puede entregar dirigida al cargo.
"""

import re

from .casos import _CANALES_TRANSPARENCIA, _GENERICOS, _texto
from .catalogo import estado_correo, leer_json, sin_vacios
from .destinatarios import USOS_CORREO
from .errores import ErrorDominio
from .escritos import ABUSOS, AVISO_BUSCA_ANTES
from .representacion import es_representante
from .territorio import ESTADOS, norm

PERIODICOS = leer_json("periodicos_oficiales.json")["periodicos"]
_SIN_OFICINA = {"estado-mexicano", *_GENERICOS, *_CANALES_TRANSPARENCIA}
_COMO_PEDIRLO = "Investígalo con solicitar_directorio y ese id."
_SI_FALTA = ("Si a una de estas fichas le falta el nombre o el correo, "
             "solicitar_directorio con su id dice cómo investigarlo y, si no "
             "aparece, prepara la solicitud de transparencia.")
_CONSULTA_PUBLICA = "https://consultapublicamx.plataformadetransparencia.org.mx"
_CORREGIR = ("https://github.com/alegarbar2018-droid/mcp-ciudadano-mexico/"
             "issues/new?template=corregir-dato.yml")
_REGLAS = {
    "es_concluyente_si": [
        "Abriste la página y es de la propia institución o de su gobierno.",
        "Dice el puesto junto al nombre o al correo.",
        "Es de la administración actual: trae fecha reciente o nada la "
        "contradice."],
    "no_basta": [
        "El resumen del buscador, sin abrir la página.",
        "Solo redes sociales, prensa o directorios privados: sirven de pista.",
        "Un correo deducido del nombre o del dominio, o uno personal.",
        "Una página de una administración anterior."],
    "cuidado": "Busca solo el cargo y sus datos oficiales, nada de la vida "
               "privada. No escribas en el buscador lo que contó la persona.",
    "en_los_pdf": "Abre los PDF de la institución; casi nadie los consulta. "
                  "Busca directorio, organigrama, reglamento, gaceta con "
                  "nombramientos, programa de obra, código o decálogo de "
                  "ética y formatos. Anota la página que lo dice. Si es una "
                  "imagen, míralo. No cites uno que no abriste.",
    "hasta_donde": "Recorre el sitio oficial completo, no solo la portada: "
                   "investigar_sitio_oficial, con el mismo id, da la lista "
                   "de secciones. Para cuando ya no salgan páginas nuevas "
                   "que toquen al cargo. Si un sitio no te deja entrar, no "
                   "lo evadas: dale el enlace a la persona.",
    "si_lo_encuentras": "Dale a la persona nombre, puesto, correo, enlace y "
                        "fecha, y dile que lo encontraste tú, no el "
                        "catálogo. Con su visto bueno, dirige ahí su carta. "
                        f"Para sumarlo al catálogo: {_CORREGIR}",
    "si_no_es_concluyente": "Repite solicitar_directorio y di en "
                            "«busqueda_previa» dónde buscaste y qué faltó: "
                            "así se redacta la solicitud de transparencia.",
    "si_no_puedes_navegar": "Dale los enlaces a la persona. Si no lo "
                            "encuentra, sigue con la solicitud.",
}
_MIENTRAS = ("No detengas tu carta: entrégala en la oficialía de partes, "
             "dirigida al cargo, aunque todavía no sepas el nombre.")


def _que_falta(ficha):
    """Lo que no consta de quien atiende: «nombre», «correo» o ambos."""
    contacto = ficha.get("contacto") or {}
    sirve = "arreglar" in USOS_CORREO.get(
        contacto.get("email_uso"), ((), ""))[0]
    return [dato for dato, consta in (
        ("nombre", ficha.get("titular")),
        ("correo", contacto.get("email") and sirve)) if not consta]


def _puesto(ficha, cargo):
    """El puesto o área por el que se pregunta, sin partir la lista."""
    cargo = re.sub(r"[\s;]+", " ", cargo or "").strip(" .")
    if cargo:
        return cargo
    if es_representante(ficha["id"]) or "-area-" in ficha["id"]:
        return ficha["nombre"]
    if ficha["id"].startswith("mun-"):
        return ("Titular de la alcaldía" if ficha["id"][4:6] == "09"
                else "Presidencia municipal")
    rol = ficha.get("rol") or ""
    # «Presidente … durante diciembre 2026» dice quién era, no el puesto.
    return rol if rol and not re.search(r"\d", rol) else (
        "Titular de la institución")


def _que_pide(puesto):
    return [
        "Nombre completo, cargo y fecha de alta de quien hoy ocupa este "
        f"puesto o dirige esta área: {puesto}",
        "Su teléfono, domicilio para recibir correspondencia y correo "
        "electrónico, todos oficiales",
        "Si el puesto está vacante o tiene otro nombre, los mismos datos de "
        "quien atiende hoy esos asuntos",
        "La dirección de internet del directorio completo y la fecha en que "
        "se actualizó"]


def _pasos(puesto, institucion, electo):
    primeros = [
        f"Entra al sitio de {institucion} y busca la lista de integrantes "
        "de la legislatura actual, por distrito o por estado.",
        f"Confirma quién ocupa hoy el cargo: {puesto}. Puede haber licencia "
        "o suplencia. El instituto electoral dice quién ganó, no quién está "
        "hoy."] if electo else [
        f"Confirma qué área lo atiende ({institucion}): organigrama, "
        "reglamento interior o manual de organización. El nombre del área "
        "cambia en cada lugar.",
        f"Busca quién está a cargo hoy: {puesto}. Directorio, sección de "
        "transparencia o nombramiento en el periódico oficial."]
    return [
        *primeros,
        "Busca su correo oficial. Si no hay, sirve el del área, el de "
        "atención ciudadana o el de oficialía de partes.",
        "Abre cada página antes de dar el dato y anota enlace y fecha."]


def _busquedas(puesto, institucion, estado, electo):
    """Listas para copiar; solo nombran la oficina, el cargo y el estado."""
    # Hay municipios con el mismo nombre en varios estados.
    donde = institucion if not estado or norm(estado) in norm(
        institucion) else f"{institucion} {estado}"
    return [f"{donde} {puesto} directorio correo site:gob.mx",
            f"{donde} {puesto} legislatura actual" if electo
            else f"{donde} {puesto} titular actual",
            f"{donde} directorio de integrantes filetype:pdf" if electo
            else f"{donde} organigrama reglamento directorio filetype:pdf"]


class DirectorioMixin:
    def _datos_por_pedir(self, *ids, tema=None):
        """Qué no consta de esas oficinas y cómo pedirlo, o None."""
        if tema in ABUSOS:
            return None
        faltan = {}
        for ficha in filter(None, map(self.resolver_responsable, ids)):
            falta = _que_falta(ficha)
            if falta and ficha["id"] not in _SIN_OFICINA:
                faltan[ficha["id"]] = " y ".join(falta)
        return {"no_consta": faltan,
                "como": _COMO_PEDIRLO} if faltan else None

    def _aviso_si_falta(self, ids):
        """La nota de una lista de resultados, si a alguno le falta algo."""
        fichas = (self.resolver_responsable(i) for i in ids
                  if i not in _SIN_OFICINA)
        return {"datos_por_pedir": _SI_FALTA} if any(
            f and _que_falta(f) for f in fichas) else {}

    def _donde_buscar(self, institucion):
        """Páginas oficiales donde puede estar el dato ya publicado."""
        sitio = (institucion["contacto"] or {}).get("sitio")
        paginas = [{"que": "Su sitio oficial: busca «directorio» o "
                           "«transparencia».", "url": sitio}] if sitio else []
        paginas.append({"que": "Consulta pública de la Plataforma Nacional "
                               "de Transparencia: elige la institución y la "
                               "obligación «Directorio».",
                        "url": _CONSULTA_PUBLICA})
        clave = institucion["clave_entidad"]
        if clave and institucion["nivel"] != "federal":
            periodico = PERIODICOS[clave]
            paginas.append({"que": "Periódico oficial del estado: ahí salen "
                                   "reglamentos y muchos nombramientos.",
                            "url": periodico["url"]})
            if "otra" in periodico:
                paginas.append({"que": "Otra dirección del mismo periódico, "
                                       "por si la primera no abre.",
                                "url": periodico["otra"]})
        return paginas

    def _investigar(self, ficha, puesto, institucion):
        """Qué buscar, dónde y cuándo dar el dato por bueno."""
        contacto = ficha.get("contacto") or {}
        correo, estado = contacto.get("email"), estado_correo(contacto)
        electo = es_representante(ficha["id"])
        return {
            "texto": None,
            "investigar_primero": {
                "puesto": puesto, "institucion": institucion["nombre"],
                "falta": _que_falta(ficha),
                **({"correo_por_comprobar": sin_vacios({
                    "correo": correo,
                    "fuente_url": contacto.get("email_fuente_url")
                    or ficha.get("fuente_url")})}
                   if correo and estado != "verificado" else {}),
                "pasos": _pasos(puesto, institucion["nombre"], electo),
                "donde_buscar": self._donde_buscar(institucion),
                "busquedas": _busquedas(
                    puesto, institucion["nombre"],
                    ESTADOS.get(institucion["clave_entidad"]), electo),
                **_REGLAS},
            "tu_carta": _MIENTRAS}

    def solicitar_directorio(self, responsable_id=None, cargo=None,
                             estado=None, municipio=None,
                             nombre_solicitante=None, busqueda_previa=None):
        """Cómo investigar quién atiende; si no aparece, la solicitud."""
        ficha = self._resolver_o_error(responsable_id, estado, municipio)
        if not ficha:
            lugar = self.catalogo_nacional.ubicar(estado, municipio)
            if lugar["municipio"] and not lugar["contradice"]:
                ficha = self.resolver_responsable(lugar["municipio"]["id"])
        if not ficha or ficha["id"] in _SIN_OFICINA:
            raise ErrorDominio(
                "Falta saber a qué institución se le pide. Da su "
                "responsable_id, que devuelve buscar_responsable o "
                "identificar_competencia, o el municipio y el estado si es "
                "un ayuntamiento.")
        puesto = _puesto(ficha, _texto(cargo, "cargo"))
        # Una diputación o un área la contesta su congreso o ayuntamiento.
        institucion, _ = self._quien_responde("informacion", ficha)
        previa = _texto(busqueda_previa, "busqueda_previa")
        if not previa:
            return self._investigar(ficha, puesto, institucion)
        pedido = _que_pide(puesto)
        borrador = self.crear_borrador(
            "informacion", f"Directorio oficial: {puesto}",
            responsable_id=institucion["id"], delicado=False,
            nombre_solicitante=nombre_solicitante,
            asunto=f"Solicitud de información pública, directorio: {puesto}",
            que_pide=";\n".join(pedido),
            ubicacion=institucion["territorio"]
            if institucion["nivel"] == "municipal" else None)
        borrador["avisos"].remove(AVISO_BUSCA_ANTES)
        if not cargo and not _que_falta(ficha):
            borrador["avisos"].insert(0, (
                f"El catálogo ya tiene nombre y correo de {ficha['nombre']}: "
                "revisa ahí su fuente y su fecha. Pídelo solo si cambió."))
        return {**borrador, "que_pide": "; ".join(pedido),
                "busqueda_previa": previa,
                "mientras_contestan": {
                    "tu_carta": _MIENTRAS,
                    "donde_buscar": self._donde_buscar(institucion)}}
