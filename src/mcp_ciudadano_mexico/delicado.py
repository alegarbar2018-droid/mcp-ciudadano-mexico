"""Cuándo lo que se cuenta es delicado, aunque llegue junto a un bache.

La gente cuenta un abuso, una amenaza o un cobro con rodeos y mezclado con
otra cosa. Aquí hay dos barreras:
- `hay_delito`: lo dice, aunque no lo llame por su nombre.
- `conviene_confirmar`: una persona le hace algo a otra y no queda claro qué.
  No se afirma nada: se pregunta antes de copiar a nadie.
La tercera es el asistente, que puede marcar «delicado» o «peligro».
"""

import re

from .territorio import norm

# Los patrones se buscan sobre el texto sin acentos ni signos.
_SERVICIO = (r"(?:basura|limpia|obras(?: publicas)?|agua|alumbrado|parques|"
             r"jardines|mercados?|transito|transporte|municipio|"
             r"ayuntamiento|alcaldia|delegacion|gobierno|ventanilla|"
             r"licencias|reglamentos|catastro|registro civil|bienestar|"
             r"proteccion civil|servicios publicos)")
# Quien trabaja para una autoridad, con su cargo o por el área donde está.
AUTORIDAD = (
    r"(?:polic(?:ia|ias|iaco|iacos)|patruller\w+|patrullas?|"
    r"(?:agentes?|oficiales|oficial) de transito|"
    r"(?<!por )(?<!mucho )(?<!hay )transitos?|inspector\w*|funcionari\w+|"
    r"servidor\w* public\w+|regidor\w*|sindic[oa]s?|alcalde\w*|"
    r"delegad[oa]s?|(?:guardias?|vigilantes?|administrador\w*) del? "
    r"(?:la )?(?:parque|mercado|plaza|panteon|deportivo|palacio|hospital)|"
    r"president[ea] municipal|director\w* (?:de|del) (?:obras|seguridad|"
    r"transito|mercados?|agua|parques)|ministerio publico|soldad\w+|marinos|"
    r"guardia nacional|"
    # el de obras, los de la basura, el chofer del camión de basura
    r"\b(?:el|la|los|las|un|una|unos) (?:(?!no\b)\w+ ){0,2}?(?:del?|de la) "
    rf"(?:camion(?:es)? del? (?:la )?)?{_SERVICIO})")
_CONOCIDO = (r"(?:maestr\w+|profe\w*|director\w*|chofer\w*|conductor\w*|"
             r"medic[oa]s?|doctor\w*|enfermer\w+|vecin\w+|ti[oa]s?|"
             r"padrastros?|jef[ea]s?|patron\w*|entrenador\w*|companer\w+|"
             r"prefect\w+|conserjes?|cajer[oa]s?|senor(?:es)?|tipos?|"
             r"hombres?|muchachos?)")
_MENOR = (r"(?:nin(?:it)?[oa]s?|bebes?|hij(?:it)?[oa]s?|niet[oa]s?|"
          r"sobrin[oa]s?|alumn[oa]s?|menor(?:es)?|adolescentes?)")
_PERSONA = (rf"(?:{_MENOR}|mujer|senora|espos[oa]|muchach[oa]s?|joven|"
            r"mama|papa|herman[oa]s?|abuel[oa]s?|prim[oa]s?|personas?)")
_CUERPO = (r"(?:piernas?|nalgas?|pechos?|cuerpo|senos|partes|cintura|"
           r"entrepierna|genitales|gluteos?|trasero)\b")
_CARA = (r"(?:brazo|nariz|cara|cabeza|boca|hocico|pierna|mano|dientes?|ceja|"
         r"costillas?)\b")
_ME = r"(?:me|nos|les?|l[ao]s?)"
_DINERO = (r"(?:dinero|lana|mordidas?|moches?|cuotas?|billetes?|propinas?|"
           r"refrescos?|\d+(?: mil)?(?: pesos)?|(?:cien|quinientos|mil|"
           r"dos mil|tres mil|cinco mil)(?: pesos)?)\b")

_PIDE_DINERO = "|".join((
    rf"\b{AUTORIDAD} (?:(?!recibo)\w+ ){{0,9}}?(?:pid\w+|exig\w+|cobr\w+|"
    rf"quit(?:o|an?|aron)|sac(?:o|an?|aron)|quiere[n]?) (?:\w+ ){{0,4}}?"
    rf"{_DINERO}(?!.{{0,20}}\brecibo oficial)",
    r"\bsi (?:no )?(?:les?|se los?) (?:da[sn]?|dab\w+|doy|damos|dieras?) "
    r"(?:\w+ ){0,3}?(?:propina|dinero|lana|billete|refresco|mordida|moche|"
    r"feria|\d+)",
    r"\bcon un billete\b|\bse moch(?:an?|e|o|aron)\b|\bmocharse\b",
    r"\b(?:quier|pid|cobr|da|pag)\w* (?:\w+ ){0,4}por debajo del agua\b",
    r"\b(?:pid|cobr|exig|pag|d[aio])\w* (?:\w+ ){0,3}?(?:mordidas?|"
    r"moches?)\b(?! de (?:\w+ )?(?:perr|animal))",
    r"\bcobr(?:aron|an|o) (?:\w+ ){0,8}?(?:no (?:nos |me )?(?:dieron|dio|dan)|"
    r"sin(?: dar)?) (?:\w+ )?recibo\b"))
_SE_QUEDA_CON = (
    r"\bse (?:quedan?|quedo|quedaron|rob(?:an?|o|aron)|clav\w+|embols\w+) "
    r"(?:con )?(?:el|la|parte del|parte de la) (?:dinero|mitad|lana|"
    r"recursos?|presupuesto)\b|"
    r"\b(?:cunad|prim|compadre|herman|sobrin|amig)\w* del? (?:la )?"
    r"(?:alcalde\w*|president[ea]|regidor\w*|gobernador\w*|director\w*)\b|"
    r"\bvenden? (?:los|las) (?:lugares|plazas|permisos|tarjetas)\b")
_ENCUBRE = (rf"\b{AUTORIDAD} (?:\w+ ){{0,4}}?(?:(?:lo|ya) saben?|"
            r"l[oae]s? (?:proteg\w+|solap\w+|cuida\w*|encubr\w+)|"
            r"encubr\w+|(?:esta|estan) (?:coludid|de acuerdo|metid)\w*)")
_VOTO_FORZADO = (
    r"\b(?:porque|si) no vot\w+|\bcompr\w+ (?:\w+ ){0,2}votos?\b|"
    r"\b(?:dinero|despensas?|tinacos?|laminas|pesos|pag\w+|ofrec\w+|"
    r"regal\w+) (?:\w+ ){0,5}?(?:por|a cambio de) (?:\w+ ){0,2}votos?\b|"
    r"\b(?:obliga\w*|presiona\w*|amenaza\w*) (?:\w+ ){0,5}vot(?:ar|emos|o)\b")

# ---------- lo que se dice con rodeos ----------
_SEXUAL = (
    rf"\bme toc\w+ (?:l[ao]s?|el|mis?|una?) {_CUERPO}",
    # Le agarra las piernas, me rozó el pecho, agarrarle sus partes.
    r"\b(?:(?:me|nos|les?) (?:\w+ )?(?:toc|agarr|roz|sob|apret|acaric|lam)"
    r"\w*|(?:toc|agarr|roz|sob|apret|acaric)\w+(?:me|nos|les?)) "
    rf"(?:l[ao]s?|el|sus?|mis?|una?) {_CUERPO}",
    r"\ben (?:sus|las) piernas\b",
    rf"\b{_CONOCIDO} (?:\w+ ){{0,8}}?(?:la|lo|las|los|me) (?:toca|toco|"
    r"tocaba|manose\w+|acaric\w+|bes(?:a|o|aba))\b"
    r"(?! (?:la puerta|el timbre|el cuarto|el turno|por|de))",
    r"\b(?:acos(?!t)|hostig|manose|nalgue|toquete)\w+",
    r"\babus\w+ (?:sexual\w*|de (?:mi|su|una?|la|las|los) (?:\w+ )?"
    rf"{_PERSONA})",
    r"\bviol(?:o|aron|ada|ado)\b",
    rf"(?<!\ble )(?<!\bles )\b(?:toc|bes)(?:a|o|aba) a "
    rf"(?:mis?|una?|sus?|las?|los|el) {_MENOR}(?! \w+(?:ar|er|ir)\b)",
    r"\bse (?:me|nos|les?) (?:\w+ )?(?:repeg|arrim|restrieg|restreg|frot)"
    r"\w*|\bse frota\b",
    # Se enseña, pide o manda fotos íntimas, le baja la ropa.
    r"\b(?:desnud[oa]s?|sin ropa|en calzones|encuera\w*)\b|"
    r"\bde su (?:miembro|pene)\b|\bsus genitales\b",
    r"\b(?:me|nos|les?|la|las) (?:\w+ )?(?:baj|quit|levant|alz)\w* "
    r"(?:el|la|los|las|su) (?:shorts?|pantalon\w*|faldas?|ropa|calzon\w*|"
    r"blusas?|pants)\b",
    r"\b(?:cosas|palabras) (?:sucias|feas|obscenas|morbosas|vulgares)\b|"
    r"\b(?:me|nos|les) (?:chifla|morbose)\w*",
    # A cambio de sexo o de una cita.
    r"\bsexo\b(?! (?:femenino|masculino|del bebe))|\bfavores sexuales\b|"
    r"\bacost\w+ con (?:el|ella|ellos)\b|"
    r"\b(?:si|que) (?:\w+ ){0,3}(?:salgo|salga|salir|saliera) con el\b|"
    r"\binvit\w+ a salir\b|\b(?:es|sea|fuera|ser) su novia\b",
    r"\bbane con (?:el|ella)\b|\bacompan\w+ a su (?:coche|carro|casa|"
    r"camioneta|cuarto)\b",
    rf"\babraz\w+ (?:\w+ ){{0,3}}a la fuerza\b")
_VIOLENCIA = (
    r"\bbullying\b", r"\bburlan de (?:el|ella)",
    r"\bl[eo]s? (?:pegan?|golpea\w*) (?:\w+ ){0,3}(?:escuela|salon|clase)",
    r"\b(?:peg(?:an?|o|aron)|golpe\w+|pate\w+|cachete\w+|arrastr\w+) a "
    rf"(?:mis?|una?|sus?|la|el|las|los) (?:\w+ )?{_PERSONA}",
    r"\b(?:(?:me|nos|les?) (?:\w+ )?|l[ao]s? )(?:golpe(?:o|an?|aron|aba|en|aran)|"
    r"jalone\w+|cachete\w+|"
    r"ahorc\w+|empuj(?:o|an?|aron)|pate(?:o|an?|aron))\b",
    rf"\b{_ME} (?:avient|avent)\w+ (?:contra|los?|las?|un|una)\b",
    rf"\b{_ME} d(?:a|an|io|ieron|aba|aban) (?:de |una? )?(?:patadas|golpes?|"
    r"cachetad\w+|cinturonazos|golpiza|madriza)\b",
    rf"(?<!\bse )\b(?:me|nos|les?) (?:romp|quebr|part|cort|abr|pic)"
    rf"(?:io|ieron|o|aron) (?:\w+ )?{_CARA}",
    r"\bmoret(?:ead[oa]s?|ones)\b|\bgolpizas?\b",
    r"\bsac\w+ (?:un |una |la |el )?(?:navajas?|cuchillos?)\b|"
    r"\btra\w+ (?:un |una )?(?:navajas?|cuchillos?)\b",
    rf"\b{_MENOR} (?:\w+ ){{0,2}}(?:sin comer|amarrad|encerrad|golpead)",
    r"\bgrit\w+ (?:que )?(?:(?:la|lo|las|los) (?:dejen|suelten)|auxilio)\b",
    # Una amenaza a alguien; un árbol que «amenaza con caer» no lo es.
    r"\bamenaz\w+\b(?! (?:con )?(?:caer\w*|derrumb\w*|desplom\w*|colaps\w*|"
    r"venir\w*))", r"\bme (?:van?|quieren?) a? ?(?:matar|golpear|pegar)\b",
    rf"\b(?:me|nos|la|las) (?:persig\w+|espi(?:a|an)|acech\w+|"
    r"sigu?en?(?= (?:desde|hasta|por|a|en|cuando|cada|un|una|y)\b)"
    r"(?! (?:a|en|por) (?:la|el) (?:\w+ )?(?:fila|lista)))\b",
    r"\b(?:me|nos|la|las) graban? (?:\w+ ){0,5}(?:ventana|bano|cambi\w+|"
    r"escondid\w+)\b",
    r"\b(?:golpe|maltrat|envenen|pate)\w+ (?:\w+ ){0,3}(?:perr|gat|animal)\w+")
_COBRO_O_AMENAZA = (
    r"\b(?:o|si no) (?:me|nos|les?|lo) (?:quem|mat|golpe|romp|levant|"
    r"desaparec)(?:an?|en?|aran?)\b",
    r"\bsi no (?:(?:les?|nos|se) )*(?:doy|damos|pag\w+|deposit\w+|cooper\w+) "
    r"(?:\w+ ){0,6}?(?:pasar|venir|quem\w+|mat\w+|golpe\w+|romp\w+|"
    r"llevar\w*)\b",
    r"\bextorsion\w*",
    r"\b(?:pag\w+|cooper\w+|dar(?:les?)?|damos|cobr\w+) (?:\w+ ){0,3}?"
    r"(?:proteccion(?! civil)|la mana|el cartel|derecho de piso)\b|"
    r"\b(?:cobr|pag)\w+ (?:el |de )?piso\b(?! de)",
    r"\b(?:cobr|pid|exig|pag)\w* (?:\w+ ){0,12}?para dejar(?:me|nos|l[oae]s?)\b",
    r"\bsaben? donde (?:vivo|vivimos|estudi\w+|trabajo|viven? mi)",
    r"\b(?:me|nos|te) (?:iba|va|vas|ibamos|vamos) a arrepentir\b",
    r"\bdejaron (?:un|una) (?:papel|nota|mensaje|recado|manta) (?:\w+ ){0,5}?"
    r"(?:pag|cooper|quem|mat)\w*")
_DROGA = (
    r"\bdrog(?!uer)\w*", r"\bnarco\w*",
    r"\b(?:mari[hg]?uana|metanfetamina\w*|fentanilo|cocaina|crack|perico)\b",
    r"\b(?:vend|compr|consum|fum|repart|distribu|mueven?)\w* (?:\w+ ){0,3}?"
    r"(?:cristal|piedra(?! (?:para|de|laja|bola))|mota(?! de)|"
    r"coca(?! cola)|hierba|sustancias?)\b",
    r"(?<!terminal )(?<!terminal de )\bpunto de venta\b(?! (?:de|para|con|"
    r"autoriz))",
    r"\bmone(?:ar|an|ando)\b|\bhalcones\b(?=.{0,40}\b(?:vigil|avis|cuid))|"
    r"\bpicadero\b",
    r"\brepart\w+ bolsitas\b(?! de)|\besconden? (?:la |su )?mercancia\b")
_MIEDO = (
    r"\brepresalias?\b",
    r"\b(?:miedo|temor|temo) (?:\w+ ){0,3}?(?:denunciar|"
    r"que (?:se )?(?:sepan?|enteren?|venguen?)|"
    r"que (?:me|nos) (?:haga|hagan|busquen?|corran?|reconozcan?(?! mal)))\b",
    r"\bno (?:quiero|queremos) (?:problemas|broncas|dar mi nombre|"
    r"que (?:\w+ )?(?:se )?(?:sepan?|enteren?))\b",
    r"\bque no (?:se )?(?:sepan?|enteren?|digan?) (?:\w+ ){0,3}?(?:yo|quien|"
    r"nosotros|mi nombre)\b",
    r"\bsi (?:se enteran?|me descubren|reclamo|reclamamos|me quejo|hablo|"
    r"denuncio) (?:\w+ ){0,4}?(?:me|nos|les?|se)\b",
    r"(?<!\bno )\b(?:me|nos) va (?:a ir )?peor\b",
    r"\b(?:quej|reclam|denunci)\w+ (?:\w+ ){0,3}?(?:me|nos|les?) (?:ponch|ray|"
    r"castig|corri|golpe|quem)\w*",
    r"\bpor (?:denunciar|quejar|reclamar)(?:me|nos|se|l[oea]s?)?\b",
    r"\bgente pesada\b|\bgente peligrosa\b")
_VIOLENTO = re.compile(
    r"\b(?:es|son|se pone|se ponen) (?:\w+ )?(?:violent|agresiv)[oa]s?\b")
_OTROS = (
    r"(?<!concreto )\barmad[oa]s\b(?! (?:de|con) )",
    r"\barmas?\b", r"\bpistolas?\b", r"\bbalac\w+", r"\bbalazos\b",
    r"\bhuachicol\w*", r"\btomas? clandestinas?\b",
    r"\b(?:roban|ordenan|perforan) (?:\w+ ){0,3}(?:gasolina|ducto|gas)\b",
    r"\bconecta\w* tomas\b",
    # Tala a escondidas.
    r"\btala (?:clandestina|ilegal|inmoderada)", r"\btalamontes\b",
    r"\b(?:cort|tal|tumb)(?:an|ando|aron) (?:\w+ ){0,3}arboles (?:\w+ ){0,8}?"
    r"(?:cerros?|bosques?|montes?|noche|camion\w*|reserva)\b")
_DELITO = re.compile("|".join((
    *_SEXUAL, *_VIOLENCIA, *_COBRO_O_AMENAZA, *_DROGA, *_MIEDO, *_OTROS,
    _PIDE_DINERO, _SE_QUEDA_CON, _ENCUBRE, _VOTO_FORZADO)))
_VENTA = re.compile("|".join(_DROGA))
_DINERO_PEDIDO = re.compile(f"{_PIDE_DINERO}|{_SE_QUEDA_CON}")
_PRESION_POR_VOTO = re.compile(_VOTO_FORZADO)
_ANIMALES = r"(?:perr|gat|animal|abej|mosquit|mosc|zancud|insect|rat)[oae]\w*"
# Suenan a delito y no lo son. Se quitan antes de buscar.
_NO_ES = re.compile("|".join((
    rf"\b{_ANIMALES} (?:\w+ ){{0,5}}?acos\w+",
    r"\bcomo (?:un )?balazo\b|\b(?:cohet|cuet)\w+ (?:\w+ ){0,4}balazos?\b",
    r"\bme toca (?:el|la) (?:cuarto|casa|departamento|lado|turno)\b",
    r"\bsangre de grado\b")))

# ---------- cuando no queda claro ----------
# Alguien le hace algo a otra persona: cuenta cualquier verbo, menos los que
# casi siempre son trato común. Así no hay que adivinar cada rodeo.
_ALGUIEN = (r"\b(?:(?:el|los|un|unos|ese|esos) (?:de (?:la |los |las )?|que )"
            r"\w+|(?:el|la|los|las|un|una|unos|mi|mis|su|ese|esos|otro) "
            r"(?:\w+ ){0,2}?(?:senor(?:es)?|hombres?|tipos?|sujetos?|vecin\w+|"
            r"muchachos?|chavos?|chofer\w*|conductor\w*|maestr\w+|profe\w*|"
            r"director\w*|prefect\w+|conserjes?|intendentes?|entrenador\w*|"
            r"guardias?|vigilantes?|velador|polic\w+|agentes?|inspector\w*|"
            r"cajer[oa]|administrador\w*|encargad\w+|jef[ea]s?|patron\w*|"
            r"lider\w*|doctor|medico|espos[oa]|marido|pareja|novi[oa]|ex|"
            r"yerno|cunad\w+|tio|padrastro|suegr\w+|trabajador\w*|ayudante|"
            r"supervisor\w*|operador\w*|checador\w*|verificador\w*|"
            r"president[ea]|papas?|mama|tia|abuel[oa]|herman[oa]|sobrin[oa]|"
            r"compadre|ingenier[oa]|taxistas?|viejit[oa]s?|oficial|"
            r"plomer[oa]|electricista|mujer|companer\w+|albanil\w*|"
            r"cobrador\w*|coordinador\w*|lideres[ae]s?))\b")
_COMUN = (r"(?!(?:dij|dic|dec|cont[eo]|cuent|contest|respond|avis|coment|"
          r"explic|inform|pregunt|ayud|apoy|atiend|atend|cuid|llev|tra[ej]|"
          r"arregl|repar|prest|vend|cobr|gust|qued|falt|duel|dol|serv|sirv|"
          r"import|conv|afect|preocup|molest|despiert|despert|asust|estorb|"
          r"tap|cort|cambi|cost|cuest|tard|llam|llen|pus|inscrib|recib|recog|bloque|cerr|"
          r"cierr|urg|interes|parec|enoj|cans|acompan|espant|llev|"
          r"mostr|muestr|ensen|baj(?:o|aron)|lleg|sub|muerd|mord|moj|inund|"
          r"ensuci|firm|entreg|reg(?:al|res)|neces|orient|recomend|promet|"
          r"pas(?:a|o|an|aron)\b|pic|vin|vien)\w*\b)"
          r"(?!(?:d(?:a|an|io|ieron|e|en|ej\w+)|deb\w+|sal\w*|hac(?:e|en) "
          r"(?:caso|falta|la parada)|hi(?:zo|cieron) (?:caso|la parada)|va|van|iba|esta|estan|es|son|"
          r"fue|fueron|ha|han|habia|tocan?|cae|cayo|pone|ponen|de|en|que|no|"
          r"se|ya|lo|la|donde|cuando|porque|para|como|sobre|entre|contra|"
          r"desde|calle|casa|zona|colonia|escuela|parada|banqueta|gente|"
          r"noche|tarde|frente|junto|cerca)\b)")
# Un verbo en tercera persona, no un infinitivo ni un plural.
_LE_HACE = rf"\b{_COMUN}\w+(?:[aeo]|[aeo]n)\b"
_CONFIRMAR = re.compile("|".join((
    # El velador le mete mano; el maestro les escribe cosas.
    rf"{_ALGUIEN} (?:(?!que\b|pero\b|porque\b)\w+ ){{0,3}}?(?<!\bno )"
    rf"(?:me|nos|les?) (?!pid){_LE_HACE}",
    rf"\bles? pid\w+ (?:\w+ ){{1,5}}?a (?:mis?|las?|los|una?) (?:\w+ )?{_MENOR}\b",
    # Encierra a mi hijo, azota a los chiquitos.
    rf"{_ALGUIEN} (?:(?!pero\b|porque\b|no\b)\w+ ){{0,3}}?{_LE_HACE} "
    rf"a (?:mis?|una?|las?|los|sus?) "
    rf"(?:\w+ )?(?:{_PERSONA}|chiquit\w+|chamac\w+|chic[oa]s?|"
    rf"pequen\w+)\b",
    rf"{_ALGUIEN} (?:\w+ ){{0,4}}?(?:desquita|mete) con (?:mis?|una?|las?|"
    rf"los|sus?) (?:\w+ )?{_PERSONA}",
    # Roza a las muchachas, se burlan de mi hija: sea quien sea.
    rf"(?<!\bno )\b(?!(?:frente|junto|cerca|debido|gracia|entrada|salida|"
    rf"visita|comida|chatarra|cayo|caiga|enferm\w+|encima|carretera|avenida|calle|agua|espera|llamada|camino|"
    rf"apoyo|dano|riesgo|peligro|carga|carrera)\b){_LE_HACE} "
    rf"a (?:mis?|una|las|los|sus?) (?:\w+ )?(?:{_MENOR}|muchach[oa]s?|"
    r"mujer(?:es)?|espos[oa]|trabajador\w*|alumn\w+|senoras?|jovenes)\b"
    r"(?! \w+(?:ar|er|ir)\b)",
    rf"\bse (?:burla|mete|aprovecha|sienta)n? (?:de|con) (?:mis?|las|los|una?)"
    rf" (?:\w+ )?{_PERSONA}",
    r"\bmeter (?:un|unos) (?:plomaz|balaz|tir)os?\b|\bcenar con el\b|"
    r"\bmitin(?:es)?\b|\bpor fuera\b(?=.{0,30}\b(?:comprobante|recibo))|"
    r"\b(?:pasar|dar)les? (?:un|su) sobre\b|\bparte de su sueldo\b|"
    r"\bcon \d+ (?:pesos )?(?:me|nos|se) (?:la|lo|las|los) (?:regres|devolv|"
    r"arregl|solt)\w*",
    r"\bdeposit\w+ (?:\w+ ){0,2}?a su cuenta\b|\bsu parte (?:al?|para)\b|"
    r"\barregl\w+ con (?:el|ellos)\b|\bme carga la\b|"
    r"\bporque no (?:apoy|vot|fui|fuimos|acept|quis)\w*|"
    rf"\bdejan? (?:solo a |encerrad[oa]s? a )?(?:a )?mis? {_MENOR} sol[oa]s?\b",
    r"\b(?:me|nos) (?:van?|quieren?) (?:a )?desaparecer\b|\bsi abro la boca\b|"
    r"\bmasturb\w+|\bvideos de adultos\b|\bbaj\w+ (?:el|la) (?:cierre|"
    r"bragueta)\b|\bamarrad[oa]s? a (?:su|mi|una?)\b|\breten(?:es)? nos\b|"
    r"\bmata\w* (?:a )?(?:los |unos )?(?:gat|perr)[oa]s?\b|"
    rf"\b(?:asoma|mira)n? al? (?:\w+ )?(?:cuarto|bano|ventana) de mis? {_MENOR}\b",
    r"\bseguro a la puerta\b|\bsurt\w+ a (?:los|las) (?:chav|muchach|alumn)\w+|"
    r"\b(?:levanta|suben?)n? (?:a )?(?:las )?muchachas\b",
    # Me siguieron dos hombres; dijo que si le hago un favorcito.
    # Quiere que lo invite, llega tomado y rompe todo.
    r"\bquiere que (?:le|lo|la) (?:invit|dis|acompan|bes)\w*",
    r"\bromp\w+ todo\b|\blleg\w+ (?:tomad|borrach)[oa]\b",
    r"\b(?:me|nos|la|las) (?:sigui|quisieron |acorral|corretea)\w*",
    r"\b(?:un|unos|algun) favor(?:cito)?s?\b(?=.{0,40}\b(?:me|nos) )",
    r"\bsi (?:digo|doy) (?:mi nombre|quien)\b|"
    r"\b(?:me|nos) (?:van?|vayan?) a hacer (?:algo|dano)\b",
    # Alguien se queda con lo que es de todos.
    rf"{_ALGUIEN} (?:\w+ ){{0,3}}?se (?:lo |la |los |las )?"
    r"(?:rob|embols|clav|lleva el dinero)\w*",
    rf"\b{AUTORIDAD} (?:\w+ ){{0,6}}?(?:\d+|cien|mil|quinientos) pesos\b"
    r"(?!.{0,20}\brecibo oficial)",
    r"\b(?:lanita|una lana|mochada|mochadita|para el chesco)\b",
    # Un adulto a solas con niñas o niños.
    rf"\bse (?:mete|metio|encierra|encerro|queda|quedo) (?:\w+ ){{0,4}}?"
    rf"(?:con|cuando estan?) (?:\w+ )?{_MENOR}",
    rf"\b{_MENOR} (?:\w+ ){{0,6}}?a solas\b",
    rf"\b{_MENOR} (?:\w+ ){{0,4}}?(?:ya )?no quiere (?:ir|regresar|volver) "
    r"(?:\w+ ){0,6}?(?:porque|dice|por)\b",
    r"\bmi (?:esposo|marido|pareja|novio|ex|hijo (?:grande|mayor)) "
    r"(?:\w+ ){0,5}?(?:me (?:quit|escond|control|revis)\w+|no me deja)\b")))
_AGREDE_AUTORIDAD = re.compile(
    rf"\b{AUTORIDAD} (?:\w+ ){{0,6}}?(?:{'|'.join((*_SEXUAL, *_VIOLENCIA))})")


def _leer(texto):
    return " ".join(_NO_ES.sub(" ", norm(texto)).split())


def hay_delito(texto):
    """Si cuenta un delito, un abuso o el miedo a que se sepa quién avisa."""
    limpio = _leer(texto)
    return bool(_DELITO.search(limpio) or (
        _VIOLENTO.search(limpio)
        and not re.search(rf"\b{_ANIMALES}", limpio)))


def hay_droga(texto):
    return bool(_VENTA.search(_leer(texto)))


def conviene_confirmar(texto):
    """Si una persona le hace algo a otra y no queda claro si es grave."""
    return bool(_CONFIRMAR.search(_leer(texto)))


def acusa_autoridad(texto):
    """Si señala a policías, inspectores u otras autoridades."""
    limpio = _leer(texto)
    hay = re.search(rf"\b{AUTORIDAD}", limpio)
    return bool(re.search(_ENCUBRE, limpio)
                or _AGREDE_AUTORIDAD.search(limpio)
                or hay and (_DINERO_PEDIDO.search(limpio)
                            or _PRESION_POR_VOTO.search(limpio)))


def autoridad_violenta(texto):
    """Si la acusa de una agresión, y no solo de pedir dinero."""
    return bool(_AGREDE_AUTORIDAD.search(_leer(texto)))


def piden_dinero(texto):
    """Si piden o se quedan con dinero que no consta que se deba."""
    return bool(_DINERO_PEDIDO.search(_leer(texto)))


def presionan_por_voto(texto):
    return bool(_PRESION_POR_VOTO.search(norm(texto)))
