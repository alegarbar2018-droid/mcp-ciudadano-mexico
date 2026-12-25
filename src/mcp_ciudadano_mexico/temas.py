"""Los temas que el servidor reconoce, uno por registro.

Cada tema dice quién suele atenderlo, qué datos hacen falta, qué hacer hoy y
con qué palabras lo describe la gente. No hay nombres de personas ni correos:
eso vive en el catálogo, con fuente y fecha.

`claves` agrupa frases por peso. Como referencia: 9 o más, la frase basta para
reconocer el tema; 6 a 8, orienta; 5 o menos, es ambigua y da confianza baja.
La comparación es por palabras completas, sin acentos ni plurales, y permite
hasta dos palabras en medio (ver competencia.py). Un * final acepta cualquier
terminación: "extorsion*" reconoce "extorsionando".
"""

TEMAS = {
    "agua_municipal": {
        "nivel": "municipal",
        "rol": "Organismo operador o área de agua potable del municipio",
        "institucion": "Organismo operador local o ayuntamiento",
        "coadyuvante": "Gobierno estatal / comisión estatal del agua",
        "control": "Contraloría del municipio o del organismo operador",
        "fundamento": (
            "El agua potable y el drenaje locales suelen ser servicio "
            "municipal, directo o por un organismo operador. En algunos "
            "estados y en la Ciudad de México los presta un organismo del "
            "gobierno local. Ríos y presas son federales."),
        "datos_faltan": [
            "calle y colonia", "desde cuándo",
            "si hay fuga activa o falta total", "folio previo si existe",
        ],
        "siguiente_paso": (
            "Reporta hoy al organismo o área de agua y pide folio. Si es una "
            "fuga activa, usa su teléfono de emergencias."),
        "competencias": [
            "suministro de agua potable domiciliario",
            "reparación de fugas en red local", "pipas y tandeo",
            "tomas domiciliarias y medidores",
            "cobro del servicio local de agua",
        ],
        "claves": {
            10: [
                "fuga de agua", "no cae agua", "no llega el agua",
                "recibo del agua", "m3 de agua", "no sale agua",
                "sin gota de agua", "llave no echa", "no tenemos agua",
                "no tengo agua", "cortaron agua",
            ],
            9: [
                "no ay agua",
                "no hay agua", "tuberia rota", "no hubo agua", "falta de agua",
                "agua sale sucia", "agua sale café", "días sin agua",
                "se fue el agua", "llega* el agua", "quedamos sin agua", "CEA",
                "CESPT", "JAPAM", "gota en la llave",
            ],
            8: [
                "sin agua", "agua sucia", "agua turbia", "tandeo",
                "recibo de agua", "cobro de agua", "pipa de agua",
                "llave gota", "agua huele", "agua amarilla", "tinaco",
                "cisterna", "garrafón",
            ],
            7: ["toma de agua", "agua potable"],
            6: [
                "corte de agua", "presión baja de agua", "llave sin agua",
                "tinaco vacío", "cisterna vacía", "medidor de agua",
                "válvula rota", "chorro de agua en la calle", "pipa",
                "llenado de tinaco", "suministro de agua",
                "red de agua potable", "desabasto de agua", "agua cortada",
                "reconexión de agua", "fuga en banqueta",
                "fuga en toma domiciliaria",
            ],
            5: ["agua", "fuga"],
        },
        "ejemplos": [
            "No hay agua en mi casa desde ayer",
            ("Hay una fuga enorme en la esquina y se está desperdiciando el "
             "agua"),
            "El agua sale turbia y con tierra",
            "Necesitamos una pipa porque cortaron el suministro",
        ],
        "anti_ejemplos": [
            "El río está contaminado por una fábrica (agua_federal)",
            "No hay luz en mi casa (electricidad)",
            "El drenaje huele a aguas negras (drenaje)",
        ],
    },
    "drenaje": {
        "nivel": "municipal",
        "rol": "Área de drenaje/desazolve del organismo operador municipal",
        "institucion": "Ayuntamiento u organismo operador local",
        "coadyuvante": "Servicios públicos municipales",
        "control": "Contraloría municipal",
        "fundamento": (
            "Alcantarillado y desazolve local son municipales/organismo "
            "operador."),
        "datos_faltan": [
            "calle y colonia", "si hay inundación o aguas negras",
            "desde cuándo",
        ],
        "siguiente_paso": (
            "Pedir desazolve con folio; si hay aguas negras en vivienda, "
            "marcar urgencia sanitaria."),
        "competencias": [
            "desazolve de alcantarillado local",
            "reparación de colectores y registros",
            "atención de aguas negras en vía pública", "tapas de coladera",
        ],
        "claves": {
            10: [
                "se inunda calle", "inunda la calle",
            ],
            9: [
                "alcantarillado", "desazolve", "coladera tapada",
                "inundacion por drenaje", "coladera", "alcantarilla",
                "drenaje tapado", "aguas negras", "registro sin tapa",
                "registro abierto", "huele a caño", "apesta a caño",
                "olor a caño", "cañería tapada",
            ],
            8: ["drenaje", "se tapó el caño", "aguas residuales"],
            7: ["caño", "cañería", "fosa séptica", "drenaje huele"],
            6: [
                "registro tapado", "se regresa el drenaje", "olor a drenaje",
                "saneamiento", "colector tapado", "desagüe tapado",
                "inundación por coladera", "socavón por drenaje",
                "tapa de coladera rota", "sin tapa de alcantarilla",
                "brota agua sucia", "drenaje colapsado", "letrina",
                "canal de aguas negras",
            ],
        },
        "ejemplos": [
            "La coladera está tapada y se inunda la calle",
            "Brota aguas negras frente a mi casa",
            "Se regresa el drenaje al baño",
        ],
        "anti_ejemplos": [
            "Fuga de agua potable limpia (agua_municipal)",
            "Se inundó mi casa por la lluvia (proteccion_civil)",
            "Basura acumulada en la esquina (basura)",
        ],
    },
    "alumbrado": {
        "nivel": "municipal",
        "rol": "Dirección de Servicios Públicos / Alumbrado municipal",
        "institucion": "Ayuntamiento o alcaldía",
        "coadyuvante": "CFE solo si es falla de red eléctrica general",
        "control": "Contraloría municipal / concejo o cabildo",
        "fundamento": (
            "Alumbrado público de calles y parques es servicio "
            "municipal/alcaldía."),
        "datos_faltan": [
            "calle, colonia y referencia", "número de poste si se ve",
            "desde cuándo", "si toda la calle está oscura",
        ],
        "siguiente_paso": (
            "Reportar al área de servicios públicos con ubicación exacta y "
            "pedir folio y fecha de reparación."),
        "competencias": [
            "alumbrado público de calles y parques",
            "reparación y reposición de luminarias",
            "reporte por poste y circuito de alumbrado",
        ],
        "claves": {
            12: [
                "no hay luz en la calle", "sin luz en la calle",
                "calle sin luz", "no hay luz en el parque",
                "parque sin luz",
            ],
            11: [
                "luminaria no prende", "lámpara de la calle",
                "luces de la calle no prenden",
            ],
            10: [
                "luminaria apagada", "alumbrado publico", "no prend* lámpara",
                "no prend* foco", "esquina oscura", "calle oscura",
                "parque oscuro", "foco poste", "lámpara poste",
                "poste no enciende", "poste no prende",
            ],
            9: [
                "poste sin luz", "poste apagado", "poste fundido",
                "lámpara fundida", "lámpara apagada",
            ],
            8: [
                "luminaria", "alumbrado", "foco fundido", "focos avenida",
                "oscuridad en la calle", "no encienden lámparas",
                "calle a oscuras", "calle en penumbras",
            ],
            7: ["farola", "farol"],
            6: [
                "foco de la calle", "luz de la calle", "poste de luz apagado",
                "luminaria fundida", "luminaria parpadea", "alumbrado dañado",
                "cable de luminaria", "fotocelda", "lámpara rota",
                "no prenden las luces de la calle", "luminaria led apagada",
                "brazo de luminaria caído",
            ],
            5: ["todo oscuro", "lámpara"],
        },
        "ejemplos": [
            "La luminaria de mi calle lleva una semana apagada",
            "Todo el parque está oscuro porque no prenden las lámparas",
            "El poste sin luz deja la esquina insegura",
        ],
        "anti_ejemplos": [
            "Apagón en mi casa y vecinos sin electricidad (electricidad/CFE)",
            "Recibo de luz caro (electricidad)",
            "Cable caído con chispas (electricidad, riesgo 911)",
        ],
    },
    "baches": {
        "nivel": "municipal",
        "rol": "Dirección de Obras Públicas municipal",
        "institucion": "Ayuntamiento o alcaldía",
        "coadyuvante": "Gobierno estatal si es vialidad estatal",
        "control": "Contraloría municipal / cabildo o concejo",
        "fundamento": (
            "Calles locales, bacheo y banquetas son municipales; carretera "
            "federal es SICT."),
        "datos_faltan": [
            "calle, entre qué calles y colonia", "tamaño/profundidad",
            "foto si se puede sin riesgo",
        ],
        "siguiente_paso": (
            "Pedir bacheo con folio; si hay daño a vehículo, guardar "
            "evidencia y preguntar procedimiento de reclamación."),
        "competencias": [
            "bacheo de calles locales", "banquetas y guarniciones",
            "pavimentación local", "señalización vial local cuando aplica",
        ],
        "claves": {
            10: [
                "bachesot*", "bachezot*", "bachot*", "bachesit*", "bachecit*", "vachesot*",
                "vache", "bache"],
            9: [
                "hoyote", "oyote", "hoyo grand*", "oyo grand*", "oyo en la calle",
                "bacheo", "hoyo calle", "hoyo en la calle", "banqueta rota",
                "banqueta está rota", "socavón", "socabón", "repaviment*",
                "banqueta destroz*", "banqueta destruid*", "pavimento mal",
                "calle levantada",
            ],
            8: [
                "dejaron hoyo", "agujerad*", "pavimento roto",
                "banqueta levantada", "cráter", "pavimentad*",
                "sin pavimentar", "campo minado", "calle deshecha",
                "calle destruida", "calle fea",
            ],
            7: [
                "calle rota", "pavimento", "asfalto", "hoyo", "hundido calle",
                "empedrado levantado", "me caí en la banqueta",
                "tropecé banqueta",
            ],
            6: [
                "hoyo en el pavimento", "cráter en la calle",
                "pavimento hundido", "asfalto roto", "calle destrozada",
                "guarnición rota", "tope dañado", "reencarpetado",
                "pavimentación", "calle sin pavimentar",
                "socavón en calle local", "grieta en la calle",
                "adoquín levantado", "daño a mi llanta por bache",
                "suspensión dañada por hoyo", "ponchó llanta", "empedrado",
            ],
        },
        "ejemplos": [
            "Hay un bache enorme que ya dañó dos llantas",
            "La banqueta está rota y no pasa la silla de ruedas",
            "La calle está destrozada desde las lluvias",
        ],
        "anti_ejemplos": [
            "Bache en autopista federal (carreteras_federales)",
            "Fuga de agua que rompió el pavimento (agua_municipal primero)",
            "Banqueta invadida por un puesto (parques_mercados)",
        ],
    },
    "basura": {
        "nivel": "municipal",
        "rol": "Dirección de Servicios Públicos / Limpia municipal",
        "institucion": "Ayuntamiento o alcaldía",
        "coadyuvante": (
            "Medio ambiente estatal si es tiradero clandestino grande"),
        "control": "Contraloría municipal",
        "fundamento": (
            "Recolección de residuos sólidos urbanos y limpia son "
            "municipales."),
        "datos_faltan": [
            "calle y colonia", "días sin recolección",
            "si es tiradero o solo no pasó el camión",
        ],
        "siguiente_paso": (
            "Reportar ruta no atendida o tiradero con ubicación y pedir "
            "folio; no quemar residuos."),
        "competencias": [
            "recolección de residuos sólidos urbanos", "limpia y barrido",
            "tiraderos clandestinos locales", "contenedores y acopio",
        ],
        "claves": {
            11: ["camión recolector", "camión de la basura"],
            10: [
                "no a pasado la basura", "no ha pasado la basura",
                "no pasó la basura", "no recogieron la basura"],
            9: [
                "basura acumulada", "recoleccion de basura",
                "tiradero clandestino", "camión de desechos",
                "camión basurero", "no recogen basura", "no pasa la basura",
                "bolsas llevan días", "bolsas de basura",
            ],
            8: [
                "basurero", "escombro", "tiradero", "cascajo",
            ],
            7: [
                "basura", "desperdicios", "barrendero", "contenedor de basura",
                "desechos domésticos",
            ],
            6: [
                "bolsas de basura en la calle",
                "escombro tirado", "residuos acumulados",
                "contenedor desbordado", "mal olor por basura",
                "barrido de calle", "limpia pública",
                "recolección de residuos", "separación de basura",
                "punto de acopio saturado", "llantas tiradas",
                "muebles tirados en la calle",
            ],
            5: ["lote baldío", "limpia", "mal olor"],
        },
        "ejemplos": [
            "El camión de la basura no pasó en toda la semana",
            "Hay un tiradero clandestino de escombro en el lote",
            "Las bolsas llevan días y ya hay mal olor",
        ],
        "anti_ejemplos": [
            "Quema de basura o de llantas (medio_ambiente)",
            "Drenaje tapado por basura (drenaje)",
            "Parque abandonado sin basura (parques_mercados)",
        ],
    },
    "seguridad_local": {
        "nivel": "municipal",
        "rol": (
            "Policía municipal para vigilancia; fiscalía del estado para "
            "denunciar un delito"),
        "institucion": "Ayuntamiento/alcaldía; policía estatal como apoyo",
        "coadyuvante": (
            "Policía municipal, para vigilancia y apoyo; fiscalía del "
            "estado, si hubo un delito"),
        "control": "Derechos humanos estatal si hay abuso; contraloría",
        "fundamento": (
            "Prevención local es municipal/estatal; delito se denuncia en "
            "fiscalía. Emergencia: 911."),
        "datos_faltan": ["si hay peligro ahora", "lugar y hora", "si ya hay denuncia"],
        "siguiente_paso": (
            "Si hay peligro, 911 primero. Si ya hubo un delito, denuncia en "
            "la fiscalía y pide tu número de carpeta. Para más vigilancia, "
            "reporta al municipio y pide folio."),
        "competencias": [
            "prevención y patrullaje local", "atención de emergencias 911",
            "canalización a fiscalía para denuncia de delito",
        ],
        "claves": {
            11: ["mano armada"],
            10: ["me robaron", "me asaltaron", "balazo", "balacera"],
            9: [
                "asalto", "policia no viene", "asalt*", "disparo",
                "vende* droga", "venta de droga", "narcomenudeo",
                "quisieron robar", "narcomenudista", "roba* casa",
                "banda que roba", "entraron a robar", "abrieron el coche",
                "abrieron el carro", "robaron el coche", "me robaron el carro",
                "me arrebataron", "me despojaron", "se metieron a mi casa",
            ],
            8: [
                "se drogan",
                "inseguridad", "delincuencia", "robo", "robar*", "robaron",
                "patrulla no viene", "pandilla", "más policías",
                "más vigilancia", "ladrones", "ratero",
                "me quitaron el celular", "cristalearon", "ladrón",
                "me amenazó", "me amenazaron", "falta* vigilancia",
                "no hay vigilancia",
            ],
            7: [
                "patrulla", "delincuente", "asaltante", "maleante",
                "me golpearon unos",
            ],
            6: [
                "asalto a mano armada", "cristalazo", "robo de auto",
                "robo a casa habitación", "pandillas",
                "venta de droga en la esquina", "disparos", "balazos",
                "acoso en la calle", "patrullaje",
                "cámara de seguridad municipal", "botón de pánico",
                "no llega la patrulla", "caseta de vigilancia", "me quitaron",
            ],
            5: ["vigilancia", "policía"],
        },
        "ejemplos": [
            "Nos asaltaron en la esquina y nunca pasa la patrulla",
            "Hay venta de droga afuera de la escuela",
            "Escuchamos balacera anoche",
        ],
        "anti_ejemplos": [
            "Me pidieron mordida en un trámite (corrupcion)",
            "La policía me golpeó (derechos_humanos y fiscalía)",
            "Ruido de fiesta sin delito (ruido)",
        ],
    },
    "escuela": {
        "nivel": "estatal",
        "rol": (
            "Secretaría de Educación estatal / autoridad educativa del "
            "plantel"),
        "institucion": "Gobierno estatal; SEP federal como política nacional",
        "coadyuvante": "Ayuntamiento solo apoyo de entorno/servicios",
        "control": (
            "Órgano interno de control educativo; derechos humanos si hay "
            "discriminación"),
        "fundamento": (
            "Educación básica opera principalmente el estado; SEP marca "
            "política nacional. Verificar sostenimiento del plantel."),
        "datos_faltan": [
            "nombre de escuela", "nivel y turno", "municipio/colonia",
            "qué falta o qué pasó",
        ],
        "siguiente_paso": (
            "Escribir a autoridad educativa estatal y dirección del plantel, "
            "pedir folio y respuesta por escrito."),
        "competencias": [
            "operación de educación básica estatal",
            "plantilla docente y cupo",
            "infraestructura escolar según sostenimiento",
            "inscripción y permanencia",
        ],
        "claves": {
            12: [
                "cobran cuotas secundaria", "cobran cuotas primaria",
                "cobran cuotas escuela",
            ],
            9: [
                "maestro no viene", "maestro sin ir", "cuota escolar",
                "cuotas escolares", "bullying", "acoso escolar",
                "falta de maestros", "profesor no clases", "maestra no clases",
                "director no deja entrar", "maestra falta",
                "primaria se inunda", "escuela se inunda",
                "secundaria se inunda",
            ],
            8: [
                "escuela", "inscripcion escuela", "cupo escuela",
                "director de la escuela", "directora de la escuela",
                "uniforme",
            ],
            7: [
                "plantel", "kínder", "inscribir a mi hijo",
                "inscribir a mi hija", "profesor", "profesora", "maestra",
                "salón de clases", "universidad", "colegiatura",
            ],
            6: [
                "secundaria", "primaria", "maestro faltó", "sin clases",
                "escuela sin agua", "baños de la escuela",
                "techo de la escuela", "inscripciones", "uniformes",
                "útiles escolares", "beca escolar", "comedor escolar",
                "transporte escolar", "preescolar", "preparatoria pública",
                "universidad pública", "certificado de estudios",
                "revalidación de estudios", "maestro", "preparatoria",
                "alumno", "clases",
            ],
        },
        "ejemplos": [
            "En la primaria no hay maestro de tercer grado",
            "La escuela no tiene agua en los baños",
            "No me dejan inscribir a mi hija",
        ],
        "anti_ejemplos": [
            "Parque junto a la escuela abandonado (parques_mercados)",
            "Venta de droga afuera de la escuela (seguridad_local)",
            "Fuga de agua en la calle de la escuela (agua_municipal)",
        ],
    },
    "salud": {
        "nivel": "estatal",
        "rol": (
            "Secretaría de Salud estatal / institución del hospital (IMSS, "
            "ISSSTE o estatal)"),
        "institucion": (
            "Gobierno estatal o institución de seguridad social según "
            "derechohabiencia"),
        "coadyuvante": "Secretaría de Salud federal como política nacional",
        "control": (
            "Órgano interno de control; CNDH/comisión estatal si hay "
            "violación de derechos"),
        "fundamento": (
            "Depende de quién administra el hospital: IMSS o ISSSTE si es de "
            "derechohabientes; el estado o IMSS-Bienestar si es para "
            "población abierta."),
        "datos_faltan": [
            "hospital o clínica y qué institución lo administra", "urgencia",
            "folio o referencia",
        ],
        "siguiente_paso": (
            "Si es urgencia, urgencias/911. Si no, queja formal en la "
            "institución del hospital con folio."),
        "competencias": [
            "atención hospitalaria según institución",
            "abasto de medicamentos de la institución", "citas y urgencias",
            "salud pública estatal",
        ],
        "claves": {
            10: ["no hay medicina", "no hay medicamento", "negligencia médica"],
            9: [
                "centro de salud", "doctor no llegó", "doctora no llegó",
                "no hay insulina", "sin insulina", "cita con especialista",
                "no hay vacunas",
            ],
            8: [
                "urgencias", "hospital", "cita médica", "no hay camas",
                "lista de espera cirugía", "me negaron atención",
            ],
            7: [
                "medicamento", "clínica", "vacuna", "ambulancia", "insulina",
                "tratamiento", "especialista", "quirófano", "quimioterapia",
            ],
            6: [
                "sin medicamentos", "farmacia sin medicina", "cita tardada",
                "no me atienden", "urgencias saturadas", "ambulancia no llega",
                "cirugía programada cancelada", "falta de doctores",
                "clínica cerrada", "vacunas", "dengue", "fumigación",
                "embarazo sin atención", "enfermera", "operación",
                "consulta médica",
            ],
            5: ["doctor", "doctora", "salud"],
        },
        "ejemplos": [
            "En el hospital no hay medicamento para mi tratamiento",
            "Llevo meses esperando cita con especialista",
            "La ambulancia nunca llegó",
        ],
        "anti_ejemplos": [
            "Basura acumulada que atrae moscas (basura, con riesgo sanitario)",
            "Ruido que no deja dormir (ruido)",
            "Falta de agua potable en la colonia (agua_municipal)",
        ],
    },
    "transporte": {
        "nivel": "estatal",
        "rol": (
            "Secretaría de Movilidad/Transporte estatal o municipal según "
            "ruta"),
        "institucion": "Gobierno estatal; municipio en vialidad local",
        "coadyuvante": (
            "SICT federal si es transporte federal/carretera federal"),
        "control": "Contraloría estatal/municipal",
        "fundamento": (
            "Transporte público local suele ser estatal/metropolitano; "
            "vialidad y señalización local, municipal."),
        "datos_faltan": ["ruta, línea o estación", "municipio/colonia", "hora y sentido"],
        "siguiente_paso": (
            "Reportar a movilidad estatal con ruta y hora; si es calle/señal "
            "local, al municipio."),
        "competencias": [
            "transporte público estatal o metropolitano",
            "rutas, tarifas y frecuencia",
            "conducta de choferes y accesibilidad",
        ],
        "claves": {
            10: [
                "camión no pasa", "línea de metro", "camión nunca pasa",
                "chofer celular", "chofer borracho", "subieron la tarifa",
                "subieron el pasaje",
            ],
            9: [
                "transporte publico", "camión parada", "respeta parada",
                "silla de ruedas camión", "no me quiso subir",
                "no quiso subir",
            ],
            8: [
                "mexibús", "mexicable",
                "ruta de camion", "microbus*", "metrobús", "tren ligero",
                "cablebús", "camión tardado", "pesero", "pesera",
                "ruta dejó de pasar", "parada", "microbusero", "micro",
            ],
            7: [
                "parada de camion", "combi", "chofer de camión",
                "conductor de combi", "autobús", "camión lleno", "autobuses",
                "camionero", "trolebús", "suburbano",
            ],
            6: [
                "transporte", "ruta suspendida", "chofer imprudente",
                "aumento al pasaje", "estación cerrada", "metro detenido",
                "metrobús saturado", "paradero inseguro", "taxi pirata",
                "mototaxi", "transbordo", "metro", "taxi", "chofer", "pasaje",
                "tarifa del pasaje",
            ],
            5: ["ruta", "tarifa"],
        },
        "ejemplos": [
            "El camión de la ruta ya no pasa por la colonia",
            "Los microbuseros manejan a exceso de velocidad",
            "Subieron la tarifa sin aviso",
        ],
        "anti_ejemplos": [
            "Bache en calle local (baches)",
            "Caseta de autopista federal (carreteras_federales)",
            "Alumbrado apagado en el paradero (alumbrado)",
        ],
    },
    "corrupcion": {
        "nivel": "por_confirmar",
        "rol": (
            "Órgano interno de control o contraloría de la institución "
            "señalada"),
        "institucion": (
            "Contraloría federal, estatal o municipal, según quién trabaja "
            "ahí"),
        "coadyuvante": "Fiscalía anticorrupción, si hubo un delito",
        "control": "Auditoría superior local o federal",
        "fundamento": (
            "La corrupción se denuncia ante el órgano de control de la "
            "institución señalada, no ante la oficina de la persona acusada. "
            "Si hubo un delito, también ante la fiscalía."),
        "datos_faltan": [
            ("en qué institución trabaja la persona señalada: federal, "
             "estatal o municipal"),
            "fecha y lugar", "pruebas que ya tengas, sin exponerte",
        ],
        "siguiente_paso": (
            "Escribe qué pasó, dónde y cuándo, y denuncia ante el órgano "
            "interno de control. Pregunta si puedes hacerlo de forma anónima "
            "y pide folio. No pagues ni enfrentes a la persona."),
        "competencias": [
            "control interno de la institución señalada",
            "denuncia administrativa",
            "canalización a fiscalía anticorrupción si hay delito",
            "auditoría del gasto público",
        ],
        "claves": {
            13: ["policía me pidió dinero", "tránsito me pidió dinero"],
            11: [
                "funcionario pide dinero", "desvi* dinero", "desvi* recursos",
                "pidieron dinero extra", "inspector pidió dinero",
                "inspector pide dinero", "inspector pidió",
                "funcionario quiere dinero",
            ],
            10: [
                "me pidieron mordida", "servidor publico pidio dinero",
                "pidió dinero", "mordida", "soborno", "corrupción",
                "pide dinero permiso", "pide dinero trámite",
                "robaron dinero de la obra", "dinero de la obra",
                "me pidió una lana", "pidió lana", "me pidió para el refresco",
                "una feria para", "obra pagó y nunca se hizo",
                "obra nunca se hizo",
            ],
            9: [
                "moche", "funcionario pidió dinero", "pidieron dinero trámite",
                "cobro ilegal", "contrat* familia", "contrat* parientes",
            ],
            8: ["agilizar trámite dinero", "me quieren cobrar de más en trámite"],
            7: ["nepotismo", "aviador", "piden dinero"],
            6: [
                "me pidieron dinero", "pago por debajo del agua",
                "gestor que cobra por trámite gratuito",
                "funcionario corrupto", "obra fantasma",
                "conflicto de interés", "licitación amañada",
                "enriquecimiento ilícito", "tráfico de influencias",
                "me condicionaron el apoyo", "programa social condicionado",
            ],
        },
        "ejemplos": [
            "Me pidieron mordida para darme la licencia",
            "El funcionario quiere dinero para agilizar mi trámite",
            "La obra se pagó y nunca se hizo",
        ],
        "anti_ejemplos": [
            "Cobro de predial que creo incorrecto sin pedir dinero (predial)",
            "Extorsión de delincuentes, no de un funcionario (extorsion)",
            "Trámite lento sin soborno (tema del trámite)",
        ],
    },
    "licencias_locales": {
        "nivel": "municipal",
        "rol": (
            "Dirección de Desarrollo Urbano / ventanilla de licencias "
            "municipal"),
        "institucion": "Ayuntamiento o alcaldía",
        "coadyuvante": "Protección civil y salud según giro",
        "control": "Contraloría municipal",
        "fundamento": (
            "Licencias de funcionamiento, uso de suelo y construcción local "
            "son municipales."),
        "datos_faltan": [
            "giro del negocio", "colonia y uso de suelo si se sabe",
            "si es apertura, renovación o clausura",
        ],
        "siguiente_paso": (
            "Para un permiso, pide los requisitos por escrito en la "
            "ventanilla municipal, con folio, y no pagues a gestores sin "
            "recibo oficial. Para denunciar una obra o un negocio sin "
            "permiso, pide una verificación o inspección, también con "
            "folio."),
        "competencias": [
            "licencias de funcionamiento", "uso de suelo y construcción local",
            "comercio en vía pública", "inspección y clausura local",
        ],
        "claves": {
            12: ["constru* sin permiso", "construye* sin permiso"],
            11: [
                "poner una tienda", "poner un negocio", "abrir una tienda",
                "abrir un negocio", "abrir negocio", "obra sin permiso",
            ],
            10: [
                "permiso de negocio", "licencia de funcionamiento",
                "licencia de construcción", "construcción ilegal",
                "clausur* mi negocio", "poner un puesto",
            ],
            9: [
                "uso de suelo", "permiso de construccion", "vecino construyó",
                "cerraron mi local", "multaron negocio", "cerraron mi negocio", "constru* pisos",
                "letrero de permiso", "constru* sin licencia",
                "levantando edificio", "abri* sin licencia",
                "negocio sin permiso", "bar sin permiso", "taller sin permiso",
                "negocio sin licencia", "bar sin licencia",
            ],
            8: ["clausur*", "qué permiso", "necesito permiso"],
            7: ["puesto de comida"],
            6: [
                "tienda nueva", "permiso para vender", "puesto en la calle",
                "comercio ambulante", "licencia comercial",
                "renovación de licencia", "uso de suelo comercial",
                "construir un cuarto", "remodelación sin permiso",
                "obra sin licencia", "anuncio espectacular",
                "letrero comercial", "horario de bar", "venta de alcohol",
                "giro comercial", "dictamen de protección civil local",
                "construcción",
            ],
            5: ["negocio"],
        },
        "ejemplos": [
            "Quiero abrir una tienda y no sé qué licencia necesito",
            "Clausuraron mi negocio sin dejarme el acta",
            "El vecino construye sin permiso y tapa mi ventana",
        ],
        "anti_ejemplos": [
            "Me pidieron mordida por la licencia (corrupcion)",
            "Ruido del bar de junto (ruido)",
            "Impuesto federal del negocio (impuestos_federales)",
        ],
    },
    "ruido": {
        "nivel": "municipal",
        "rol": "Área de medio ambiente / inspección municipal o alcaldía",
        "institucion": "Ayuntamiento o alcaldía",
        "coadyuvante": "Policía municipal si es fiesta/escándalo en curso",
        "control": "Contraloría municipal",
        "fundamento": (
            "Ruido vecinal/comercial local se atiende por reglamento "
            "municipal y medio ambiente local."),
        "datos_faltan": ["fuente del ruido", "horario y frecuencia", "colonia"],
        "siguiente_paso": (
            "Reportar con horarios y pedir inspección/folio; si es en curso "
            "y hay riesgo, policía municipal/911."),
        "competencias": [
            "inspección de ruido vecinal y comercial",
            "reglamento municipal de ruido", "horarios de establecimientos",
        ],
        "claves": {
            9: [
                "musica fuerte", "fiesta toda la noche", "vecino ruidoso",
                "música a todo volumen", "música alta", "vecino fiesta",
                "ruido", "música altísima", "ponen música",
                "no nos dejan dormir", "no me dejan dormir",
                "no me deja dormir", "no podemos dormir", "pone música",
                "música hasta", "no dejan dormir", "perro ladra*",
            ],
            8: ["salón de fiestas", "volumen", "escándalo"],
            7: ["bocinas", "no deja dormir"],
            6: [
                "fiesta ruidosa", "vecino escandaloso", "bocinas en la calle",
                "bar con ruido", "taller ruidoso",
                "alarma que suena toda la noche",
                "perro que ladra toda la noche", "cohetes", "pirotecnia",
                "ruido de obra de madrugada", "concierto sin permiso",
                "decibeles", "fiestas", "antro", "cantina", "karaoke",
            ],
        },
        "ejemplos": [
            "El bar de junto pone música fuerte hasta las 3 de la mañana",
            "Mi vecino hace fiesta toda la noche cada fin de semana",
        ],
        "anti_ejemplos": [
            "Balacera o disparos (seguridad_local)",
            "Ruido de avión o aeropuerto federal (transporte federal)",
            "Obra sin licencia sin ruido (licencias_locales)",
        ],
    },
    "poda": {
        "nivel": "municipal",
        "rol": "Servicios Públicos / Medio Ambiente municipal (arbolado)",
        "institucion": "Ayuntamiento o alcaldía",
        "coadyuvante": "CFE si el árbol toca cables eléctricos",
        "control": "Contraloría municipal",
        "fundamento": (
            "Arbolado urbano y parques son municipales; no podar por cuenta "
            "propia si es vía pública."),
        "datos_faltan": [
            "calle y colonia", "si toca cables o bloquea paso",
            "foto si se puede",
        ],
        "siguiente_paso": (
            "Pedir dictamen/poda municipal con folio; si toca cables, avisar "
            "también CFE."),
        "competencias": [
            "dictamen y poda de arbolado urbano",
            "retiro de árbol caído en vía pública",
            "mantenimiento de áreas verdes",
        ],
        "claves": {
            10: [
                "poda de arbol", "arbol caido", "árbol a punto de caer",
                "se cayó un árbol",
            ],
            9: [
                "rama peligrosa", "ramas ventana", "ramas techo",
                "ramas cables", "rama tirada",
            ],
            8: ["arbol tapa", "podar"],
            7: ["árbol", "rama", "ramas", "tronco"],
            6: [
                "árbol peligroso", "rama sobre cables", "árbol seco",
                "tronco podrido", "raíces levantan banqueta",
                "árbol tapa la luminaria", "árbol caído bloquea calle",
                "derribo de árbol", "plaga en árboles", "muérdago",
                "pasto crecido en parque",
            ],
        },
        "ejemplos": [
            "La rama del árbol está sobre los cables y puede caer",
            "El árbol seco amenaza con caerse en la calle",
        ],
        "anti_ejemplos": [
            "Árbol caído sobre cable eléctrico con chispas (electricidad/911)",
            "Parque abandonado en general (parques_mercados)",
            "Banqueta rota sin árbol (baches)",
        ],
    },
    "predial": {
        "nivel": "municipal",
        "rol": "Tesorería municipal / catastro municipal",
        "institucion": "Ayuntamiento",
        "coadyuvante": "Gobierno estatal solo catastro estatal según entidad",
        "control": (
            "Contraloría municipal; tribunal administrativo si hay cobro "
            "indebido"),
        "fundamento": (
            "Predial es impuesto municipal; catastro puede ser municipal o "
            "estatal según entidad."),
        "datos_faltan": [
            "municipio",
            "clave catastral si la tienes, sin compartirla en público",
            "año del cobro",
        ],
        "siguiente_paso": (
            "Pedir estado de cuenta y fundamento del cobro en tesorería, con "
            "folio."),
        "competencias": [
            "cobro y estado de cuenta de predial", "catastro según entidad",
            "aclaración de cobros municipales",
        ],
        "claves": {
            10: ["predial", "impuesto predial"],
            9: [
                "cobro de predial", "impuesto de mi casa",
                "impuesto de mi terreno", "impuesto de la propiedad",
            ],
            8: ["catastro", "clave catastral"],
            6: [
                "impuesto de la casa", "pago de predial", "adeudo de predial",
                "descuento de predial", "valor catastral", "avalúo catastral",
                "traslado de dominio municipal", "constancia de no adeudo",
                "recargo de predial", "predial cobrado doble",
                "catastro municipal", "manifiesto catastral",
            ],
        },
        "ejemplos": [
            "Me cobraron el predial dos veces",
            "Quiero saber cuánto debo de predial sin ir a la tesorería",
        ],
        "anti_ejemplos": [
            "Recibo de agua caro (agua_municipal)",
            "Impuesto sobre la renta (impuestos_federales)",
            "Me pidieron mordida en tesorería (corrupcion)",
        ],
    },
    "registro_civil": {
        "nivel": "estatal",
        "rol": "Registro Civil del estado",
        "institucion": "Registro Civil del estado",
        "coadyuvante": "Oficialía del Registro Civil donde se hizo el acta",
        "control": "Contraloría estatal",
        "fundamento": (
            "Las actas de nacimiento, matrimonio y defunción son del "
            "Registro Civil del estado donde se registraron, con oficialías "
            "locales."),
        "datos_faltan": ["tipo de acta", "entidad y municipio de registro", "año aproximado"],
        "siguiente_paso": (
            "Acude a la oficialía o al Registro Civil del estado con los "
            "datos del acta y pide los requisitos por escrito."),
        "competencias": [
            "actas del registro civil estatal",
            "correcciones administrativas de actas", "oficialías locales",
        ],
        "claves": {
            10: [
                "acta de nacimiento", "acta de matrimonio", "registro civil",
                "acta de defuncion", "acta certificada", "error en mi acta",
                "acta de divorcio", "registrar a mi bebé",
                "registrar a mi hijo", "registrar a mi hija",
                "registrar un nacimiento", "registro extemporáneo",
            ],
            9: ["correccion de acta"],
            8: [
                "recién nacido registrar", "casarme por el civil",
                "acta de mi hijo", "acta de mi hija",
            ],
            6: [
                "copia de acta", "nombre mal escrito en acta",
                "acta de defunción", "registro de bebé",
                "reconocimiento de hijo", "oficialía del registro civil",
                "matrimonio civil", "constancia de soltería",
            ],
            5: ["acta"],
        },
        "ejemplos": [
            "Mi acta de nacimiento tiene mal mi apellido",
            "Necesito el acta de defunción de mi padre",
        ],
        "anti_ejemplos": [
            "Credencial para votar (elecciones)", "Pasaporte (pasaporte)",
            "La CURP sale mal, pero el acta está bien (curp)",
        ],
    },
    "carreteras_federales": {
        "nivel": "federal",
        "rol": "SICT / CAPUFE según tramo federal",
        "institucion": (
            "Secretaría de Infraestructura, Comunicaciones y Transportes"),
        "coadyuvante": (
            "Guardia Nacional carreteras; gobierno estatal como apoyo"),
        "control": "Órgano interno de control SICT",
        "fundamento": (
            "Carreteras y autopistas federales son competencia federal."),
        "datos_faltan": ["carretera y kilómetro", "sentido", "si hay accidente o bloqueo"],
        "siguiente_paso": (
            "Reportar a SICT/CAPUFE del tramo con kilómetro; emergencia 911."),
        "competencias": [
            "conservación de carreteras federales", "casetas y tramos CAPUFE",
            "seguridad vial carretera con Guardia Nacional",
        ],
        "claves": {
            16: [
                "hoyo en la carretera", "bache en la carretera",
                "bache en carretera",
            ],
            14: ["carretera federal", "autopista federal"],
            11: ["derrumbe en la autopista", "derrumbe autopista"],
            9: [
                "capufe", "caseta de cobro", "caseta cobraron", "autopista",
                "derrumbe en carretera",
            ],
            8: ["peaje"],
            6: [
                "libramiento federal", "puente federal",
                "accidente en autopista", "señalización carretera",
                "acotamiento", "bache en autopista", "tráiler accidentado",
                "bloqueo carretero", "kilómetro de carretera",
                "vialidad federal", "SICT", "carretera",
            ],
            4: ["caseta"],
        },
        "ejemplos": [
            "Hay un bache peligroso en la autopista federal",
            "Un derrumbe bloquea la carretera federal",
        ],
        "anti_ejemplos": [
            "Bache en mi calle (baches municipal)",
            "Bache en una carretera estatal (carreteras_estatales)",
            "Camión urbano que no pasa (transporte)",
        ],
    },
    "electricidad": {
        "nivel": "federal",
        "rol": "CFE",
        "institucion": "Comisión Federal de Electricidad",
        "coadyuvante": "SENER como política energética",
        "control": "PROFECO, si el problema es de cobro o de aparatos dañados",
        "fundamento": (
            "Suministro eléctrico público lo opera CFE; alumbrado de calle "
            "es municipal."),
        "datos_faltan": [
            "si es casa o calle", "colonia/municipio", "desde cuándo",
            "si hay cable caído",
        ],
        "siguiente_paso": (
            "Repórtalo a CFE en el 071 y pide número de reporte. Si hay un "
            "cable caído o chispas, no te acerques: primero 911."),
        "competencias": [
            "suministro eléctrico CFE", "fallas y reconexión",
            "riesgo eléctrico en vía pública", "aclaración de recibo",
        ],
        "claves": {
            10: [
                "apagon", "cable caido", "se fue la luz", "cable tirado",
                "sin luz en mi casa", "cfe", "explotó transformador",
                "sin corriente", "no hay corriente", "no tenemos luz",
                "no tengo luz", "corte de luz",
            ],
            9: [
                "cable suelto", "transformador", "recibo de luz",
                "medidor de luz", "días sin luz", "cortaron luz",
            ],
            8: [
                "no hay luz", "alto voltaje", "electricidad", "cables cuelgan",
                "cables colgando", "cable bajo", "quedamos a oscuras",
                "días a oscuras", "colonia a oscuras", "casa a oscuras",
                "a oscuras cuadra", "dejaron a oscuras", "variaciones de luz",
                "se quemaron aparatos", "corto circuito", "subestación",
            ],
            6: [
                "apagón en la colonia", "sin electricidad", "voltaje bajo",
                "variación de voltaje", "transformador explotó",
                "cable eléctrico caído", "poste de CFE caído", "recibo de CFE",
                "cobro excesivo de luz", "reconexión de luz",
                "contrato de luz", "diablito", "robo de energía",
                "chispas en cables", "corriente", "voltaje",
            ],
            5: ["luz"],
        },
        "ejemplos": [
            "Se fue la luz en toda la cuadra desde anoche",
            "Hay un cable caído echando chispas",
            "Mi recibo de CFE llegó altísimo",
        ],
        "anti_ejemplos": [
            "Luminaria de la calle apagada pero hay luz en casas (alumbrado)",
            "Internet caído (telecom)",
            "Árbol sobre cables sin chispas (poda con aviso a CFE)",
        ],
    },
    "telecom": {
        "nivel": "federal",
        "rol": "PROFECO, como defensa de las personas usuarias",
        "institucion": "Primero tu proveedor, con folio; después PROFECO",
        "coadyuvante": (
            "Comisión Reguladora de Telecomunicaciones (CRT), solo en "
            "regulación, cobertura o portabilidad"),
        "control": (
            "Órgano interno de control de la institución que no responda"),
        "fundamento": (
            "Las fallas, cobros y contratos de internet o telefonía se "
            "reclaman primero al proveedor y luego a PROFECO. El IFT ya no "
            "existe; hoy regula la CRT."),
        "datos_faltan": ["proveedor", "si es falla, cobro o contrato", "folio con proveedor"],
        "siguiente_paso": (
            "Levanta un folio con tu proveedor. Si no resuelve, presenta la "
            "queja en PROFECO con ese folio y tu contrato o recibo."),
        "competencias": [
            "regulación de telecomunicaciones CRT (antes IFT)",
            "queja de consumo PROFECO", "falla del proveedor con folio previo",
        ],
        "claves": {
            12: ["señal de internet"],
            10: [
                "señal celular", "robot llama", "señal en el celular",
                "compañía de teléfono", "compañía de celular",
                "compañía de internet",
            ],
            9: [
                "sin internet", "proveedor de internet", "llamada spam",
                "internet", "cobran un plan", "cobrando un plan",
            ],
            8: [
                "telefono sin senal", "telmex", "telcel", "izzi", "megacable",
                "portabilidad", "telecomunicaciones", "ift", "módem",
            ],
            7: ["fibra optica", "teléfono", "wifi", "cancelé el plan"],
            6: [
                "sin señal de celular", "internet lento", "fibra cortada",
                "cable de internet caído", "cobro de telefonía",
                "plan de celular", "roaming", "antena de telefonía",
                "radio comunitaria", "televisión abierta",
                "proveedor no responde", "falla de internet",
                "modem sin servicio", "celular",
            ],
        },
        "ejemplos": [
            "Llevo tres días sin internet y el proveedor no resuelve",
            "Me cobran un plan que ya cancelé",
        ],
        "anti_ejemplos": [
            "Sin luz eléctrica (electricidad)",
            "Página del gobierno caída (institución dueña de la página)",
            "Llamadas de extorsión (extorsion)",
        ],
    },
    "agua_federal": {
        "nivel": "federal",
        "rol": "CONAGUA",
        "institucion": "Comisión Nacional del Agua",
        "coadyuvante": "Gobierno estatal/municipal según obra local",
        "control": "Órgano interno de control",
        "fundamento": "Ríos, presas y aguas nacionales son federales.",
        "datos_faltan": ["río/presa/cuerpo de agua", "municipio y estado"],
        "siguiente_paso": (
            "Reportar a CONAGUA con ubicación del cuerpo de agua."),
        "competencias": [
            "aguas nacionales y concesiones CONAGUA",
            "descargas a cuerpos federales", "presas y distritos de riego",
        ],
        "claves": {
            12: ["presa desborda*", "río contaminado"],
            11: ["extra* agua del pozo", "pozo sin concesión"],
            9: ["concesion de agua"],
            8: ["pozo federal", "presa"],
            6: [
                "lago", "cuenca", "concesión de pozo",
                "descarga industrial al río", "extracción ilegal de agua",
                "zona federal de río", "inundación por presa",
                "canal de riego federal", "distrito de riego",
                "aguas nacionales", "playa contaminada", "manglar destruido",
                "laguna", "arroyo",
            ],
            5: ["río"],
        },
        "ejemplos": [
            "La presa está por desbordarse",
            "Están extrayendo agua del pozo sin concesión",
        ],
        "anti_ejemplos": [
            "Fuga de agua potable en mi calle (agua_municipal)",
            "Drenaje tapado en la colonia (drenaje)",
            "Basura en la playa por visitantes (basura municipal)",
        ],
    },
    "derechos_humanos": {
        "nivel": "estatal",
        "rol": (
            "Comisión de derechos humanos del estado, o CNDH si la autoridad "
            "es federal"),
        "institucion": "Comisión de derechos humanos competente",
        "coadyuvante": "Fiscalía, si hubo un delito",
        "control": "Órgano interno de control de la autoridad señalada",
        "fundamento": (
            "Abuso de autoridad: comisión según nivel de la autoridad; "
            "delito a fiscalía."),
        "datos_faltan": ["autoridad señalada", "fecha/lugar", "si hay detención o riesgo"],
        "siguiente_paso": (
            "Si alguien sigue detenido o en riesgo, pide ayuda ahora. "
            "Después presenta la queja: es gratuita y no necesitas abogado. "
            "Anota autoridad, lugar, hora y testigos."),
        "competencias": [
            "queja ante comisión de derechos humanos competente",
            "medidas de protección y recomendación",
            "canalización a fiscalía si hay delito",
        ],
        "claves": {
            14: [
                "policía golpe*", "soldado* golpe*", "militar* golpe*",
                "guardia nacional golpe*", "marino* golpe*",
            ],
            13: [
                "policía golpeó", "policía me golpeó",
                "policía entraron casa sin orden",
            ],
            12: [
                "soldado* casa", "militar* casa",
                "policía entró casa sin orden", "policías se metieron casa",
            ],
            11: [
                "me detuvieron sin", "tortura", "abuso policial",
                "detuvo sin motivo", "policía detuvo", "detuvieron sin razón",
            ],
            10: [
                "detencion arbitraria", "abuso de autoridad", "policía empujó",
                "policía insultó", "sin orden de cateo",
                "se metieron a mi casa sin orden", "soldado* revisaron",
                "soldado* detuvieron", "guardia nacional revis*",
                "guardia nacional detuv*", "revis* a la fuerza",
            ],
            9: ["derechos humanos"],
            7: ["detuvieron", "cateo", "allanamiento"],
            6: [
                "detención injusta", "violencia institucional",
                "desaparición forzada", "represión de protesta",
                "censura de autoridad", "preso sin proceso",
                "migrantes detenidos con abuso",
                "violencia contra mujeres por autoridad",
            ],
        },
        "ejemplos": [
            "La policía detuvo a mi hijo sin motivo y lo golpeó",
            "Los policías entraron a mi casa sin orden",
        ],
        "anti_ejemplos": [
            "Robo por particulares (seguridad_local/fiscalía)",
            "Mordida en trámite (corrupcion)",
            "Mal servicio sin abuso de autoridad (tema del servicio)",
        ],
    },
    "transparencia": {
        "nivel": "por_confirmar",
        "rol": (
            "Unidad de transparencia de la institución que tiene la "
            "información"),
        "institucion": "La institución que tiene los documentos",
        "coadyuvante": (
            "Plataforma Nacional de Transparencia, para presentar la "
            "solicitud"),
        "control": (
            "Autoridad garante de transparencia que corresponda, mediante "
            "recurso de revisión"),
        "fundamento": (
            "La información pública se pide a la institución que la tiene. "
            "Si no contesta o la niega, procede un recurso de revisión."),
        "datos_faltan": [
            "qué institución tiene la información",
            "qué documento o dato buscas", "de qué fechas",
        ],
        "siguiente_paso": (
            "Presenta la solicitud a esa institución, en la Plataforma "
            "Nacional de Transparencia o en su unidad de transparencia, y "
            "guarda el folio."),
        "competencias": [
            "solicitud de información al sujeto obligado",
            "recurso ante órgano garante",
            "datos abiertos y directorio institucional",
        ],
        "claves": {
            11: ["cuánto gastó municipio", "cuánto gastó ayuntamiento"],
            10: [
                "solicitud de informacion", "quiero saber cuánto gastó",
                "información pública", "cuánto gana", "pedí información",
                "solicité información", "ver el contrato",
                "copia del contrato", "recibos de gasto", "cuánto gasto",
                "en qué gasto alcalde", "gastó la alcaldesa",
                "gastó el alcalde", "gastó el gobernador",
                "contratos de la obra", "contrato de la obra",
            ],
            9: [
                "transparencia", "cuánto gastaron", "cuánto costó",
                "en qué se gasta", "cuánto cuesta la obra",
                "facturas del ayuntamiento", "facturas del gobierno",
                "copia de la nómina", "cuánto costó la obra",
            ],
            8: ["quiero documentos", "contratos públicos"],
            6: [
                "quiero saber cuánto gastaron", "contratos del gobierno",
                "sueldos de funcionarios", "información del ayuntamiento",
                "documentos públicos", "plataforma nacional de transparencia",
                "me negaron información", "datos abiertos",
                "presupuesto municipal", "obra pública costo",
                "directorio de funcionarios", "licitación", "nómina",
            ],
        },
        "ejemplos": [
            "Quiero los contratos de la obra de mi colonia",
            "Me negaron la información del gasto municipal",
        ],
        "anti_ejemplos": [
            "Denunciar mordida (corrupcion)",
            "Pedir un servicio, no información (tema del servicio)",
            "Datos personales de un funcionario (no se publican)",
        ],
    },
    "parques_mercados": {
        "nivel": "municipal",
        "rol": "Servicios Públicos / administración de mercados municipal",
        "institucion": "Ayuntamiento o alcaldía",
        "coadyuvante": "Desarrollo urbano si es invasión de vía pública",
        "control": "Contraloría municipal",
        "fundamento": "Parques, mercados y vía pública local son municipales.",
        "datos_faltan": ["parque/mercado y colonia", "qué está mal"],
        "siguiente_paso": "Reportar al área municipal con ubicación y folio.",
        "competencias": [
            "mantenimiento de parques y plazas",
            "administración de mercados municipales",
            "vía pública y comercio ambulante local",
        ],
        "claves": {
            10: ["juegos del parque", "juegos oxidados", "columpio"],
            9: [
                "parque abandonado", "mercado municipal",
                "via publica invadida", "ambulante", "puesto en la banqueta",
                "juegos infantiles rotos", "puestos no dejan pasar",
            ],
            8: ["panteón"],
            7: [
                "parque", "mercado", "tianguis", "jardín público",
                "resbaladilla",
                "unidad deportiva", "plaza pública",
            ],
            6: [
                "parque sucio", "cancha abandonada", "mercado sucio",
                "puesto invadiendo banqueta",
                "vendedores ambulantes bloquean paso", "baños del mercado",
                "plaza pública dañada", "fuente sin funcionar",
                "grafiti en parque", "invasión de área verde",
                "camellón descuidado", "cancha",
            ],
        },
        "ejemplos": [
            "Los juegos del parque están rotos y peligrosos",
            "Los puestos invaden toda la banqueta del mercado",
        ],
        "anti_ejemplos": [
            "Basura acumulada sin recoger (basura)",
            "Luminaria del parque apagada (alumbrado)",
            "Poda de árbol del parque (poda)",
        ],
    },
    "consumo": {
        "nivel": "federal",
        "rol": "PROFECO — Procuraduría Federal del Consumidor",
        "institucion": "PROFECO",
        "coadyuvante": (
            "Proveedor primero con folio; CONDUSEF si es banco/seguro/Afore"),
        "control": (
            "Órgano interno de control; tribunal si no hay conciliación"),
        "fundamento": (
            "Compras, garantías, publicidad engañosa y cobros de proveedores "
            "son consumo federal (PROFECO)."),
        "datos_faltan": [
            "proveedor y producto/servicio", "fecha y comprobante",
            "folio con proveedor",
        ],
        "siguiente_paso": (
            "Reclamar primero al proveedor y guardar folio; si no resuelve, "
            "queja PROFECO con comprobantes."),
        "competencias": [
            "queja y conciliación PROFECO", "garantías y publicidad",
            "verificación a proveedores",
        ],
        "claves": {
            11: [
                "pagué por internet y no llegó", "compré internet nunca llegó",
                "pagué internet nunca llegó",
            ],
            10: [
                "profeco", "no me respetaron la garantia",
                "garantia no respetada", "publicidad enganosa", "gasolinera",
                "litro incompleto", "litros de a litro",
                "me vendieron no sirve", "canceló mi vuelo",
                "compré por internet", "tanque incompleto",
                "tienda no cambiar", "pagué y no llegó", "pagué nunca llegó",
                "compré nunca llegó", "compré nunca entregaron",
                "compré en línea",
            ],
            9: [
                "cobro indebido de la tienda",
                "no me entregaron lo que compre", "fraude de tienda",
                "aerolínea", "gasero", "no me llegó mi pedido",
                "me vendieron no", "no hacen válida garantía",
            ],
            8: [
                "producto defectuoso", "quiero mi reembolso", "garantia",
                "paquetería", "vendedor no responde", "no me entregaron",
            ],
            7: ["reembolso", "me vendieron", "cobraron de más"],
            6: [
                "garantía", "devolución", "tienda no cumple",
                "precio no respetado", "publicidad engañosa",
                "cobro indebido comercial", "servicio no prestado",
                "contrato de adhesión", "cancelar servicio comercial",
                "queja contra proveedor",
            ],
            5: ["tienda", "no respetaron"],
        },
        "ejemplos": [
            "La tienda no respetó la garantía de la lavadora",
            "Compré en línea y nunca entregaron",
        ],
        "anti_ejemplos": [
            "Cargo bancario no reconocido (servicios_financieros)",
            "Cobro de predial (predial)",
            "Recibo de luz CFE (electricidad, PROFECO coadyuvante)",
        ],
    },
    "servicios_financieros": {
        "nivel": "federal",
        "rol": (
            "CONDUSEF — Comisión Nacional para la Protección y Defensa de "
            "los Usuarios de Servicios Financieros"),
        "institucion": "CONDUSEF",
        "coadyuvante": (
            "Unidad especializada (UNE) del banco, la aseguradora o la Afore"),
        "control": "CNBV/CNSF/CONSAR según institución; tribunal",
        "fundamento": (
            "En bancos, tarjetas, seguros, Afore y créditos puedes elegir: "
            "reclamar en la unidad especializada (UNE) de la institución o "
            "directamente en CONDUSEF."),
        "datos_faltan": [
            "institución financiera", "producto: tarjeta/crédito/seguro/Afore",
            "folio de reclamación en la institución",
        ],
        "siguiente_paso": (
            "Elige: reclama en la UNE de la institución y guarda el folio, "
            "que es lo que CONDUSEF recomienda hacer primero, o ve "
            "directamente a CONDUSEF. Si la UNE no resuelve, sigue "
            "CONDUSEF."),
        "competencias": [
            "queja CONDUSEF", "conciliación financiera",
            "defensa usuario banco/seguro/Afore",
        ],
        "claves": {
            11: ["clonaron tarjeta", "cargo no reconozco", "cargo no reconocido"],
            10: [
                "condusef", "clonaron mi tarjeta", "fraude bancario",
                "montadeuda", "buró de crédito", "tarjeta compra no hice",
                "banco no me devuelve", "banco no me regresa",
                "app de préstamos", "cajero tarjeta",
            ],
            9: [
                "seguro no pago", "despacho de cobranza", "banco dinero",
                "llaman despacho cobrar*", "banco cobra",
                "me cobra seguro que no pedí", "crédito que no solicité",
                "crédito que no pedí", "seguro no pag*", "seguro del coche",
                "seguro del carro", "seguro de auto",
            ],
            8: ["afore", "cobro del banco", "cajero automático", "aseguradora"],
            7: [
                "tarjeta de credito", "credito hipotecario", "banco",
                "préstamo", "intereses", "tarjeta bloqueada",
            ],
            6: [
                "tarjeta clonada", "seguro no paga", "Afore", "crédito",
                "hipoteca", "UNE del banco", "cuenta bloqueada",
                "comisión bancaria",
            ],
            5: ["tarjeta"],
        },
        "ejemplos": [
            "Me clonaron la tarjeta y el banco no devuelve",
            "La aseguradora no pagó el siniestro",
        ],
        "anti_ejemplos": [
            "Tienda no entregó producto pagado en efectivo (consumo)",
            "Extorsión de delincuentes sin banco (extorsion)",
            "Impuesto federal (impuestos_federales)",
        ],
    },
    "elecciones": {
        "nivel": "federal",
        "rol": (
            "INE — Instituto Nacional Electoral / instituto electoral local "
            "según elección"),
        "institucion": "INE u OPLE local",
        "coadyuvante": "Tribunal Electoral si hay impugnación",
        "control": "Fiscalía de delitos electorales si hay delito electoral",
        "fundamento": (
            "Credencial para votar y elecciones federales son INE; "
            "elecciones locales, instituto electoral local."),
        "datos_faltan": [
            "si es credencial o elección", "entidad y municipio",
            "sección si la sabes, sin compartirla en público",
        ],
        "siguiente_paso": (
            "Credencial y padrón en módulo INE; elección local en instituto "
            "local; delito electoral se denuncia."),
        "competencias": [
            "credencial y padrón INE", "elecciones federales INE",
            "elecciones locales OPLE", "delitos electorales fiscalía",
        ],
        "claves": {
            10: [
                "credencial para votar", "compra de votos", "delito electoral",
                "compró voto", "credencial de elector", "reponer mi ine",
                "perdí mi ine",
            ],
            9: ["padron electoral", "ine"],
            8: ["casilla"],
            7: ["votar", "elecciones"],
            6: [
                "padrón electoral", "voto", "elección local",
                "elección federal", "lista nominal", "módulo INE",
                "credencial",
            ],
        },
        "ejemplos": [
            "Perdí mi credencial para votar",
            "Ofrecieron dinero por votos en mi colonia",
        ],
        "anti_ejemplos": [
            "Acta de nacimiento (registro_civil)",
            "Licencia de conducir (transporte estatal)",
            "Pasaporte (pasaporte)",
        ],
    },
    "justicia": {
        "nivel": "estatal",
        "rol": (
            "Fiscalía del estado para denunciar delitos; Poder Judicial para "
            "juicios; defensoría pública para abogado gratuito"),
        "institucion": "Fiscalía, tribunal o defensoría, según el asunto",
        "coadyuvante": "Defensoría pública si no hay abogado",
        "control": "Consejo de la judicatura; derechos humanos si hay abuso",
        "fundamento": (
            "Juicios locales son poder judicial estatal; delitos se "
            "denuncian en fiscalía; defensa gratuita en defensoría pública."),
        "datos_faltan": [
            ("si quieres denunciar un delito, saber de un juicio o conseguir "
             "defensa gratuita"),
            "entidad y municipio",
            "número de carpeta o expediente, sin publicarlo",
        ],
        "siguiente_paso": (
            "Para un delito, denuncia en la fiscalía y pide tu número de "
            "carpeta. Para un juicio, acude al juzgado o a la defensoría "
            "pública, que es gratuita."),
        "competencias": [
            "denuncia e investigación fiscalía",
            "juicios poder judicial estatal",
            "defensa gratuita defensoría pública",
        ],
        "claves": {
            11: ["abogado gratis", "pensión alimenticia", "abogado gratuito"],
            10: [
                "denuncia penal", "carpeta de investigacion",
                "defensoria publica", "custodia de mis hijos", "perdí juicio",
                "tengo un juicio", "juicio en mi contra",
                "juicio de alimentos", "defensor público", "defensora pública",
                "pensión de los niños", "pensión de mis hijos",
            ],
            9: [
                "fiscalia", "ministerio publico", "poder judicial",
                "denuncio un fraude", "denunciar un fraude",
                "demanda de divorcio", "herencia", "testamento",
                "quieren sacar* casa", "quiere sacar* casa",
                "sin orden de un juez",
            ],
            8: [
                "juzgado", "divorcio", "denunciar un delito", "divorci*",
                "desaloj*",
            ],
            7: ["demandar", "demanda", "demandé", "sentencia"],
            6: [
                "fiscalía", "carpeta de investigación", "juicio local",
                "defensoría pública", "ministerio público",
                "tribunal superior", "fraude", "expediente", "abogado",
                "abogada",
            ],
            5: ["denunciar"],
            4: ["juicio"],
        },
        "ejemplos": [
            "Quiero denunciar un delito en la fiscalía",
            "Necesito defensoría pública para mi juicio",
        ],
        "anti_ejemplos": [
            "Robo en curso (seguridad_local 911 primero)",
            "Mordida de funcionario (corrupcion)",
            "Abuso policial (derechos_humanos y fiscalía)",
        ],
    },
    "gas": {
        "nivel": "municipal",
        "rol": "Protección Civil y Bomberos del municipio",
        "institucion": "Protección Civil municipal",
        "coadyuvante": (
            "Distribuidora de gas; PROFECO si es por cobro o litros "
            "incompletos"),
        "control": "Contraloría municipal",
        "fundamento": (
            "Una fuga es una emergencia que atienden Bomberos y Protección "
            "Civil. Cobros y tanques incompletos son asunto de consumo."),
        "datos_faltan": [
            "si huele a gas en este momento",
            "si es tanque, estacionario o gas natural", "colonia y municipio",
        ],
        "siguiente_paso": (
            "Con olor a gas: sal, no enciendas nada y llama al 911 desde "
            "afuera. Cuando sea seguro, pide revisión a tu distribuidora y "
            "guarda el folio."),
        "competencias": [
            "atención de fugas y riesgo por gas", "revisión de instalaciones",
            "canalización a consumo por cobros",
        ],
        "claves": {
            14: ["fuga de gas", "huele a gas", "olor a gas", "escape de gas"],
            9: ["boquilla de gas", "instalación de gas"],
            8: [
                "gas natural", "cilindro de gas", "tanque de gas",
                "tanque estacionario", "gas lp", "gasoducto", "pipa de gas",
                "medidor de gas", "regulador de gas", "manguera de gas",
            ],
            5: ["gas"],
        },
        "ejemplos": ["Huele a gas en el edificio", "Tengo una fuga de gas en la cocina"],
        "anti_ejemplos": [
            "El gasero me vendió un tanque incompleto (consumo)",
            "Fuga de agua en la calle (agua_municipal)",
            "Huele a gasolina junto a un ducto (hidrocarburos)",
        ],
    },
    "proteccion_civil": {
        "nivel": "municipal",
        "rol": "Protección Civil municipal",
        "institucion": "Protección Civil del municipio o alcaldía",
        "coadyuvante": "Protección Civil del estado",
        "control": "Contraloría municipal",
        "fundamento": (
            "La prevención y la primera atención de inundaciones, incendios "
            "y derrumbes corresponden a Protección Civil del municipio, con "
            "apoyo del estado."),
        "datos_faltan": [
            "si hay personas en peligro ahora", "colonia y municipio",
            "qué se dañó y desde cuándo",
        ],
        "siguiente_paso": (
            "Con peligro ahora, 911. Si ya pasó, pide a Protección Civil una "
            "inspección y su dictamen por escrito, con folio."),
        "competencias": [
            "inspección y dictamen de riesgo",
            "atención de inundaciones, incendios y derrumbes",
            "albergues y prevención",
        ],
        "claves": {
            10: [
                "mete el agua casa",
                "se metió el agua casa"],
            9: [
                "incendio", "inundó mi casa", "se inundó casa", "derrumbe",
                "deslave", "riesgo de colapso", "alud", "casa por caerse",
                "barda por caerse", "cerro desgaj*", "barda caer", "muro caer",
                "techo caer", "barda se cayó", "inunda la colonia",
            ],
            8: [
                "inundación", "inundaciones", "protección civil",
                "se inunda mi casa", "atlas de riesgo", "edificio dañado",
            ],
            7: ["bomberos", "huracán", "hundimiento", "evacua*", "se inunda"],
            6: ["grieta", "temblor", "sismo", "albergue"],
        },
        "ejemplos": [
            "Se inundó mi casa por la lluvia",
            "La barda de al lado está por caerse",
        ],
        "anti_ejemplos": [
            "Coladera tapada sin inundación en casas (drenaje)",
            "Cable caído con chispas (electricidad)",
            "Presa desbordada (agua_federal)",
        ],
    },
    "hidrocarburos": {
        "nivel": "federal",
        "rol": "Petróleos Mexicanos (Pemex)",
        "institucion": "Pemex",
        "coadyuvante": (
            "ASEA por seguridad y ambiente; Fiscalía General de la República "
            "si es un delito"),
        "control": "Órgano interno de control de Pemex",
        "fundamento": (
            "Ductos, derrames y tomas clandestinas de combustible son asunto "
            "federal."),
        "datos_faltan": [
            "lugar y referencia, sin acercarte",
            "si hay olor fuerte, fuego o personas en riesgo", "desde cuándo",
        ],
        "siguiente_paso": (
            "Aléjate, no enciendas nada y llama al 911. Después reporta a "
            "Pemex con el lugar aproximado y pide folio."),
        "competencias": [
            "reporte de derrames y ductos",
            "seguridad en instalaciones petroleras",
            "canalización a ASEA y FGR",
        ],
        "claves": {
            13: ["toma clandestina ducto", "toma clandestina de combustible"],
            12: [
                "derrame de petróleo", "derrame de combustible",
                "derrame de gasolina",
            ],
            11: [
                "huachicol*", "huele a gasolina", "olor a gasolina",
                "fuga de gasolina",
            ],
            10: ["pemex", "toma clandestina"],
            8: [
                "ducto", "petróleo", "oleoducto", "refinería",
                "pozo petrolero", "chapopote", "robo de combustible",
            ],
        },
        "ejemplos": [
            "Pemex tiene un derrame de petróleo en mi parcela",
            "Huele a gasolina junto al ducto",
        ],
        "anti_ejemplos": [
            "La gasolinera da litros incompletos (consumo)",
            "Fuga de gas en casa (gas)",
            "Fábrica que contamina el río (medio_ambiente)",
        ],
    },
    "extorsion": {
        "nivel": "estatal",
        "rol": "Fiscalía del estado, unidad antiextorsión o antisecuestro",
        "institucion": "Fiscalía del estado",
        "coadyuvante": "Denuncia anónima en el 089",
        "control": (
            "Comisión de derechos humanos o contraloría de la fiscalía, si "
            "no atienden"),
        "fundamento": (
            "La extorsión es un delito: se denuncia en la fiscalía y puede "
            "reportarse de forma anónima al 089."),
        "datos_faltan": [
            "si la amenaza es ahora", "estado donde ocurre",
            "números, cuentas o mensajes que recibiste, sin publicarlos",
        ],
        "siguiente_paso": (
            "No pagues ni des datos. Cuelga, confirma que tu familia está "
            "bien y llama al 089; si hay amenaza ahora, 911. Guarda mensajes "
            "y números para la denuncia."),
        "competencias": ["denuncia anónima 089", "investigación de extorsión en la fiscalía"],
        "claves": {
            12: [
                "extorsion*", "cobro de piso", "cobrar piso", "cobran piso",
                "derecho de piso", "secuestro virtual", "llamada secuestrado",
            ],
            11: [
                "tienen secuestrado", "me amenazan si no pago",
                "piden dinero para no hacerme daño", "matar si no pago",
                "amenaz* si no pago", "pedirnos cuota", "piden cuota",
                "cobran cuota", "cuota por dejarnos trabajar",
                "cobran por dejarme trabajar",
            ],
            10: [
                "secuestr*", "rescate", "me piden dinero por protección",
                "amenazan negocio dinero",
            ],
            9: ["fraude telefónico", "amenazan con matar familia"],
            8: ["me exigen dinero", "me piden depósito", "llamada de amenaza"],
        },
        "ejemplos": [
            "Me están extorsionando por teléfono",
            "Me quieren cobrar piso en mi negocio",
        ],
        "anti_ejemplos": [
            "Un funcionario me pidió dinero (corrupcion)",
            "Me robaron en la calle (seguridad_local)",
            "Cobranza agresiva de una app (servicios_financieros)",
        ],
    },
    "personas_desaparecidas": {
        "nivel": "estatal",
        "rol": "Fiscalía del estado y comisión de búsqueda local",
        "institucion": "Fiscalía del estado",
        "coadyuvante": (
            "Comisión de búsqueda del estado y Comisión Nacional de Búsqueda"),
        "control": (
            "Comisión de derechos humanos, si se niegan a buscar o a recibir "
            "el reporte"),
        "fundamento": (
            "La búsqueda debe empezar de inmediato. Nadie puede pedirte que "
            "esperes 72 horas."),
        "datos_faltan": [
            "dónde y cuándo fue vista por última vez", "estado y municipio",
            "foto reciente, ropa y señas, solo para la autoridad",
        ],
        "siguiente_paso": (
            "Llama ya al 911 y a la Comisión Nacional de Búsqueda, y "
            "presenta el reporte en la fiscalía. No tienes que esperar 72 "
            "horas."),
        "competencias": [
            "reporte y búsqueda inmediata", "ficha de búsqueda",
            "carpeta de investigación",
        ],
        "claves": {
            11: [
                "no aparece desde", "hija no aparece", "hijo no aparece",
                "no encuentro a mi hermana", "no encuentro a mi hija",
                "no encuentro a mi hijo", "no encuentro a mi hermano",
                "no ha regresado no contesta", "salió y no ha regresado",
                "salió y no regresó", "no regresó a casa",
                "no sabemos dónde está",
            ],
            10: [
                "desaparecid*", "desaparición", "ficha de búsqueda",
                "alerta amber", "comisión de búsqueda", "protocolo alba",
                "desapareció hermano", "desapareció hermana",
                "desapareció sobrina", "desapareció sobrino",
                "desapareció tío", "desapareció tía", "desapareció vecina",
            ],
            9: [
                "persona no localizada", "no ha regresado a casa",
                "no ha vuelto a casa", "no contesta desde",
                "no regres* contesta*",
            ],
            7: ["no sabemos nada de", "extraviad*"],
        },
        "ejemplos": ["Mi hija no aparece desde ayer", "Desapareció mi hermano"],
        "anti_ejemplos": [
            "Mi nombre no aparece en el padrón (elecciones)",
            "Se perdió mi perro (fauna)",
            "Un secuestro con llamada de rescate (extorsion)",
        ],
    },
    "violencia_familiar": {
        "nivel": "estatal",
        "rol": (
            "Fiscalía del estado y centro de justicia o de atención a "
            "víctimas"),
        "institucion": "Fiscalía del estado",
        "coadyuvante": (
            "Secretaría de las Mujeres (079, opción 1) si la víctima es "
            "mujer; DIF"),
        "control": "Comisión de derechos humanos, si la autoridad no actúa",
        "fundamento": (
            "La violencia familiar y sexual es delito, sin importar el sexo "
            "de quien la sufre o la ejerce. La fiscalía recibe la denuncia y "
            "puede dictar medidas de protección."),
        "datos_faltan": [
            "si estás en peligro ahora", "estado y municipio",
            "si hay niñas, niños o personas mayores en riesgo",
        ],
        "siguiente_paso": (
            "Con peligro ahora, 911. En un lugar seguro, pide orientación y "
            "medidas de protección; puedes denunciar en la fiscalía sin "
            "abogado."),
        "competencias": [
            "denuncia y medidas de protección", "orientación a víctimas",
            "centros de justicia y refugios",
        ],
        "claves": {
            13: ["papá le pega mamá"],
            12: [
                "esposo me golpea", "esposa me golpea", "esposo me pega",
                "esposa me pega", "marido me pega", "marido me golpea",
                "pareja me golpea", "pareja me pega", "novio me amenaza",
                "novio me pega", "me violó", "me violaron", "abuso sexual",
                "violación sexual",
            ],
            11: [
                "ex me amenaza", "ex me acosa", "violencia familiar",
                "violencia doméstica", "violencia de género", "acoso sexual",
                "violencia contra las mujeres",
            ],
            10: [
                "orden de protección", "refugio para mujeres",
                "hostigamiento sexual", "ex me sigue", "ex amenaza*",
                "ex me manda amenazas", "miedo de mi pareja",
                "miedo de mi esposo",
            ],
        },
        "ejemplos": ["Mi esposo me golpea", "Mi pareja me pegó anoche"],
        "anti_ejemplos": [
            "La policía me golpeó (derechos_humanos)",
            "Maltrato a un niño (ninez)", "Un vecino pone música alta (ruido)",
        ],
    },
    "salud_mental": {
        "nivel": "estatal",
        "rol": "Secretaría de Salud del estado, servicios de salud mental",
        "institucion": "Secretaría de Salud del estado",
        "coadyuvante": "Línea de la Vida",
        "control": "Órgano interno de control de la institución de salud",
        "fundamento": (
            "La atención en salud mental y adicciones es un servicio de "
            "salud. En una crisis, primero 911."),
        "datos_faltan": [
            "si hay peligro ahora", "estado y municipio",
            "si la persona tiene IMSS o ISSSTE",
        ],
        "siguiente_paso": (
            "Con peligro ahora, 911, y no dejes sola a la persona, salvo que "
            "esté armada o te amenace. También puedes llamar a la Línea de la "
            "Vida, de día y de noche."),
        "competencias": ["atención en crisis", "consulta de salud mental y adicciones"],
        "claves": {
            14: ["suicid*", "quitarme la vida", "quitarse la vida"],
            10: ["dejar las drogas", "dejar el alcohol", "dejar de tomar"],
            9: [
                "salud mental", "crisis emocional", "ataque de pánico",
                "necesito terapia",
            ],
            8: [
                "depresión", "deprimid*", "adicción", "adicto", "psicólogo",
                "psiquiatra", "alcoholismo", "consume drogas",
                "consumo de drogas",
            ],
            7: [
                "ansiedad", "anexo", "centro de rehabilitación", "muy triste",
                "me siento solo", "me siento sola",
            ],
            6: ["terapia"],
        },
        "ejemplos": [
            "Mi hermano tiene depresión y no sé dónde llevarlo",
            "Busco ayuda para dejar las drogas",
        ],
        "anti_ejemplos": [
            "No hay medicamento en el hospital (salud)",
            "Venta de droga en la esquina (seguridad_local)",
            "Me quiero morir de risa (no es una crisis)",
        ],
    },
    "ninez": {
        "nivel": "estatal",
        "rol": (
            "Procuraduría de protección de niñas, niños y adolescentes del "
            "estado"),
        "institucion": "Procuraduría de protección o DIF del estado",
        "coadyuvante": "DIF municipal",
        "control": "Comisión de derechos humanos, si la autoridad no actúa",
        "fundamento": (
            "La protección de niñas, niños y adolescentes en riesgo "
            "corresponde a la procuraduría de protección, junto con el DIF. "
            "El maltrato también se denuncia en la fiscalía."),
        "datos_faltan": [
            "si el niño o la niña está en peligro ahora",
            "colonia y municipio", "qué se ha visto u oído y cuándo",
        ],
        "siguiente_paso": (
            "Con peligro ahora, 911. Después reporta a la procuraduría de "
            "protección o al DIF; puedes pedir que no se den a conocer tus "
            "datos."),
        "competencias": [
            "protección de derechos de niñas y niños",
            "medidas urgentes de protección",
        ],
        "claves": {
            14: ["niños pidiendo dinero"],
            12: [
                "le pegan a un niño", "golpean a un niño", "maltrato infantil",
                "abuso infantil", "le pegan a la niña", "niño amarrado",
            ],
            11: ["niño encerrado"],
            10: [
                "niños trabajando", "trabajo infantil", "niño abandonado",
                "bebé abandonado", "omisión de cuidados", "niños pidiendo",
            ],
            9: ["niños en la calle pidiendo", "casa hogar", "bebé solo"],
            8: ["niños solos"],
            7: ["dif", "niño solo", "menor en riesgo", "adopción"],
            5: ["niños"],
        },
        "ejemplos": ["Le pegan a un niño en la casa de al lado", "Hay un bebé abandonado"],
        "anti_ejemplos": [
            "Falta de maestros (escuela)", "Pensión alimenticia (justicia)",
            "Acoso escolar (escuela)",
        ],
    },
    "seguridad_social": {
        "nivel": "federal",
        "rol": "IMSS o ISSSTE, según tu afiliación",
        "institucion": "IMSS, ISSSTE, INFONAVIT o FOVISSSTE",
        "coadyuvante": "PROFEDET, en pensiones y prestaciones del IMSS",
        "control": "Órgano interno de control de la institución",
        "fundamento": (
            "Las clínicas, incapacidades, pensiones y guarderías de "
            "derechohabientes dependen de la institución federal que da el "
            "servicio."),
        "datos_faltan": [
            "oficina, clínica o trámite",
            "folio o número de queja, si ya tienes",
        ],
        "siguiente_paso": (
            "Presenta tu queja o aclaración en la institución que te da el "
            "servicio y pide folio."),
        "competencias": [
            "atención médica a derechohabientes",
            "incapacidades, pensiones y guarderías", "semanas cotizadas",
        ],
        "claves": {
            12: ["imss", "issste"],
            11: [
                "seguro social", "patrón alta seguro",
                "no me dio de alta en el seguro",
            ],
            10: [
                "semanas cotizadas", "guardería imss", "incapacidad imss",
                "pensión del imss", "subdelegación",
            ],
            9: [
                "infonavit", "fovissste", "derechohabiente",
                "pensión por invalidez", "pensión de viudez",
            ],
            8: [
                "jubilación", "me dieron de baja del seguro",
                "número de seguridad social", "pensionado",
            ],
            5: ["incapacidad"],
        },
        "ejemplos": [
            "No me quieren atender en el seguro social",
            "El ISSSTE no me da mi pensión",
        ],
        "anti_ejemplos": [
            "Hospital del estado sin medicamento (salud)",
            "El seguro del coche no pagó (servicios_financieros)",
            "No me pagan el aguinaldo (laboral)",
        ],
    },
    "laboral": {
        "nivel": "federal",
        "rol": "PROFEDET, asesoría gratuita a personas trabajadoras",
        "institucion": (
            "PROFEDET o procuraduría de la defensa del trabajo del estado"),
        "coadyuvante": "Centro de conciliación laboral federal o del estado",
        "control": "Órgano interno de control de la institución",
        "fundamento": (
            "Según el giro de la empresa, el caso es federal o local. IMSS, "
            "Pemex, INFONAVIT, Correos y CFE son federales. PROFEDET orienta gratis y canaliza a la procuraduría del "
            "trabajo del estado cuando corresponde."),
        "datos_faltan": [
            "para quién trabajas: una empresa y su giro, o qué gobierno",
            "fecha del despido o de la falta de pago",
            "contrato, recibos o mensajes que tengas",
        ],
        "siguiente_paso": (
            "Pide asesoría gratuita pronto, porque los plazos para reclamar "
            "son cortos. No firmes una renuncia ni un finiquito que no "
            "entiendas."),
        "competencias": [
            "asesoría y representación laboral gratuita",
            "conciliación laboral", "pago de prestaciones",
        ],
        "claves": {
            10: [
                "aguinaldo", "finiquito", "me despidieron",
                "me despidió",
                "despid* injustificad*", "despido", "me corrieron",
                "corrieron del trabajo", "no me pagan sueldo",
                "no me pagan mi salario", "reparto de utilidades",
                "no me dieron utilidad*", "acoso laboral",
                "no quieren pagar sueldo", "no me pagan", "me deben quincenas",
                "me debe quincenas", "jefe debe", "no me pagan la quincena",
                "me deben mi sueldo",
            ],
            9: [
                "mi patrón", "horas extras", "vacaciones no pagadas",
                "sin contrato de trabajo", "profedet", "no dan vacaciones",
                "debe* meses sueldo",
            ],
            8: [
                "sindicato", "prestaciones de ley", "empleador",
                "obligan a renunciar", "trabajo sin contrato",
                "sin prestaciones", "mi jefe", "quincena", "mi empleo",
                "no le pagan", "no nos pagan", "quitaron la plaza",
                "no me han pagado",
            ],
            7: ["liquidación", "empresa no paga", "me dieron de baja"],
            6: ["sueldo", "salario", "patrón", "renuncia"],
        },
        "ejemplos": [
            "La empresa no me quiso pagar el aguinaldo",
            "Me despidieron estando embarazada",
        ],
        "anti_ejemplos": [
            "Semanas del IMSS que faltan (seguridad_social)",
            "Impuestos de mi sueldo (impuestos_federales)",
            "Mi empresa contamina el río (medio_ambiente)",
        ],
    },
    "medio_ambiente": {
        "nivel": "por_confirmar",
        "rol": (
            "PROFEPA, el estado o el municipio, según la fuente de "
            "contaminación"),
        "institucion": "Autoridad ambiental competente",
        "coadyuvante": "Secretaría de medio ambiente del estado",
        "control": "Órgano interno de control de la autoridad ambiental",
        "fundamento": (
            "Tala en bosques, fauna silvestre e industria de alto riesgo son "
            "federales (PROFEPA); ríos y descargas, CONAGUA; quema de basura "
            "y humo de comercios, municipio o estado."),
        "datos_faltan": [
            "qué contamina: fábrica, quema, tala o descarga",
            "lugar y horario", "si hay personas afectadas",
        ],
        "siguiente_paso": (
            "Anota lugar, fecha y hora, toma fotos sin ponerte en riesgo y "
            "presenta la denuncia ambiental. Pide folio."),
        "competencias": [
            "denuncia ambiental", "tala, fauna y descargas",
            "quema a cielo abierto y emisiones",
        ],
        "claves": {
            13: ["contamin* río", "quema* basura", "quema* llanta"],
            12: [
                "tala* árbol", "contaminando el río", "químicos arroyo",
                "químicos río", "desechos río", "desechos arroyo",
            ],
            11: [
                "tira* árboles cerro", "tira* árboles bosque",
                "derriban árboles cerro",
            ],
            10: [
                "fábrica humo", "humo de fábrica", "tala ilegal",
                "tala clandestina", "denuncia ambiental", "tira* desechos",
            ],
            9: [
                "contamina*", "tala", "fauna silvestre", "tráfico de animales",
                "profepa", "manglar", "echa humo", "deforest*", "desmont*",
                "huele a químicos", "aire contaminado",
            ],
            8: [
                "desechos tóxicos", "residuos peligrosos", "bosque",
                "incendio forestal",
            ],
            7: [
                "mina", "mal olor de la fábrica", "químicos",
                "polvo de la fábrica", "humo",
            ],
        },
        "ejemplos": [
            "Están contaminando el río con aguas de una fábrica",
            "Están talando árboles en el bosque",
        ],
        "anti_ejemplos": [
            "Rama peligrosa en mi calle (poda)", "No pasó la basura (basura)",
            "Drenaje tapado (drenaje)",
        ],
    },
    "fauna": {
        "nivel": "municipal",
        "rol": "Control animal o bienestar animal del municipio",
        "institucion": "Ayuntamiento o alcaldía",
        "coadyuvante": "Centro de salud, si hubo mordedura",
        "control": "Contraloría municipal",
        "fundamento": (
            "Los perros y gatos en la calle y el maltrato animal se atienden "
            "primero en el municipio."),
        "datos_faltan": [
            "colonia y municipio", "si alguien fue mordido",
            "si el animal tiene dueño",
        ],
        "siguiente_paso": (
            "Si hubo mordedura, lava la herida y ve hoy al centro de salud "
            "por el riesgo de rabia. Después reporta al municipio y pide "
            "folio."),
        "competencias": [
            "control y bienestar animal", "retiro de animales muertos",
            "esterilización",
        ],
        "claves": {
            11: ["mordió un perro", "perro mordió"],
            10: [
                "perro callejero", "perros callejeros", "perro bravo",
                "perro agresivo", "maltrato animal", "perro suelto", "jauría",
                "perros sueltos", "perros en la calle", "perro amarrado",
                "perro encadenado", "golpe* perro",
            ],
            9: [
                "gato callejero", "perro muerto", "animal muerto",
                "animales muertos en la calle", "perro abandonado",
                "gatos calle", "maltrat* perro", "maltrat* gato", "abejas",
            ],
            8: ["control canino", "antirrábico", "enjambre de abejas"],
            7: [
                "esterilización", "perrera", "rabia", "animales sueltos",
                "perro sin dueño", "animal herido",
            ],
            6: ["gato", "mascota"],
            5: ["perro"],
        },
        "ejemplos": ["Hay muchos perros callejeros", "Me mordió un perro en la calle"],
        "anti_ejemplos": [
            "Perro que ladra toda la noche (ruido)",
            "Venta de animales silvestres (medio_ambiente)",
            "Restaurante con cucarachas (salubridad)",
        ],
    },
    "vialidad": {
        "nivel": "municipal",
        "rol": "Tránsito o movilidad del municipio",
        "institucion": (
            "Ayuntamiento; en la Ciudad de México, dependencias centrales"),
        "coadyuvante": "Secretaría de movilidad o seguridad del estado",
        "control": "Contraloría municipal",
        "fundamento": (
            "Los semáforos, señales y agentes de tránsito de calles locales "
            "suelen ser municipales; en algunas ciudades los opera el "
            "estado."),
        "datos_faltan": ["cruce o tramo exacto", "municipio", "desde cuándo falla"],
        "siguiente_paso": (
            "Reporta el cruce exacto y pide folio. Si hay riesgo de choque "
            "ahora, avisa al 911."),
        "competencias": [
            "semáforos y señales", "infracciones y corralones",
            "ordenamiento de calles locales",
        ],
        "claves": {
            10: [
                "semáforo", "falta un tope", "poner un tope", "necesit* tope",
                "coche* abandonado*", "carro* abandonado*",
                "auto* abandonado*", "vehículo* abandonado*",
                "camioneta* abandonada*",
                "falta* tope", "pon* tope",
            ],
            9: [
                "bloque* la calle", "reja en la calle", "pluma en la calle", "apart* lugar*",
                "corralón", "cruce peligroso", "ciclovía invadida",
                "señalamiento vial", "multa injusta", "tránsito multa",
                "señal* vial", "van muy rápido",
            ],
            8: [
                "motos banqueta",
                "señal de alto", "agente de tránsito",
                "me levantaron la multa", "grúa", "parquímetro", "foto multa",
                "fotomulta", "licencia de conducir",
                "carril confinado invadido", "doble fila",
            ],
            7: [
                "me multaron", "cerr* la calle",
                "tope", "multa de tránsito", "tráfico por obra",
                "paso peatonal", "rayas del cruce", "carro* chatarra", "coche* chatarra", "estacionan en mi cochera", "multa",
            ],
        },
        "ejemplos": ["El semáforo no sirve", "La grúa se llevó mi coche sin motivo"],
        "anti_ejemplos": [
            "El policía me pidió dinero para no multarme (corrupcion)",
            "Bache en la calle (baches)",
            "El camión no respeta la parada (transporte)",
        ],
    },
    "salubridad": {
        "nivel": "estatal",
        "rol": "Autoridad sanitaria del estado (regulación sanitaria)",
        "institucion": "Secretaría de Salud del estado",
        "coadyuvante": "COFEPRIS, si es un producto o medicamento",
        "control": "Órgano interno de control de la autoridad sanitaria",
        "fundamento": (
            "La higiene de restaurantes, mercados y locales la vigila la "
            "autoridad sanitaria del estado; productos y medicamentos, "
            "COFEPRIS."),
        "datos_faltan": ["nombre y lugar del establecimiento", "fecha", "si alguien enfermó"],
        "siguiente_paso": (
            "Si alguien está grave, urgencias o 911. Después presenta la "
            "denuncia sanitaria con lugar y fecha, y pide folio."),
        "competencias": ["vigilancia sanitaria de establecimientos", "denuncia sanitaria"],
        "claves": {
            10: ["gusano comida", "carne echada a perder"],
            9: [
                "intoxic*", "comida echada a perder", "restaurante sucio",
                "alimento caducado", "comida caducada", "cocina sucia",
                "cofepris", "medicamento caducado", "puesto sucio",
                "me enfermé comida", "me enfermé comer",
                "me hizo daño la comida",
            ],
            8: [
                "rata", "cucaracha", "producto milagro", "plaga",
                "comida en mal estado", "echada a perder",
            ],
            7: [
                "salubridad", "insalubre", "restaurante insalubre",
                "fauna nociva", "rastro clandestino", "comida del restaurante",
            ],
            5: ["restaurante"],
        },
        "ejemplos": ["Hay ratas en el cine", "Me intoxiqué en un restaurante"],
        "anti_ejemplos": [
            "Basura acumulada en la calle (basura)",
            "Hospital sin medicamento (salud)",
            "Producto que no sirve (consumo)",
        ],
    },
    "curp": {
        "nivel": "federal",
        "rol": "Registro Nacional de Población (RENAPO)",
        "institucion": "RENAPO",
        "coadyuvante": "Registro Civil del estado, si el error viene del acta",
        "control": "Órgano interno de control de la Secretaría de Gobernación",
        "fundamento": (
            "La CURP es federal. Si el acta de nacimiento está bien, la "
            "corrige RENAPO; si el error está en el acta, primero hay que "
            "corregirla en el Registro Civil del estado."),
        "datos_faltan": [
            "si tu acta de nacimiento está correcta", "qué dato está mal",
            "estado donde te registraron",
        ],
        "siguiente_paso": (
            "Compara tu CURP con tu acta de nacimiento. Si el acta está "
            "bien, pide la corrección a RENAPO; si no, corrige primero el "
            "acta. No publiques tu CURP."),
        "competencias": ["corrección y consulta de CURP"],
        "claves": {
            10: ["curp"],
            9: [
                "clave única de registro", "renapo", "curp incorrecta",
                "curp duplicada", "curp biométrica",
            ],
            8: [
                "corregir curp", "curp no aparece", "curp con error",
                "curp de otra persona", "dos curp", "curp de mi hijo",
            ],
            7: ["registro de población", "cédula de identidad"],
            6: ["imprimir curp", "consultar curp"],
        },
        "ejemplos": ["Mi CURP tiene un error", "Mi CURP sale con datos de otra persona"],
        "anti_ejemplos": [
            "Mi acta de nacimiento tiene mal mi apellido (registro_civil)",
            "Mi credencial de elector venció (elecciones)",
            "Mi RFC está mal (impuestos_federales)",
        ],
    },
    "impuestos_federales": {
        "nivel": "federal",
        "rol": "Servicio de Administración Tributaria (SAT)",
        "institucion": "SAT",
        "coadyuvante": "PRODECON, defensa gratuita de contribuyentes",
        "control": (
            "Órgano interno de control del SAT; tribunal si impugnas un cobro"),
        "fundamento": (
            "El RFC, las declaraciones, las devoluciones y las multas "
            "fiscales son del SAT. PRODECON te defiende gratis."),
        "datos_faltan": [
            "trámite o tipo de multa", "fecha en que te notificaron",
            "folio, sin publicar tu RFC",
        ],
        "siguiente_paso": (
            "Guarda la notificación y su fecha, porque los plazos cuentan "
            "desde ahí. Pide ayuda gratuita a PRODECON antes de que venza."),
        "competencias": [
            "RFC, declaraciones y devoluciones",
            "defensa gratuita de contribuyentes",
        ],
        "claves": {
            10: ["devolución de impuestos", "prodecon"],
            9: [
                "sat", "rfc", "declaración anual",
                "constancia de situación fiscal", "buzón tributario",
            ],
            8: [
                "impuesto sobre la renta", "isr", "firma electrónica",
                "sellos digitales", "multa fiscal", "crédito fiscal",
            ],
            7: ["facturación", "iva", "auditoría fiscal"],
            5: ["factura", "impuestos"],
        },
        "ejemplos": [
            "El SAT me congeló la cuenta",
            "No me llega mi devolución de impuestos",
        ],
        "anti_ejemplos": [
            "Predial (predial)", "Tenencia o placas (gobierno del estado)",
            "Un funcionario del SAT me pidió mordida (corrupcion)",
        ],
    },
    "programas_sociales": {
        "nivel": "federal",
        "rol": "Secretaría de Bienestar",
        "institucion": "Secretaría de Bienestar o la dependencia del programa",
        "coadyuvante": "Módulo o delegación de Bienestar",
        "control": (
            "Órgano interno de control; Secretaría Anticorrupción si "
            "condicionan el apoyo"),
        "fundamento": (
            "Las pensiones y becas federales las paga la dependencia que "
            "opera cada programa. Los programas estatales o municipales los "
            "atiende su propio gobierno."),
        "datos_faltan": [
            "nombre del programa", "estado y municipio",
            "desde cuándo falta el pago",
        ],
        "siguiente_paso": (
            "Acude al módulo del programa con tu comprobante y pide folio de "
            "la aclaración. Todo trámite es gratuito."),
        "competencias": ["pensiones y apoyos federales", "aclaración de pagos"],
        "claves": {
            12: [
                "pensión del bienestar", "pensión bienestar",
                "tarjeta del bienestar", "beca benito juárez",
                "beca rita cetina", "jóvenes construyendo el futuro",
                "sembrando vida",
            ],
            10: [
                "banco del bienestar", "apoyo del bienestar",
                "pensión adultos mayores",
            ],
            9: [
                "dif atender", "dif quier* atender", "dif atiende*", "dif despensa*", "despensa* dif",
                "terapia* dif", "dif terapia*", "cita* dif", "trámite* dif",
                "apoyo* dif", "dif apoyo*", "consulta* dif",
                "programa social", "programas sociales", "bienestar",
                "apoyo de adulto mayor", "apoyo adultos mayores",
                "apoyo no llega", "depositaron la beca",
                "depositaron la pensión", "depositaron el apoyo",
            ],
            8: [
                "apoyo del gobierno", "servidores de la nación",
                "beca del gobierno", "padrón de beneficiarios", "despensa",
            ],
            7: ["adulto mayor"],
            6: ["pensión", "beca"],
        },
        "ejemplos": [
            "A mi abuelita no le llega la pensión del bienestar",
            "No me depositaron la beca",
        ],
        "anti_ejemplos": [
            "Me condicionaron el apoyo por mi voto (elecciones)",
            "Pensión del IMSS (seguridad_social)",
            "Pensión alimenticia (justicia)",
        ],
    },
    "pasaporte": {
        "nivel": "federal",
        "rol": "Secretaría de Relaciones Exteriores (SRE)",
        "institucion": "SRE",
        "coadyuvante": "Oficina de pasaportes o consulado",
        "control": "Órgano interno de control de la SRE",
        "fundamento": (
            "Los pasaportes y la atención consular son de la Secretaría de "
            "Relaciones Exteriores."),
        "datos_faltan": [
            "si estás en México o en el extranjero",
            "si es primera vez, renovación o pérdida",
        ],
        "siguiente_paso": (
            "Haz la cita solo en el sitio oficial de la SRE. Las citas no se "
            "venden."),
        "competencias": ["pasaportes", "protección consular"],
        "claves": {
            10: ["pasaporte"],
            9: ["consulado", "embajada"],
            8: [
                "doble nacionalidad", "cita de pasaporte", "renovar pasaporte",
                "relaciones exteriores", "protección consular", "visa",
            ],
            7: [
                "naturalización", "nacionalidad", "deportado",
                "mexicano detenido en el extranjero", "apostilla",
                "migrante en estados unidos", "repatriación",
            ],
            6: ["viajar a estados unidos"],
        },
        "ejemplos": ["Quiero sacar mi pasaporte", "Necesito ayuda del consulado"],
        "anti_ejemplos": [
            "Acta de nacimiento (registro_civil)", "CURP con error (curp)",
            "Migrantes detenidos con abuso (derechos_humanos)",
        ],
    },
    "correos": {
        "nivel": "federal",
        "rol": "Correos de México (Servicio Postal Mexicano)",
        "institucion": "Correos de México",
        "coadyuvante": "PROFECO, si fue una paquetería privada",
        "control": "Órgano interno de control de Correos de México",
        "fundamento": (
            "Los envíos de Correos de México se reclaman a esa institución; "
            "los de paqueterías privadas, a la empresa y luego a PROFECO."),
        "datos_faltan": [
            "si fue Correos de México o una paquetería privada",
            "número de guía", "fecha de envío",
        ],
        "siguiente_paso": (
            "Presenta la reclamación con tu número de guía y pide folio."),
        "competencias": ["envíos y reclamaciones postales"],
        "claves": {
            11: [
                "correos de méxico", "oficina de correos", "sepomex",
                "servicio postal",
            ],
            10: ["cartero"],
            9: ["telegrama", "código postal incorrecto", "mexpost"],
            8: [
                "paquete perdido", "carta certificada", "número de guía",
                "giro postal",
            ],
            7: [
                "estampilla", "buzón de correo", "envío postal",
                "correspondencia",
            ],
            6: ["paquete"],
        },
        "ejemplos": [
            "En la oficina de correos perdieron mi paquete",
            "El cartero no pasa por mi calle",
        ],
        "anti_ejemplos": [
            "Compré por internet y no llegó (consumo)",
            "Correo electrónico (telecom)", "Telegrama de despido (laboral)",
        ],
    },
    "discriminacion": {
        "nivel": "federal",
        "rol": (
            "Organismo público contra la discriminación, federal o del estado"),
        "institucion": "Organismo contra la discriminación",
        "coadyuvante": (
            "Comisión de derechos humanos, si discriminó una autoridad"),
        "control": "Órgano interno de control del organismo",
        "fundamento": (
            "Si discriminó una autoridad, la queja va a la comisión de "
            "derechos humanos. Si fue una empresa o persona, a un organismo "
            "contra la discriminación. El nombre del organismo federal está "
            "por confirmar en fuente oficial."),
        "datos_faltan": [
            "quién discriminó: autoridad, empresa o persona", "lugar y fecha",
            "si hay testigos o mensajes",
        ],
        "siguiente_paso": (
            "Escribe qué te dijeron, quién y cuándo, y guarda pruebas. La "
            "queja es gratuita."),
        "competencias": ["queja por discriminación"],
        "claves": {
            10: ["discrimin*", "conapred"],
            9: [
                "racismo", "homofobia", "xenofobia", "por mis tatuajes",
                "por mi color de piel", "por mi religión", "por mi edad",
            ],
            8: [
                "no me dejaron entrar por", "me negaron el servicio por",
                "por ser indígena", "por ser gay", "por mi discapacidad",
                "por mi orientación", "por embarazada",
            ],
            7: ["me corrieron por ser", "racista", "homofóbico", "burlas por mi"],
        },
        "ejemplos": [
            "Me discriminaron por ser gay",
            "No me dejaron entrar por mi discapacidad",
        ],
        "anti_ejemplos": [
            "Me despidieron embarazada (laboral)",
            "La policía me golpeó (derechos_humanos)",
            "Acoso escolar (escuela)",
        ],
    },
    "carreteras_estatales": {
        "nivel": "estatal",
        "rol": (
            "Secretaría de infraestructura u obras del estado, o junta de "
            "caminos"),
        "institucion": "Gobierno del estado",
        "coadyuvante": "Ayuntamiento, en tramos dentro de zona urbana",
        "control": "Contraloría del estado",
        "fundamento": (
            "Las carreteras y caminos estatales los conserva el gobierno del "
            "estado; las federales, la SICT."),
        "datos_faltan": [
            "nombre o número de la carretera", "kilómetro o poblados cercanos",
            "estado",
        ],
        "siguiente_paso": (
            "Reporta con kilómetro o referencia y pide folio. Si hay riesgo "
            "de accidente ahora, 911."),
        "competencias": ["conservación de carreteras estatales y caminos rurales"],
        "claves": {
            30: ["bache en la carretera estatal", "hoyo en la carretera estatal"],
            20: ["carretera estatal", "carretera del estado"],
            14: ["camino estatal", "camino del estado", "autopista estatal"],
            9: ["camino rural", "camino saca cosechas", "terracería", "brecha"],
            8: [
                "camino vecinal", "puente estatal", "camino a la comunidad",
                "libramiento estatal", "camino a mi pueblo",
                "camino al pueblo", "camino al rancho",
            ],
            7: ["junta de caminos", "entronque estatal", "puente vehicular"],
        },
        "ejemplos": [
            "Hay un bache en la carretera estatal",
            "El camino rural está intransitable",
        ],
        "anti_ejemplos": [
            "Carretera federal o autopista (carreteras_federales)",
            "Bache en mi calle (baches)", "Semáforo descompuesto (vialidad)",
        ],
    },
}
