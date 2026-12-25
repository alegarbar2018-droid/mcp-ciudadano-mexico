"""Lo que la autoridad ya publicó y ayuda a quien pide algo.

Un compromiso suyo, citado con respeto, convierte la petición en una
oportunidad de cumplirlo. Y si se trata de una obra o un programa social, la
gente puede organizarse para vigilarlo: es la contraloría social.

Todo se ofrece aparte. La carta no cambia si la persona no lo agrega.
"""

from . import senales
from .catalogo import leer_json
from .escritos import FUNDAMENTOS, explicar_leyes

DOCUMENTOS = leer_json("documentos_publicos.json")["documentos"]
# Quién revisa la transparencia en los estados donde ya consta.
ENTIDADES = leer_json("reclamos.json")["entidades"]
TIPOS_DE_DOCUMENTO = ("compromiso", "debe_publicar", "formato_vigilancia",
                      "guia_denuncia", "reglas_vigilancia")
# Hablan de obras de particulares, no del gobierno.
_DE_VECINOS = {"ruido", "licencias_locales"}


def aviso_del_estado(ficha):
    """Lo que cambió en ese estado para quien pide información, o None."""
    entidad = ENTIDADES.get((ficha or {}).get("clave_entidad"))
    if not entidad or ficha["nivel"] == "federal":
        return None
    return " ".join(entidad[c] for c in ("ya_no", "solicitudes", "plazos"))


def _documento(tipo, e):
    """El de esa oficina; si no consta cuál es, el del municipio."""
    rid = e.responsable_id or e.municipio_id or ""
    d = next((d for d in DOCUMENTOS if d["tipo"] == tipo
              and (rid == d["de"] or rid.startswith(f"{d['de']}-"))
              and rid not in d.get("excepto", ())
              and e.tema in d.get("temas", (e.tema,))), None)
    return d and {k: v for k, v in d.items()
                  if k not in ("id", "tipo", "de", "excepto", "temas",
                                "nota_interna")}


def _compromiso(e):
    """Solo al invitar a resolver: en un delito o al insistir sonaría a burla.
    """
    if not (e.amable and e.problema) or e.gestion or not e.responsable_id:
        return None
    return _documento("compromiso", e)


def _contraloria_social(e):
    """Cómo vigilar una obra o un programa entre vecinos, o None."""
    if e.informacion:
        return None
    programa = e.tema == "programas_sociales"
    if not programa and (e.tema in _DE_VECINOS
                         or not senales.habla_de_obra(e.hechos)):
        return None
    esto, ley = (("este programa", "lgds-69") if programa
                 else ("esta obra", "lcf-33"))
    formato = _documento("formato_vigilancia", e)
    reglas = _documento("reglas_vigilancia", e)
    return {
        "que_es": "Personas beneficiadas se organizan en un comité para "
                  f"revisar que {esto} cumpla y que el dinero se use bien.",
        "que_hacer": [
            f"Pregunta en la contraloría de la institución si {esto} ya "
            "tiene comité y cómo integrarte.",
            "Pide por transparencia de qué fondo sale el dinero, cuánto "
            "cuesta, qué se prometió y las fechas.",
            "Anoten lo que vean, con fecha y fotos, y entreguen sus quejas "
            "por escrito con acuse."],
        "para_agregar_a_la_carta": f"Que me digan si {esto} tiene comité de "
                                   "contraloría social y cómo integrarme",
        "leyes": explicar_leyes([f for f in FUNDAMENTOS if f["id"] == ley]),
        **({"reglas": reglas} if reglas else {}),
        **({"formato": formato} if formato else {})}


def _como_sigue_la_denuncia(e):
    """Qué pasa después de denunciar a alguien del gobierno, o None."""
    if e.tema != "corrupcion" or e.recurso or e.informacion:
        return None
    guia = _documento("guia_denuncia", e)
    return {
        "que_saber": [
            "Puedes denunciar sin dar tu nombre. Incluye datos que permitan "
            "investigar: qué pasó, cuándo, dónde y en qué oficina.",
            "Si no das cómo localizarte, no te podrán avisar qué "
            "decidieron. Pide el folio al entregarla.",
            "Si te avisan que la falta no es grave o que no abrirán el "
            "procedimiento, tienes 5 días hábiles desde ese aviso para "
            "presentar un recurso de inconformidad ante quien investigó."],
        "ley": "Ley General de Responsabilidades Administrativas, artículos "
               "91, 93, 102 y 103",
        "fuente_url": "https://www.diputados.gob.mx/LeyesBiblio/pdf/LGRA.pdf",
        **({"guia": guia} if guia else {})}


def lo_que_ya_publico(e):
    """Lo que acompaña a la carta. En delitos y asuntos delicados, solo cómo
    sigue la denuncia.
    """
    denuncia = _como_sigue_la_denuncia(e)
    if denuncia:
        return {"como_sigue_tu_denuncia": denuncia}
    if e.recurso or e.sobrio or e.riesgo or e.datos_propios or e.directorio:
        return {}
    vigilar = _contraloria_social(e)
    pregunta = e.informacion and senales.pregunta_por_programas(
        f"{e.hechos} {e.que_pide or ''}")
    salida = {
        "compromiso_publico": _compromiso(e),
        "contraloria_social": vigilar,
        "debe_estar_publicado": _documento("debe_publicar", e)
        if vigilar or pregunta else None}
    return {clave: valor for clave, valor in salida.items() if valor}
