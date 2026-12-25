"""Señales de peligro en lo que cuenta la persona. Van antes que el trámite.

Ante la duda se prefiere avisar de más: el aviso no bloquea la respuesta
normal. Solo una negación clara («no huele a gas») quita la señal. El 911
siempre va primero. Estas listas no lo ven todo: el asistente, que entiende
la conversación, puede indicar el tipo de peligro.
"""

import re

from .territorio import norm

# Cómo lo escribe la gente -> cómo lo esperan las expresiones de abajo.
_ORTOGRAFIA = tuple((re.compile(patron), escrito) for patron, escrito in (
    (r"\bk(?=ier|ise|iso|em)", "qu"), (r"\b[qk]\b", "que"),
    (r"\b(?:guele|uele)\b", "huele"), (r"\bin[sc]+endi", "incendi"),
    (r"\be[sx]tor[scx]i", "extorsi"), (r"\bsu[iy]?[scz]+id", "suicid"),
    (r"\bapares(?=[ei])", "aparec"), (r"\bdesapares(?=[ei])", "desaparec"),
    (r"\bbalas(?=os?\b)", "balaz"), (r"\bbalasera", "balacera"),
    (r"\b(?:ay|ahi)(?= (?:un|una|fuego|gente|mucho)\b)", "hay"),
    (r"\bcall(?=o\b|endo\b|eron\b)", "cay"),
    (r"\b(?:h?aorc|horc)", "ahorc"), (r"\bh?aog", "ahog"),
    (r"\bdesmall", "desmay"), (r"\batrope(?:y|l(?!l))", "atropell"),
    (r"\b(a?cuch)iy", r"\1ill"), (r"\bgolpi(?=[oa]\b)", "golpe"),
    (r"\bbiol(?=o\b|a\b|ar\b|aron\b|ada\b)", "viol"),
    (r"\be[nm][bv]enen", "envenen"), (r"\bamenas", "amenaz"),
    (r"\bas[cf]*[if]+[scx]+i", "asfixi"), (r"\bconvulci", "convulsi"),
    (r"\bin[ck]on[sc]+i", "inconsci"), (r"\bder+u[mn]b", "derrumb"),
    (r"\bde[sz][vb]ord", "desbord"), (r"\bs(?:e|i)[ck]uest", "secuest"),
    # "Un camión arrolló a mi hijo" es un atropello; "el arrollo", un río.
    (r"\barro(?:ll|y)(?=aron\b|ando\b|ad[oa]s?\b)", "atropell"),
    (r"\b(me|nos|l[oae]|carro|coche|camion|camioneta|moto|taxi|tren) "
     r"arro(?:ll|y)o\b", r"\1 atropello"),
    (r"\barrollo(?= a (?!(?:una?|dos|tres) (?:cuadras?|calles?|lado)))",
     "atropello"),
    (r"\barrollo", "arroyo"),
))

# ---------- negación ----------
_PEGA = (r"peg(?:o|an?|uen?|aban?|aron|ando|ar)"
         r"(?:me|nos|se|les?|l[oa]s?)?\b")
_MATA = r"mat(?:[aeo]n?|aron|ando|ar)(?:me|nos|se|les?|l[oa]s?)?\b"
_VIOLA = r"viol(?:[aeo]n?|aban?|aron|ando|ar)(?:me|nos|se|les?|l[oa]s?)?\b"
_PISO = r"(?:el |de |por |derecho de )*piso\b"
# "Que no me pegue" es una súplica, no una negación.
_SUPLICA = r"(?:peguen?|maten?|violen?|golpeen?|amenacen?|derrumben?)"
_NIEGA_ACTO = (
    r"(?:(?:me|te|se|nos|les?|l[oa]s?|quieren?|van? a|han?|estan?) )*"
    rf"(?!{_SUPLICA}\b)(?:golpe\w+|{_PEGA}|{_MATA}|{_VIOLA}|"
    r"amenaz\w+|abus\w+|asalt\w+|secuestr\w+|extorsion\w+|"
    rf"cobr\w+ {_PISO}|incendi\w+|explot\w+|trono|desbord\w+|derrumb\w+)")
_NIEGA_HECHO = (
    r"(?:(?:me |nos )?huele(?: \w+){0,2} a gas|"
    r"(?:es|son|era|fue|hay|hubo|se trata de|tiene|tengo) "
    r"(?:(?:un|una|ningun|ninguna|nada de|de|el|la|por) )*"
    r"(?:(?:fuga|olor|escape) (?:de|a) gas|incendios?|fuego|"
    r"violencia(?: familiar| domestica| de genero)?|extorsion|"
    rf"cobro de {_PISO}|balacera|balazos?|disparos|secuestro|derrumbe|"
    r"suicidio|infarto|"
    r"(?:(?:gente|personas?) )?(?:herid|lesionad|atrapad|armad)[oa]s?))\b")
# "Mi mamá no aparece en el padrón" es un trámite, no una desaparición.
_EN_UN_REGISTRO = (
    r"(?= (?:en|de|del|como) "
    r"(?:(?:el|la|las|los|mi|su|un|una|del?|lista|nuevo) )*"
    r"(?:padron|lista|sistema|actas?|curp|registros?|nomina|imss|issste|"
    r"infonavit|plataforma|becas?|pension|derechohabiente|beneficiari[oa]|"
    r"programa|expediente|base de datos)\b)")
# "No me pega diario", "no me pega pero hoy me ahorcó": a veces sí ocurre.
_NO_SIEMPRE = (
    r"(?!(?:me|nos|l[ao]s?) (?:\w+ ){0,2}(?:golpe|peg|mat|viol|amenaz)\w* "
    r"(?:.*\bpero (?:hoy|ayer|antier|anoche|ahora|ahorita|a veces|esta vez)|"
    r"(?:\w+ ){0,5}(?:diario|siempre|seguido|todos los dias|cuando no))\b)")
# "No hay incendio aquí, es en la escuela": sí hay, en otro lugar.
_EN_OTRO_LADO = r"(?: (?:\w+ ){0,3}(?:es|esta|sino) en\b)"
_NEGADO = re.compile(
    rf"\bno (?:{_NO_SIEMPRE}{_NIEGA_ACTO}|{_NIEGA_HECHO}(?!{_EN_OTRO_LADO})|"
    rf"aparec\w+(?: (?:mi|su|el|la) \w+)?{_EN_UN_REGISTRO})|"
    rf"\bdesaparec\w+{_EN_UN_REGISTRO}|"
    r"\bsin (?:(?:personas|ningun|ninguna) )?(?:herid|lesionad)[oa]s?\b")
# «Casi hay un accidente», «no ha habido choques»: todavía no pasa.
_NO_HA_PASADO = re.compile(
    r"\b(?:casi|por poco|no (?:ha|hay|hubo|han|habia)|sin|antes de que|"
    r"(?:puede|podria|va a|vaya a) (?:haber|ocurrir|pasar|causar))"
    r"(?: (?:que |y |se |nos |me |ha |han |habido |hay |hubo |haya |ocurrido |"
    r"provoca\w* |causa\w* |ocurr\w+ |otro |ningun |algun |un |una |el |"
    r"(?:mas |muchos? ))*(?=(?:choque|accidente|volcadura|atropellad)\w*))"
    r"(?:choque|accidente|volcadura|atropellad)\w*")
_SEPARADOR = re.compile(r"([.,;:!?¿¡\n]+)")


def sin_negar(texto):
    """Texto normalizado, sin los peligros que la persona niega.

    Cada trozo entre signos va aparte: en «No, me está pegando» el «no» no
    niega el golpe, y «¿no huele a gas?» es una pregunta, no una negación.
    """
    trozos = _SEPARADOR.split(str(texto or "")) + [""]
    claros = []
    for trozo, signo in zip(trozos[::2], trozos[1::2]):
        trozo = norm(trozo)
        for patron, escrito in _ORTOGRAFIA:
            trozo = patron.sub(escrito, trozo)
        claros.append(trozo if "?" in signo else _NO_HA_PASADO.sub(
            " ", _NEGADO.sub(" ", trozo)))
    return " ".join(" ".join(claros).split())


# ---------- dichos ----------
# Se quitan antes de buscar señales: suenan a peligro y no lo son.
_ANIMAL = (r"(?:perr\w+|gat[oa]s?|animal(?:es)?|vacas?|caballos?|gallin\w+|"
           r"pajaros?|rat(?:as?|on|ones))")
_MUERO_DE = (r"(?:risa|pena|verguenza|hambre|calor|frio|sueno|coraje|ganas|"
             r"sed|curiosidad|aburrimiento|nervios|antojo)")
_DICHOS = re.compile(r"\b(?:" + "|".join((
    # me muero de risa, me mata el calor, matarse trabajando
    r"(?:(?:me|nos) (?:\w+ ){0,2}|quier\w+ |queria )"
    rf"(?:mor|muer|mur)\w* de (?:la |pur[oa] )?{_MUERO_DE}",
    r"(?:me|nos) (?:va a |van a |estan? )?mat\w+ (?:de |el |la )"
    rf"(?:la |pur[oa] )?(?:{_MUERO_DE}|ruido|dolor de)",
    r"(?:mat|mor|muer)\w* (?:trabajando|estudiando|chambeando)",
    r"me (?:voy a|puedo) matar en (?:es[ea]|est[ea]|el|un|una|la|los) "
    r"(?:bache|hoyo|coladera|escalon|tope)s?",
    r"casi (?:me mato|se mata|nos matamos)",  # salvo _CASI_ME_MATA
    r"(?:casi )?me (?:da|va a dar|dio) (?:un |una )?(?:infarto|embolia) "
    r"(?:con|de|del|por|cuando|al ver)",
    r"(?:me|nos) (?:\w+ )?ahog\w+ (?:en|de) "
    r"(?:un vaso|deudas?|trabajo|tramites|calor)",
    # me pega el sol, me pegó la gripa, pegó un cartel
    r"(?:me |nos |les? )?peg\w+ "
    r"(?:(?:el|la|los|las|un|una|unos|unas|su|mi|mucho|bien|duro|de) )*"
    r"(?:sol|aire|frio|gripa|gripe|tos|virus|covid|calor|luz|susto|hambre|"
    r"antojo|nostalgia|recibos?|cartel(?:es)?|anuncios?|hojas?|papel\w*|"
    r"sellos?|stickers?|calcomanias?|etiquetas?|engomados?|fotos?|"
    r"zapatos?|avisos?|multa|chicles?|lonas?|propaganda)",
    r"(?:les? |(?<!\bme )(?<!\bnos )(?<!\bla )(?<!\blo ))"
    r"(?:peg|golpe)\w+ (?:a|en|con) (?:un|una|el|la|mi|su) "
    r"(?:poste|carro|coche|camioneta|balon|pelota|barda|arbol|pared|reja)",
    r"robando (?:(?:en|con|el|la|los|mi|del?|cobro|recibo) )*"
    r"(?:luz|senal|internet|agua|recibos?|cobros?|litros)",
    r"(?:banco|empresa|gasolinera|cfe|telcel|telmex|gobierno) "
    r"(?:me |nos )?esta robando",
    # derechos, sellos y cerraduras también "se violan"
    r"viol\w+ (?:a )?(?:mis?|nuestros|sus?|los|el|la|un) (?:derecho|sello|"
    r"correspondencia|privacidad|intimidad|ley|reglament|candado|acuerdo|"
    r"cerradura|constitucion|contrato)\w*",
    r"(?:atropell\w+ (?:a )?|abus\w+ de )(?:mis?|nuestros|sus|los) "
    r"(?:derechos|confianza|buena fe)",
    # animales y plantas: su atención es otra
    r"(?:atropell|mat|envenen|secuestr|levant|llev|rob|desaparec)\w+ "
    rf"(?:a )?(?:mis?|un|una|el|la|los|las|sus?|varios|al) {_ANIMAL}",
    rf"{_ANIMAL} (?:\w+ ){{0,2}}(?:atropellad|herid|envenenad|muriendo|"
    r"ahogand|encerrad|atrapad|vomitando|"
    r"(?:echando|echa|saca|sacando) espuma|convulsion)\w*",
    r"se (?:esta |estan )?(?:muer|mur)\w* (?:el|la|los|las|mis?) "
    r"(?:arbol|planta|pasto|negocio|comercio|turismo|pueblo|rio|laguna|"
    r"peces|perr|gat)\w*",
    r"(?:el|la|los|las|mis?) (?:arbol|planta|negocio|comercio)\w* (?:\w+ )?"
    r"se estan? muriendo",
    # fuego y luz de todos los días
    r"fuegos artificiales",
    # el bache suena como balazo; los cohetes parecen balazos
    r"como (?:un )?balazo",
    r"(?:cohet\w+|cuet\w+|motos?|escapes?) (?:\w+ ){0,3}(?:parecen?|como|igual "
    r"que|a) (?:a )?(?:balazos?|disparos|balacera)",
    r"(?:contra|prevenir|prevencion de|alarma de|simulacro de|seguro de|"
    r"riesgo de|en caso de) incendios?",
    r"ya (?:se )?(?:apago|apagaron|controlaron) (?:el |un )?"
    r"(?:incendio|fuego)",
    r"se (?:me |nos )?(?:esta )?(?:prend|encend|fund)\w+ (?:(?:el|la|las|los|"
    r"un|una|mi|unos) )?(?:focos?|luz|luces|lamparas?|tele\w*|alarma|"
    r"semaforo|motor|estufa|boiler)",
    r"se (?:me |nos )?(?:esta )?quem\w+ (?:(?:el|la|las|los|un|unos) )?"
    r"(?:focos?|comida|arroz|frijoles|tortillas)",
    r"focos? (?:\w+ )?se (?:esta )?quem\w+",
    r"atrapad[oa]s? (?:en|por|con) (?:el|la|un|una|los|las|este|esta) "
    r"(?:trafico|tramite|deudas?|fila|burocracia|contrato|credito)",
    r"se (?:me |nos )?perdi\w+ (?:\w+ ){0,3}en (?:l[oa]s?|el|un|tant[oa]s) "
    r"(?:tramites?|papeleos?|filas?)",
    # la guitarra la toca su primo; el maestro de guitarra no cuenta
    r"(?<!\bde )(?<!\bde la )(?:guitarra|piano|violin|tambor(?:es)?|"
    r"trompeta|flauta|bateria|claxon|bocina|timbre|puerta|campanas?|"
    r"cancion(?:es)?|musica)\b (?:\w+ ){0,6}?l[oa]s? toc\w+",
    # pedir cifras no es reportar un caso
    r"cuant[oa]s (?:personas )?(?:desaparecid|secuestrad)[oa]s",
)) + r")\b")

# ---------- piezas de las señales ----------
_FAMILIA = (
    r"(?:ex ?)?(?:espos[oa]|marido|novi[oa]|pareja|concubin[oa]|padrastro|"
    r"madrastra|suegr[oa]|cunad[oa]|yerno|nuera|hij(?:it|astr)?[oa]s?|"
    r"pap[ai](?:to)?s?|mam[ai](?:ta)?s?|padre|madre|herman(?:it|astr)?[oa]s?|"
    r"abuel(?:it)?[oa]s?|ti[oa]s?|prim[oa]s?|sobrin[oa]s?|niet[oa]s?)")
_MENOR = r"(?:nin(?:it)?[oa]s?|bebes?|menor(?:es)?|hij(?:it)?[oa]s?)"
_PERSONA = (
    rf"(?:{_FAMILIA}|{_MENOR}|amig[oa]s?|vecin[oa]s?|senor(?:a|es|as)?|"
    r"muchach[oa]s?|jovenes|joven|chav[oa]s?|hombres?|mujer(?:es)?|"
    r"personas?|gente|companer[oa]s?|maestr[oa]s?|"
    r"trabajador(?:a|es)?|albanil(?:es)?|obreros?|"
    r"ancian[oa]s?|taxista|chofer)")
_EXTRANO = (r"(?:alguien|hombres?|tipos?|sujetos?|desconocidos?|ladron(?:es)?|"
            r"rateros?|encapuchados|senor(?:es)?|muchachos?|chavos?|cholos)")
_UNA = (r"(?:mi|mis|su|sus|un|una|unos|unas|el|la|los|las|al|otr[oa]|dos|"
        r"tres|vari[oa]s)")
# Quien agrede. "A mi hijo lo golpearon" no: ahí el hijo es la víctima.
_AGRESOR = (
    rf"(?<!\ba )\b(?:(?:mis?|tu|sus?|el|la|un|una) {_FAMILIA}|"
    r"mi (?:senor|senora|viej[oa]|mujer|hombre)|"
    r"(?:mi|su) ex(?! (?:jef|patron|companer|soci|vecin|emplead|alumn))|"
    rf"^{_FAMILIA})\b")
_AGREDE = (
    rf"(?:golpe(?!ad)\w+|{_PEGA}|{_MATA}|{_VIOLA}|amenaz\w+|abusa\w*|abuso|"
    r"madre(?:an?|o|aron|ando|ar)\b|(?:avent|quem)(?:o|an?|aron|ando)\b|"
    r"(?:da|dan|dio|met\w+) (?:\w+ ){0,2}(?:madriza|golpiza|paliza|golpes|"
    r"cachetad\w+|patadas?|punetazos?)|"
    r"(?:ahorc|asfixi|estrangul|pate[ao]|cachete|empuj|maltrat|lastim|"
    r"agred|apunal|acuchill|corret|encerr|tortur|manose|violent|insult|humill|"
    r"persig|acos)\w*|tiene encerrad\w+|sigue a todos|"
    r"(?:hace|hizo|hacer|haga) dano|quitar la vida)")
_LE = r"(?:me|nos|les?|l[oa]s?)"
_QUIERE = (r"(?:quier(?:e|en)|quis(?:o|ieron)|querian?|van? a|iban? a|"
           r"intent(?:an?|o|aron)|trat(?:an?|o|aron) de|busca|planea|"
           r"amenaz\w+ con)")
_ATACAR = (r"(?:matar|golpear|pegar|ahorcar|violar|asaltar|robar|apunalar|"
           r"acuchillar|secuestrar|atacar|linchar|quemar|lastimar|"
           r"quitar la vida|hacer dano)")
# "No deja de golpearme", "viene a pegarnos", "está pegándome".
_ATACARME = (r"(?:golpe|peg|mat|ahorc|patea|persigui|lastim|maltrat|amenaz|"
             r"agred|viol)(?:[ai]r|[ai]?e?ndo)(?:me|nos)\b")
_ARMA = r"(?:cuchillo|pistola|machete|navaja|rifle|escopeta|armas?|picahielo)"
# Quien ataca y no es una persona.
_FIERA = (r"(?:perr[oa]s?|pit ?bulls?|jauria|toros?|cocodrilos?|"
          r"enjambres?(?: de \w+)?|abejas|avispas|viboras?|serpientes?)")
_VEHICULO = (r"(?:carro|coche|camion|camioneta|combi|autobus|moto|trailer|"
             r"taxi|tren|metrobus)")
_PAREJA = (r"(?:(?:mi|su) ex|(?:ex ?)?(?:espos[oa]|marido|novi[oa]|pareja|"
           r"concubin[oa]))")
_AUTORIDAD = (r"(?:polic|soldad|milita|guardia|marin|ejercit|agente|"
              r"custodi|transito)")
# Yo quiero, pienso en, ganas de... / Ella o él quiere, va a...
_YO = (r"(?:quiero|quisiera|queria|quise|voy a|iba a|pienso(?: en)?|"
       r"pensado(?: en)?|pensando(?: en)?|intente|trate de|decidi|planeo|"
       r"estoy por|a punto de|(?:prefier|dese)o|preferiria|ganas de)")
_ELLA = (r"(?:quier(?:e|en)|quis(?:o|iera)|queria|va a|iba a|piensa(?: en)?|"
         r"pensando(?: en)?|intent[ao]|trat[ao] de|amenaz\w+ con|"
         r"a punto de|ganas de)")
_ALTURA = (r"(?:puente|azotea|balcon|edificio|techo|ventana|torre|barranco|"
           r"metro|tren|vias)")
_MATARSE = (r"(?:matar|ahorcar|suicidar|envenenar|quitar la vida|lastimar|"
            r"cortar las venas|hacer dano|(?:dar|pegar) un (?:tiro|balazo)|"
            r"colgar(?! (?:del?|a) (?:\w+ )?(?:luz|cable|poste|red|internet|"
            r"medidor|diablito|transformador))|"
            r"(?:aventar|tirar|lanzar|arrojar)"
            rf"(?= (?:\w+ ){{1,3}}{_ALTURA}))")
_MATARME, _MATARSELE = (
    rf"(?:(?:matar|ahorcar|suicidar|envenenar|colgar|lastimar|morir){pron}\b|"
    rf"quitar{pron} la vida|cortar{pron} las venas|hacer{pron} dano|"
    rf"(?:dar|pegar){pron} un (?:tiro|balazo)|"
    rf"(?:aventar|tirar|lanzar|arrojar){pron} (?:\w+ ){{1,3}}{_ALTURA})"
    for pron in ("me", "se"))
_PARA_MATARSE = (r"(?:pastillas|veneno|raticida|navaja|cuchillo|pistola|"
                 r"soga|cuerda)")
_NO_DE_LA_LUZ = (r"(?! (?:del?|al?|en) (?:(?:el|la|los|mi|su) )?(?:luz|"
                 r"cables?|postes?|red|internet|medidor|diablito|"
                 r"transformador|celular|telefono|linea|llamada|agua)\b)")
_CAUCE = r"(?:la (?:corriente|creciente)|el (?:agua|rio|arroyo|canal))"
_RIO = r"(?:presa|represa|rio|dique|arroyo|canal|laguna)(?:e?s)?"
_MURO = (r"(?:bardas?|muros?|pared(?:es)?|techos?|casas?|edificios?|losas?|"
         r"puentes?|cerros?|construccion|balcon|andamios?|piso de arriba)")
_ARDE = (r"(?:casas?|departamento|edificio|bodega|fabrica|mercado|escuela|"
         r"local|tienda|negocio|cocina|cuarto|techo|colchon|cortinas?|"
         r"carro|coche|camion|camioneta|taller|cerro|monte|bosque|"
         r"pastizal|terreno|lote|vecindad|hospital|puesto|guarderia)"
         r"(?:e?s)?")
_CABLE = (r"cables?\b(?! (?:del?|para) (?:la |el )?"
          r"(?:internet|tele\w*|fibra|cargador|audio))")

# ---------- señales por tipo ----------
# Expresiones sobre el texto sin acentos, signos, negaciones ni dichos.
# "Mi esposo me quería matar" es agresión; "me quería matar", crisis.
_AGRESOR_QUIERE_MATAR = (
    rf"{_AGRESOR} .{{0,25}}\b(?:{_LE} {_QUIERE} {_ATACAR}\b|"
    rf"{_QUIERE} (?:{_ATACAR}(?:me|nos|l[ea])|quitarme la vida)\b)",
    rf"{_AGRESOR} .{{0,25}}\b{_QUIERE} {_ATACAR} a {_UNA} (?:\w+ )?"
    rf"{_PERSONA}\b",
    rf"{_AGRESOR} (?:ya |dice que )?(?:tiene|trae|trajo|saco|compro|"
    r"consiguio|agarro|busca|vino|viene) (?:(?!y\b)\w+ ){0,4}para matarme\b",
    # "Se va a matar y a matar a los niños", "se mata y nos mata".
    rf"{_AGRESOR} .{{0,60}}\b(?:matar(?:se)?|se mata) (?:y|o) (?:(?:dice|que|"
    r"va|quiere|amenaza|con|a|tambien|nos|me|luego|antes) )*"
    r"(?:matar(?!se)\w*|llevar(?:se|me|nos)?|nos mata|mi tambien|"
    rf"{_UNA} {_PERSONA}(?: tambien| con el| con ella|$))",
)
_QUIEREN_QUITARME_LA_VIDA = (
    rf"\b(?:{_QUIERE}|vien\w+ a|vinieron a|capaz de) quitarme la vida\b",
)
_CRISIS = (
    r"\bsuicid",
    rf"\bme (?:\w+ )?{_YO} {_MATARSE}",
    rf"\bse (?:\w+ )?{_ELLA} {_MATARSE}",
    rf"\b{_YO} {_MATARME}",
    r"\bquitarme la vida\b|\bse como matarme\b",
    # "Tengo las pastillas en la mano y me las voy a tomar todas".
    rf"\b(?:tengo|tiene|trae) (?:{_UNA} )?(?:\w+ de )?{_PARA_MATARSE} "
    r"en la mano\b",
    rf"\b(?:me l[oa]s (?:\w+ )?{_YO}|se l[oa]s (?:\w+ )?{_ELLA}) "
    r"(?:tomar|tragar) (?:tod|junt)[oa]s\b",
    r"\b(?:tengo|compre|consegui|junte|guarde|busco|buscando) "
    r"(?:(?!miedo\b|que\b|a\b)\w+ ){0,4}(?:para|como) matarme\b",
    rf"\b{_ELLA} {_MATARSELE}",
    r"(?<!\bno )\b(?:quier[oe]|quisiera|preferiria|prefiero|deseo|desea) "
    r"morir",
    r"(?<!\bno )\b[ms]e (?:quier[oe]|quisiera|queria|dan ganas de) "
    r"morir\b|\bme mato\b",
    r"\b(?:me|se) (?:quit[oe]|intent[oe] quitar) la vida\b",
    r"\b(?:se|me) (?:\w+ ){0,2}cort\w+ (?:las|sus|los) "
    r"(?:venas|munecas|brazos)",
    r"\bse (?:dio|pego) un tiro\b|\bnos queremos (?:matar|morir)\b|"
    r"\bqueremos (?:matar|morir)nos\b",
    r"\bse (?:esta )?ahorc(?:o|a|ando)\b",
    rf"\b{_PERSONA} se colgo\b(?! del? (?:la )?(?:luz|poste|cable))",
    r"\b(?:estar|estuviera|mejor) muert[oa]\b",
    r"\bojala (?:me|no) (?:muriera|muera|despert\w+)",
    r"\bdormir\w* y (?:ya )?no despertar\b",
    r"\bdesaparecer de (?:este|el) mundo\b|\bquiero desaparecer\b(?! "
    r"(?:el|la|los|las|un)\b)",
    r"\b(?:nadie|todos|mejor)\b.{0,30}\bsi me (?:muero|mato|muriera)\b",
    r"\bsentido a (?:la|mi) vida\b|\bvida (?:ya )?no tiene sentido\b",
    # "No quiero vivir junto a una cantina" es una queja, no una crisis.
    r"\bno (?:quier[oe]|tengo ganas de|tiene ganas de) "
    r"(?:seguir viviendo|vivir|existir|despertar|"
    r"(?:seguir|estar) viv[oa])\b"
    r"(?! (?:aqui|junto|cerca|al lado|con ruido|"
    r"en (?:esta|este|la|el) (?:casa|colonia|calle|barrio|edificio|"
    r"zona)))",
    r"\b(?:para|quier[eo]) morirse\b",
    rf"\b{_ALTURA}\b.{{0,30}}\b[ms]e (?:quier[eo]|va a|voy a) "
    r"(?:aventar|tirar|lanzar)\b",
    r"\b(?:acabar|terminar) con (?:mi|su) vida\b|\bacabar con todo\b|"
    r"\bterminar con todo(?: esto)?$",
)
_GAS = (
    r"\b(?:huelen?|huelo|olia|oler|olor(?:es)?|escapes?|"
    r"fugas?(?! de agua)|tirando|goteando|"
    r"saliendo|escapando)\b.{0,20}\bgas\b",
    r"\bgas\b.{0,20}\b(?:fugando|escapando|goteando|tirando|saliendo|"
    r"explot\w+|volco|volcad\w+|volteo|choco|abiert[oa])\b",
    r"\b(?:explot|estall|volc|volt[ei]o|choc|abiert)\w* .{0,20}\bgas\b",
    r"\bse (?:sale|salio) el gas\b|\bolor\b.{0,35}\bgas\b",
    r"\bgas\b.{0,20}\b(?:tiene|trae|hay) (?:una )?fuga\b(?! de agua)",
    r"\b(?:tanque|cilindro)s?\b(?: \w+){0,6} (?:silb|chifl)(?:a|ando)\b",
    r"\bhuevo podrido\b.{0,40}\b(?:tanque|cilindro|gas|estufa|boiler)\b",
)
_INCENDIO = (
    r"\b(?:hay|se) .{0,12}\b(?:incendi|fuego)",
    r"\bincendi(?:os?|ando\w*|aron)\b",
    r"\bse (?:me |nos |le )?(?:estan? )?(?:queman?|quemando|"
    r"incendian?)\b",
    r"\b(?:quemandose|en llamas)\b|\bprendi\w+ fuego a\b",
    rf"\bfuego en (?:el|la|un|una|mi) {_ARDE}\b",
    r"\b(?:quem\w+|prendi\w+|lumbre|fuego)\b.{0,30}\bya (?:se paso|llego|"
    r"agarro|alcanzo|prendio) (?:al? )?(?:(?:el|la|las|los|mi) )?"
    rf"(?:arbol(?:es)?|{_ARDE})\b",
    r"\bardiendo\b(?! (?:en|de) |.{0,8}(?:ojos|piel|garganta))",
    r"\bse (?:me |nos |le )?(?:quemo|quemaron|prendio|"
    r"prendieron) "
    rf"(?:{_UNA} )?(?:fuego|{_ARDE})\b",
    rf"\b{_ARDE} (?:\w+ ){{0,3}}se (?:quemo|quemaron|"
    r"prendio|prendieron|estan? prendiendo)\b",
    r"\b(?:hay|metio|agarro|agarraron) (?:mucha )?"
    r"(?:lumbre|fuego|llamas|flamas)\b",
    r"\b(?:sal\w+ (?:mucho )?humo|humo (?:\w+ )?sal\w+) "
    rf"(?:del?|por) (?:\w+ ){{0,2}}{_ARDE}",
    rf"\bestan quemando (?:el|la|un|una|mi|su) {_ARDE}\b",
    r"\b(?:hubo|hay|oimos|escuch\w+) (?:un|una)? ?(?:\w+ )?explosion\b",
    r"\bexplot(?:o|aron) (?:un|una|el|la|unos|los) (?!transformador|"
    r"poste|cable|medidor|llanta|foco|cohete|cuete)",
)
_BALACERA = (
    r"\b(?:hay|siguen?|estan?|se (?:oyen|escuchan)|oigo|escucho) "
    r"(?:(?!herid)\w+ ){0,3}(?:balazos?|balacera|disparos|disparando|"
    r"tiroteo)\b",
)
# Quemar carbón o gasolina sin ventilación puede matar, aunque no huela.
_QUEMA = (r"(?:anafres?|braseros?|carbon|lena|fogata|boiler|calenton|"
          r"calentador|generador|planta de luz)")
_ENCERRADO = (r"(?:adentro|dentro|encerrad\w+|cerrad[oa]s?|"
              r"(?:en (?:el|la|su|mi)|al|a la) "
              r"(?:cuart(?:o|ito)|recamara|casa|bano|sala|cocina))")
_SE_INTOXICA = (
    r"(?:no (?:se )?(?:despierta|reacciona|respira)n?|"
    r"desmay\w+|mare(?:o|a|an|ado|ada|ados|adas|ando|aron)|intoxic\w+|"
    r"nauseas?)")
_HUMO_ENCERRADO = (
    rf"\b{_QUEMA}\b.{{0,60}}\b{_SE_INTOXICA}\b",
    rf"\b{_SE_INTOXICA}\b.{{0,60}}\b{_QUEMA}\b",
    r"\bintoxic\w+ (?:\w+ ){0,2}humo\b",
    r"\b(?:anafre|brasero|carbon|generador|planta de luz)\b.{0,20}"
    rf"\b(?:prendid|encendid)[oa]s?\b.{{0,20}}\b{_ENCERRADO}\b",
    # prendimos el generador dentro de la casa, metimos el anafre al cuarto
    r"\b(?:prend|encend|met|dej|pus|tenemos|tengo|hay)\w* (?:\w+ ){0,2}"
    r"(?:anafre|brasero|carbon|generador|planta de luz) (?:\w+ ){0,2}"
    rf"{_ENCERRADO}\b",
    r"\b(?:dorm|duerm)\w* (?:\w+ ){0,3}con (?:el |un )?"
    r"(?:anafre|brasero|carbon)\b",
    rf"\b(?:motor|{_VEHICULO}) (?:prendid|encendid)[oa] .{{0,30}}"
    rf"\b(?:cochera|garage|garaje) (?:\w+ )?{_ENCERRADO}\b",
    r"\bmonoxido\b",
)
_SUSTANCIA = (r"(?:quimic[oa]s?|amoniaco|acidos?|solventes?|cloro|toxic[oa]s?|"
              r"pesticidas?|insecticidas?)")
_IRRITA = (r"(?:tos|tosemos|tosiendo|ojos|garganta|mare\w+|nauseas?|"
           r"vomit\w+|desmay\w+|intoxic\w+|respirar)")
_QUIMICO = (
    rf"\b(?:derram|fug|volc|escap)\w*\b.{{0,30}}\b{_SUSTANCIA}\b.{{0,60}}"
    rf"\b{_IRRITA}\b",
    rf"\b{_IRRITA}\b.{{0,60}}\b(?:derram|fug|escap)\w*\b.{{0,30}}"
    rf"\b{_SUSTANCIA}\b",
    # Lo que se tira al río es una denuncia ambiental.
    r"^(?!.*\b(?:rios?|arroyo|laguna|drenaje|mar)\b).*\b(?:"
    rf"(?:hay|hubo) (?:un |una )?(?:derrame|fuga) (?:de )?{_SUSTANCIA}|"
    rf"se (?:esta )?(?:derram|volc)\w+ (?:un |una )?(?:\w+ de )?"
    rf"{_SUSTANCIA})\b",
)
_CORRIENTE = (
    # la descarga de un aparato, un contacto o un poste
    r"\b(?:da|dan|dando|dio|dieron) (?:de |un[oa]s? )?toques\b",
    rf"\b{_LE} (?:esta )?(?:dio|dando) (?:\w+ ){{0,2}}"
    r"(?:descarga|corrientazo|corriente)\b",
    r"\belectrocut(?:o|e|aron|ad[oa]s?|ando\w*)\b",
    r"\b(?:pegad|agarrad)[oa] (?:al?|del?) (?:la )?(?:cable|corriente)\b",
    rf"\bcayo (?:un |el )?{_CABLE}",
    rf"\b{_CABLE}.{{0,25}}\bcay(?:o|eron) (?:encima|sobre|en|al?)\b",
)
_SUBE_EL_AGUA = (r"\b(?:agua|rio|arroyo) (?:(?!no\b)\w+ ){0,2}"
                 r"(?:subiendo|creciendo)\b(?! al? (?:(?:la|los) )?"
                 r"(?:tinaco|azotea|departamento|piso))")
_ARRASTRA_EL_AGUA = (
    r"\bcon el agua (?:al (?:cuello|pecho)|a la cintura|hasta)\b",
    r"\b(?:corriente|agua|rio|arroyo) (?:se (?:esta )?llev\w+|"
    r"arrastr\w+) (?:a|al|un|una|el|la|los|varios) (?:\w+ )?(?:carros?|"
    rf"coches?|camionetas?|{_PERSONA})\b",
    # se llevó la corriente a un señor, se lo llevó el río
    rf"\b(?:se llev|arrastr)\w+ {_CAUCE} (?:a |al )(?:{_UNA} )?(?:\w+ )?"
    rf"{_PERSONA}\b",
    rf"\b(?:se l[oa]s? llev|(?:me|nos|l[oa]s?) arrastr)\w+ {_CAUCE}\b",
    rf"\b{_CAUCE} (?:se l[oa]s? (?:esta )?llev|(?:me|nos|l[oa]s?) "
    r"(?:esta )?arrastr)\w+\b",
    # El agua sube y hay gente en un coche o en el techo; no el tinaco.
    r"\b(?:atrapad|encerrad|coche|carro|camion|techo|azotea)\w*\b.{0,40}"
    rf"{_SUBE_EL_AGUA}|{_SUBE_EL_AGUA}.{{0,50}}\b(?:atrapad\w+|coches?|"
    r"carros?|camion\w*|techos?|azoteas?)\b",
)
_MEDICA = (
    r"\b(?:sin|no (?:(?:l[ea]s?|se) )*(?:tiene|tenia|hay|encuentr\w+|"
    r"sient[oe]n?)(?: el)?) pulso\b",
    # una persona colgada, no quien se cuelga de la luz
    rf"\b(?:encontr\w+|hall\w+|vi|vimos|hay|amanecio)\b"
    rf"(?=.{{0,30}}\b{_PERSONA}\b).{{0,30}}\bcolgad[oa]s?\b{_NO_DE_LA_LUZ}",
    rf"\bl[oa]s? (?:encontr|hall)\w+ colgad[oa]s?\b{_NO_DE_LA_LUZ}",
    rf"\b{_PERSONA} (?:\w+ ){{0,3}}colgad[oa]s? (?:del?|en) (?:\w+ )?"
    r"(?:techo|arbol|viga|puente|cuarto|bano|soga|cuerda|lazo|reata|"
    r"ventilador|cinturon)\b",
    r"\bno (?:respiran?|estan? respirando|despiertan?|reaccionan?|"
    r"(?:pued(?:o|en?)|podemos) respirar)\b",
    r"\b(?:me|les?|nos) falta (?:el aire|la respiracion)\b",
    rf"\b(?:cayo|cai|tirad[oa]|{_PERSONA})\b.{{0,25}}"
    r"\bno se (?:mueve|levanta|puede mover)\b",
    r"\b(?:cayo|tirad[oa])\b.{0,25}\bno (?:contesta|responde|habla)\b",
    r"\bno (?:(?:puede|puedo) mover[sm]e|[sm]e pued[eo] mover)\b|"
    r"\bdejo de respirar\b|\bponiendo (?:morad|azul)",
    r"\bno (?:l[oa]s? )?(?:puedo|podemos|logro|logramos) despertar\b",
    # labios azules, se está quedando sin aire
    r"\blabios (?:\w+ ){0,2}(?:azul(?:es)?|morados)\b",
    rf"\b{_PERSONA}\b.{{0,40}}\b(?:esta|se puso|se ve) (?:\w+ )?"
    r"(?:morad[oa]|azul)\b",
    r"(?<!\bse )\brespir(?:a|o|ando) (?:muy |bien |demasiado )?"
    r"(?:rapido|raro|agitad[oa])\b|\bcuesta (?:mucho )?(?:trabajo )?"
    r"respirar\b",
    # señales de infarto
    r"\bmano (?:al|en el) pecho\b|\bagarr\w+ el pecho\b",
    r"\b(?:pecho|brazo|mare\w+)\b.{0,40}\bsud\w+ frio\b|"
    r"\bsud\w+ frio\b.{0,40}\b(?:pecho|brazo|mare\w+)\b",
    # un golpe en la cabeza que confunde, marea o hace vomitar
    r"\b(?:peg|golp|cay|descalabr)\w*\b.{0,40}\bcabeza\b.{0,50}\b"
    r"(?:confundid|desorientad|vomit|mare|sangr|no (?:recuerda|reconoce|"
    r"sabe (?:donde|quien)))",
    r"\b(?:confundid|desorientad)[oa]\b.{0,40}\b(?:peg|golp|cay)\w*\b"
    r".{0,30}\bcabeza\b",
    # sangre que no para
    r"\bno (?:l[ea] )?(?:para|deja) de (?:salir(?:le)? (?:la )?sangre|"
    r"sangrar)\b",
    r"\bno (?:(?:se|l[ea]|me) )*(?:para|detiene|quita) (?:el sangrado|"
    r"la sangre|la hemorragia)\b",
    r"\bsangr\w+ (?:\w+ ){0,3}no (?:(?:se|l[ea]) )*(?:para|detiene)\b",
    # la cara o la boca de lado: puede ser una embolia
    r"\blado de la cara (?:\w+ )?(?:caid|dormid|paraliz)|"
    r"\b(?:torcio|enchueco|durmio|paralizo) (?:la (?:boca|cara)|"
    r"(?:medio|la mitad del) cuerpo)\b|"
    r"\b(?:boca|cara) (?:\w+ ){0,2}(?:chueca|torcida|caida)\b",
    r"\b(?:boca|cara) (?:de lado|chueca|torcida|caida|dormida)\b|"
    r"\bchueco la (?:boca|cara)\b|\bcayo la mitad de la cara\b",
    r"\b(?:vomit|escup|tos)\w+ (?:\w+ )?sangre\b|\bespuma (?:por|de) la "
    r"boca\b",
    # alergia que cierra la garganta
    r"\bgarganta se [ml]e (?:esta )?(?:cierra|cerro|cerrando|hincho|"
    r"hinchando)\b|"
    r"\b[sm]e (?:me |le )?(?:esta )?(?:cierra|cerro|cerrando|hincho|"
    r"hinchando) la (?:garganta|lengua)\b|\b(?:reaccion alergica|"
    r"anafila\w+)\b",
    r"\b(?:se|me) (?:estan? |estoy )?(?:desmay|ahogando|ahoga\b|ahogo\b|"
    r"asfixi|desangr|convulsion|intoxic|envenen)",
    r"\b(?:ahogandose|desmayad[oa]|desmayandose|envenenaron|"
    r"sobredosis|desangr\w+)\b",
    r"\b(?:esta|estoy|sigue) (?:\w+ )?sangrando\b|\bsangra(?:ndo)? much|"
    r"\bmucha sangre\b|\bhemorragia\b",
    r"\b(?:choque|accidente|cho(?:co|caron|car)|volc\w+|atropell\w*)\b"
    r".{0,40}\b(?:herid|lesionad|atrapad|prensad|muert)",
    r"\b(?:hay|acaba de haber|acaba de pasar) (?:un|una) (?:\w+ )?"
    r"(?:choque|accidente|volcadura|atropellad[oa])\b(?! de horario)",
    rf"\b{_VEHICULO} "
    r"(?:\w+ ){0,2}volc|\bse volc(?:o|aron) (?:un|una|el|la) (?!pipa)",
    r"\b(?:atrapad|prensad)[oa]s? (?:\w+ ){1,3}(?:carro|coche|camion|"
    r"camioneta|elevador|vehiculo|fierros|maquina\w*|prensa|molino|"
    r"rodillos?|banda)\b",
    # "Mi tarjeta se atoró en la máquina" no: tiene que ser una persona.
    rf"\b{_PERSONA} (?:\w+ ){{0,3}}atorad[oa]s? (?:en|con|entre) (?:\w+ )?"
    r"(?:maquina|prensa|molino|rodillos?|banda|fierros)\b|\bator(?:o|ad[oa]) "
    r"(?:el|la|su) (?:mano|brazo|pierna|pie|dedos?)\b",
    # le pasaron el carro encima, le pasó un camión por encima
    rf"\b{_LE} pas(?:o|aron) (?:(?:el|la|un|una|su) {_VEHICULO} (?:por )?"
    rf"encima\b|(?:por )?encima (?:con )?(?:el|la|un|una|su) {_VEHICULO})\b",
    rf"\b{_VEHICULO} (?:\w+ ){{0,2}}(?:me|nos|l[oa]s?) "
    r"(?:tumbo|avento|arrastro|aplasto|prenso)\b(?! (?:el|la|las|los|mi|"
    r"un|una|agua|lodo|humo)\b)",
    r"\batropell(?:aron|ando)\b|\b(?:me|nos|l[oae]) atropello\b|"
    rf"\batropello (?:{_UNA} \w+ )?a {_UNA}\b|"
    rf"\b{_PERSONA} atropellad[oa]s?\b",
    rf"\b(?:{_PERSONA}|estoy|estamos|esta|estan|quedo|hay|varios) "
    r"(?:\w+ ){0,2}herid[oa]s?\b",
    r"\bduele .{0,15}\bpecho\b|\bdolor\w* .{0,20}\bpecho\b",
    r"\b(?:infarto|infartando|convulsion\w*|inconsciente|embolia|"
    r"perdio el conocimiento|"
    r"derrame cerebral|paro (?:cardiaco|respiratorio))\b",
    r"\b(?:tom|trag|beb|ingiri|com)(?:o|e|i|io|ue|aron) "
    r"(?:(?!agua)\w+ ){0,3}(?:cloro|veneno|raticida|mata ratas|"
    r"matarratas|sosa|acido(?! folico)|insecticida|thinner|tiner|"
    r"gasolina|detergente|jabon|pilas?|"
    r"(?:unas|muchas|varias|todas (?:l|su)as|demasiadas) pastillas)\b",
    r"\b(?:tom|trag)(?:o|e|ue) (?:como )?(?:[1-9]\d|diez|quince|veinte|"
    r"treinta|cuarenta|cincuenta) pastillas\b",
    r"\b(?:tom|trag)(?:o|e|ue) (?:unas|muchas|varias|todas las|"
    r"todas sus|demasiadas|un monton de|un frasco de|un bote de) "
    r"(?:pastillas|medicinas?)\b",
    r"\batragant|\bse le (?:atoro|atasco) .{0,25}\bgarganta\b",
    r"\b(?:se|me) (?:me |nos )?(?:esta|estoy) muriendo\b|"
    r"\bse (?:me |nos )?(?:va a morir|muere)\b|\bme voy a morir\b",
    r"\bcontracciones\b|\bse (?:me|le) rompio la fuente\b|"
    r"\b(?:va a|esta por) (?:dar a luz|parir)\b|\bya va a nacer\b|"
    r"\bpariendo\b|\btrabajo de parto\b",
    r"\b(?:llega|necesit\w+|urge|mand\w+|ocup\w+|pid\w+)\b"
    r".{0,12}\bambulancia\b(?! cuando)",
    rf"\bhay (?:un|una|unos) (?:{_PERSONA} )?(?:muert[oa]s?|cadaver)\b",
    r"\bcuerpo (?:\w+ )?(?:tirado|sin vida|flotando)\b",
    r"\b(?:se|me) (?:cayo|cai|aventaron) (?:(?:un|una) "
    rf"{_PERSONA} )?(?:del?|desde) (?:\w+ ){{0,2}}"
    rf"(?:{_ALTURA}|escaleras?|barda|arbol|andamio|poste|"
    r"(?:segundo|tercer) piso)\b",
    rf"\bse (?:me |nos )?cayo (?:{_UNA} )?{_PERSONA} (?:a|al|en) "
    r"(?:\w+ )?(?:pozo|coladera|barranc[oa]|canal|cisterna|rio|presa|"
    r"laguna)\b",
    rf"\b{_PERSONA} (?:se )?cayo (?:a|al|en|por) (?:\w+ )?(?:pozo|"
    r"coladera|alcantarilla|barranc[oa]|canal|cisterna|rio|registro|"
    r"zanja|alberca)\b",
    r"\b(?:pico|mordio|picaron) (?:un|una|unas) (?:alacran|vibora|"
    r"serpiente|abejas|arana)",
    # un perro ataca a una persona
    rf"\b{_FIERA} (?:\w+ ){{0,3}}(?:atacando|mordiendo|ataco|atacaron|"
    rf"agarro|agarraron|mordio|mordieron) a {_UNA} (?:\w+ )?{_PERSONA}\b",
    rf"\b{_FIERA} (?:\w+ ){{0,2}}(?:me|nos|l[oae]s?) estan? "
    r"(?:atacando|mordiendo)\b",
    r"\b(?:me|nos|l[oae]s?) (?:estan? )?(?:atacando|mordiendo|ataco|"
    rf"atacaron) (?:un|una|unos|unas|el|la|los|las) {_FIERA}\b",
    r"\b(?:se|me|nos) quem(?:o|e|aron) (?:\w+ ){0,3}con (?:el |la )?"
    r"(?:agua|aceite|acido|cafe|sopa|caldo)\b",
    r"\b(?:me|nos|les?|se)\b.{0,20}\b(?:cay|ech|volte|derram|salpic|avent)"
    r"(?:o|aron)\b.{0,30}\b(?:aceite|agua|cafe|sopa|caldo|leche|manteca) "
    r"(?:muy )?(?:hirviendo|caliente)\b",
)
_SE_DESPIDIO = (
    r"\b(?:dejo|escribio|mando|encontr\w+) (?:(?:una?|su) )?(?:carta|nota|"
    r"mensaje|audio) (?:de despedida|despidiendose)\b",
    r"\bcartas? (?:\w+ )?para despedir(?:me|se)\b",
)
_CUERPO = (r"(?:piernas?|nalgas?|pechos?|cuerpo|senos|partes|cintura|"
           r"entrepierna|genitales|gluteos?|trasero|vagina|pene|boca)")
_VIOLENCIA_FAMILIAR = (
    # Mi esposo me pega / mi papá la golpea / me pega mi esposo
    rf"{_AGRESOR} .{{0,25}}\b(?:me|nos) (?:\w+ ){{0,2}}{_AGREDE}",
    rf"{_AGRESOR} (?:\w+ ){{0,3}}(?:les?|l[oa]s?) (?:esta )?"
    rf"(?!\w+aron\b){_AGREDE}",
    rf"{_AGRESOR} (?:\w+ ){{0,2}}(?:l[oa]s? )?{_AGREDE} "
    rf"(?:sexualmente )?(?:a|de) {_UNA} ",
    rf"{_AGRESOR} .{{0,60}}\b(?:me|nos) (?:{_AGREDE}|manda amenazas)",
    rf"\b{_LE} (?:\w+ ){{0,2}}{_AGREDE} (?:\w+ ){{0,3}}{_AGRESOR}",
    rf"{_AGRESOR} .{{0,40}}\b{_ATACARME}|"
    rf"\b{_ATACARME} (?:\w+ )?{_AGRESOR}",
    rf"^(?!.*\b{_AUTORIDAD}).*\b(?:(?:golpe|peg)(?:a|o|aba|ando)|"
    r"amenaza|maltrata)(?: \w+)? a (?:mi|su|la) (?!hij|nin)"
    rf"(?:{_FAMILIA}|mujer|senora)\b",
    r"\bviolencia (?:familiar|domestica|de genero)\b",
    rf"^(?!.*\b(?:{_EXTRANO}|(?:vecin|jef|patron|{_AUTORIDAD})\w*)\b).*"
    r"\bme (?:quiere|quiso|va a) (?:matar|pegar|golpear|ahorcar)\b",
    rf"{_AGRESOR} (?:\w+ ){{0,3}}(?:violent[oa]|agresiv[oa])\b",
    rf"{_AGRESOR} (?:\w+ ){{0,3}}no (?:me|nos|la) deja salir\b"
    r"(?! (?:a|con) )",
    rf"\bmiedo (?:a|de|que) .{{0,10}}{_AGRESOR}",
    # Me avienta contra la pared, me daba de patadas, la trae moreteada.
    rf"{_AGRESOR} .{{0,60}}\b(?:me|nos|l[ao]) (?:\w+ )?(?:avient\w+ (?:contra|"
    rf"l[oa]s)|d(?:a|aba|io) de (?:patadas|golpes)|trae (?:\w+ )?(?:moreteada|"
    rf"golpeada|amenazada)|encierra|jal\w+ del (?:cabello|pelo))\b",
    rf"\bmi (?:ex|{_PAREJA})\b.{{0,40}}\b(?:pate|golpe|tumb|forz|romp)\w* "
    r"(?:la|mi) (?:puerta|ventana|reja|chapa)\b",
    # violencia sexual
    r"\b(?:me|nos) (?:\w+ ){0,3}viol(?:o|aron|a|an|aba|ar)\b|"
    r"\bl[ao]s? viol(?:o|aron)\b",
    rf"\bviol(?:o|aron|a|an|ando|ar) a {_UNA}\b",
    r"\bviolarme\b|\b(?:fui|fue) violada?\b",
    r"\bme abus(?:o|a|aron)\b|\babus(?:o|a|an|aba|aron|ando) "
    r"(?:sexualmente )?de (?:mi\b|"
    rf"(?:mi|su|una|la) (?!nin|menor|bebe){_PERSONA})",
    r"\boblig\w+ a (?:tener (?:relaciones|sexo)|acostar)",
    rf"\b{_PERSONA} .{{0,20}}\bme (?:esta )?(?:toca|toco|tocaba|"
    r"tocando|manosea|manoseo)"
    # "me toca por turno el agua", "me toca en mi casilla"
    r"(?! (?:por|en) (?:(?:el|la|mi) )?(?:turnos?|mes|casilla))"
    r"(?= (?:y|mis?|cuando|en|por|la pierna|"
    r"las? partes?|sin|mientras|a la fuerza)\b|$)",
    r"\bmanose(?:o|a|aron|an)\b",
    rf"^(?!.*\b(?:medic[oa]|doctora?|enfermer[oa]|sol)\b).*\bme (?:esta )?"
    rf"toc(?:a|o|aba|aron|ando) (?:las?|los|el|mis?) {_CUERPO}\b",
    rf"{_AGRESOR} (?:\w+ )?toc(?:a|aba|o) a {_UNA} {_PERSONA}\b",
    r"\b(?:abuso|agresion|violacion) sexual\b",
)
# Posible abuso a una niña, un niño o adolescente. No hace falta que quien
# avisa lo llame abuso: basta que cuente que un adulto toca, escribe a solas,
# pide fotos o encierra.
_MENORES = (rf"(?:{_MENOR}|adolescentes?|(?:niet|sobrin)(?:it)?[oa]s?|"
            r"alumn(?:it)?[oa]s?|(?:herman|prim)it[oa]s?)")
_ADULTO = (r"(?:maestr[oa]s?|profe(?:sor(?:a|es)?)?s?|director(?:a|es)?|"
           r"prefect[oa]s?|conserjes?|intendentes?|entrenador(?:a|es)?|coach|"
           r"instructor(?:a|es)?|vecin[oa]s?|chofer(?:es)?|conductor(?:es)?|"
           r"pastor(?:es)?|sacerdotes?|cura|doctor(?:a|es)?|medic[oa]s?|"
           r"jef[ea]|patron|padrastro|companer[oa]s?|hombres?|senor(?:es)?|"
           r"adult[oa]s?|tipos?|sujetos?|desconocid[oa]s?|alguien|amigo|"
           r"novio)")
_PARIENTE = (r"(?:ti[oa]s?|abuel(?:it)?[oa]s?|prim[oa]s?|cunad[oa]s?|papa|"
             r"padre|mama|hermano|espos[oa]|marido|pareja|ex)")
_CUALQUIERA = rf"(?:{_ADULTO}|{_PARIENTE})"
_TOCA = (r"(?:toc(?:an?|o|aron|aban?|ando)|manose\w+|acaric\w+|"
         r"bes(?:an?|o|aron|aban?|ando)|acos(?:an?|o|aron|aban?|ando))\b"
         r"(?! (?:muy |bien |re)?(?:bien|mal|bonito|padre|fuerte|suave)\b)")
_INTIMO = (r"(?:desnud\w+|intim\w+|sexual\w*|obscen\w+|sin ropa|"
           r"en calzones|sin que (?:yo|nadie|nos)|a escondidas|"
           r"que no (?:me |nos |le |lo )?diga\w*)")
_MANDA = r"(?:mand|envi|escrib|pid|tom|sac|exig|ensen|pas)\w+"
_ESCOLAR = (r"(?!.*\b(?:de|del|sobre|con|para|por) (?:la |el |las |los |su |"
            r"una? )?(?:tareas?|trabajos?|juntas?|examen\w*|credencial\w*|"
            r"graduacion|anuario|festival|horarios?|calificaciones|partidos?|"
            r"entrenamientos?|cumpleanos|inscripcion)\b)")
_ENCIERRA = r"(?:encierran?|encerro|encerraron|encerraban?)"
_CON_UN_MENOR = rf"^(?=.*\b{_MENORES}\b)"
_ABUSO_A_MENOR = (
    # El maestro de mi hija la toca; mi hija dice que su tío la manosea
    rf"{_CON_UN_MENOR}(?=.*\b{_CUALQUIERA}\b).*"
    rf"\bl[oa]s? (?:esta |estaba |\w+mente )?{_TOCA}",
    rf"{_CON_UN_MENOR}.*\bles? (?:esta |estaba )?{_TOCA} "
    rf"(?:\w+ ){{0,2}}{_CUERPO}\b",
    rf"\b(?:manose\w+|acaric\w+|bes(?:a|o|aba)|acos(?:an?|o|aba)) a "
    rf"{_UNA} {_MENORES}\b",
    # «Le toca a mi hija pasar» habla de un turno.
    rf"(?<!\ble )(?<!\bles )\btoc(?:a|o|aba|aron) a {_UNA} {_MENORES}\b"
    r"(?! \w+(?:ar|er|ir)(?:se)?\b)",
    rf"\b(?:abus\w+|agresion|violacion) (?:sexual(?:mente)? )?(?:de|a|contra) "
    rf"{_UNA} {_MENORES}\b|\babuso (?:sexual )?infantil\b",
    rf"\bviol(?:o|aron|a|an|ando|ar|aba) a {_UNA} {_MENORES}\b",
    # «Toca a Sofía, mi hija»
    rf"\b(?:toc|manose|acaric|bes)(?:a|o|aba|aron) a (?:\w+ ){{1,3}}mi "
    rf"{_MENORES}\b(?! \w+(?:ar|er|ir)(?:se)?\b)",
    # Le agarra las piernas, la sienta en sus piernas, le baja el short.
    rf"{_CON_UN_MENOR}.*\b(?:les? (?:\w+ )?(?:agarr|sob|apret|roz|jal)\w*|"
    rf"(?:agarr|sob|apret|toc)\w+les?) (?:l[ao]s?|el|sus) {_CUERPO}\b",
    rf"\bsient\w+ a {_UNA} {_MENORES} en sus piernas\b",
    rf"{_CON_UN_MENOR}.*\b(?:les?|l[ao]s?) (?:baj|quit|levant)\w* "
    r"(?:el|la|los|las|su) (?:shorts?|pantalon|faldas?|ropa|calzon\w*|"
    r"blusas?|pants)\b",
    rf"{_CON_UN_MENOR}(?=.*\b{_ADULTO}\b).*\b(?:se bane con (?:el|ella)|"
    r"se (?:l[ea]s? )?ensen\w+ desnud\w+|cosas feas|es su novia|"
    r"abraza (?:\w+ )?a la fuerza|acompan\w+ a su (?:coche|carro|casa|"
    r"cuarto|camioneta))\b",
    # Un adulto se mete al baño con ellas.
    rf"\b{_ADULTO} (?:\w+ ){{0,3}}se met\w+ (?:\w+ ){{0,4}}?(?:con|cuando "
    rf"estan?|donde estan?) (?:\w+ )?{_MENORES}\b",
    # Le manda mensajes, le pide fotos
    rf"{_CON_UN_MENOR}{_ESCOLAR}(?=.*\b{_ADULTO}\b).*"
    rf"\bles? (?:\w+ ){{0,2}}{_MANDA} (?:\w+ ){{0,2}}"
    r"(?:mensajes?|fotos?|videos?|whats\w*|audios?)\b",
    rf"{_CON_UN_MENOR}(?=.*\b(?:mensajes?|fotos?|videos?)\b)"
    rf".*\b{_INTIMO}\b",
    # La encierra; se encierra con ella
    rf"{_CON_UN_MENOR}(?!.*\b{_ANIMAL}\b)(?=.*\b{_CUALQUIERA}\b).*"
    rf"(?<!\bno )\b(?:l[oa]s? {_ENCIERRA}|se {_ENCIERRA} con|"
    rf"{_ENCIERRA} a {_UNA} {_MENORES})\b",
)
_NINEZ = (
    *_ABUSO_A_MENOR,
    rf"^(?!.*\b{_AUTORIDAD}).*\b(?:{_PEGA}|golpe(?:an?|o|aban?|"
    rf"aron|ando)\b|maltrat\w+|abus(?:an?|o|aron)) .{{0,15}}\b{_MENOR}\b",
    rf"\b(?:{_MENOR}|niet[oa]s?) (?:sin comer|sin comida) (?:\w+ )?"
    r"(?:ni |y )?(?:amarrad|encerrad)\w*",
    rf"\b{_MENOR} (?:\w+ ){{0,2}}(?:amarrad|encadenad|encerrad|golpead|"
    r"abandonad)[oa]s?\b",
    rf"\bencerrad[oa]s? (?:\w+ )?a (?:{_UNA} )?{_MENOR}\b",
    r"\bencontr\w+ (?:a )?(?:un|una) (?:bebe|nin[oa]|recien nacid[oa])\b",
)
_DESAPARICION = (
    rf"\b{_PERSONA}\b.{{0,25}}\b(?:no aparecen?|desaparec(?:io|ieron)|"
    r"desaparecid[oa]s?|no ha (?:regresado|vuelto)(?! (?:el|la|mi|a "
    r"trabajar|a abrir))|no (?:regreso|volvio|llego) (?:a dormir|a "
    r"(?:la )?casa|anoche|ayer))\b",
    rf"\b{_PERSONA}\b.{{0,45}}\by (?:ya )?no aparece\b",
    r"\b(?:no aparecen?|desaparec(?:io|ieron)) (?:a )?"
    rf"{_UNA} {_PERSONA}\b",
    rf"\b(?:subieron|metieron) a {_UNA} {_PERSONA} a .{{0,15}}\b"
    r"(?:camioneta|carro|coche|fuerza)\b",
    r"\b(?:secuestraron|secuestro|levantaron|se llevaron|"
    r"se robaron) (?:a|al) (?:mi|un[oa]?|su|la|nuestr[oa]|"
    rf"{_PERSONA})\b(?! .{{0,12}}\b(?:hospital|ministerio|separos))",
    # se acaban de llevar a mi hermano; a mi primo se lo llevaron en un carro
    rf"\bse (?:lo |la )?(?:acaban de|estan) llev(?:ar|ando) a {_UNA} "
    rf"{_PERSONA}\b(?! .{{0,12}}\b(?:hospital|clinica|doctor|ministerio|"
    r"separos|urgencias))",
    rf"\b{_PERSONA}\b.{{0,30}}\bse l[oa]s? (?:acaban de )?llev(?:aron|ar) "
    rf"en (?:un|una) (?:\w+ )?{_VEHICULO}\b",
    rf"\b(?:se llev|arrebat)(?:o|aron) a {_UNA} (?:\w+ )?{_PERSONA} "
    r"(?:\w+ ){0,3}a la fuerza\b",
    r"\bme (?:secuestraron|tienen secuestrad)",
    # subieron a la fuerza a mi primo; subieron a alguien a la fuerza
    rf"\b(?:sub|met|trep|jal|llev)(?:o|io|ieron|aron) a la fuerza a "
    rf"(?:alguien|{_UNA} (?:\w+ )?{_PERSONA})\b",
    rf"\b(?:sub|met|trep|jal)(?:o|io|ieron|aron) a (?:alguien|{_UNA} "
    rf"(?:\w+ )?{_PERSONA}) (?:\w+ ){{0,5}}a la fuerza\b",
    rf"\b{_EXTRANO} (?:\w+ ){{0,2}}(?:subio|metio) a {_UNA} (?:\w+ )?"
    rf"{_PERSONA} (?:\w+ ){{0,3}}a (?:un|una|su) {_VEHICULO}\b",
    # no regresó de la escuela, no llegó y tiene el celular apagado
    rf"\b(?:{_MENOR}|{_FAMILIA})\b.{{0,30}}\bno (?:regreso|volvio|llego|"
    r"ha (?:regresado|vuelto|llegado)) (?:de (?:(?:la|el|su|una) )?"
    r"(?:escuela|kinder|primaria|secundaria|prepa\w*|universidad|"
    r"trabajo|trabajar|jugar|fiesta|tienda|calle|baile|antro)\b|"
    r"(?:\w+ ){0,12}(?:apagad[oa]|no contesta)\b)",
    # una persona mayor que se desorienta y salió
    r"\b(?:alzheimer|demencia)\b.{0,60}\b(?:no l[oa] (?:encontramos|"
    r"encuentro|hallamos|localizamos)|no (?:regresa|ha regresado|regreso|"
    r"aparece|vuelve)|se (?:salio|escapo|perdio|extravio))\b",
    r"\bse (?:salio|escapo|perdio|extravio)\b.{0,60}\b(?:alzheimer|"
    r"demencia)\b",
    rf"\b{_FAMILIA}\b.{{0,40}}\b(?:salio|se fue|fue a|iba)\b.{{0,70}}\b(?:"
    r"no l[oa] (?:encontramos|encuentro|hallamos|localizamos)|"
    r"desde (?:\w+ ){0,4}no (?:contesta|responde|sabemos nada))\b",
    r"\bno (?:encuentro|encontramos|localizo|localizamos) a "
    rf"{_UNA} {_PERSONA}",
    r"\bno (?:sabemos|se|sabe) (?:nada )?(?:de|donde esta) "
    rf"{_UNA} {_FAMILIA}\b",
    rf"\bse (?:me |nos )?perd(?:io|ieron) {_UNA} "
    rf"(?:{_MENOR}|{_FAMILIA})\b",
    rf"\b(?:{_MENOR}|{_FAMILIA}) se (?:me |nos )?perdio(?= (?:y|en|desde|"
    r"ayer|hoy|hace)\b|$)",
)
# Alguien está retenido y piden rescate. Si solo es lo que dice una llamada,
# puede ser falsa: eso es extorsión, que aconseja comprobarlo.
_SECUESTRO = (
    r"^(?!.*\b(?:dic|habl|llam|marc)\w+ (?:\w+ ){0,3}que (?:ya )?"
    r"(?:l[oa] |me |nos )?(?:tienen|secuestraron|levantaron|se llevaron))"
    r".*(?:\b(?:secuestraron|levantaron|se llevaron) a\b.{0,60}\b(?:pid|"
    r"exig|quier)\w+ (?:\w+ )?(?:rescate|dinero)\b|"
    r"\btienen (?:secuestrad|retenid)[oa]s?\b.{0,60}\b(?:pid|exig|quier)"
    r"\w+ (?:\w+ )?(?:rescate|dinero)\b|"
    r"\b(?:pid|exig)\w+ (?:\w+ )?rescate (?:por|para soltar))",
)
# "Me llamaron diciendo que secuestraron a mi hija y piden dinero."
_SECUESTRO_POR_LLAMADA = (
    r"\b(?:dic|habl|llam|marc)\w+ (?:\w+ ){0,3}que (?:ya )?(?:l[oa] |me |"
    r"nos )?(?:tienen|secuestraron|levantaron|se llevaron) a\b.{0,60}"
    r"(?:\b(?:pid|exig|quier)\w+ (?:\w+ )?(?:rescate|dinero|deposito)\b|"
    r"\bsi cuelg)",
)
_EXTORSION = (
    r"\b(?:pid|exig|quier|amenaz)\w+\b.{0,30}\b(?:public|difund|sub|mand|"
    r"compart)\w+ (?:mis?|unas|las|sus) (?:fotos?|videos?)\b",
    r"\bfotos?\b.{0,50}\b(?:quieren|piden|exigen) dinero\b",
    r"\bextorsion(?:an|aron|ando|a\b|o\b|ar)",
    r"\bpag\w+ (?:el )?derecho de piso\b",
    r"\b(?:una|es|de) extorsion\b(?=.{0,20}\b(?:ahorita|llamada|"
    r"telefon|ahora))",
    rf"\bcobr(?:ar|o|an?|aron|ando|en) {_PISO}(?! (?:y|de|extra|nuevo))",
    r"\b(?:pid|exig|cobr|pag)\w+ (?:\w+ ){0,2}cuota (?:para|por) "
    r"(?:dejar|trabajar|proteccion|seguridad|no )",
    r"\btienen secuestrad|\b(?:pid|quier|exig)\w+ (?:\w+ )?rescate\b",
    r"\b(?:pid|exig)\w+ (?:\w+ )?(?:dinero|deposito) .{0,12}\bno (?:"
    r"matar|golpear|quemar|hacer(?! (?:el|la|los|las|un|una) "
    r"(?:examen|multa|infraccion|tramite|fila|prueba|cita)))",
    # «La patrulla me pidió dinero para no llevarme» es una mordida.
    r"^(?!.*\b(?:policias?|patrullas?|patruller\w+|agentes?|transitos?)\b)"
    r".*\b(?:pid|exig)\w+ (?:\w+ )?(?:dinero|deposito) .{0,12}\bno llevar",
    rf"\btienen a {_UNA} {_FAMILIA}\b.{{0,30}}\b(?:dinero|deposit|"
    r"pag|rescate)",
    r"\b(?:muerte|mat[aeo]\w*|dano|quem\w+|golpe\w+)\b.{0,25}\bsi no "
    r"(?:les? )?(?:pag|doy|damos|deposit|entreg|mand)",
    r"\bsi no (?:les? )?(?:pag|doy|damos|deposit|entreg)\w* .{0,25}"
    r"\b(?:mat[ae]|hacen|hacer dano|quem|venir por)",
    # «La cuota o nos queman el puesto», «y si no, nos rompen los vidrios»
    r"\b(?:cobr|pid|exig|pag|cuota)\w*\b.{0,90}\b(?:o|si no) (?:me|nos|les?) "
    r"(?:quem|mat|golpe|romp)(?:an?|en?)\b",
    r"\bsaben donde (?:vivo|vivimos|estudian|viven mis|trabajo)\b",
    r"\bcooperar con la mana\b|\bpagar\w* proteccion\b(?! civil)",
    r"\b(?:pid|cobr|exig)\w* (?:\w+ ){0,3}pesos (?:\w+ ){0,9}para dejar"
    r"(?:me|nos) (?:trabajar|chambear|vender)\b",
)
_DESBORDE = (
    rf"\b{_RIO}\b.{{0,25}}\b(?:desbord|se salio|se metio|metiendo|creciendo|"
    r"saliendo|crecio|se rompio|revento)",
    rf"\b(?:desbord\w*|se salio) (?:\w+ ){{0,2}}{_RIO}\b",
    rf"\bse (?:me |nos )?(?:ya )?(?:metio|revento|esta metiendo|"
    rf"esta derramando) (?:el|la) {_RIO}\b",
    r"\bnos estamos inundando\b|\binundandose\b",
    r"(?<!\bno )(?<!\bno esta )\bentrando "
    r"(?:el |mucha )?agua (?:a|en|por) .{0,8}\b(?:casas?|local|cuarto|"
    r"escuela|carro)\b",
    r"\bse (?:me |nos |le )?(?:esta|estan) (?:inundando|metiendo (?:el "
    r"|mucha )?agua)",
    r"\bagua (?:del rio )?(?:se )?(?:nos |me )?(?:esta|sigue) "
    r"(?:subiendo|metiendo)",
    r"\b(?:agua|inund\w+|rio|lluvia)\b.{0,40}\b(?:atrapad|no (?:podemos|"
    r"puedo|pueden|puede) salir|en el techo|al cuello|a la cintura)",
    r"\batrapad.{0,30}\b(?:agua|inundacion|rio|techo|azotea)\b",
)
_VIOLENCIA = (
    r"\b(?:balazos?|balacera|disparos|disparando|tiroteo|balear\w*|"
    r"balace\w+)\b",
    rf"\b{_LE} (?:esta(?:ba)?n?|vienen?|venian?|andan?) "
    r"(?:robando|asaltando|"
    r"golpeando|pegando|siguiendo|persiguiendo|atacando|matando|"
    r"amenazando|apuntando|ahorcando)",
    r"\bestan (?:robando|asaltando|golpeando|matando|peleando)",
    rf"\b{_ATACARME}",
    r"\bestan? (?:golpe|peg|mat|asalt|ahorc)[ae]?a?ndol[eoa]s?\b",
    r"\bme (?:per)?sigu?en? (?:un|una|unos|el|la) "
    rf"(?:{_EXTRANO}|carro|camioneta|moto)",
    r"\bse estan (?:agarrando|peleando|dando|golpeando)\b",
    r"\b(?:personas?|hombres?|sujetos?|tipos?|gente|alguien|grupo|"
    r"comando|encapuchados|jovenes|muchachos?) armad[oa]s?\b",
    rf"\b(?:{_PERSONA}|{_EXTRANO}|alumn[oa]s?|estudiantes?)\b"
    r".{0,15}\b(?:con|trae|traen|saco|"
    rf"sacaron|tiene) (?:un |una )?{_ARMA}\b",
    rf"\b{_LE} (?:saco|sacaron) (?:un |una |la |el |su )?{_ARMA}\b",
    r"\bme (?:peg|golpe)\w+ .{0,40}\bme ahorco\b",
    # la obra o la lluvia también "nos tienen encerrados"
    r"^(?!.*\b(?:obras?|zanjas?|trafico|lluvias?|inundacion|puestos?)\b).*"
    r"\b(?:me|nos) tienen? (?:\w+ )?encerrad[oa]s?\b",
    # un extraño intenta llevarse a alguien
    rf"\b{_EXTRANO} (?:se (?:\w+ )?{_QUIERE} llevar|{_QUIERE} llevarse) a "
    rf"{_UNA} (?:\w+ )?{_MENOR}\b",
    rf"\b{_QUIERE} subir a {_UNA} (?:\w+ )?{_MENOR} a su {_VEHICULO}\b",
    rf"\b(?:llevar(?:se)?|jal\w+|subir) a {_UNA} (?:\w+ )?{_PERSONA} "
    r"(?:\w+ ){0,3}a la fuerza\b",
    rf"(?<!\babejas )(?<!\bavispas )\bacaban de picar a {_UNA} {_PERSONA}\b",
    rf"\b(?:apunt|amenaz|asalt|atac)\w+ .{{0,15}}\b{_ARMA}\b",
    r"\b(?:apunal|acuchill|navajea|navajeo|asesin)\w+",
    rf"\b{_LE} (?:dispar|dieron un tiro|tiraron a matar)",
    rf"\bmat(?:o|aron|ando) a {_UNA}\b",
    rf"\b{_LE} {_QUIERE} (?:volver a )?{_ATACAR}\b(?! (?:la|el|mi) "
    r"(?:luz|senal|agua|voto))",
    rf"\b(?:quieren|van a|quisieron|tratan de) {_ATACAR}"
    rf"(?:me|nos|l[aeo])?\b(?= a {_UNA} {_PERSONA}|$)",
    r"\bamenaz\w+ (?:\w+ )?(?:con|de) (?:matar|muerte|quemar|golpear|"
    r"hacer|violar|bomba)",
    r"\b(?:si .{0,30}|que )me mat[ae]n?\b|\bverme muert[oa]\b",
    rf"\b(?:golpe(?:o|an?|aban?|aron)|{_PEGA}|pate(?:o|aron)|linch\w+) a "
    rf"{_UNA} {_PERSONA}\b",
    r"\bse (?:estan? (?:queriendo )?met\w+|metieron|metio|quieren? "
    r"meter|brincaron) (?!(?:el |la )?(?:agua|lluvia|lodo|humo|"
    rf"{_ANIMAL}))(?:\w+ ){{0,4}}(?:casa|depa|departamento|cuarto|"
    r"edificio|negocio|patio|azotea)\b",
    r"\b(?:quier\w+|intent\w+|trat\w+ de) (?:entrar|meterse) (?:a|en) mi "
    r"casa\b|\bestan? entrando a robar\b",
    rf"\b{_EXTRANO} .{{0,20}}\b(?:subirme|llevarme|jalarme|me quier\w+ "
    r"(?:subir|llevar|jalar))\b",
    rf"\bpic(?:o|aron) .{{0,10}}\b{_ARMA}\b",
    rf"\bhay (?:{_EXTRANO}|un {_EXTRANO}) (?:\w+ ){{0,2}}"
    r"(?:en|de) mi (?:casa|patio|azotea|cuarto|departamento)\b",
    rf"\b(?:{_EXTRANO}|estan|quieren)\b.{{0,25}}\b(?:abrir|forz\w+|"
    r"tumba\w*|tira\w*|patea\w*) (?:la|mi) (?:puerta|chapa|reja|"
    r"cortina)\b",
    r"\b(?:rina|golpiza)\b",
    rf"(?<!\bse )\b(?:me|nos|les?) (?:romp|quebr|part|pic)(?:io|ieron|o|aron)"
    rf" (?:el|la) (?:brazo|nariz|cara|cabeza|hocico)\b(?= a |$| por | con )",
    r"\btra(?:en|e|ian?) (?:un |una )?(?:navajas?|cuchillos?|pistolas?)\b",
    # me sigue hasta mi casa, se me repega en el camión
    r"\b(?:tipo|hombre|senor|sujeto|ex) (?:\w+ ){0,4}?me (?:sigue|jalonea|"
    r"espera y me|persigue)\b",
    r"\bse me (?:repega|arrima|restriega)\b|\bse frota conmigo\b",
    r"\bme (?:nalgue|jalone)\w+|\bme (?:toc|agarr|roz|sob)\w* "
    r"(?:las nalgas|los pechos|los senos|el pecho y)\b",
    r"\barrastra\w* a (?:una?|la|mi) (?:muchacha|mujer|senora|joven)\b",
    # anda con el machete correteando a mi mamá
    rf"\b{_ARMA}\b.{{0,30}}\bcorret\w+ (?:a {_UNA} )?(?:\w+ )?{_PERSONA}\b",
    rf"\b(?:corret|persig|persigu)\w+ .{{0,40}}\bcon (?:un|una|el|la|su) "
    rf"{_ARMA}\b",
)
_ELECTRICO = (
    r"\bcables?\b.{0,25}"
    r"\b(?:caidos?|tirados?|suelto|chispa\w*|en el piso)",
    rf"\b{_CABLE}.{{0,25}}\b(?:colgando|cuelgan?|sueltos|echando|"
    r"en el suelo|se cayo|se cayeron|se revento)",
    r"\b(?:cay(?:o|eron)|(?<!\bse )cuelgan?|revento|reventaron|trozo|"
    r"pegado a) "
    rf"(?:\w+ ){{0,3}}{_CABLE}",
    r"\b(?:transformador|poste|medidor|contacto|apagador|enchufe|mufa)"
    r"(?:e?s)?\b.{0,25}\b(?:explot|tron(?:o|aron|ando)|chisp|lumbre|humo|"
    r"fuego|quemando)",
    r"\b(?:humo|lumbre|fuego|quemado)\b.{0,25}\b(?:enchufe|contacto|"
    r"apagador|medidor|mufa|clavija|multicontacto|cables?)\b",
    r"\b(?:explot\w+|trono|estallo|revento) .{0,12}transformador",
    r"\b(?:ech|sac|sal|avient)\w+ (?:\w+ )?chispas\b",
    r"\bpostes?\b.{0,25}\b(?:cayo|cayeron|caido|cayendo|caerse|caer|"
    r"tirado|ladeado)\b|\bcayo (?:\w+ ){1,2}poste\b",
)
_CAYO_UN_MURO = (
    rf"\bse (?:vencio|hundio) (?:el|la|un|una|mi) {_MURO}\b",
    rf"\b(?:desplomo|colapso|vino abajo|vino encima) (?:\w+ ){{1,3}}"
    rf"{_MURO}\b|\b{_MURO} (?:\w+ ){{0,3}}(?:se )?(?:desplomo|colapso|"
    r"vino abajo|vino encima)\b",
    # «Se cayó frente a mi casa»: ahí se cayó una persona, no la casa.
    r"\b(?:cayo|cayeron|cayendo|vino) (?!del? |desde |enfrente |frente |"
    r"afuera |fuera |cerca |ahi |saliendo |entre )"
    rf"(?:\w+ ){{0,3}}(?<!\bde la )(?<!\bdel )(?<!\bde mi ){_MURO}\b",
    # «Afuera de mi casa ya se cayó una señora»: la casa es solo la seña.
    rf"(?<!\bde mi )(?<!\ba mi )(?<!\ben mi )(?<!\bde la )(?<!\ba la )"
    rf"(?<!\ben la )\b{_MURO} (?:\w+ ){{0,4}}se (?:nos |me |le )?"
    r"(?:cayo|esta cayendo|cayeron)\b",
    rf"\b{_MURO} (?!(?:ya |ahi )?(?:una?|otr[oa]|el|la|mi|dos) "
    rf"(?:\w+ )?{_PERSONA}\b)(?:\w+ ){{0,4}}se (?:nos |me |le )?(?:cayo|"
    rf"esta cayendo|cayeron)\b(?! {_UNA} (?:\w+ )?{_PERSONA}\b)",
    rf"\b{_MURO} (?:se )?(?:le|les|me|nos) cayo\b|\b{_PERSONA} "
    r"(?:quedo|quedaron) (?:enterrad|sepultad|aplastad)",
    r"\b(?:cayo|vino) .{0,30}\bencima (?:de|a) .{0,12}"
    rf"{_PERSONA}\b",
    rf"\b(?:{_PERSONA}|hay)\b.{{0,20}}\b(?:sepultad|aplastad|"
    r"enterrad[oa]s? (?:por|bajo|en el lodo)|bajo (?:los |la )?"
    r"(?:escombros|tierra|barda|losa)|entre los escombros)",
)
_DERRUMBE = (
    r"\b(?:socavon|hoyo|hundimiento|tierra)\b.{0,15}\bse trago\b",
    r"\b(?:hay|hubo|paso|ocurrio|acaba de haber) (?:un |una )?(?:\w+ )?"
    r"(?:derrumbe|deslave|desgajamiento|alud)s?\b",
    r"\bse (?:me |nos )?(?:esta |estan )?(?:derrumb|desgaj|deslav)\w+",
    r"\b(?:derrumbad|colapsad)[oa]s?\b.{0,25}\b(?:gente|personas?)\b|"
    rf"\b{_MURO} (?:\w+ )?derrumbad[oa]s?\b",
    rf"\b{_MURO} (?:\w+ ){{0,3}}a punto de (?:caer|derrumb|colaps)",
    rf"\b{_MURO} (?:\w+ ){{0,3}}(?:quedo|esta) (?:muy )?(?:inclinad|ladead|"
    r"tronando|crujiendo|separad[oa] de)",
    # Atrapadas sin decir por qué: que vaya el 911 y nadie se meta.
    r"\b(?:gente|personas?|familia|estamos|estoy|quedamos|quede|"
    rf"{_PERSONA}) (?:\w+ )?atrapad|\b(?:hay|quedaron) atrapad",
)

# De arriba abajo gana la primera, así que el orden decide qué se aconseja.
# Un tipo puede aparecer más de una vez: lo más grave o específico va arriba.
_LO_MAS_GRAVE = (
    # 1. Agresión o crisis. "Mi esposo me quería matar" es agresión; "me
    #    quería matar", crisis. Quien amenaza con matarse y matar a otros es
    #    un agresor: no se pide que alguien se quede con él.
    ("violencia_familiar", _AGRESOR_QUIERE_MATAR),
    ("violencia_en_curso", _QUIEREN_QUITARME_LA_VIDA),
    ("crisis_emocional", _CRISIS),
)
_LUGAR_INSEGURO = (
    # 2. El lugar sigue siendo peligroso, también para quien auxilia. Va antes
    #    que las personas heridas o atrapadas.
    ("gas", _GAS),
    ("incendio", _INCENDIO),
    ("humo_encerrado", _HUMO_ENCERRADO),
    ("quimico", _QUIMICO),
    ("violencia_en_curso", _BALACERA),
    ("riesgo_electrico", _CORRIENTE),
    ("desborde", _ARRASTRA_EL_AGUA),
    ("derrumbe", _CAYO_UN_MURO),
)
_SENALES = (
    *_LO_MAS_GRAVE, *_LUGAR_INSEGURO,
    # 3. Alguien necesita atención médica ya, o se despidió.
    ("medica", _MEDICA),
    ("crisis_emocional", _SE_DESPIDIO),
    # 4. Violencia y amenazas, de la más específica a la más general.
    ("violencia_familiar", _VIOLENCIA_FAMILIAR),
    ("ninez", _NINEZ),
    ("secuestro", _SECUESTRO),
    ("extorsion", _SECUESTRO_POR_LLAMADA),
    ("desaparicion", _DESAPARICION),
    ("extorsion", _EXTORSION),
    # 5. Las demás señales de un lugar inseguro.
    ("desborde", _DESBORDE),
    ("violencia_en_curso", _VIOLENCIA),
    ("riesgo_electrico", _ELECTRICO),
    ("derrumbe", _DERRUMBE),
)
# "Mi esposo casi me mata" no es un dicho; "casi me mato en un bache", sí.
_CASI_ME_MATA = re.compile(
    rf"{_AGRESOR} casi (?:me|nos) mat[oa]\b(?! del? | (?:en|con) (?:el|la|su|"
    rf"un|una) (?:{_VEHICULO}|carretera|avenida|bache|choque)\b)|"
    rf"\bcasi (?:me|nos) mat[oa] (?:a golpes\b|{_AGRESOR})")


def _compilar(senales):
    return [(tipo, [re.compile(p) for p in patrones])
            for tipo, patrones in senales]


_COMPILADAS = _compilar(_SENALES)
_DEL_LUGAR = _compilar(_LUGAR_INSEGURO)
_DEL_ABUSO = _compilar([("ninez", _ABUSO_A_MENOR)])

# Qué hacer. Van en orden: con dos peligros, primero lo que protege a quien
# ayuda. Cada texto nombra el 911 una sola vez.
_ACCION = {
    "gas": (
        "Sal ya y llama al 911 desde afuera. No enciendas fuego ni muevas "
        "apagadores. Cierra la llave del gas y abre ventanas solo si puedes "
        "hacerlo sin riesgo."),
    "humo_encerrado": (
        "Sal ya al aire libre y llama al 911 desde afuera: ese aire puede "
        "matar aunque no huela. Abre puertas y saca a los demás solo si "
        "puedes hacerlo sin quedarte adentro. No vuelvas a entrar."),
    "incendio": "Aléjate, avisa a quienes estén cerca y llama al 911.",
    "quimico": (
        "Aléjate de lo que se derramó, sin tocarlo, y llama al 911 desde un "
        "lugar seguro. Avisa a quienes estén cerca."),
    "riesgo_electrico": (
        "No te acerques ni toques nada: ni a quien recibió la descarga ni el "
        "agua cercana. Aleja a la gente y llama al 911. Si es en casa, corta "
        "la luz solo si puedes sin riesgo; si es en la calle, repórtalo a CFE "
        "en el 071."),
    "desborde": (
        "Ve a un lugar alto y llama al 911. No cruces a pie ni en coche una "
        "corriente de agua."),
    "derrumbe": (
        "Aléjate de muros, techos y postes dañados, y llama al 911. No entres "
        "ni muevas escombros: puede caer más. Di si hay personas atrapadas."),
    "violencia_familiar": (
        "Si hay peligro ahora, ve a un lugar seguro y llama al 911. Lo que "
        "pasa no es culpa de quien lo sufre. Ya a salvo, puedes denunciar en "
        "la fiscalía; no borres mensajes ni fotos."),
    "violencia_en_curso": (
        "Resguárdate, aléjate de ventanas y llama al 911 cuando sea seguro. "
        "No intervengas ni grabes si eso te expone."),
    # Solo a quién avisar: lo demás lo indica la autoridad.
    "secuestro": (
        "Llama ya al 911. También puedes llamar al 089, denuncia anónima y "
        "extorsión."),
    "medica": (
        "Llama al 911 ahora, di dónde estás y sigue sus indicaciones. "
        "Acércate solo si el lugar es seguro: no te metas al agua, a un pozo "
        "ni a una cisterna para sacar a alguien. No muevas a una persona "
        "herida, salvo que ahí corra más peligro."),
    "crisis_emocional": (
        "Llama al 911 si hay peligro ahora. Quédate con la persona, salvo que "
        "esté armada o te amenace: entonces aléjate. Si eres tú, pide a "
        "alguien de confianza que te acompañe. Pon lejos lo que pueda hacer "
        "daño. La Línea de la Vida escucha gratis, de día y de noche."),
    "ninez": (
        "Si hay peligro ahora, llama al 911 y di dónde es y qué oyes o ves. "
        "Denuncia en la fiscalía de tu estado. No enfrentes a la persona "
        "agresora, no interrogues a la niña, niño o adolescente y no borres "
        "mensajes ni fotos. Pide apoyo a la procuraduría de protección de "
        "niñas, niños y adolescentes de tu estado."),
    "desaparicion": (
        "Llama al 911. Repórtalo ya; no hace falta esperar 72 horas: también "
        "en la fiscalía y en la Comisión Nacional de Búsqueda. Ten a la mano "
        "una foto reciente, la ropa que llevaba y el último lugar donde se "
        "le vio."),
    "extorsion": (
        "Si la amenaza es ahora o hay alguien retenido, llama al 911. Si es "
        "una llamada o mensaje, cuelga, no pagues, comprueba que tu familia "
        "está bien y repórtalo al 089."),
}
# Lo que se agrega si ya se dio otra acción: sin repetir el 911 y sin pedir
# que alguien vuelva o se quede donde corre peligro.
_ADEMAS = {
    "gas": "Si huele a gas, sal, no enciendas fuego ni muevas apagadores.",
    "humo_encerrado": (
        "No te quedes donde se quema algo sin ventilación: ese aire puede "
        "matar aunque no huela."),
    "incendio": "Aléjate del fuego y avisa a quienes estén cerca.",
    "quimico": "No toques lo que se derramó ni te quedes cerca.",
    "riesgo_electrico": (
        "No te acerques a cables ni a quien recibió una descarga, ni toques "
        "el agua cercana. Si es en la calle, repórtalo a CFE en el 071."),
    "desborde": (
        "Si sube el agua, busca un lugar alto y no cruces la corriente a pie "
        "ni en coche."),
    "derrumbe": (
        "Aléjate de lo que pueda caer; no entres ni muevas escombros. Di si "
        "hay personas atrapadas."),
    "violencia_en_curso": (
        "Si hay alguien violento o disparos, ponte a resguardo, lejos de "
        "ventanas; no intervengas ni grabes si eso te expone."),
    "violencia_familiar": (
        "Si alguien de tu casa te agrede, ve a un lugar seguro. No es tu "
        "culpa."),
    "secuestro": "El 089 recibe denuncias anónimas y de extorsión.",
    "medica": (
        "Di también si hay alguien herido o enfermo y sigue las indicaciones "
        "que te den. Acércate solo si el lugar ya es seguro, y no muevas a "
        "esa persona, salvo que ahí corra más peligro."),
    "crisis_emocional": (
        "Que alguien acompañe a la persona en crisis solo si es seguro; si "
        "está armada o amenaza, aléjense. La Línea de la Vida escucha "
        "gratis, de día y de noche."),
    "ninez": (
        "Si le pasa a una niña, niño o adolescente, denuncia en la fiscalía y "
        "pide apoyo a la procuraduría de protección de tu estado. No "
        "enfrentes a quien agrede, no interrogues al menor y no borres "
        "mensajes ni fotos."),
    "desaparicion": (
        "Si falta alguien, repórtalo ya; no hace falta esperar 72 horas. "
        "Hazlo también en la fiscalía y en la Comisión Nacional de "
        "Búsqueda."),
    "extorsion": (
        "Si te piden dinero por llamada o mensaje, cuelga, no pagues, "
        "comprueba que tu familia está bien y repórtalo al 089."),
}

# Los tipos que el asistente puede indicar.
TIPOS_EMERGENCIA = tuple(_ACCION)
MAX_INDICADOS = 3

# El trámite que sigue a cada peligro. Los que faltan no tienen uno claro.
TEMA_DEL_PELIGRO = {
    "gas": "gas", "humo_encerrado": "proteccion_civil",
    "incendio": "proteccion_civil", "quimico": "proteccion_civil",
    "riesgo_electrico": "electricidad", "desborde": "proteccion_civil",
    "derrumbe": "proteccion_civil", "violencia_en_curso": "seguridad_local",
    "violencia_familiar": "violencia_familiar", "secuestro": "justicia",
    "crisis_emocional": "salud_mental", "ninez": "ninez",
    "desaparicion": "personas_desaparecidas", "extorsion": "extorsion",
}

_CONSULTADO = "2026-12-24"


def _telefono(numero, para, fuente_url):
    return {"numero": numero, "para": para, "fuente_url": fuente_url,
            "estado_fuente": "citado_por_institucion_oficial",
            "consultado_en": _CONSULTADO}


# Solo números que publica una institución. Confírmalos cada cierto tiempo.
_T911 = _telefono(
    "911", "Emergencias, a toda hora",
    "https://www.gob.mx/sict/prensa/326524")
_T089 = _telefono(
    "089", "Denuncia anónima y extorsión",
    "https://www.gob.mx/presidencia/prensa/operativo-especial-de-invierno-"
    "2026-brinda-apoyo-a-paisanas-y-paisanos-que-visitan-a-sus-familias-en-"
    "las-fiestas-decembrinas-presidenta")
_T079 = _telefono(
    "079, opción 1", "Línea de las Mujeres, a toda hora",
    "https://www.gob.mx/mujeres/prensa/si-vives-violencia-de-genero-no-estas-"
    "sola-llama-a-la-linea-de-las-mujeres-079-opcion-1-y-recibe-"
    "acompanamiento-integral")
_TVIDA = _telefono(
    "800 911 2000", "Línea de la Vida: crisis emocional y adicciones",
    "https://www.gob.mx/salud/prensa/239-linea-de-la-vida-celebra-25-anos-de-"
    "servicio-humano-para-poblacion-con-problemas-de-salud-mental")
_TCNB = _telefono(
    "800 028 7783", "Comisión Nacional de Búsqueda",
    "https://comisionacionaldebusqueda.segob.gob.mx/wp-content/uploads/2024/"
    "03/Aviso-de-Privacidad-Capacitacion_2024.pdf")
_T071 = _telefono(
    "071", "CFE, fallas y cables caídos",
    "https://www.cfe.gob.mx/cdn/2019/Archivos/Boletines/"
    "1%20-%20BOLE%20-%20ComparenciaDG%20vff.pdf")

_OTROS_TELEFONOS = {
    "crisis_emocional": [_TVIDA],
    "violencia_familiar": [_T079],
    "desaparicion": [_TCNB],
    "extorsion": [_T089],
    "secuestro": [_T089],
    "riesgo_electrico": [_T071],
}


# ---------- hechos viejos ----------
# Estos peligros pasan: contarlos después no es una emergencia. Los demás
# (violencia en casa, crisis, alguien que falta) pueden seguir igual.
_PASAN = {"gas", "humo_encerrado", "incendio", "quimico", "riesgo_electrico",
          "desborde", "derrumbe", "violencia_en_curso", "medica"}
_HACE_TIEMPO = re.compile(
    r"(?<!\bdesde )\bhace (?:\w+ ){0,3}(?:semanas?|mes(?:es)?|anos?)\b|"
    r"\b(?:semana|mes|ano) pasad[oa]\b|\bya (?:ocurrio|sucedio)\b|"
    r"\bya paso(?= todo\b| hace\b|$)|"
    r"\bmientras (?:estab|andab)\w+ (?:de vacaciones|fuera|de viaje)\b|"
    r"\bno habia nadie\b")
_SIGUE_PASANDO = re.compile(
    r"\b(?:ahora|ahorita|hoy|otra vez|de nuevo|todavia|aun|sigue\w*|"
    r"huelen?|atrapad\w+|nadie (?:l[oa]s?|viene|ha venido)|"
    r"no (?:l[oa]s? )?han? (?:quit|levant|recog|arregl|repar|retir)\w+|"
    r"que (?:hay|estan?|sale|se sale|da|echa)|"
    r"no (?:(?:se|l[oae]) )*(?:despierta|respira|reacciona|mueve|contesta|"
    r"responde|para|puede|puedo|pued\w+)|"
    r"(?:sangr|quem|sub|cay|sal|crec|met|inund|convulsion|ahog|derrumb|"
    r"tron|vomit|desbord|muri)\w*(?:ando|iendo|yendo))\b")


def _primero(senales, claro):
    limpio = " ".join(_DICHOS.sub(" ", claro).split())
    return next((tipo for tipo, patrones in senales
                 if any(p.search(limpio) for p in patrones)), None)


def _tipo(claro):
    if _CASI_ME_MATA.search(claro):
        return "violencia_familiar"
    return _primero(_COMPILADAS, claro)


def tipo_emergencia(texto):
    """Tipo de peligro que describe el texto, o None. No mira cuándo fue."""
    return _tipo(sin_negar(texto))


def _tipos_actuales(texto):
    """El peligro principal y el del lugar, si es otro.

    No cuenta lo que pasó hace tiempo y ya terminó.
    """
    claro = sin_negar(texto)
    tipo = _tipo(claro)
    if (tipo in _PASAN and _HACE_TIEMPO.search(claro)
            and not _SIGUE_PASANDO.search(claro)):
        trozos = [t for oracion in re.split(r"[.;!\n]+", texto)
                  for t in re.split(r"\b(?:y|pero)\b", sin_negar(oracion))]
        claro = " y ".join(t for t in trozos if not _HACE_TIEMPO.search(t))
        tipo = _tipo(claro)
    # Si hay un posible abuso a un menor, se dice aunque gane otra señal.
    return {tipo, tipo and _primero(_DEL_LUGAR, claro),
            _primero(_DEL_ABUSO, claro)} - {None, ""}


def detectar_emergencia(texto, indicado=None):
    """{tipo, accion_inmediata, telefonos}, con el 911 primero, o None.

    `indicado` es el tipo, o la lista de tipos, que notó el asistente. Se
    suma a lo que señala el texto: ninguna advertencia se pierde. Primero va
    la que protege a quien ayuda; las otras van en `tambien`.
    """
    indicados = [indicado] if isinstance(indicado, str) else indicado or []
    hallados = {*indicados, *_tipos_actuales(texto)}
    if "secuestro" in hallados:
        hallados.discard("extorsion")  # «cuelga» no vale si hay un rehén
    tipos = [t for t in TIPOS_EMERGENCIA if t in hallados]
    if not tipos:
        return None
    primero, *otros = tipos
    telefonos = [_T911] + [
        t for tipo in tipos for t in _OTROS_TELEFONOS.get(tipo, [])]
    emergencia = {
        "tipo": primero,
        "accion_inmediata": " ".join(
            [_ACCION[primero], *(_ADEMAS[t] for t in otros)]),
        "telefonos": [dict(t) for t in telefonos],
    }
    if otros:
        emergencia["tambien"] = otros
    return emergencia
