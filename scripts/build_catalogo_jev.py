#!/usr/bin/env python3
"""Genera catalogo_jev.json reproducible desde competencia + personas + nodos.

Jev (TypeSafe) vía OpenRouter solo decide tema/nivel/urgencia/riesgo con
opciones acotadas. Los hechos (funcionario, contacto, fuente) salen de este
catálogo verificado. Nunca inventa titulares/correos/cuentas.
"""
import gzip, hashlib, json, os, re, sys, unicodedata
from collections import Counter, defaultdict

RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "src"))
from mcp_ciudadano_mexico.competencia import TEMAS  # noqa: E402

VERSION = "0.5.0"
GENERADO = "2026-12-24"

# Extensión detallada es-MX por tema: sinónimos, ejemplos, anti-ejemplos.
EXT = {
 "agua_municipal": dict(sinonimos=["corte de agua","se fue el agua","no sale agua","presión baja de agua","agua turbia","agua sucia","llave sin agua","tinaco vacío","cisterna vacía","medidor de agua","recibo de agua","cobro de agua","toma clandestina","válvula rota","chorro de agua en la calle","encharcamiento por fuga","pipa","llenado de tinaco","suministro de agua","red de agua potable","desabasto de agua","tandeo","agua cortada","reconexión de agua","fuga en banqueta","fuga en toma domiciliaria"],
   ejemplos=["No hay agua en mi casa desde ayer","Hay una fuga enorme en la esquina y se está desperdiciando el agua","El agua sale turbia y con tierra","Necesitamos una pipa porque cortaron el suministro"],
   anti=["El río está contaminado por una fábrica (agua_federal)","No hay luz en mi casa (electricidad)","El drenaje huele a aguas negras (drenaje)"],
   competencias=["suministro de agua potable domiciliario","reparación de fugas en red local","pipas y tandeo","tomas domiciliarias y medidores","cobro del servicio local de agua"]),
 "drenaje": dict(sinonimos=["coladera","alcantarilla","registro tapado","se regresa el drenaje","olor a drenaje","aguas residuales","saneamiento","colector tapado","desagüe tapado","inundación por coladera","socavón por drenaje","tapa de coladera rota","sin tapa de alcantarilla","brota agua sucia","drenaje colapsado","fosa séptica","letrina","canal de aguas negras"],
   ejemplos=["La coladera está tapada y se inunda la calle","Brota aguas negras frente a mi casa","Se regresa el drenaje al baño"],
   anti=["Fuga de agua potable limpia (agua_municipal)","Inundación por río desbordado (agua_federal/protección civil)","Basura acumulada en la esquina (basura)"],
   competencias=["desazolve de alcantarillado local","reparación de colectores y registros","atención de aguas negras en vía pública","tapas de coladera"]),
 "alumbrado": dict(sinonimos=["lámpara apagada","foco de la calle","luz de la calle","poste de luz apagado","luminaria fundida","luminaria parpadea","calle sin luz","parque oscuro","alumbrado dañado","cable de luminaria","fotocelda","lámpara rota","no prenden las luces de la calle","oscuridad en la calle","luminaria led apagada","brazo de luminaria caído"],
   ejemplos=["La luminaria de mi calle lleva una semana apagada","Todo el parque está oscuro porque no prenden las lámparas","El poste sin luz deja la esquina insegura"],
   anti=["Apagón en mi casa y vecinos sin electricidad (electricidad/CFE)","Recibo de luz caro (electricidad)","Cable caído con chispas (electricidad, riesgo 911)"],
   competencias=["alumbrado público de calles y parques","reparación y reposición de luminarias","reporte por poste y circuito de alumbrado"]),
 "baches": dict(sinonimos=["hoyo en el pavimento","cráter en la calle","pavimento hundido","asfalto roto","calle destrozada","banqueta levantada","guarnición rota","tope dañado","reencarpetado","pavimentación","calle sin pavimentar","socavón en calle local","grieta en la calle","adoquín levantado","daño a mi llanta por bache","suspensión dañada por hoyo"],
   ejemplos=["Hay un bache enorme que ya dañó dos llantas","La banqueta está rota y no pasa la silla de ruedas","La calle está destrozada desde las lluvias"],
   anti=["Bache en autopista federal (carreteras_federales)","Fuga de agua que rompió el pavimento (agua_municipal primero)","Banqueta invadida por un puesto (parques_mercados)"],
   competencias=["bacheo de calles locales","banquetas y guarniciones","pavimentación local","señalización vial local cuando aplica"]),
 "basura": dict(sinonimos=["no recogieron la basura","camión recolector no pasó","bolsas de basura en la calle","basurero","tiradero","escombro tirado","residuos acumulados","contenedor desbordado","mal olor por basura","animales muertos en la calle","barrido de calle","limpia pública","recolección de residuos","separación de basura","punto de acopio saturado","llantas tiradas","muebles tirados en la calle"],
   ejemplos=["El camión de la basura no pasó en toda la semana","Hay un tiradero clandestino de escombro en el lote","Las bolsas llevan días y ya hay mal olor"],
   anti=["Quema de basura de una fábrica (medio ambiente estatal/federal según fuente)","Drenaje tapado por basura (drenaje)","Parque abandonado sin basura (parques_mercados)"],
   competencias=["recolección de residuos sólidos urbanos","limpia y barrido","tiraderos clandestinos locales","contenedores y acopio"]),
 "seguridad_local": dict(sinonimos=["me robaron","asalto a mano armada","cristalazo","robo de auto","robo a casa habitación","pandillas","venta de droga en la esquina","disparos","balazos","extorsión telefónica","cobro de piso","secuestro","persona desaparecida","violencia familiar","acoso en la calle","patrullaje","cámara de seguridad municipal","botón de pánico","alumbrado inseguro por delincuencia","no llega la patrulla"],
   ejemplos=["Nos asaltaron en la esquina y nunca pasa la patrulla","Hay venta de droga afuera de la escuela","Escuchamos balacera anoche"],
   anti=["Me pidieron mordida en un trámite (corrupcion)","La policía me golpeó (derechos_humanos y fiscalía)","Ruido de fiesta sin delito (ruido)"],
   competencias=["prevención y patrullaje local","atención de emergencias 911","canalización a fiscalía para denuncia de delito"]),
 "escuela": dict(sinonimos=["falta de maestros","maestro faltó","sin clases","escuela sin agua","baños de la escuela","techo de la escuela","inscripciones","cuotas escolares","acoso escolar","bullying","uniformes","útiles escolares","beca escolar","comedor escolar","transporte escolar","kínder","preescolar","preparatoria pública","universidad pública","certificado de estudios","revalidación de estudios"],
   ejemplos=["En la primaria no hay maestro de tercer grado","La escuela no tiene agua en los baños","No me dejan inscribir a mi hija"],
   anti=["Parque junto a la escuela abandonado (parques_mercados)","Venta de droga afuera de la escuela (seguridad_local)","Fuga de agua en la calle de la escuela (agua_municipal)"],
   competencias=["operación de educación básica estatal","plantilla docente y cupo","infraestructura escolar según sostenimiento","inscripción y permanencia"]),
 "salud": dict(sinonimos=["sin medicamentos","farmacia sin medicina","cita tardada","no me atienden","urgencias saturadas","ambulancia no llega","cirugía programada cancelada","falta de doctores","clínica cerrada","centro de salud","vacunas","dengue","fumigación","perros callejeros enfermos","intoxicación alimentaria","restaurante insalubre","agua contaminada en casa","salud mental","adicciones","embarazo sin atención"],
   ejemplos=["En el hospital no hay medicamento para mi tratamiento","Llevo meses esperando cita con especialista","La ambulancia nunca llegó"],
   anti=["Basura acumulada que atrae moscas (basura, con riesgo sanitario)","Ruido que no deja dormir (ruido)","Falta de agua potable en la colonia (agua_municipal)"],
   competencias=["atención hospitalaria según institución","abasto de medicamentos de la institución","citas y urgencias","salud pública estatal"]),
 "transporte": dict(sinonimos=["camión tardado","microbús","combi","ruta suspendida","chofer imprudente","tarifa del pasaje","aumento al pasaje","estación cerrada","metro detenido","metrobús saturado","paradero inseguro","semáforo descompuesto","tráfico por obra","carril confinado invadido","ciclovía invadida","taxi pirata","mototaxi","transporte escolar","línea de metro","transbordo"],
   ejemplos=["El camión de la ruta ya no pasa por la colonia","El semáforo lleva días descompuesto y hay choques","Subieron la tarifa sin aviso"],
   anti=["Bache en calle local (baches)","Caseta de autopista federal (carreteras_federales)","Alumbrado apagado en el paradero (alumbrado)"],
   competencias=["transporte público estatal/metropolitano","rutas, tarifas y frecuencia","movilidad y vialidad según nivel","semáforos según jurisdicción"]),
 "corrupcion": dict(sinonimos=["mordida","soborno","me pidieron dinero","pago por debajo del agua","gestor que cobra por trámite gratuito","funcionario corrupto","desvío de dinero público","obra fantasma","nepotismo","conflicto de interés","licitación amañada","enriquecimiento ilícito","tráfico de influencias","cobro indebido de un servidor","me condicionaron el apoyo","programa social condicionado"],
   ejemplos=["Me pidieron mordida para darme la licencia","El funcionario quiere dinero para agilizar mi trámite","La obra se pagó y nunca se hizo"],
   anti=["Cobro de predial que creo incorrecto sin pedir dinero (predial)","Extorsión de delincuentes, no funcionario (seguridad_local/fiscalía)","Trámite lento sin soborno (tema del trámite)"],
   competencias=["control interno de la institución señalada","denuncia administrativa","canalización a fiscalía anticorrupción si hay delito","auditoría del gasto público"]),
 "licencias_locales": dict(sinonimos=["abrir negocio","tienda nueva","permiso para vender","puesto en la calle","comercio ambulante","licencia comercial","renovación de licencia","clausuraron mi negocio","uso de suelo comercial","construir un cuarto","remodelación sin permiso","obra sin licencia","anuncio espectacular","letrero comercial","horario de bar","venta de alcohol","giro comercial","dictamen de protección civil local"],
   ejemplos=["Quiero abrir una tienda y no sé qué licencia necesito","Clausuraron mi negocio sin dejarme el acta","El vecino construye sin permiso y tapa mi ventana"],
   anti=["Me pidieron mordida por la licencia (corrupcion)","Ruido del bar de junto (ruido)","Impuesto federal del negocio (hacienda federal)"],
   competencias=["licencias de funcionamiento","uso de suelo y construcción local","comercio en vía pública","inspección y clausura local"]),
 "ruido": dict(sinonimos=["música a todo volumen","fiesta ruidosa","vecino escandaloso","bocinas en la calle","bar con ruido","taller ruidoso","alarma que suena toda la noche","perro que ladra toda la noche","cohetes","pirotecnia","ruido de obra de madrugada","concierto sin permiso","decibeles"],
   ejemplos=["El bar de junto pone música fuerte hasta las 3 de la mañana","Mi vecino hace fiesta toda la noche cada fin de semana"],
   anti=["Balacera o disparos (seguridad_local)","Ruido de avión o aeropuerto federal (transporte federal)","Obra sin licencia sin ruido (licencias_locales)"],
   competencias=["inspección de ruido vecinal y comercial","reglamento municipal de ruido","horarios de establecimientos"]),
 "poda": dict(sinonimos=["árbol peligroso","rama sobre cables","árbol seco","tronco podrido","raíces levantan banqueta","árbol tapa la luminaria","árbol caído bloquea calle","tala de árbol","derribo de árbol","plaga en árboles","muérdago","jardín público descuidado","pasto crecido en parque"],
   ejemplos=["La rama del árbol está sobre los cables y puede caer","El árbol seco amenaza con caerse en la calle"],
   anti=["Árbol caído sobre cable eléctrico con chispas (electricidad/911)","Parque abandonado en general (parques_mercados)","Banqueta rota sin árbol (baches)"],
   competencias=["dictamen y poda de arbolado urbano","retiro de árbol caído en vía pública","mantenimiento de áreas verdes"]),
 "predial": dict(sinonimos=["impuesto de la casa","pago de predial","adeudo de predial","descuento de predial","valor catastral","avalúo catastral","traslado de dominio municipal","constancia de no adeudo","recargo de predial","predial cobrado doble","catastro municipal","manifiesto catastral"],
   ejemplos=["Me cobraron el predial dos veces","Quiero saber cuánto debo de predial sin ir a la tesorería"],
   anti=["Recibo de agua caro (agua_municipal)","Impuesto sobre la renta federal (hacienda federal)","Me pidieron mordida en tesorería (corrupcion)"],
   competencias=["cobro y estado de cuenta de predial","catastro según entidad","aclaración de cobros municipales"]),
 "registro_civil": dict(sinonimos=["acta certificada","copia de acta","error en mi acta","nombre mal escrito en acta","acta de divorcio","acta de defunción","registro de bebé","reconocimiento de hijo","CURP incorrecta","CURP no aparece","identidad","oficialía del registro civil","matrimonio civil","constancia de soltería"],
   ejemplos=["Mi acta de nacimiento tiene mal mi apellido","Necesito el acta de defunción de mi padre","Mi CURP sale con datos de otra persona"],
   anti=["Credencial para votar INE (elecciones, instituto electoral)","Pasaporte (relaciones exteriores federal)","Licencia de conducir (transporte estatal)"],
   competencias=["actas del registro civil estatal","correcciones administrativas de actas","oficialías locales","CURP por canal federal"]),
 "carreteras_federales": dict(sinonimos=["autopista","caseta de cobro","peaje","libramiento federal","puente federal","derrumbe en carretera","accidente en autopista","señalización carretera","acotamiento","bache en autopista","tráiler accidentado","bloqueo carretero","kilómetro de carretera","vialidad federal","CAPUFE","SICT"],
   ejemplos=["Hay un bache peligroso en la autopista federal","Un derrumbe bloquea la carretera federal"],
   anti=["Bache en mi calle (baches municipal)","Semáforo descompuesto en avenida local (transporte)","Camión urbano que no pasa (transporte)"],
   competencias=["conservación de carreteras federales","casetas y tramos CAPUFE","seguridad vial carretera con Guardia Nacional"]),
 "electricidad": dict(sinonimos=["se fue la luz","apagón en la colonia","sin electricidad","voltaje bajo","variación de voltaje","transformador explotó","cable eléctrico caído","poste de CFE caído","medidor de luz","recibo de CFE","cobro excesivo de luz","reconexión de luz","contrato de luz","diablito","robo de energía","chispas en cables"],
   ejemplos=["Se fue la luz en toda la cuadra desde anoche","Hay un cable caído echando chispas","Mi recibo de CFE llegó altísimo"],
   anti=["Luminaria de la calle apagada pero hay luz en casas (alumbrado)","Internet caído (telecom)","Árbol sobre cables sin chispas (poda con aviso a CFE)"],
   competencias=["suministro eléctrico CFE","fallas y reconexión","riesgo eléctrico en vía pública","aclaración de recibo"]),
 "telecom": dict(sinonimos=["sin señal de celular","internet lento","fibra cortada","cable de internet caído","cobro de telefonía","plan de celular","portabilidad","roaming","antena de telefonía","radio comunitaria","televisión abierta","proveedor no responde","falla de internet","modem sin servicio"],
   ejemplos=["Llevo tres días sin internet y el proveedor no resuelve","Me cobran un plan que ya cancelé"],
   anti=["Sin luz eléctrica (electricidad)","Página del gobierno caída (gobierno digital, institución dueña)","Estafa telefónica de delincuentes (seguridad_local/fiscalía)"],
   competencias=["regulación de telecomunicaciones IFT","queja de consumo PROFECO","falla del proveedor con folio previo"]),
 "agua_federal": dict(sinonimos=["río contaminado","presa","lago","cuenca","concesión de pozo","descarga industrial al río","extracción ilegal de agua","zona federal de río","inundación por presa","canal de riego federal","distrito de riego","aguas nacionales","playa contaminada","manglar destruido"],
   ejemplos=["Una fábrica descarga desechos al río","Están extrayendo agua del pozo sin concesión"],
   anti=["Fuga de agua potable en mi calle (agua_municipal)","Drenaje tapado en la colonia (drenaje)","Basura en la playa por visitantes (basura municipal)"],
   competencias=["aguas nacionales y concesiones CONAGUA","descargas a cuerpos federales","presas y distritos de riego"]),
 "derechos_humanos": dict(sinonimos=["abuso policial","detención injusta","tortura","discriminación de autoridad","negaron atención por discriminación","violencia institucional","desaparición forzada","represión de protesta","censura de autoridad","preso sin proceso","migrantes detenidos con abuso","violencia contra mujeres por autoridad"],
   ejemplos=["La policía detuvo a mi hijo sin motivo y lo golpeó","En la oficina pública me discriminaron y no me atendieron"],
   anti=["Robo por particulares (seguridad_local/fiscalía)","Mordida en trámite (corrupcion)","Mal servicio sin abuso de autoridad (tema del servicio)"],
   competencias=["queja ante comisión de derechos humanos competente","medidas de protección y recomendación","canalización a fiscalía si hay delito"]),
 "transparencia": dict(sinonimos=["quiero saber cuánto gastaron","contratos del gobierno","sueldos de funcionarios","información del ayuntamiento","documentos públicos","plataforma nacional de transparencia","me negaron información","datos abiertos","presupuesto municipal","obra pública costo","directorio de funcionarios"],
   ejemplos=["Quiero los contratos de la obra de mi colonia","Me negaron la información del gasto municipal"],
   anti=["Denunciar mordida (corrupcion)","Pedir un servicio, no información (tema del servicio)","Datos personales de un funcionario (no se publican)"],
   competencias=["solicitud de información al sujeto obligado","recurso ante órgano garante","datos abiertos y directorio institucional"]),
 "parques_mercados": dict(sinonimos=["parque sucio","juegos infantiles rotos","cancha abandonada","mercado sucio","puesto invadiendo banqueta","vendedores ambulantes bloquean paso","baños del mercado","plaza pública dañada","fuente sin funcionar","grafiti en parque","perros sueltos en parque","invasión de área verde","camellón descuidado"],
   ejemplos=["Los juegos del parque están rotos y peligrosos","Los puestos invaden toda la banqueta del mercado"],
   anti=["Basura acumulada sin recoger (basura)","Luminaria del parque apagada (alumbrado)","Poda de árbol del parque (poda)"],
   competencias=["mantenimiento de parques y plazas","administración de mercados municipales","vía pública y comercio ambulante local"]),
 "consumo": dict(sinonimos=["garantía","devolución","reembolso","tienda no cumple","precio no respetado","publicidad engañosa","cobro indebido comercial","producto defectuoso","servicio no prestado","contrato de adhesión","cancelar servicio comercial","queja contra proveedor"],
   ejemplos=["La tienda no respetó la garantía de la lavadora","Compré en línea y nunca entregaron"],
   anti=["Cargo bancario no reconocido (servicios_financieros)","Cobro de predial (predial)","Recibo de luz CFE (electricidad, PROFECO coadyuvante)"],
   competencias=["queja y conciliación PROFECO","garantías y publicidad","verificación a proveedores"]),
 "servicios_financieros": dict(sinonimos=["cargo no reconocido","tarjeta clonada","banco","seguro no paga","Afore","crédito","hipoteca","UNE del banco","fraude bancario","cuenta bloqueada","comisión bancaria"],
   ejemplos=["Me clonaron la tarjeta y el banco no devuelve","La aseguradora no pagó el siniestro"],
   anti=["Tienda no entregó producto pagado en efectivo (consumo)","Extorsión de delincuentes sin banco (seguridad_local)","Impuesto federal (hacienda)"],
   competencias=["queja CONDUSEF tras UNE","conciliación financiera","defensa usuario banco/seguro/Afore"]),
 "elecciones": dict(sinonimos=["credencial para votar","padrón electoral","casilla","voto","elección local","elección federal","compra de votos","delito electoral","lista nominal","módulo INE"],
   ejemplos=["Perdí mi credencial para votar","Ofrecieron dinero por votos en mi colonia"],
   anti=["Acta de nacimiento (registro_civil)","Licencia de conducir (transporte estatal)","Pasaporte (federal relaciones exteriores)"],
   competencias=["credencial y padrón INE","elecciones federales INE","elecciones locales OPLE","delitos electorales fiscalía"]),
 "justicia": dict(sinonimos=["fiscalía","denuncia penal","carpeta de investigación","juzgado","juicio local","defensoría pública","abogado gratuito","ministerio público","tribunal superior","sentencia"],
   ejemplos=["Quiero denunciar un delito en la fiscalía","Necesito defensoría pública para mi juicio"],
   anti=["Robo en curso (seguridad_local 911 primero)","Mordida de funcionario (corrupcion)","Abuso policial (derechos_humanos y fiscalía)"],
   competencias=["denuncia e investigación fiscalía","juicios poder judicial estatal","defensa gratuita defensoría pública"]),
}

# Persona -> temas Jev (solo enlace de competencia, no inventa funciones nuevas)
PERSONA_TEMAS = {
 "sener": ["electricidad"], "sict": ["carreteras_federales", "transporte"],
 "sep": ["escuela"], "salud": ["salud"], "anticorrupcion": ["corrupcion", "transparencia"],
 "atdt": ["telecom"], "cndh": ["derechos_humanos"], "fgr": ["seguridad_local", "corrupcion"],
 "sspc": ["seguridad_local"], "semarnat": ["agua_federal", "poda", "ruido"],
 "sedatu": ["licencias_locales", "predial"], "segob": ["derechos_humanos", "registro_civil"],
 "shcp": ["predial"], "inegi": ["transparencia"], "scjn": ["derechos_humanos","justicia"],
 "profeco":["consumo","telecom"],"condusef":["servicios_financieros"],"ine":["elecciones"],
 "transparencia-pueblo":["transparencia"],"cndh":["derechos_humanos"],"fgr":["justicia","seguridad_local","corrupcion"],
 "conagua":["agua_federal"],"cfe":["electricidad"],"crt":["telecom"],"profepa":["agua_federal","poda","ruido"],
 "cofepris":["salud"],"imss":["salud"],"issste":["salud"],"prodecon":["predial"],"ifdp":["justicia"],
 "profedet":["justicia"],"conamed":["salud"],"diputados":["transparencia"],"senado":["transparencia"],
}
MUNICIPAL_TEMAS = ["agua_municipal","drenaje","alumbrado","baches","basura","seguridad_local",
 "licencias_locales","ruido","poda","predial","parques_mercados","corrupcion","transparencia","escuela","transporte"]
NEZA_AREA_TEMAS = {"odapas":["agua_municipal","drenaje"],"servicios-publicos":["alumbrado","basura","parques_mercados"],
 "obras-publicas":["baches"],"seguridad":["seguridad_local"],"movilidad":["transporte"],
 "desarrollo-urbano":["licencias_locales"],"medio-ambiente":["ruido","poda"],
 "contraloria":["corrupcion"],"transparencia":["transparencia"],"tesoreria":["predial"],
 "educacion":["escuela"],"derechos-humanos":["derechos_humanos"]}

def slug(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "sin-rol"

def contacto_norm(c):
    c = c or {}
    email = c.get("email")
    return {"email_institucional": email,
            "email_estado": "verificado" if email else "pendiente_verificacion",
            "telefono_institucional": c.get("telefono"),
            "sitio_oficial": c.get("sitio"),
            "formulario_oficial": c.get("formulario"),
            "cuenta_publica_institucional": c.get("cuenta_publica_institucional"),
            "cuenta_estado": "verificado" if c.get("cuenta_publica_institucional") else "pendiente_verificacion",
            "nota": c.get("nota")}

def main():
    personas_doc = json.load(open(os.path.join(RAIZ, "src/mcp_ciudadano_mexico/personas.json"), encoding="utf-8"))
    personas = personas_doc["personas"]
    with gzip.open(os.path.join(RAIZ, "src/mcp_ciudadano_mexico/catalogo_nacional.json.gz"), "rt", encoding="utf-8") as f:
        nacional = json.load(f)
    nodos = nacional["nodos_federales_estatales"] + nacional["municipios"] + nacional["colonias"]
    nodo_por_id = {n["id"]: n for n in nodos}

    # Funcionarios: 98 personas + titulares solo-en-nodo (prioritarios verificados)
    funcionarios, ids_persona = [], set()
    for p in personas:
        ids_persona.add(p["id"])
        temas = PERSONA_TEMAS.get(p["id"], [t for t in (p.get("temas") or []) if t in TEMAS])
        if p["nivel"] == "municipal" and "area-" not in p["id"]:
            temas = MUNICIPAL_TEMAS
        for k, v in NEZA_AREA_TEMAS.items():
            if p["id"].endswith(k):
                temas = v
        if p["nivel"] == "estatal" and not temas:
            temas = ["escuela","salud","transporte","registro_civil","derechos_humanos","seguridad_local"]
        if p["id"].endswith("-congreso"): temas = ["transparencia","corrupcion"]
        if p["id"].endswith("-judicial"): temas = ["justicia","derechos_humanos"]
        if "seceducacion" in p["id"]: temas = ["escuela"]
        if "secsalud" in p["id"]: temas = ["salud"]
        if "secseguridad" in p["id"]: temas = ["seguridad_local"]
        if "secmovilidad" in p["id"]: temas = ["transporte"]
        if "contraloria" in p["id"]: temas = ["corrupcion","transparencia"]
        funcionarios.append({
            "id": p["id"], "nombre": p["nombre"], "rol": p["rol"], "rol_id": slug(p["rol"]),
            "institucion": p["institucion"], "nivel": p["nivel"], "poder": p.get("poder"),
            "territorio": p.get("territorio"), "tema_catalogo": p.get("tema"),
            "temas_jev": temas, "nodo_id": p["id"] if p["id"] in nodo_por_id else None,
            "en_personas_json": True, "desde": p.get("desde"),
            "foto": p.get("foto"), "contacto": contacto_norm(p.get("contacto")),
            "fuente": p.get("fuente"), "fuente_url": p.get("fuente_url"),
            "verificado_en": p.get("verificado_en"), "origen": p.get("origen")})
    for n in nodos:
        if n.get("titular") and n["id"] not in ids_persona:
            funcionarios.append({
                "id": n["id"], "nombre": n["titular"], "rol": n.get("rol"), "rol_id": slug(n.get("rol")),
                "institucion": n.get("nombre"), "nivel": n["nivel"], "poder": n.get("poder"),
                "territorio": n.get("territorio"), "tema_catalogo": None,
                "temas_jev": MUNICIPAL_TEMAS if n["nivel"] == "municipal" else [],
                "nodo_id": n["id"], "en_personas_json": False, "desde": None,
                "foto": n.get("foto"), "contacto": contacto_norm(n.get("contacto")),
                "fuente": n.get("fuente"), "fuente_url": n.get("fuente_url"),
                "verificado_en": n.get("verificado_en"), "origen": "catalogo_nacional nodo con titular verificado",
                "nota": n.get("nota")})
    func_por_id = {f["id"]: f for f in funcionarios}

    # Temas Jev
    temas = []
    for tid, (nivel, rol, inst, coad, control, fund, faltan, sig, claves) in TEMAS.items():
        ext = EXT[tid]
        palabras = [{"frase": f, "peso": p, "origen": "ontologia_competencia"} for f, p in claves]
        vistas = {f for f, _ in claves}
        for s in ext["sinonimos"]:
            if s not in vistas:
                palabras.append({"frase": s, "peso": 6, "origen": "extension_jev_es_mx"})
        enlazados = [f["id"] for f in funcionarios if tid in f["temas_jev"]]
        temas.append({
            "id": tid, "nivel": nivel, "rol_directo": rol, "rol_directo_id": slug(rol),
            "institucion_tipo": inst, "competencias": ext["competencias"],
            "fundamento": fund, "palabras_clave": palabras,
            "ejemplos_ciudadano": ext["ejemplos"], "anti_ejemplos": ext["anti"],
            "ruta": {"directo": rol, "coadyuvante": coad, "control_escalamiento": control},
            "datos_faltan": faltan, "siguiente_paso": sig,
            "territorio_requerido": ["estado", "municipio"] if nivel != "federal" else [],
            "funcionarios_enlazados_ids": enlazados,
            "funcionarios_enlazados": len(enlazados)})

    # Roles: temas + funcionarios + nodos
    roles = {}
    def rol_add(nombre, nivel=None, tema=None, nodo=None, funcionario=None, tipo="catalogo"):
        if not nombre:
            return
        r = roles.setdefault(slug(nombre), {"id": slug(nombre), "nombre": nombre, "tipos": set(),
            "niveles": set(), "temas_jev": set(), "nodos": 0, "funcionarios_ids": set()})
        r["tipos"].add(tipo)
        if nivel: r["niveles"].add(nivel)
        if tema: r["temas_jev"].add(tema)
        if nodo: r["nodos"] += 1
        if funcionario: r["funcionarios_ids"].add(funcionario)
    for t in temas:
        rol_add(t["rol_directo"], t["nivel"], t["id"], tipo="directo_tema")
        rol_add(t["ruta"]["coadyuvante"], t["nivel"], t["id"], tipo="coadyuvante")
        rol_add(t["ruta"]["control_escalamiento"], t["nivel"], t["id"], tipo="control_escalamiento")
    for f in funcionarios:
        for tid in f["temas_jev"] or [None]:
            rol_add(f["rol"], f["nivel"], tid, funcionario=f["id"], tipo="funcionario_verificado")
    for n in nodos:
        rol_add(n.get("rol"), n["nivel"], nodo=n["id"], tipo="nodo_nacional")
    roles_lista = [{**r, "tipos": sorted(r["tipos"]), "niveles": sorted(r["niveles"]),
                    "temas_jev": sorted(r["temas_jev"]),
                    "funcionarios_ids": sorted(r["funcionarios_ids"])}
                   for r in sorted(roles.values(), key=lambda x: x["id"])]

    # Nodos compactos completos
    nodos_jev = []
    for n in nodos:
        temas_nodo = MUNICIPAL_TEMAS if n["nivel"] in ("municipal", "colonia") else \
            [t["id"] for t in temas if n["id"] in t["funcionarios_enlazados_ids"]]
        nodos_jev.append({
            "id": n["id"], "nombre": n.get("nombre"), "nivel": n["nivel"], "poder": n.get("poder"),
            "rol": n.get("rol"), "rol_id": slug(n.get("rol")) if n.get("rol") else None,
            "titular_id": n["id"] if n["id"] in func_por_id else None,
            "titular": n.get("titular"),
            "titular_estado": "verificado" if n.get("titular") else "pendiente_verificacion",
            "territorio": n.get("territorio"), "estado": n.get("estado"),
            "clave_entidad": n.get("clave_entidad"), "cvegeo": n.get("cvegeo"),
            "cabecera": n.get("cabecera"), "poblacion": n.get("poblacion"),
            "codigo_postal": n.get("codigo_postal"), "municipio_id": n.get("municipio_id"),
            "temas_jev": temas_nodo, "temas_catalogo": n.get("temas", []),
            "contacto": contacto_norm(n.get("contacto")), "foto": n.get("foto"),
            "fuente": n.get("fuente"), "fuente_url": n.get("fuente_url"),
            "verificado_en": n.get("verificado_en"), "fase": n.get("fase"),
            "prioridad": n.get("prioridad"), "nota": n.get("nota")})

    palabras_total = sum(len(t["palabras_clave"]) for t in temas)
    pendientes = Counter()
    for n in nodos_jev:
        if not n["titular"]: pendientes[f"{n['nivel']}_titular_pendiente"] += 1
        if not n["contacto"]["email_institucional"]: pendientes[f"{n['nivel']}_correo_pendiente"] += 1
        if not n["contacto"]["cuenta_publica_institucional"]: pendientes[f"{n['nivel']}_cuenta_pendiente"] += 1
    cobertura = {
        "version_catalogo_jev": VERSION, "generado_en": GENERADO,
        "temas": len(temas), "roles": len(roles_lista), "palabras_clave": palabras_total,
        "ejemplos_ciudadano": sum(len(t["ejemplos_ciudadano"]) for t in temas),
        "anti_ejemplos": sum(len(t["anti_ejemplos"]) for t in temas),
        "funcionarios_enlazados": len(funcionarios),
        "funcionarios_en_personas_json": sum(1 for f in funcionarios if f["en_personas_json"]),
        "funcionarios_solo_en_nodo_nacional": sum(1 for f in funcionarios if not f["en_personas_json"]),
        "funcionarios_con_correo_institucional": sum(1 for f in funcionarios if f["contacto"]["email_institucional"]),
        "nodos_nacionales": len(nodos_jev),
        "nodos_por_nivel": dict(Counter(n["nivel"] for n in nodos_jev)),
        "nodos_con_titular": sum(1 for n in nodos_jev if n["titular"]),
        "nodos_titular_pendiente": sum(1 for n in nodos_jev if not n["titular"]),
        "pendientes": dict(sorted(pendientes.items())),
        "cobertura_nacional_origen": nacional["cobertura"],
        "nota": "Completo en estructura y territorio; titulares/correos/cuentas solo verificados, resto pendiente_verificacion. Nunca inventado."}

    # Preguntas Jev (OpenRouter)
    tema_criteria = {t["id"]: (f"{t['rol_directo']}. Competencias: {'; '.join(t['competencias'])}. "
        f"Palabras: {', '.join(p['frase'] for p in t['palabras_clave'][:14])}. "
        f"Ejemplo: {t['ejemplos_ciudadano'][0]} No usar si: {t['anti_ejemplos'][0]}") for t in temas}
    tema_criteria["otro_no_claro"] = "El problema no encaja en ningún tema o falta información para clasificar. No adivinar."
    preguntas = {
      "proveedor": {"via": "OpenRouter", "modelo": "typesafe/jev-1.16",
        "endpoint_principal": "https://openrouter.ai/api/v1/decisions",
        "endpoint_alternativo_systemone": "https://openrouter.ai/api/v1/systemone",
        "llave_env": "OPENROUTER_API_KEY",
        "nota_llave": "Solo variable de entorno local o Vercel. Nunca en repo, chat ni cliente público."},
      "limites": {"choice_max_opciones": 255, "score_niveles": [2, 10],
        "estrategia_dos_etapas": [
          "Etapa 1: Choice tema (<=255), nivel, tipo_caso + Score urgencia + Noul riesgo/falta_territorio/corrupcion.",
          "Etapa 2: con tema+territorio, Choice rol/funcionario solo entre candidatos del catálogo para ese tema y territorio.",
          "Si candidatos >255 (ej. municipios de Oaxaca 570): partir por estado y luego por bloques alfabéticos/de población <=255, o filtrar primero por estado/municipio declarado; nunca mandar 2,478 municipios en un Choice.",
          "Si confianza Choice <0.60 o tema=otro_no_claro: fallback palabras clave + pedir territorio/dato faltante. Jev no inventa funcionario: el id sale del catálogo."]},
      "etapa1": {
        "state_plantilla": {"descripcion_ciudadano": "<texto>", "estado": "<o null>",
          "municipio": "<o null>", "colonia": "<o null>", "codigo_postal": "<o null>"},
        "questions": {
          "tema": {"type": "choice",
            "instructions": "Clasifica el problema ciudadano de México en UN tema según la competencia que lo resuelve, no según la palabra suelta. Usa anti-ejemplos para desambiguar. Si no encaja o falta información, elige otro_no_claro.",
            "criteria": tema_criteria},
          "nivel": {"type": "choice",
            "instructions": "Nivel de gobierno competente principal para resolverlo.",
            "criteria": {"municipal": "Ayuntamiento/alcaldía u organismo local: agua local, drenaje, alumbrado, baches, basura, licencias, ruido, poda, predial, parques/mercados.",
                         "estatal": "Gobierno/secretaría estatal: educación básica, salud estatal, transporte estatal, registro civil, derechos humanos estatal.",
                         "federal": "Federación: carreteras federales, CFE, telecom, aguas nacionales, transparencia federal.",
                         "compartido_no_claro": "Competencia compartida o falta territorio/institución concreta para decidir."}},
          "tipo_caso": {"type": "choice",
            "instructions": "Qué quiere hacer la persona ciudadana.",
            "criteria": {"arreglar": "Que se repare/resuelva un servicio o daño.", "proponer": "Proponer un proyecto o mejora.",
                         "reportar": "Reportar una falta, delito o irregularidad.", "sugerir": "Sugerencia general.",
                         "informacion": "Pedir información/documentos públicos.", "audiencia": "Pedir audiencia/reunión."}},
          "urgencia": {"type": "score",
            "instructions": "Urgencia práctica del caso para la persona y terceros.",
            "criteria": ["Sin urgencia: trámite o mejora sin daño actual.", "Baja: molestia menor, puede esperar semanas.",
                         "Media: servicio afectado, conviene resolver en días.", "Alta: daño activo, servicio esencial caído o riesgo probable.",
                         "Crítica: peligro inmediato para vida, salud o patrimonio; orientar 911."]},
          "riesgo_inmediato": {"type": "noul",
            "instructions": "Hay peligro inmediato para personas (violencia en curso, cable eléctrico, incendio, emergencia médica, inundación peligrosa).",
            "criteria": {"true": "Peligro ocurriendo o inminente.", "false": "Sin peligro inmediato descrito."}},
          "falta_territorio": {"type": "noul",
            "instructions": "Falta estado/municipio/colonia necesarios para identificar al responsable concreto.",
            "criteria": {"true": "Sin territorio suficiente.", "false": "Territorio suficiente en el state."}},
          "hay_corrupcion": {"type": "noul",
            "instructions": "Se describe soborno, mordida, desvío o abuso de un servidor público.",
            "criteria": {"true": "Corrupción de servidor público descrita.", "false": "No se describe corrupción."}}}},
      "etapa2_plantilla": {
        "descripcion": "Choice de rol/funcionario generado desde catalogo_jev.json filtrando por tema_jev y territorio; opciones = id del catálogo, criteria = rol + institución + territorio + temas. Máximo 255; si excede, dos etapas por estado/bloque.",
        "question": {"type": "choice",
          "instructions": "Elige el responsable directo óptimo SOLO entre estas opciones del catálogo verificado. Si ninguna encaja, elige sin_candidato_verificado.",
          "criteria": {"<funcionario_o_rol_id>": "<rol> — <institucion>, <territorio>. Temas: <temas_jev>.",
                       "sin_candidato_verificado": "No hay candidato verificado en el catálogo para este tema/territorio; usar rol tipo y oficialía de partes, titular pendiente."}}},
      "ejemplo_request_sin_llave": {
        "model": "typesafe/jev-1.16",
        "state": {"descripcion_ciudadano": "La luminaria de mi calle en Prados de Aragón lleva una semana apagada",
                  "estado": "Estado de México", "municipio": "Nezahualcóyotl",
                  "colonia": "Prados de Aragón", "codigo_postal": "57179"},
        "questions": "<etapa1.questions>"}
    }

    doc = {"version": VERSION, "generado_en": GENERADO,
           "fuentes": {"ontologia": "src/mcp_ciudadano_mexico/competencia.py TEMAS + extensión es-MX en scripts/build_catalogo_jev.py",
                       "personas": "src/mcp_ciudadano_mexico/personas.json",
                       "nacional": "src/mcp_ciudadano_mexico/catalogo_nacional.json.gz (nodos en cobertura)"},
           "principios": ["Jev decide tema/nivel/urgencia/riesgo; el catálogo pone funcionario/contacto/fuente.",
                          "Sin titulares, correos ni cuentas inventadas; pendiente_verificacion honesto.",
                          "Fallback palabras clave si no hay llave, hay error o baja confianza.",
                          "No enviar mensajes a autoridades sin aprobación humana del texto exacto."],
           "cobertura": cobertura, "temas": temas, "roles": roles_lista,
           "funcionarios": funcionarios, "nodos": nodos_jev, "preguntas_jev": preguntas}
    salida = os.path.join(RAIZ, "src/mcp_ciudadano_mexico/catalogo_jev.json")
    texto = json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"
    with open(salida, "w", encoding="utf-8") as f:
        f.write(texto)
    # Runtime gzip sin duplicar nodos (ya viven en catalogo_nacional.json.gz);
    # el JSON completo versionado sí trae los 2,753 nodos.
    runtime = {k: v for k, v in doc.items() if k != "nodos"}
    runtime["nodos_referencia"] = "catalogo_nacional.json.gz (2,753 nodos); ver catalogo_jev.json completo en repo"
    with gzip.open(salida + ".gz", "wt", encoding="utf-8", compresslevel=9) as f:
        f.write(json.dumps(runtime, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(json.dumps({**cobertura, "archivo": salida, "bytes": len(texto.encode()),
                      "sha256": hashlib.sha256(texto.encode()).hexdigest()}, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
