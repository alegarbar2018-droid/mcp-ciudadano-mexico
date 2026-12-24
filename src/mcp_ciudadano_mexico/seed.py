"""Datos semilla honestos: instituciones y competencias, sin titulares inventados.

Solo se incluyen canales institucionales públicos ampliamente conocidos
(sitios oficiales) o se marca el contacto directo como pendiente de
verificación. Nunca datos personales privados.
"""

ENTIDADES = [
    "Aguascalientes", "Baja California", "Baja California Sur", "Campeche",
    "Chiapas", "Chihuahua", "Ciudad de México", "Coahuila", "Colima",
    "Durango", "Estado de México", "Guanajuato", "Guerrero", "Hidalgo",
    "Jalisco", "Michoacán", "Morelos", "Nayarit", "Nuevo León", "Oaxaca",
    "Puebla", "Querétaro", "Quintana Roo", "San Luis Potosí", "Sinaloa",
    "Sonora", "Tabasco", "Tamaulipas", "Tlaxcala", "Veracruz", "Yucatán",
    "Zacatecas",
]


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
    for entidad in ENTIDADES:
        slug = (entidad.lower()
                .replace("á", "a").replace("é", "e").replace("í", "i")
                .replace("ó", "o").replace("ú", "u").replace("ñ", "n")
                .replace(" ", "-"))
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


# Reglas de competencia: palabras clave -> (nivel, tema, nodo sugerido, fundamento)
REGLAS = [
    (["alumbrado", "luminaria", "farola"], "municipal", "alumbrado",
     "mun-ayuntamiento-generico",
     "El alumbrado público local es un servicio municipal."),
    (["bache", "calle", "pavimento", "banqueta"], "municipal", "baches",
     "mun-ayuntamiento-generico",
     "Las calles locales y su mantenimiento corresponden al municipio; "
     "si es carretera federal, corresponde a la SICT."),
    (["basura", "recoleccion", "residuos"], "municipal", "basura",
     "mun-ayuntamiento-generico",
     "La recolección de residuos sólidos urbanos es municipal."),
    (["fuga de agua", "drenaje", "alcantarillado"], "municipal",
     "agua_municipal", "mun-ayuntamiento-generico",
     "Agua potable y drenaje local suelen ser municipales o del organismo "
     "operador local; ríos y presas son federales (CONAGUA)."),
    (["rio", "presa", "concesion de agua"], "federal", "agua", "fed-conagua",
     "Las aguas nacionales son competencia federal (CONAGUA)."),
    (["carretera federal", "autopista federal"], "federal",
     "carreteras_federales", "fed-sict",
     "Las carreteras federales corresponden a la SICT."),
    (["apagon", "electricidad", "luz electrica", "cfe"], "federal",
     "electricidad", "fed-cfe",
     "El suministro eléctrico público lo opera la CFE."),
    (["hospital", "medicamento", "clinica", "salud"], "federal", "salud",
     "fed-salud",
     "Salud tiene competencias compartidas: política nacional federal, "
     "operación estatal y seguridad social (IMSS/ISSSTE). Verificar el "
     "establecimiento concreto."),
    (["escuela", "educacion", "maestro"], "federal", "educacion", "fed-sep",
     "Educación tiene competencias compartidas federal/estatal; verificar "
     "el plantel y su sostenimiento."),
    (["credencial para votar", "eleccion", "casilla", "partido politico"],
     "federal", "elecciones", "fed-ine",
     "Las elecciones federales y la credencial para votar son del INE."),
    (["derechos humanos", "abuso de autoridad", "detencion arbitraria"],
     "federal", "derechos_humanos", "fed-cndh",
     "Quejas por violaciones de derechos humanos de autoridades federales: "
     "CNDH; si la autoridad es estatal/municipal, la comisión estatal."),
    (["informacion publica", "transparencia", "documentos de la dependencia"],
     "federal", "transparencia", "fed-transparencia",
     "El acceso a información pública se ejerce ante el sujeto obligado, "
     "también vía Plataforma Nacional de Transparencia."),
    (["ley federal", "reforma legal", "iniciativa de ley"], "federal",
     "leyes", "fed-diputados",
     "Las leyes federales las aprueba el Congreso de la Unión."),
    (["contaminacion", "medio ambiente", "tala"], "federal",
     "medio_ambiente", "fed-semarnat",
     "La política ambiental federal es de SEMARNAT; hay competencias "
     "estatales y municipales según la fuente de contaminación."),
    (["parque", "mercado municipal", "licencia de funcionamiento"],
     "municipal", "parques", "mun-ayuntamiento-generico",
     "Parques, mercados y licencias locales son municipales."),
    (["seguridad", "robo", "policia"], "municipal", "seguridad_local",
     "mun-ayuntamiento-generico",
     "La policía preventiva local es municipal/estatal; delitos federales "
     "y seguridad nacional son federales. En emergencia, 911."),
]
