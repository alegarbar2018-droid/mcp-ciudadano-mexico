"""Señales de peligro en lo que cuenta la persona. Van antes que el trámite.

Ante la duda se prefiere avisar de más: el aviso no bloquea la respuesta
normal. Solo una negación clara («no huele a gas») quita la señal. El 911
siempre va primero.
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
_NEGADO = re.compile(
    rf"\bno (?:{_NIEGA_ACTO}|{_NIEGA_HECHO}|"
    rf"aparec\w+(?: (?:mi|su|el|la) \w+)?{_EN_UN_REGISTRO})|"
    rf"\bdesaparec\w+{_EN_UN_REGISTRO}|"
    r"\bsin (?:(?:personas|ningun|ninguna) )?(?:herid|lesionad)[oa]s?\b")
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
        claros.append(trozo if "?" in signo else _NEGADO.sub(" ", trozo))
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
    r"casi (?:me mato|se mata|nos matamos)",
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
    r"ahogand|encerrad|atrapad)\w*",
    r"se (?:esta |estan )?(?:muer|mur)\w* (?:el|la|los|las|mis?) "
    r"(?:arbol|planta|pasto|negocio|comercio|turismo|pueblo|rio|laguna|"
    r"peces|perr|gat)\w*",
    r"(?:el|la|los|las|mis?) (?:arbol|planta|negocio|comercio)\w* (?:\w+ )?"
    r"se estan? muriendo",
    # fuego y luz de todos los días
    r"fuegos artificiales",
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
    r"agred|apunal|acuchill|encerr|tortur|manose|violent|insult|humill|"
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

# (Tipo, expresiones) sobre el texto sin acentos, signos, negaciones ni
# dichos. Gana la primera; un tipo puede aparecer dos veces.
_SENALES = (
    # "Mi esposo me quería matar" es agresión; "me quería matar", crisis.
    ("violencia_familiar", (
        rf"{_AGRESOR} .{{0,25}}\b(?:{_LE} {_QUIERE} {_ATACAR}\b|"
        rf"{_QUIERE} {_ATACAR}(?:me|nos|l[ea])\b)",
    )),
    ("crisis_emocional", (
        r"\bsuicid",
        rf"\bme (?:\w+ )?{_YO} {_MATARSE}",
        rf"\bse (?:\w+ )?{_ELLA} {_MATARSE}",
        rf"\b{_YO} {_MATARME}",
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
        rf"\b{_ALTURA}\b.{{0,30}}\b[ms]e quier[eo] (?:aventar|tirar|lanzar)\b",
        r"\b(?:acabar|terminar) con (?:mi|su) vida\b|\bacabar con todo\b|"
        r"\bterminar con todo(?: esto)?$",
    )),
    ("gas", (
        r"\b(?:huelen?|huelo|olia|oler|olor(?:es)?|escapes?|"
        r"fugas?(?! de agua)|tirando|goteando|"
        r"saliendo|escapando)\b.{0,20}\bgas\b",
        r"\bgas\b.{0,20}\b(?:fugando|escapando|goteando|tirando|saliendo|"
        r"explot\w+|volco|volcad\w+|choco|abiert[oa])\b",
        r"\b(?:explot|estall|volc|volt[ei]o|choc|abiert)\w* .{0,20}\bgas\b",
        r"\bse (?:sale|salio) el gas\b|\bolor\b.{0,35}\bgas\b",
    )),
    ("incendio", (
        r"\b(?:hay|se) .{0,12}\b(?:incendi|fuego)",
        r"\bincendi(?:os?|ando\w*|aron)\b",
        r"\bse (?:me |nos |le )?(?:estan? )?(?:queman?|quemando|"
        r"incendian?)\b",
        r"\b(?:quemandose|en llamas)\b|\bprendi\w+ fuego a\b",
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
        r"\b(?:hubo|hay|oimos|escuch\w+) (?:un|una)? ?(?:\w+ )?explosion\b",
        r"\bexplot(?:o|aron) (?:un|una|el|la|unos|los) (?!transformador|"
        r"poste|cable|medidor|llanta|foco|cohete|cuete)",
    )),
    ("medica", (
        r"\bno (?:respiran?|estan? respirando|despiertan?|reaccionan?|"
        r"(?:pued(?:o|en?)|podemos) respirar)\b",
        r"\b(?:me|les?|nos) falta (?:el aire|la respiracion)\b",
        rf"\b(?:cayo|cai|tirad[oa]|{_PERSONA})\b.{{0,25}}"
        r"\bno se (?:mueve|levanta|puede mover)\b",
        r"\b(?:cayo|tirad[oa])\b.{0,25}\bno (?:contesta|responde|habla)\b",
        r"\bno (?:(?:puede|puedo) mover[sm]e|[sm]e pued[eo] mover)\b|"
        r"\bdejo de respirar\b|\bboca (?:de lado|"
        r"chueca|torcida)\b|\bponiendo (?:morad|azul)",
        r"\b(?:se|me) (?:esta |estoy )?(?:desmay|ahogando|ahoga\b|ahogo\b|"
        r"asfixi|desangr|convulsion|intoxic|envenen)",
        r"\b(?:ahogandose|desmayad[oa]|envenenaron|sobredosis|desangr\w+)\b",
        r"\b(?:esta|estoy|sigue) (?:\w+ )?sangrando\b|\bsangra(?:ndo)? much|"
        r"\bmucha sangre\b|\bhemorragia\b",
        r"\b(?:choque|accidente|cho(?:co|caron|car)|volc\w+|atropell\w*)\b"
        r".{0,40}\b(?:herid|lesionad|atrapad|prensad|muert)",
        r"\b(?:hay|acaba de haber|acaba de pasar) (?:un|una) (?:\w+ )?"
        r"(?:choque|accidente|volcadura|atropellad[oa])\b(?! de horario)",
        r"\b(?:carro|coche|camion|camioneta|combi|autobus|moto|trailer|taxi) "
        r"(?:\w+ ){0,2}volc|\bse volc(?:o|aron) (?:un|una|el|la) (?!pipa)",
        r"\batrapad[oa]s? (?:\w+ ){1,3}(?:carro|coche|camion|camioneta|"
        r"elevador|vehiculo|fierros)\b",
        r"\batropell(?:aron|ando)\b|\b(?:me|nos|l[oae]) atropello\b|"
        rf"\batropello (?:{_UNA} \w+ )?a {_UNA}\b|"
        rf"\b{_PERSONA} atropellad[oa]s?\b",
        rf"\b(?:{_PERSONA}|estoy|estamos|esta|estan|quedo|hay|varios) "
        r"(?:\w+ ){0,2}herid[oa]s?\b",
        r"\bduele .{0,15}\bpecho\b|\bdolor\w* .{0,20}\bpecho\b",
        r"\b(?:infarto|infartando|convulsion\w*|inconsciente|embolia|"
        r"derrame cerebral|paro (?:cardiaco|respiratorio))\b",
        r"\b(?:tom|trag|beb|ingiri|com)(?:o|e|i|io|ue|aron) "
        r"(?:(?!agua)\w+ ){0,3}(?:cloro|veneno|raticida|mata ratas|"
        r"matarratas|sosa|acido(?! folico)|insecticida|thinner|tiner|"
        r"gasolina|detergente|jabon|pilas?|"
        r"(?:unas|muchas|varias|todas (?:l|su)as|demasiadas) pastillas)\b",
        r"\b(?:tom|trag)(?:o|e|ue) (?:unas|muchas|varias|todas las|"
        r"todas sus|demasiadas|un monton de|un frasco de|un bote de) "
        r"(?:pastillas|medicinas?)\b",
        r"\batragant|\bse le (?:atoro|atasco) .{0,25}\bgarganta\b",
        r"\b(?:se|me) electrocut(?:o|e|aron)\b|\belectrocutad[oa]\b|"
        r"\belectrocuto a\b",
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
        rf"\b{_PERSONA} (?:se )?cayo (?:a|al|en|por) (?:\w+ )?(?:pozo|"
        r"coladera|alcantarilla|barranc[oa]|canal|cisterna|rio|registro|"
        r"zanja|alberca)\b",
        r"\b(?:pico|mordio|picaron) (?:un|una|unas) (?:alacran|vibora|"
        r"serpiente|abejas|arana)",
        r"\bse quemo (?:\w+ ){0,3}con (?:agua|aceite|acido|cafe|sopa)\b",
    )),
    ("violencia_familiar", (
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
        # violencia sexual
        r"\b(?:me|nos) (?:\w+ ){0,3}viol(?:o|aron|a|an|aba|ar)\b|"
        r"\bl[ao]s? viol(?:o|aron)\b",
        rf"\bviol(?:o|aron|a|an|ando) a {_UNA}\b",
        r"\bviolarme\b|\b(?:fui|fue) violada?\b",
        r"\bme abus(?:o|a|aron)\b|\babus(?:o|a|an|aba|aron|ando) "
        r"(?:sexualmente )?de (?:mi\b|"
        rf"(?:mi|su|una|la) (?!nin|menor|bebe){_PERSONA})",
        r"\boblig\w+ a (?:tener (?:relaciones|sexo)|acostar)",
        rf"\b{_PERSONA} .{{0,20}}\bme (?:esta )?(?:toca|toco|tocaba|"
        r"tocando|manosea|manoseo)(?= (?:y|mis?|cuando|en|por|la pierna|"
        r"las? partes?|sin|mientras|a la fuerza)\b|$)",
        r"\bmanose(?:o|a|aron|an)\b",
        rf"{_AGRESOR} (?:\w+ )?toc(?:a|aba|o) a {_UNA} {_PERSONA}\b",
        r"\b(?:abuso|agresion|violacion) sexual\b",
    )),
    ("ninez", (
        rf"^(?!.*\b{_AUTORIDAD}).*\b(?:{_PEGA}|golpe(?:an?|o|aban?|"
        rf"aron|ando)\b|maltrat\w+|abus(?:an?|o|aron)) .{{0,15}}\b{_MENOR}\b",
        rf"(?<!\ble )(?<!\bles )\btoc(?:a|o|aba|aron) a {_UNA} {_MENOR}\b",
        rf"\b{_MENOR} (?:\w+ ){{0,2}}(?:amarrad|encadenad|encerrad|golpead|"
        r"abandonad)[oa]s?\b",
        r"\bencontr\w+ (?:a )?(?:un|una) (?:bebe|nin[oa]|recien nacid[oa])\b",
    )),
    ("desaparicion", (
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
        r"\bme (?:secuestraron|tienen secuestrad)",
        r"\bno (?:encuentro|encontramos|localizo|localizamos) a "
        rf"{_UNA} {_PERSONA}",
        r"\bno (?:sabemos|se|sabe) (?:nada )?(?:de|donde esta) "
        rf"{_UNA} {_FAMILIA}\b",
        rf"\bse (?:me |nos )?perd(?:io|ieron) {_UNA} "
        rf"(?:{_MENOR}|{_FAMILIA})\b",
        rf"\b(?:{_MENOR}|{_FAMILIA}) se (?:me |nos )?perdio(?= (?:y|en|desde|"
        r"ayer|hoy|hace)\b|$)",
    )),
    ("extorsion", (
        r"\bextorsion(?:an|aron|ando|a\b|o\b|ar)",
        r"\bpag\w+ (?:el )?derecho de piso\b",
        r"\b(?:una|es|de) extorsion\b(?=.{0,20}\b(?:ahorita|llamada|"
        r"telefon|ahora))",
        rf"\bcobr(?:ar|o|an?|aron|ando|en) {_PISO}(?! (?:y|de|extra|nuevo))",
        r"\b(?:pid|exig|cobr|pag)\w+ (?:\w+ ){0,2}cuota (?:para|por) "
        r"(?:dejar|trabajar|proteccion|seguridad|no )",
        r"\btienen secuestrad|\b(?:pid|quier|exig)\w+ (?:\w+ )?rescate\b",
        r"\b(?:pid|exig)\w+ (?:\w+ )?(?:dinero|deposito) .{0,12}\bno (?:hacer|"
        r"matar|golpear|quemar|llevar)",
        rf"\btienen a {_UNA} {_FAMILIA}\b.{{0,30}}\b(?:dinero|deposit|"
        r"pag|rescate)",
        r"\b(?:muerte|mat[aeo]\w*|dano|quem\w+|golpe\w+)\b.{0,25}\bsi no "
        r"(?:les? )?(?:pag|doy|damos|deposit|entreg|mand)",
        r"\bsi no (?:les? )?(?:pag|doy|damos|deposit|entreg)\w* .{0,25}"
        r"\b(?:mat[ae]|hacen|hacer dano|quem)",
    )),
    ("desborde", (
        rf"\b{_RIO}\b.{{0,25}}\b(?:desbord|se salio|creciendo|saliendo|"
        r"crecio|se rompio|revento)",
        rf"\b(?:desbord\w*|se salio) (?:\w+ ){{0,2}}{_RIO}\b",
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
        r"\b(?:corriente|agua|rio|arroyo) (?:se (?:esta )?llev\w+|"
        r"arrastr\w+) (?:a|al|un|una|los|varios) (?:\w+ )?(?:carros?|"
        rf"coches?|camionetas?|{_PERSONA})\b",
    )),
    ("violencia_en_curso", (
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
        rf"\b(?:{_PERSONA}|{_EXTRANO})\b.{{0,15}}\b(?:con|trae|traen|saco|"
        rf"sacaron|tiene) (?:un |una )?{_ARMA}\b",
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
        r"tumba\w*|tira\w*|patea\w*) (?:la|mi) (?:puerta|chapa|reja)\b",
        r"\b(?:rina|golpiza)\b",
    )),
    ("riesgo_electrico", (
        r"\bcables?\b.{0,20}"
        r"\b(?:caidos?|tirados?|suelto|chispa\w*|en el piso)",
        rf"\b{_CABLE}.{{0,25}}\b(?:colgando|cuelgan?|sueltos|echando|"
        r"en el suelo|se cayo|se cayeron|se revento)",
        r"\b(?:cay(?:o|eron)|(?<!\bse )cuelgan?|revento|reventaron|trozo|"
        r"pegado a) "
        rf"(?:\w+ ){{0,3}}{_CABLE}",
        r"\bpegad[oa] al cable\b|\belectrocutando",
        r"\b(?:transformador|poste|medidor|contacto|apagador|enchufe|mufa)"
        r"(?:e?s)?\b.{0,25}\b(?:explot|tron(?:o|aron|ando)|chisp|lumbre|humo|"
        r"fuego|quemando)",
        r"\b(?:explot\w+|trono|estallo|revento) .{0,12}transformador",
        r"\b(?:ech|sac|sal|avient)\w+ (?:\w+ )?chispas\b",
        r"\bpostes?\b.{0,25}\b(?:cayo|cayeron|caido|cayendo|caerse|caer|"
        r"tirado|ladeado)\b|\bcayo (?:\w+ ){1,2}poste\b",
        r"\b(?:da|dan|dando|dio) (?:de )?toques\b",
    )),
    ("derrumbe", (
        r"\b(?:hay|hubo|paso|ocurrio|acaba de haber) (?:un |una )?(?:\w+ )?"
        r"(?:derrumbe|deslave|desgajamiento|alud)s?\b",
        r"\bse (?:me |nos )?(?:esta |estan )?(?:derrumb|desgaj|deslav)\w+",
        r"\b(?:derrumbad|colapsad)[oa]s?\b.{0,25}\b(?:gente|personas?)\b|"
        rf"\b{_MURO} (?:\w+ )?derrumbad[oa]s?\b",
        rf"\b(?:desplomo|colapso|vino abajo|vino encima) (?:\w+ ){{1,3}}"
        rf"{_MURO}\b|\b{_MURO} (?:\w+ ){{0,3}}(?:se )?(?:desplomo|colapso|"
        r"vino abajo|vino encima)\b",
        r"\b(?:cayo|cayeron|cayendo|vino) (?!del? |desde )"
        rf"(?:\w+ ){{0,3}}(?<!\bde la )(?<!\bdel )(?<!\bde mi ){_MURO}\b",
        rf"\b{_MURO} (?:\w+ ){{0,4}}se (?:nos |me |le )?(?:cayo|"
        r"esta cayendo|cayeron)\b",
        rf"\b{_MURO} (?:\w+ ){{0,3}}a punto de (?:caer|derrumb|colaps)",
        rf"\b{_MURO} (?:se )?(?:le|les|me|nos) cayo\b|\b{_PERSONA} "
        r"(?:quedo|quedaron) (?:enterrad|sepultad|aplastad)",
        r"\b(?:cayo|vino) .{0,30}\bencima (?:de|a) .{0,12}"
        rf"{_PERSONA}\b",
        rf"\b(?:{_PERSONA}|hay)\b.{{0,20}}\b(?:sepultad|aplastad|"
        r"enterrad[oa]s? (?:por|bajo|en el lodo)|bajo (?:los |la )?"
        r"(?:escombros|tierra|barda|losa)|entre los escombros)",
        # Atrapadas sin decir por qué: que vaya el 911 y nadie se meta.
        r"\b(?:gente|personas?|familia|estamos|estoy|quedamos|quede|"
        rf"{_PERSONA}) (?:\w+ )?atrapad|\b(?:hay|quedaron) atrapad",
    )),
)
_COMPILADAS = [(tipo, [re.compile(p) for p in patrones])
               for tipo, patrones in _SENALES]

_ACCION = {
    "crisis_emocional": (
        "Llama al 911 si hay peligro ahora. Quédate con la persona, o pide a "
        "alguien de confianza que te acompañe, y aleja lo que pueda hacer "
        "daño. La Línea de la Vida escucha gratis, de día y de noche."),
    "gas": (
        "Sal ya y llama al 911 desde afuera. No enciendas fuego ni muevas "
        "apagadores. Cierra la llave del gas y abre ventanas solo si puedes "
        "hacerlo sin riesgo."),
    "incendio": "Aléjate, avisa a quienes estén cerca y llama al 911.",
    "medica": (
        "Llama al 911 ahora, di dónde estás y sigue sus indicaciones. No "
        "muevas a una persona herida, salvo que corra más peligro ahí."),
    "violencia_familiar": (
        "Si hay peligro ahora, ve a un lugar seguro y llama al 911. Lo que "
        "pasa no es culpa de quien lo sufre."),
    "ninez": (
        "Si está pasando ahora, llama al 911. No enfrentes a la persona "
        "agresora: describe dónde es y qué oyes o ves."),
    "desaparicion": (
        "Llama ya al 911 y presenta el reporte en la fiscalía. No hay que "
        "esperar 72 horas. Ten a la mano una foto reciente, la ropa que "
        "llevaba y el último lugar donde se le vio."),
    "extorsion": (
        "Si la amenaza es ahora o hay alguien retenido, llama al 911. Si es "
        "una llamada o mensaje, cuelga, no pagues, comprueba que tu familia "
        "está bien y repórtalo al 089."),
    "violencia_en_curso": (
        "Resguárdate, aléjate de ventanas y llama al 911 cuando sea seguro. "
        "No intervengas ni grabes si eso te expone."),
    "riesgo_electrico": (
        "No te acerques ni toques nada, tampoco el agua cercana. Aleja a la "
        "gente, llama al 911 y repórtalo a CFE en el 071."),
    "desborde": (
        "Ve a un lugar alto y llama al 911. No cruces a pie ni en coche una "
        "corriente de agua."),
    "derrumbe": (
        "Aléjate de muros, techos y postes dañados, y llama al 911. No entres "
        "ni muevas escombros: puede caer más. Di si hay personas atrapadas."),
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
    "riesgo_electrico": [_T071],
}


def tipo_emergencia(texto):
    """Tipo de peligro que describe el texto, o None."""
    limpio = " ".join(_DICHOS.sub(" ", sin_negar(texto)).split())
    return next((tipo for tipo, patrones in _COMPILADAS
                 if any(p.search(limpio) for p in patrones)), None)


def detectar_emergencia(texto):
    """{tipo, accion_inmediata, telefonos}, con el 911 primero, o None."""
    tipo = tipo_emergencia(texto)
    if not tipo:
        return None
    return {
        "tipo": tipo,
        "accion_inmediata": _ACCION[tipo],
        "telefonos": [dict(t) for t in (
            _T911, *_OTROS_TELEFONOS.get(tipo, []))],
    }
