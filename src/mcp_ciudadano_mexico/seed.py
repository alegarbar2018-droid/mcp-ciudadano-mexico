"""Datos semilla honestos: instituciones y competencias, sin titulares inventados.

Solo se incluyen canales institucionales públicos ampliamente conocidos
(sitios oficiales) o se marca el contacto directo como pendiente de
verificación. Nunca datos personales privados.
"""

from .territorio import ESTADOS, norm


def _nodo(id_, nombre, nivel, poder, temas, sitio=None, estado=None,
          competencia=""):
    return {
        "id": id_,
        "nombre": nombre,
        "nivel": nivel,            # federal | estatal | municipal
        "poder": poder,            # ejecutivo | legislativo | judicial | autonomo
        "temas": temas,
        "estado": estado,
        "titular": None,           # pendiente de verificación; no inventar
        "canal_oficial": sitio,    # sitio institucional público o None
        "contacto_directo": "pendiente_verificacion",
        "competencia": competencia,
        "fuente": "catálogo semilla del MVP; verificar titular y contacto "
                  "directo en el sitio oficial antes de enviar",
    }


FEDERALES = [
    _nodo("fed-presidencia", "Presidencia de la República", "federal",
          "ejecutivo", ["gobierno", "peticion_general"],
          "https://www.gob.mx/presidencia",
          competencia="Titular del Poder Ejecutivo federal; peticiones "
                      "generales y coordinación de la administración pública."),
    _nodo("fed-segob", "Secretaría de Gobernación", "federal", "ejecutivo",
          ["gobernabilidad", "derechos_humanos", "proteccion_civil"],
          "https://www.gob.mx/segob",
          competencia="Política interior, derechos humanos y protección civil."),
    _nodo("fed-shcp", "Secretaría de Hacienda y Crédito Público", "federal",
          "ejecutivo", ["hacienda", "presupuesto", "impuestos"],
          "https://www.gob.mx/shcp",
          competencia="Finanzas públicas, presupuesto e ingresos federales."),
    _nodo("fed-salud", "Secretaría de Salud", "federal", "ejecutivo",
          ["salud", "hospitales", "medicamentos"],
          "https://www.gob.mx/salud",
          competencia="Política nacional de salud."),
    _nodo("fed-imss", "Instituto Mexicano del Seguro Social", "federal",
          "ejecutivo", ["salud", "seguridad_social", "pensiones"],
          "https://www.imss.gob.mx",
          competencia="Seguridad social y servicios de salud a derechohabientes."),
    _nodo("fed-sep", "Secretaría de Educación Pública", "federal", "ejecutivo",
          ["educacion", "escuelas"],
          "https://www.gob.mx/sep",
          competencia="Política educativa nacional."),
    _nodo("fed-sict", "Secretaría de Infraestructura, Comunicaciones y Transportes",
          "federal", "ejecutivo",
          ["carreteras_federales", "transporte", "comunicaciones"],
          "https://www.gob.mx/sict",
          competencia="Infraestructura y transporte de competencia federal."),
    _nodo("fed-conagua", "Comisión Nacional del Agua", "federal", "ejecutivo",
          ["agua", "rios", "presas"],
          "https://www.gob.mx/conagua",
          competencia="Aguas nacionales, ríos, presas y concesiones."),
    _nodo("fed-semarnat", "Secretaría de Medio Ambiente y Recursos Naturales",
          "federal", "ejecutivo", ["medio_ambiente", "contaminacion"],
          "https://www.gob.mx/semarnat",
          competencia="Política ambiental federal."),
    _nodo("fed-sspc", "Secretaría de Seguridad y Protección Ciudadana",
          "federal", "ejecutivo", ["seguridad_federal", "proteccion_civil"],
          "https://www.gob.mx/sspc",
          competencia="Seguridad pública federal."),
    _nodo("fed-sener", "Secretaría de Energía", "federal", "ejecutivo",
          ["energia", "electricidad", "combustibles"],
          "https://www.gob.mx/sener",
          competencia="Política energética nacional."),
    _nodo("fed-cfe", "Comisión Federal de Electricidad", "federal", "ejecutivo",
          ["electricidad", "apagones"],
          "https://www.cfe.mx",
          competencia="Servicio público de energía eléctrica."),
    _nodo("fed-diputados", "Cámara de Diputados", "federal", "legislativo",
          ["leyes", "presupuesto", "representacion"],
          "https://www.diputados.gob.mx",
          competencia="Legislación federal y aprobación del presupuesto."),
    _nodo("fed-senado", "Senado de la República", "federal", "legislativo",
          ["leyes", "representacion", "politica_exterior"],
          "https://www.senado.gob.mx",
          competencia="Legislación federal y representación de las entidades."),
    _nodo("fed-scjn", "Suprema Corte de Justicia de la Nación", "federal",
          "judicial", ["justicia_federal", "constitucional"],
          "https://www.scjn.gob.mx",
          competencia="Máximo tribunal constitucional; no es ventanilla de "
                      "servicios municipales o estatales."),
    _nodo("fed-ine", "Instituto Nacional Electoral", "federal", "autonomo",
          ["elecciones", "credencial_votar", "partidos"],
          "https://www.ine.mx",
          competencia="Organización de elecciones federales y credencial para votar."),
    _nodo("fed-cndh", "Comisión Nacional de los Derechos Humanos", "federal",
          "autonomo", ["derechos_humanos", "quejas"],
          "https://www.cndh.org.mx",
          competencia="Protección y defensa de derechos humanos frente a "
                      "autoridades federales."),
    _nodo("fed-banxico", "Banco de México", "federal", "autonomo",
          ["moneda", "inflacion", "sistema_financiero"],
          "https://www.banxico.org.mx",
          competencia="Política monetaria y estabilidad de precios."),
    _nodo("fed-transparencia", "Plataforma Nacional de Transparencia",
          "federal", "autonomo", ["transparencia", "informacion_publica"],
          "https://www.plataformadetransparencia.org.mx",
          competencia="Solicitudes de información pública a sujetos obligados."),
]


def nodos_semilla():
    nodos = list(FEDERALES)
    for entidad in sorted(ESTADOS.values(), key=norm):
        slug = norm(entidad).replace(" ", "-")
        nodos.append(_nodo(
            f"est-{slug}-ejecutivo", f"Gobierno de {entidad}", "estatal",
            "ejecutivo",
            ["salud_estatal", "educacion_estatal", "seguridad_estatal",
             "transporte_estatal", "agua_estatal"],
            None, estado=entidad,
            competencia="Administración pública estatal; verificar "
                        "dependencia y titular en el sitio oficial del estado."))
        nodos.append(_nodo(
            f"est-{slug}-congreso", f"Congreso de {entidad}", "estatal",
            "legislativo", ["leyes_estatales", "representacion"],
            None, estado=entidad,
            competencia="Legislación estatal y representación local."))
        nodos.append(_nodo(
            f"est-{slug}-judicial", f"Poder Judicial de {entidad}", "estatal",
            "judicial", ["justicia_estatal"], None, estado=entidad,
            competencia="Impartición de justicia en la entidad."))
    nodos.append(_nodo(
        "mun-ayuntamiento-generico",
        "Ayuntamiento / alcaldía del municipio (genérico)", "municipal",
        "ejecutivo",
        ["alumbrado", "baches", "basura", "agua_municipal", "drenaje",
         "parques", "mercados", "transito_local", "licencias_locales"],
        None,
        competencia="Servicios públicos municipales: alumbrado, calles "
                    "locales, recolección, parques y mercados. Identificar "
                    "el ayuntamiento concreto según municipio y verificar "
                    "su canal oficial."))
    nodos.append(_nodo(
        "mun-cabildo-generico", "Cabildo municipal (genérico)", "municipal",
        "legislativo", ["reglamentos_locales", "representacion"],
        None,
        competencia="Reglamentos municipales y decisiones del cabildo."))
    return nodos
