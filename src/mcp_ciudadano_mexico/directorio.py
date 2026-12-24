"""Cuando no se sabe quién atiende o cuál es su correo, se pide por escrito.

El directorio de cada institución es público por ley: nombre, cargo, teléfono,
domicilio y correo oficiales. Aquí se arma esa solicitud para la Unidad de
Transparencia. No recibe ni menciona el problema de la persona, y no detiene
su carta: esta se puede entregar dirigida al cargo.
"""

import re

from .casos import _CANALES_TRANSPARENCIA, _GENERICOS, _texto
from .catalogo import leer_json
from .destinatarios import USOS_CORREO
from .errores import ErrorDominio
from .escritos import ABUSOS
from .representacion import es_representante

PERIODICOS = leer_json("periodicos_oficiales.json")["periodicos"]
_SIN_OFICINA = {"estado-mexicano", *_GENERICOS, *_CANALES_TRANSPARENCIA}
_COMO_PEDIRLO = "Ofrece pedirlo con solicitar_directorio y ese id."
_SI_FALTA = ("Si a una de estas fichas le falta el nombre o el correo, "
             "solicitar_directorio con su id prepara la solicitud de "
             "transparencia para pedirlo.")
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

    def solicitar_directorio(self, responsable_id=None, cargo=None,
                             estado=None, municipio=None,
                             nombre_solicitante=None):
        """La solicitud de transparencia para saber quién atiende y dónde."""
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
        pedido = _que_pide(puesto)
        borrador = self.crear_borrador(
            "informacion", f"Directorio oficial: {puesto}",
            responsable_id=institucion["id"], delicado=False,
            nombre_solicitante=nombre_solicitante,
            asunto=f"Solicitud de información pública, directorio: {puesto}",
            que_pide=";\n".join(pedido),
            ubicacion=institucion["territorio"]
            if institucion["nivel"] == "municipal" else None)
        if not cargo and not _que_falta(ficha):
            borrador["avisos"].insert(0, (
                f"El catálogo ya tiene nombre y correo de {ficha['nombre']}: "
                "revisa ahí su fuente y su fecha. Pídelo solo si cambió."))
        return {**borrador, "que_pide": "; ".join(pedido),
                "mientras_contestan": {
                    "tu_carta": _MIENTRAS,
                    "donde_buscar": self._donde_buscar(institucion)}}
