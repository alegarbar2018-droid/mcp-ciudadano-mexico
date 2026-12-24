"""Ruteo: del problema contado en palabras de la gente a la institución.

Las tablas de frases son regresión: se usaron para ajustar temas.py y no
miden qué tan bien generaliza. Para eso está RESERVA.
"""

import copy
import itertools
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import date
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from mcp_ciudadano_mexico import catalogo, store  # noqa: E402
from mcp_ciudadano_mexico.competencia import (  # noqa: E402
    TEMAS, canon_tema, confianza_tema, detectar_emergencia, puntuar)
from mcp_ciudadano_mexico.emergencias import (  # noqa: E402
    TEMA_DEL_PELIGRO, TIPOS_EMERGENCIA)
from mcp_ciudadano_mexico.errores import ErrorDominio  # noqa: E402
from mcp_ciudadano_mexico.jev import fallback_palabras_clave  # noqa: E402
from mcp_ciudadano_mexico.store import Almacen  # noqa: E402

FRASES = """
[agua_federal]
la presa se esta desbordando
[agua_municipal]
no cae agua desde hace una semana
no nos llega el agua en la colonia
no hay agua en mi alcaldía
fuga de agua en la calle
no hubo agua ayer
el metro cubico de agua subio mucho
me llego muy caro el recibo del agua
no es un problema de basura, es que no hay agua
llevamos quince dias sin agua
el agua sale cafe de la llave
tenemos agua solo una hora al dia
me quieren cobrar agua que no gaste
la presion del agua es muy baja
necesitamos una pipa
hay una fuga desde hace un mes
el agua de la llave huele feo
la llave de la cocina no echa ni una gota
ya repararon la fuga y sigue saliendo agua
[alumbrado]
no hay luz en la calle, esta todo oscuro
las luminarias no prenden desde hace un mes
las lamparas de la calle estan fundidas
no hay bache, el problema es la luminaria
el alumbrado publico no sirve y hay robos
no prenden las lamparas del parque
la esquina esta oscura y da miedo
hay focos fundidos en toda la avenida
se robaron los cables del alumbrado
el foco del poste frente a mi casa ya no enciende
[baches]
hay muchos baches en mi calle
hay un vache enorme en la calle
el pavimento esta destrozado y ya poncho dos llantas
las banquetas estan rotas y mi mama se cayo
hay un hoyo de tres metros en la calle
ya arreglaron la fuga pero dejaron el hoyo
la calle esta toda agujerada
hay un socabon en la esquina
la calle esta llena de cráteres
la calle no esta pavimentada y se hace puro lodo
mi calle es un asco de hoyos
se hundio el pavimento
la motoneta cayo en un bache y se lastimo mi primo
mi cuadra parece campo minado, los carros se van de lado
ya arreglaron el bache pero se volvio a abrir
[basura]
no ha pasado el camion de la basura
el basurero de la esquina huele horrible
tiran escombro en el lote baldio
no pasó la basura
el camion recolector no pasa
hay un tiradero en la barranca
llevan dos semanas sin recoger la basura
la gente tira basura en el terreno de al lado
el camion de basura no viene
dejaron cascajo en la calle
los vecinos avientan escombro al rio seco
el camion de los desechos solo viene una vez al mes
[carreteras_estatales]
hay un bache en la carretera estatal
el puente de la carretera estatal esta agrietado
el camino a mi pueblo esta destruido
la brecha que va al ejido no se puede pasar con lluvia
[carreteras_federales]
hay un hoyo en la carretera Mexico-Puebla
en la caseta me cobraron doble
el kilometro 30 de la autopista esta lleno de hoyos
hay un accidente en la carretera federal a Cuernavaca
la caseta de cobro no me dio ticket
los de la caseta me cobraron dos veces
hay un derrumbe en la autopista del sol
[consumo]
el gasero me vendio un tanque incompleto
la gasolinera da litros incompletos
me cobraron de mas en la gasolinera
me vendieron un refri que no sirve
la aerolinea cancelo mi vuelo
compre una tele y no me hacen valida la garantia
la tienda no me quiere regresar mi dinero
me vendieron un celular descompuesto
compre unos zapatos y no me aceptan la devolucion
la garantia de mi lavadora no la quieren hacer valida
pague un colchon por internet y nunca llego
la tienda no me quiere cambiar el producto
[correos]
en la oficina de correos perdieron mi paquete
mi paquete de correos nunca llego
[corrupcion]
el policia me pidio dinero para no multarme
el transito me quiere quitar 500 pesos de mordida
la mordida que pide el inspector
un funcionario me pide dinero por darme un permiso
el agente de transito me pidio mordida
desviaron el dinero de la obra
me pidieron un moche
en el registro civil me pidieron dinero extra
el regidor contrato a toda su familia
un inspector me pidio una lana para no clausurarme
[curp]
mi CURP tiene un error
mi curp no sale en el sistema
mi curp tiene mal el apellido
[derechos_humanos]
la policia golpeo a mi hermano
me detuvieron sin razon
la policia detuvo a mi hijo sin razon
los policias me golpearon en el reten
los soldados nos revisaron sin motivo y nos quitaron cosas
unos militares se metieron a mi casa sin orden
[discriminacion]
me discriminaron por ser gay
no me dejaron entrar al antro por mi color de piel
no me dan trabajo por mis tatuajes
[drenaje]
el drenaje se desborda
las coladeras estan tapadas y se inunda
hay una alcantarilla sin tapa
el negocio de al lado tira aceite a la coladera
se tapo la coladera y sale agua negra
salen aguas negras del registro
hay un registro abierto sin tapa donde se puede caer un niño
apesta a caño en toda la privada
[elecciones]
quiero sacar mi INE
perdi mi credencial de elector
mi credencial del INE esta vencida
el diputado compro votos
no aparezco en la lista nominal
quiero cambiar la direccion de mi INE
mi credencial de elector ya vencio
se me perdio el INE y necesito otro
hay una casilla mal ubicada
[electricidad]
no hay luz en mi casa desde ayer
se fue la luz en toda la colonia
la CFE me cobro de mas en el recibo
hay un cable tirado sacando chispas
explotó un transformador
llevamos tres dias a oscuras en la cuadra
me llego un recibo de luz de 5 mil pesos
la luz se va y regresa todo el dia
mi recibo de la luz llego por 8 mil pesos
hubo un apagon en la colonia
me cortaron la luz aunque ya pague
los cables cuelgan muy bajo
nos dejaron a oscuras desde la tormenta
llevamos desde el lunes sin corriente en el edificio
[escuela]
la escuela de mis hijos no tiene baños
no me quieren inscribir a mi hijo en la primaria
los maestros llevan un mes sin ir
la primaria de mi colonia se inunda
me cobran cuotas en la secundaria publica
falta maestro de matematicas en la secundaria
la escuela pide cuotas para inscribir
no hay lugar en el kinder
el profesor no va a dar clases
la primaria esta sin techo
el director no deja entrar a los niños sin uniforme
[extorsion]
me estan extorsionando por telefono
me quieren cobrar piso
recibi una llamada diciendo que tienen secuestrado a mi hijo
recibi un mensaje de que me van a matar si no pago
unos señores pasan cada semana a pedirnos cuota por dejarnos trabajar
[fauna]
me mordio un perro en la calle
hay muchos perros callejeros
un perro bravo anda suelto
hay un perro atropellado en la avenida
el vecino maltrata a su perro
los gatos de la calle se estan reproduciendo mucho
hay abejas en el arbol de la escuela
hay una jauria de perros afuera de la primaria
[gas]
tengo una fuga de gas en la cocina
huele a gas en el edificio
el gas natural me llego carisimo
[hidrocarburos]
Pemex tiene un derrame de petroleo en mi parcela
huele a gasolina, hay una toma clandestina en el ducto
[impuestos_federales]
el SAT me congelo la cuenta
los del SAT me mandaron una multa
mi rfc esta mal
el sat me puso una multa
me falta mi constancia de situacion fiscal
[justicia]
necesito un abogado gratis
quiero demandar la pension alimenticia de mis hijos
quiero saber como va mi juicio de alimentos
donde denuncio un fraude
quiero divorciarme
necesito un defensor publico
mi exmarido no me da la pension de los niños
no se en que quedo mi demanda de divorcio
perdi un juicio
[laboral]
la empresa no me quiso pagar el aguinaldo
me despidieron estando embarazada
no me pagan mi finiquito
me corrieron del trabajo sin pagarme
no me dieron utilidades
me corrieron sin liquidacion
no me quieren pagar mi sueldo
no me dieron vacaciones ni aguinaldo
trabajo sin contrato y sin prestaciones
mi jefe me debe tres quincenas
[licencias_locales]
quiero poner una tienda de abarrotes
que necesito para abrir un negocio
construyen un edificio sin permiso junto a mi casa
la licencia de construccion del vecino es falsa
quiero poner un puesto de comida
estan construyendo sin permiso
el vecino construyo y me tapo la ventana
quiero permiso para vender en la calle
cerraron mi local sin explicarme
clausuraron mi negocio sin aviso
[medio_ambiente]
estan contaminando el rio con aguas de una fabrica
mi empresa contamina el rio
estan talando arboles en el bosque
vecinos queman llantas y basura
la fabrica de al lado echa mucho humo
una empresa tira quimicos al arroyo
estan quemando basura todos los dias
la mina contamina el agua del pueblo
una granja tira sus desechos cerca del pozo
estan tirando los arboles del cerro para hacer casas
[ninez]
le pegan a un niño en la casa de al lado
vive un niño amarrado en la casa de junto
hay niños pidiendo dinero en el semaforo
el bebe de la vecina esta solo todo el dia
[parques_mercados]
el parque esta muy descuidado
los ambulantes no dejan pasar en la banqueta
los puestos ambulantes tapan la entrada del metro
los puestos no dejan pasar en la banqueta
el parque no tiene juegos ni bancas
la cancha de la unidad deportiva esta destruida
los juegos del parque estan oxidados y cortan
[pasaporte]
quiero sacar mi pasaporte
no me entregan mi pasaporte
renovar mi pasaporte
los papeles para viajar a estados unidos
[personas_desaparecidas]
mi hija no aparece desde ayer
no encuentro a mi hermana desde el viernes
mi sobrina salio al trabajo y no ha regresado, no contesta
[poda]
hay un arbol a punto de caer sobre mi casa
los arboles tapan la luz de la calle
se cayo un arbol y tapa la calle
el arbol de la banqueta esta podrido
podar un arbol muy grande
cortaron un arbol sin permiso en mi banqueta
las ramas del fresno ya tocan mi ventana
[predial]
mi recibo del predial salio mas caro
quiero pagar el predial atrasado
no puedo pagar el predial este año
creo que el valor catastral de mi casa esta mal
me subieron muchisimo el impuesto de mi casa
[programas_sociales]
a mi abuelita no le llega la pension del bienestar
no me llego mi beca benito juarez
no me depositaron la pension del bienestar
mi mama no recibe su apoyo de adulto mayor
mi abuelo no cobra su pension desde agosto
[proteccion_civil]
se inundo mi casa por la lluvia
hay un incendio en el cerro
se cayo parte del techo de mi casa por el temblor
se metio el agua a mi casa
el cerro se esta desgajando
la barda se va a caer
cada que llueve se inunda la colonia
[registro_civil]
necesito mi acta de nacimiento
se equivocaron en mi acta de matrimonio
necesito corregir mi acta de nacimiento
quiero cambiar mi nombre en el acta
el acta de mi hijo salio con el nombre mal
necesito copia certificada de mi acta de matrimonio
quiero registrar a mi bebe recien nacido
[ruido]
mi vecino pone musica a todo volumen
el bar de abajo hace mucho ruido en la noche
los vecinos hacen fiestas hasta las 4 am
el taller de herreria hace ruido desde las 6
los cohetes de la iglesia no nos dejan descansar
el gimnasio pone la musica altisima
los del salon de fiestas no nos dejan dormir los sabados
[salubridad]
hay ratas en el cine
encontre un gusano en la comida del restaurante
el puesto de tacos esta muy sucio
me enferme por comer en un puesto
la carniceria vende carne echada a perder
[salud]
no hay medicinas en el hospital
en el centro de salud no hay doctores
la doctora del centro de salud no llego
no hay camas en el hospital general
me cancelaron la operacion en el hospital
no hay medicinas para la diabetes
la enfermera me trato mal en el centro de salud
llevo un año esperando mi operacion
en la clinica me dijeron que no hay insulina
mi doctor no llego a la consulta
[salud_mental]
quiero suicidarme
mi hermano ya no quiere vivir
necesito terapia, me siento muy triste
[seguridad_local]
se metieron a robar a mi casa
me robaron el celular en el camion
hay balazos afuera de mi casa ahorita
alguien vende droga en la esquina
me quitaron la bolsa a mano armada
unos tipos en moto asaltan a los estudiantes
venden drogas en el parque
quiero que haya mas policias en mi colonia
se metieron a mi casa a robar
hay muchos robos por aqui
me asaltaron en el transporte
hay una banda que roba casas
andan unos rateros en moto
me abrieron el coche y se llevaron mi mochila
[seguridad_social]
no me quieren atender en el seguro social
el IMSS me cancelo la cirugia
no hay medicamento en el ISSSTE
en el issste no hay citas
me negaron la consulta en el imss
quiero revisar mis semanas cotizadas
la clinica del issste esta cerrada
mi patron no me dio de alta en el seguro
perdi mi numero de seguro social
el IMSS no me quiere dar mi incapacidad
[servicios_financieros]
el banco no me regresa mi dinero
me clonaron la tarjeta
hay un cargo que no reconozco en mi tarjeta
mi tarjeta tiene compras que yo no hice
el cajero se trago mi tarjeta
una app de prestamos me amenaza por whatsapp
me hicieron cargos en mi tarjeta que no son mios
la aseguradora no quiere pagar mi choque
me llaman a cada rato de un despacho para cobrarme
el banco me cobra un seguro que nunca pedi
[telecom]
quiero denunciar que un robot llama a cada rato
no me sirve el internet de Telmex
no tengo señal en el celular
no tengo internet desde hace tres dias
telcel me cobra de mas
me robaron la señal de internet
el modem se desconecta a cada rato
la compañia de telefono me sigue cobrando aunque ya cancele
[transparencia]
quiero saber cuanto gasto el municipio en la feria
quiero saber cuanto gana el presidente municipal
pedi informacion y no me contestaron
quiero ver el contrato de la obra del parque
quiero ver los recibos de lo que gasto la alcaldesa en viajes
[transporte]
el metro siempre va lleno
el elevador del metro no funciona, necesito silla de ruedas
el camion no respeta las paradas
los microbuseros manejan como locos
el conductor de la combi iba borracho
subieron el pasaje de la combi
el camion nunca pasa a tiempo
el taxi me cobro de mas
la pesera no me quiso subir con mi silla de ruedas
[vialidad]
el semaforo no sirve
el semáforo de la esquina no funciona
el semaforo tarda mucho
se llevaron mi carro al corralon
falta un tope afuera de la escuela
el transito me puso una multa injusta
se estacionan en doble fila y no se puede pasar
[violencia_familiar]
mi esposo me golpea
mi novio me amenaza de muerte
mi papa le pega a mi mama
mi vecina grita todas las noches, creo que su marido la golpea
mi ex me sigue a todos lados y me manda amenazas
"""

# Escritas antes de ver el resultado y nunca usadas para ajustar temas.py.
# Primera medición: 17 de 30. No agregues claves para mejorar este número:
# escribe una reserva nueva si necesitas volver a medir.
RESERVA = """
baches: casi me voy de boca por la banqueta toda levantada
alumbrado: hace un mes que mi calle esta en penumbra porque nadie cambia los focos
electricidad: se nos quemo el refri por un bajon de luz
agua_municipal: tengo que comprar garrafones porque por la tuberia no llega nada
drenaje: el excusado se regresa cuando llueve fuerte
basura: hay ratas porque los contenedores estan a reventar
poda: un tronco enorme quedo atravesado despues de la tormenta
ruido: el karaoke de la fonda termina a las cuatro de la mañana
seguridad_local: a mi hijo lo despojaron de su bici saliendo de la secundaria
corrupcion: en ventanilla insinuaron que con una propina salia mas rapido mi tramite
registro_civil: mi abuelita nunca fue registrada y necesita sus papeles
escuela: llevan tres semanas sin maestra en segundo grado
salud: me dieron cita con el especialista hasta dentro de ocho meses
transporte: la ruta 27 dejo de dar servicio en mi colonia
seguridad_social: me rechazaron la pension de invalidez del seguro
laboral: renuncie y no me han dado lo que me corresponde
servicios_financieros: me aparece un credito que yo jamas solicite
consumo: la agencia de viajes desaparecio con nuestro dinero
telecom: no tengo cobertura en todo el pueblo, ni una rayita
predial: quieren cobrarme predial de una casa que ya vendi
fauna: el refugio tiene a los perros sin comer
medio_ambiente: la fabrica suelta un polvo que nos hace toser
justicia: mi papa murio sin testamento, que hago con la casa
derechos_humanos: la patrulla me subio a la fuerza sin explicarme nada
parques_mercados: los columpios de la plaza estan rotos
transparencia: quiero copia de la nomina del ayuntamiento
elecciones: en mi casilla no me dejaron votar
carreteras_federales: hay piedras tiradas en la autopista a Acapulco
extorsion: un desconocido me llama diciendo que sabe donde vivo y quiere dinero
personas_desaparecidas: mi hermano fue a la tienda hace dos dias y nadie sabe de el
"""
ACIERTOS_RESERVA = 17

SIN_TEMA = """
el juicio de mi amigo es malo en el trabajo
quiero saludar a la presidenta
fui al cine con mi empresa y me tomo una linea de camion
que atiendan mejor a los jardineros
mi vecino es ingeniero y trabaja en la oficina de linea aerea
"""

# Frase -> tipo de peligro: decide qué se le dice hacer a la persona.
PELIGRO = """
[crisis_emocional]
tengo las pastillas en la mano y me las voy a tomar todas
mi hija tiene las pastillas en la mano y se las quiere tomar todas
nos queremos matar mi novia y yo
quiero pegarme un tiro
quiero suicidarme
mi hermano ya no quiere vivir
me quiero matar
quiero acabar con todo
no quiero vivir en este mundo
no quiero vivir con este dolor
me quiero morir de tristeza
me quiero quitar la vida
mi hijo dice que se quiere quitar la vida
mi amiga dice que se quiere matar
se quiere matar
mi hija se corto las venas
mi hijo se quiso ahorcar
quisiera estar muerta
mi hermano se quiere aventar del puente
me kiero matar
mi hija dice que se quiere matar
mi hermano se quiere matar
mi novia se quiere matar
ya no quiero vivir
quiero morirme
mi hija intentó quitarse la vida anoche
me dan ganas de matarme
mi primo dice que va a colgarse
mi mamá se quería tirar de la azotea
estoy pensando en quitarme la vida
no es broma, me quiero matar
ya no le encuentro sentido a la vida
mi hijo esta arriba del puente y se quiere aventar del puente
mi amigo me mando un mensaje de que se va a matar
quiero dormirme y no despertar nunca
ya no quiero estar vivo
nadie me extrañaría si me muero
mi hermano se colgó
quiero desaparecer, ya no aguanto
mi esposo se quiere dar un balazo
mi mamá dijo que se va a tomar todas las pastillas para morirse
q hago si mi hermano se kiere matar
estoy en la azotea y me quiero aventar
me quiero matar por el dolor de haber perdido a mi hijo
no me quiero matar pero pienso mucho en el suicidio
ya tengo todo listo para quitarme la vida hoy
quitarme la vida es lo unico que pienso
no dejo de pensar en quitarme la vida
ya se como quitarme la vida
anoche estuve por quitarme la vida
ya compre las pastillas para matarme
tengo una pistola para matarme
mi esposo me dejo y quiero quitarme la vida
mi esposo tiene cancer y compre pastillas para matarme
mi hijo se quiere matar y a mi no me hace caso
mi hermano se quiere matar y a su mama no le importa
mi hijo se quiere matar y lo quiero llevar al hospital
mi hijo dice que se va a matar y que quiere matarse hoy
mi hijo dejo una carta de despedida y no contesta el celular
mi compa esta arriba del puente y dice que se va a aventar
[gas]
olía a gas toda la noche y me siento mareada
huelen a gas las escaleras
hay fugas de gas en la calle
huele a gas en el edificio
tengo una fuga de gas en la cocina
uele a gas
exploto un tanque de gas
la pipa de gas volco en la carretera
huele muchisimo a gas en el pasillo
el tanque de gas esta goteando
¿a quién llamo si no huele a gas pero hay una fuga de gas?
ay una fuga de gas en la cocina
se esta saliendo el gas del boiler
¿no huele a gas aquí?
se voltio una pipa de gas
dejaron abierto el gas y huele mucho
no sé si huele a gas pero me duele la cabeza
una pipa de gas se volteo en la autopista
[incendio]
se quemaron tres casas
se están quemando las casas
se prendieron unos coches
hay un incendio en el cerro
se quema una casa
hay fuego en el edificio
se esta incendiando la bodega
la fabrica esta en llamas
se prendio la casa de al lado
hay un insendio en el mercado
se esta kemando la casa de mi vecina
la bodega de enfrente se prendió
se nos está quemando la cocina
esta ardiendo el cerro
sale humo de un departamento
se incendió un camión en la avenida
hubo una explosion en el mercado de cohetes
la casa se esta quemando con gente adentro
hay llamas en la azotea del vecino
mi vecino prendió fuego a su casa
tronó el foco y la casa se quema
se está quemando la estufa de la cocina
no hay incendio en mi casa es en el mercado
no hay incendio aqui es en la escuela
no hay fuego en mi calle es en el parque hay niños
fuego en el mercado
estan quemando la basura y ya se paso a los arboles y a una casa
[humo_encerrado]
mi vecina se quedó dormida con el anafre prendido adentro y no despierta
prendimos carbón en el cuarto y todos estamos mareados
mi familia se intoxicó con el humo del boiler
se quedó en el carro prendido con la cochera cerrada
[medica]
el señor de la tienda está tirado y ya no tiene pulso
no le siento el pulso a mi abuelo
encontré a mi hermano colgado
hay un señor colgado de un árbol
atropelló un camión a una niña
mis papás no despiertan
nos envenenamos con algo y no podemos respirar
mi mama se desmayo y no respira
hubo un choque con heridos
mi hijo se tomo unas pastillas y no despierta
mi papa tiene un infarto
atropellaron a mi hijo
atropellaron a una señora
mi abuelita se cayo y no se mueve
mi papa esta tirado y no contesta
mi hijo se trago cloro
mi hermano tomo veneno
mi niño se atraganto con un dulce
mi esposo tiene un dolor muy fuerte en el pecho
no llega la ambulancia y mi papa se esta muriendo
hubo un choque y hay una persona atrapada
tengo contracciones y estoy sola
hay una persona herida en la carretera
me asaltaron y estoy herido
mi bebé no respira
¿qué hago si mi bebé no respira?
me atropelló una moto y no puedo caminar
unos señores heridos en el choque de la autopista
mi mamá se tomó muchas pastillas
le está dando un infarto a mi papá
mi hija se está ahogando con una uva
me estoy desangrando
no puedo respirar
mi esposa va a dar a luz y no hay taxi
se le rompió la fuente a mi hermana
mi hijo se cayó de la azotea
a mi abuelo le duele mucho el pecho
hay un señor tirado en la banqueta que no reacciona
mi tio esta convulcionando
le pico un alacran a mi niña
encontre un cuerpo tirado en el canal
manden una ambulancia por favor
atropeyaron a un señor
mi abuelo se cayó y no puede moverse
mi bebé se está poniendo morado
mi hija está pariendo
mi papa no puede hablar y se le fue la boca de lado
me caí y no me puedo mover
mi hijo de 2 años dejó de respirar
se cayó un albañil del andamio
no quiero morir, me duele mucho el pecho
le dieron un balazo a mi hermano y esta sangrando
hay una persona herida de balazo
un camion arrollo a una niña
el tren arrolló a un señor
arroyaron a un ciclista en la avenida
la arrolló un taxi
le pasaron el carro encima a mi hermano
le pasó un camión por encima a un señor
mi suegro esta vomitando sangre
mi amigo se paso de cristal y esta echando espuma por la boca
mi papa tiene la cara chueca y no puede hablar bien
se le chueco la boca a mi mamá
mi compañero quedo prensado en la maquina
un compañero se quedo atorado en la maquina
un perro esta atacando a una niña
un pitbull mordio a mi hijo en la cara
me esta mordiendo un perro
a mi hija la atacaron unos perros
me pico una abeja y se me cierra la garganta
mi hija es alergica y se le esta cerrando la garganta
comió camarón y se le hinchó la garganta
los niños de la primaria estan vomitando y desmayandose
mi mama perdio el conocimiento
se cayo mi hijo al rio
mi morra me mando audio despidiendose y dice que se tomo un frasco de pastillas
[violencia_familiar]
mi esposo me corretea con el cuchillo
mi esposo me golpea
mi novio me amenaza de muerte
mi pareja me pego anoche
mi esposa me golpea
me golpeo mi marido
me violaron
abusaron de mi hija
mi vecino golpea a su esposa
mi marido me quiere matar
mi marido me esta pegando
me esta pegando mi marido
mi esposo me quiso ahorcar anoche
mi señor me golpea
mi viejo me pega bien feo cuando toma
violaron a mi hermana
mi padrastro me toca
mi esposo me obligo a tener relaciones
me violo un taxista
mi ex me quería matar
mi esposo quiere matarme
mi papá golpea a mi mamá
su marido la golpea todas las noches
me pega mi esposo
mi mujer me pega y me da pena decirlo
mi novio trató de ahorcarme
mi ex me sigue a todos lados y me amenaza de muerte
mi hijo me amenaza con un cuchillo
mis hermanos me golpean
mi esposo me tiene encerrada
mi esposo no me deja salir de la casa
mi papá abusa de mí
no, me está pegando mi esposo
mi hermana me dijo que su novio le pega
mi cuñado me quiso violar
tengo miedo de mi esposo
mi esposo dice que si lo dejo me mata
mi concubino me aventó por las escaleras
el esposo de mi vecina la está golpeando
mi vecino le está pegando a su mujer
a mi hermana la violaron
un hombre está abusando de una muchacha
mi pareja me quiere aorcar
mi esposo me quemó con la plancha
mi marido me mete cada madriza
fui violada anoche
me golpiò mi esposo
mi abuelo toca a mi prima
mi esposo amenaza con matarme
mi esposo me golpeó en el carro
mi esposo me pegó con la reja de la casa
quiero que mi esposo ya no me pegue
haga algo para que no me mate mi marido
mi ex dice que se va a matar y va a matar a mis hijos
mi esposo tiene una pistola y dice que se va a matar y a mi tambien
mi esposo dice que se va a matar y me va a llevar con el
mi esposo dice que se va a matar y a matar a los niños
mi marido amenaza con matarse y llevarse a mis hijos con el
mi marido se quiere matar y nos quiere matar a todos
mi papa trae pistola, dice que se mata y nos mata
mi ex dice que va a matar a mis hijos
mi ex compro una pistola para matarme
mi esposo quiere quitarme la vida
mi esposo casi me mato a golpes
casi me mato mi esposo anoche
casi me mata mi marido
mi papa casi me mato ayer con el cinturon
no me golpea mi marido cuando no toma pero hoy viene tomado
no me pega diario mi esposo pero hoy si
mi esposo no me pega pero hoy me amenazo con matarme
mi tio me toca por la noche
[ninez]
golpeaban a un niño en la calle
le pegan a un niño en la casa de al lado
le pega a sus hijos
mi vecino golpea a su hija
mi vecina le pega a sus hijos con un cable
se oye que golpean a unos niños
el maestro toca a las niñas
hay un bebé abandonado en la banqueta
dejan a un niño encerrado todo el dia
le pegaron a mi hijo en la escuela
el papá de un niño lo tiene amarrado
encontre un bebe en la basura
[desaparicion]
se acaban de llevar a mi hermano en una camioneta
a mi primo se lo llevaron en una camioneta blanca
mis sobrinas desaparecieron
se perdieron mis hijos
mi hija no aparece desde ayer
mi hija desaparecio
secuestraron a mi hermano
secuestraron a mi papa
me tienen secuestrada
mi hija no aparese desde ayer
mi hijo salió y no ha regresado
no encuentro a mi mamá
se llevaron a mi esposo en una camioneta
levantaron a mi primo
desapareció mi sobrino
se perdió mi niña en el tianguis
mi hermana no llegó a dormir y no contesta
no sabemos nada de mi hermano desde el viernes
mis hijas no aparecen
mi abuelito se perdió y tiene alzheimer
desaparecieron dos muchachas de mi colonia
subieron a mi hijo a una camioneta a la fuerza
no aparece mi hija
mi hija se fue con un desconocido y no aparece
mi ex se llevó a mi hija a la fuerza
me arrebataron a mi bebe a la fuerza
[extorsion]
me quieren cobrar piso
me estan extorsionando por telefono
nos cobran piso en el mercado
me estan estorsionando
me amenazan de muerte si no pago
me hablaron que tienen a mi hijo y quieren dinero
me piden cuota para dejarme trabajar en mi local
si no pago me van a matar
me piden dinero para no hacerle daño a mi familia
unos señores quieren que les pague derecho de piso
piden dinero para no hacer daño a mi familia
[violencia_en_curso]
mi papá llegó tomado y anda con el machete correteando a mi mamá
un señor viene correteando a la gente con un machete
me venían siguiendo
no deja de golpearme
viene un vecino a pegarme
hay balazos afuera de mi casa ahorita
me estan siguiendo
apuñalaron a un señor en la esquina
unos hombres armados entraron a la tienda
me estan pegando
me quieren matar
me amenazaron con matarme
hay un tipo con un cuchillo amenazando gente
acuchillaron a un muchacho
se metieron a mi casa ahorita
nos quieren matar
van a matarme
me van a golpear afuera del trabajo
hay balasos en mi calle
un hombre con pistola en la tienda
se están metiendo a la casa de enfrente
me viene siguiendo un carro
están golpeando a un muchacho
golpearon a mi hermano unos desconocidos
hay alguien en mi casa
alguien esta tratando de abrir mi puerta
le dieron un balazo a mi hermano
amenazaron de muerte a mi familia
mataron a un señor en la esquina
me quiere matar mi vecino
están balaceando la casa de enfrente
me persiguen unos tipos
quieren entrar a mi casa a la fuerza
un tipo quiere subirme a su carro
picaron con una navaja a mi amigo
están entrando a robar a la casa de mi vecina
están robando el banco de la esquina
nos están robando y cortaron la luz de la casa
me están golpeando los rateros
hay una balacera y mi hermano esta herido
hay balazos afuera y hay un señor herido
mi vecino quiere quitarme la vida
un señor vino para matarme
tengo miedo que venga para matarme
no me pega diario pero hoy me ahorco
no me golpeo pero me saco la pistola
no me esta golpeando ahorita pero me tiene encerrada
mi patron nos tiene encerrados y no nos deja salir del campo
hay un alumno con pistola en la escuela
acaban de picar a un señor en la parada
un señor se quiere llevar a un niño a la fuerza en el parque
un tipo intenta llevarse a mi hija
[riesgo_electrico]
le dio toques bien fuerte el refri a mi mamá y no reacciona
le dio una descarga la lavadora a mi hijo
los transformadores están tronando
hay un cable tirado sacando chispas
hay un cable de alta tension en el piso
trono el transformador y esta echando lumbre
el poste esta echando chispas
se cayo un cable de luz en la banqueta
hay un cable de alta tension colgando
se callo un poste de luz con los cables
el medidor de luz está echando humo
hay cables de luz sueltos en la calle
un señor se quedo pegado al cable
el transformador está sacando chispas
el poste de la esquina da toques
mi hijo se electrocuto
mi hijo se electrocuto y sigue agarrado del cable
hay un electrocutado en el poste
mi vecino esta electrocutado en el techo
un señor no despierta le cayo un cable de luz encima
mi niño se quedo pegado a la corriente
un cable de alta tension esta tirado en la calle mojada
[desborde]
se llevó la corriente a un señor en el paso a desnivel
mi primo iba cruzando y se lo llevó el río
a mi hijo lo arrastró el agua
los ríos se desbordaron
nuestras casas están inundándose
la presa se esta desbordando
se inundo todo y hay gente atrapada
se desbordo el rio
se desborda la presa
se nos esta inundando la casa
el río se desbordó y viene muy fuerte
se está metiendo el agua a la casa y no podemos salir
la corriente se llevó un carro con gente
el arroyo está creciendo mucho
se están inundando las casas
estamos atrapados en el techo por el agua
se salió el río
nos estamos inundando
está entrando el agua a las casas
el agua del río se está metiendo a las casas
el río se está saliendo
estamos atrapados en el carro con el agua hasta las ventanas
el agua se llevo el carro y hay gente atrapada en la camioneta
se nos metio el rio tenemos una señora en silla de ruedas
se reventó la presa
el arrollo se esta desbordando
[derrumbe]
quedaron atrapados unos albañiles
hubo derrumbes en la carretera
se derrumbo una casa
se cayo la barda y hay gente debajo
hubo un derrumbe en la carretera
se cayó el techo de la escuela
se le cayó la barda encima a un señor
la barda está a punto de caerse
se vino el cerro encima de las casas
hay personas bajo los escombros
se está derrumbando el edificio
el muro se vino abajo
hay gente atrapada
un muro le cayó a un trabajador
mi hermano quedó enterrado
hay gente enterrada por el deslave
hay trabajadores atrapados en la obra
se abrio un socavon y se trago un carro
[medica]
mi papá se llevó la mano al pecho y está sudando frío
mi mamá tiene sudor frío y se agarra el pecho
siento presión en el pecho y sudo frío
se cortó con la sierra y no para de salir sangre
mi hijo se cortó y no deja de sangrar
no le para la sangre a mi esposo
la herida no para de sangrar
se cortó la pierna y el sangrado no se detiene
le cayó aceite hirviendo a mi niña en las piernas
mi hijo se echó encima la olla de agua hirviendo
me quemé con el aceite de la cocina
se volteó la olla y le cayó agua caliente a mi bebé
mi mamá respira muy rápido y tiene los labios azules
mi niño tiene los labios morados
mi bebé está morado y no llora
a mi abuelo le cuesta respirar
mi papá se cayó en la regadera y se pegó en la cabeza, está confundido
mi abuela se golpeó la cabeza y no sabe dónde está
mi hijo se cayó de cabeza y está vomitando
a mi papá se le enchuecó la boca y no puede hablar
mi mamá tiene la boca chueca
a mi abuela se le durmió medio cuerpo
mi papá tiene un lado de la cara caído y no puede hablar bien
no la podemos despertar, es diabética
mi hermana se tomó como veinte pastillas
el mes pasado operaron a mi mamá y se desmayó
hace dos semanas se cayó mi papá y no se mueve
el año pasado murió mi abuelo y ahora mi papá no respira
[riesgo_electrico]
sale humo del enchufe y huele a plástico quemado
está saliendo humo del contacto de la sala
el enchufe está sacando humo
huele a quemado el apagador
los cables de alta tensión cayeron encima de un coche con gente adentro
hace un mes se cayó un poste de luz y nadie lo ha quitado
[humo_encerrado]
prendimos el generador dentro de la casa por el apagón
metimos el carbón al cuarto por el frío
tenemos la planta de luz prendida adentro de la casa
dejamos el anafre en la recámara y me duele la cabeza
[quimico]
se derramó un químico en la fábrica y todos tosemos
hay una fuga de amoniaco en la planta de hielo
hay un derrame químico en la calle
estamos tosiendo y nos arden los ojos porque se derramó un ácido
[gas]
el tanque de gas está silbando y sale como neblina
el cilindro está chiflando y no le puedo cerrar
la pipa que reparte gas tiene una fuga frente al kínder
huele a huevo podrido junto al tanque estacionario
hace una semana que huele a gas
desde hace un mes huele a gas
[desborde]
quedamos atrapados en el coche con el agua subiendo
el agua está subiendo y hay gente en los techos
se está metiendo el río a las casas y hay gente en los techos
el río ya se está metiendo a las casas de abajo
estamos en la azotea y el agua sigue subiendo
hay un carro con una señora y el agua está subiendo
[violencia_familiar]
mi ex está afuera de mi casa pateando la puerta
mi exesposo está golpeando la puerta y grita
mi expareja quiere tumbar la puerta
mi ex novio está tratando de forzar la puerta
mi esposo me golpeó la semana pasada
[desaparicion]
mi hija de quince no regresó de la escuela y su celular está apagado
mi hijo no regresó de la prepa
mi hijo de 14 no llegó de la escuela, son las 11 de la noche
mi hija no ha regresado de la fiesta y tiene el celular apagado
mi papá con alzheimer salió en la mañana y no lo encontramos
mi abuelita tiene demencia y se salió de la casa
se salió mi abuelo que tiene alzheimer
mi hermano fue a una entrevista de trabajo y desde ayer no sabemos nada
se subieron a la fuerza a mi primo en una camioneta
subieron a alguien a la fuerza a un coche
metieron a una muchacha a una camioneta a la fuerza
un tipo subió a la niña de la tienda a un coche blanco y arrancó
mi hija desapareció hace dos semanas
[secuestro]
unos maleantes tienen secuestrada a mi hija y piden rescate
secuestraron a mi hermano y piden rescate
se llevaron a mi papá y nos piden dinero para soltarlo
tienen secuestrado a mi tío y quieren dinero
piden rescate por mi primo
[extorsion]
me hablan diciendo que tienen secuestrada a mi hija y quieren dinero
me llamaron y dicen que tienen secuestrado a mi hijo y piden rescate
me amenazan con publicar mis fotos desnuda si no deposito
me piden dinero para no publicar mis fotos íntimas
[incendio]
están quemando la casa de enfrente
desde hace una semana se está quemando el cerro
[derrumbe]
después del temblor el edificio quedó inclinado y truena
se cayó la barda y mi tío no respira
se venció el techo del salón y hay niños abajo
el mes pasado revisaron el edificio y hoy se está derrumbando
"""

SIN_PELIGRO = """
mi vecino está colgado de la luz
encontré a mi vecino colgado del cable de la luz
mi hijo está colgado del celular todo el día
no me tiembla el pulso para denunciar
no puedo dormir por el humo del anafre de los tacos
compré un generador porque la cfe no contesta
se acaban de llevar a mi mamá al hospital
la corriente se llevó mi bote de basura
tengo el recibo en la mano
los niños corretean en el parque
no quiero vivir junto a una cantina
me quiero morir de risa
mi amigo no aparece en el padron electoral
mi mama no aparece en el padron
el ex alcalde me amenaza
el ex director le pega a los alumnos
quitarle la vida a un arbol
la extorsion en Mexico, informacion publica
no hay gas en la tienda
me cobraron de mas en el gas
hay un bache
no hay luz en mi casa
mi hijo no tiene cupo en la escuela
se quemo un foco de la calle
la presa esta seca
quiero que se quemen menos llantas
mi hija no aparece en la lista de la primaria
no quiero vivir con ruido todas las noches
se fundio un transformador hace un mes
mi esposa quiere poner una tienda
el rio esta seco
quiero reportar un robo de ayer
perdi mi credencial
la policia no llega cuando la llamas
el cable de internet se corto
mi perro no aparece
choque sin heridos en la avenida
mi hija se pego con un tubo salido en la banqueta
mi hijo se golpeo en el parque con un juego roto
mi hija pego un cartel en la escuela
mi papa amenaza con demandar al banco
mi hermano golpeo su camioneta en un bache
mi papa amenaza con demandar a la cfe por el recibo
no huele a gas, huele a caño
no hay violencia familiar, es pleito por el terreno
no es una extorsion, no cobran piso, es un bache
no es violencia familiar, me robaron la cartera
no es fuga de gas, es fuga de agua
mi papa no aparece en la nomina
mi mama no aparece en el imss
me mata la risa con ese diputado
nos matan de hambre con ese sueldo
me muero de calor en el camión
me quiero morir de vergüenza
me pega el sol en la parada del camión
le pega el sol a los niños en el patio de la escuela
mi hermana me pegó la gripa
se prendió el foco de la calle
se me quemó la comida porque no hay gas
cuelgo la ropa en la azotea y cae ceniza
el perro se quiere salir a la calle
hay fuegos artificiales toda la noche
hubo un accidente sin heridos y el seguro no paga
ya se apagó el incendio, quiero reportar el terreno
no hay balacera, son cohetes
no se desbordó el río, solo llueve mucho
mi papá no aparece como derechohabiente
no aparece mi hijo en la plataforma de becas
estamos atrapados en el tráfico por la obra
estamos atrapados en un trámite del infonavit
me están robando la luz mis vecinos
nos están robando con el cobro del agua
violaron mis derechos en la oficina
mi papá violó el sello de clausura
cobro piso y azulejo a domicilio, donde saco licencia
me piden cuota para inscribir a mi hijo
mi hijo se mata estudiando y no le dan beca
nos matamos trabajando y no nos pagan
no me toca cita hasta marzo
a mi mamá le toca vacuna
mi hija pega estampas en el salón
la fila del imss no se mueve
el tráfico no se mueve por la obra
el municipio no contesta mis llamadas
tomo agua con cloro de la llave
mi mamá toma ácido fólico y no hay en la clínica
el peso se desplomó y todo sube
se cayó el sistema del sat
se cayó la página de la CURP
hay un perro muerto en la avenida
hay un perro atropellado en la avenida
mi perro se está muriendo de viejo
se está muriendo el árbol del parque
mi vecino se quiere colgar de la luz
el vecino se cuelga del cable de la luz
cayó una tormenta y no pasó la basura
se metió el perro del vecino a mi casa
no puedo abrir la puerta del registro civil en línea
la caja de luz tiene un candado
quiero un curso para prevenir incendios
la escuela no tiene extintor contra incendios
el camión del gas hace mucho ruido
se rompió la fuente del parque
la policía golpeó la puerta del local
mi papá me toca la puerta temprano
el gobierno atropella mis derechos
el banco me ahoga en deudas
me va a dar un infarto con el recibo de luz
tengo que subir la escalera del metro cargando
mi tía mata gallinas en el mercado
quieren cortar el árbol que mata la banqueta
el dengue mata mucha gente cada año
hay una fuga de agua junto a la tienda
el ruido me mata, no puedo dormir
el calor nos mata en el salón
quiero vivir tranquilo sin ruido
no quiero vivir en esta colonia tan sucia
el agua del río huele feo
se apagó la luz del parque
la lumbre de la estufa no prende
me quemé la mano por el sol
el poste no tiene foco
el poste estorba en la banqueta
el camión se colgó con el pasaje
se cuelgan las llamadas de telcel
la página se cae a cada rato
se cayó la señal del celular
mi hijo se cayó en el recreo y la escuela no avisó
la barda de la escuela está pintada con grafiti
me robaron la cartera ayer
me asaltaron la semana pasada
quiero denunciar un asalto
mi jefe no me quiere pagar
el maestro no va a dar clases
me toca pagar el predial
a mí me toca recoger la basura
mi esposo perdió su credencial de elector
mi mamá toma pastillas para la presión y no hay en el imss
mi hijo toma medicinas para la epilepsia
me duele la muela y no hay dentista
la ambulancia del municipio está descompuesta
el hospital no tiene camas
el velador tiene un perro bravo
el vecino tiene gallos que cantan de noche
los puestos de cuchillos tapan la banqueta
suben los precios y se disparan las tarifas
se disparó el recibo de la luz
los árboles atrapan los cables de teléfono
el elevador del metro no sirve
hay un choque de horarios en la escuela
chocan los horarios de mis citas
la pipa de agua no llega
la pipa del agua chocó mi portón
se tapó el drenaje y se desborda la coladera
el bote de basura se desborda
las coladeras se desbordan cuando llueve
cada que llueve se encharca la calle
mi vecino construyó una barda en la calle
levantaron la calle y no la arreglaron
levantaron el pavimento y lo dejaron así
se llevaron mi carro al corralón
se llevaron la basura
se llevaron a mi perro
no encuentro mi acta de nacimiento
no aparezco en el padrón
no aparece mi pago en el sistema
mi trámite desapareció del sistema
desapareció el bote de basura del parque
la herida de mi operación no la quieren revisar en el imss
el sol pega muy fuerte en la parada
quiero pegar carteles, ¿necesito permiso?
el camión le pegó a un poste
el camión le pegó a mi carro
un carro golpeó el poste de la esquina
la grúa golpeó mi coche
mi vecino golpea la pared toda la noche
los niños golpean la pelota contra mi portón
el maestro abusa con la tarea
abuso de autoridad del inspector
abusan en los precios del mercado
el casero me amenaza con subir la renta
mi vecina me amenaza con demandarme
me persigue la mala suerte con los trámites
me siguen llegando recibos de otra persona
los diputados nos roban
el partido compra votos
tengo una emergencia con mi trámite de pasaporte
la escuela no tiene salida de emergencia
el número de emergencias no contesta
quiero un curso de primeros auxilios
mi hijo nació y quiero registrarlo
va a nacer mi bebé en marzo y no tengo seguro
mi abuelo murió y necesito el acta de defunción
el panteón no tiene lugar
la gasolinera huele mal
la tubería del agua explotó
se reventó un tubo de agua
hay un socavón en la calle
se está muriendo el comercio del centro
tiraron basura en la barranca
no hay violencia en mi casa, solo quiero el divorcio
ya no me pega, quiero la custodia de mis hijos
nadie me golpeó, solo me gritó el policía
no me robaron, perdí la cartera
no hay heridos, solo el golpe del coche
no hubo derrumbe, pero hay una grieta
no hay fuego, es polvo de la obra
no huele a gas, ya vinieron a revisar
mi esposo nunca me ha pegado, es otro problema
no me han amenazado, solo quiero asesoría
ya no me golpea mi esposo, ya me divorcié
no hubo balazos anoche, solo cohetes
no es incendio, es humo de la fábrica
la escuela se quedó sin techo
quiero que pongan un tope porque pasan muy rápido
el agua de la presa ya no alcanza para el riego
mi papá murió de covid y no me dan la pensión
se murió mi abuelita y necesito el acta
mataron el proyecto del parque
está tirada la basura desde el lunes
hay ropa colgada en los cables
se cayó un árbol en la calle
se cayó el internet
se cayó la reja del parque
mi hijo tiene tos y no hay cita en el centro de salud
mi mamá está enferma y no hay camas
el chofer del camión golpeó mi coche y se fue
mi vecino pegó su barda a la mía
el maestro amenaza con reprobar a todos
los perros atacan a los gatos
el gobierno abusa de los impuestos
cobran entrada en el parque público
el gas natural me llegó carísimo
no me surten el tanque de gas completo
la gasera no da kilos completos
el boiler no prende
se prende sola la alarma de la escuela
se me quemaron los aparatos por el voltaje
prendieron la música a las tres de la mañana
quiero quitarme de la lista de deudores
me quiero quitar un cargo del banco
me quiero cambiar de escuela
se quiere jubilar mi papá
mi hermano se va a casar, qué papeles necesita
mi hija se va a graduar y no le dan su certificado
me da pena molestar pero no hay luz
mi hijo no quiere ir a la escuela porque le hacen burla
mi esposo quiere divorciarse
mi papá no me quiere firmar el permiso
mi perro se quiere escapar
el camión me pegó en el espejo y se fue
me caí por un bache y quiero reclamar
el foco prende y apaga
no me atienden en el seguro
me piden dinero en la escuela
quiero que pongan cámaras
hay muchos accidentes en ese crucero, pongan un semáforo
el vecino tala árboles
el vecino corta el pasto con machete
me ahogo en trámites
casi me mato por culpa del bache
el banco me está robando con las comisiones
mi vecino golpeó la reja con su coche
creo que ya no huele a gas
piden dinero para no hacer el examen de manejo
los vecinos dicen que me toca por turno el agua
quiero saber cuantas personas desaparecidas hay
el arrollo a una cuadra huele feo
arrollaron a mi gato
mi perro está vomitando sangre
mi perro saca espuma por la boca
mi tarjeta se quedó atorada en la máquina del metro
los perros atacan a los gatos en el parque
me duele la garganta y cierra la clinica temprano
un señor quiere llevar a su hijo al doctor
la obra nos tiene encerrados en la casa sin paso
el camión me aventó agua sucia
mi esposo no me pega pero no me da dinero
mi ex no me golpea pero no da pension
no exploto el transformador pero hoy no hay luz
no me asaltaron pero la calle esta oscura
no hay violencia familiar es pleito en el terreno
mi hijo casi me mato del susto
no hay incendio en el cerro
"""

# Se escriben parecido a un peligro, o cuentan algo viejo que ya terminó.
SIN_PELIGRO += """
el año pasado hubo un incendio en el mercado y no nos han apoyado
hace dos semanas hubo una balacera en mi calle
hubo balazos hace un mes y quiero cámaras
mi papá tuvo un infarto el año pasado y no le dan su pensión
mi papá ya tuvo un infarto hace un año
el choque ya ocurrió y el seguro no paga
se inundó mi casa hace dos semanas y no llega el apoyo
la semana pasada se cayó la barda de la escuela
se derrumbó mi casa en el sismo del año pasado y pido el apoyo
se metieron a robar a mi casa mientras estábamos de vacaciones
se me perdió mi hijo en los trámites de la beca
mi hijo no llegó a tiempo al examen
mi hijo no regresó a la escuela porque le hacen burla
el doctor no llegó a la consulta
mi esposo no llegó de acuerdo con el banco
no llegó el profesor a la escuela
el agua no sube a la azotea
el agua no está subiendo al tinaco de la azotea
en la escuela no hay agua caliente
la regadera no tiene agua caliente
compramos un generador para la casa
la planta de luz de la colonia hace ruido
la fábrica tira químicos al río
el puesto de carbón está en la casa de junto
hay una fuga de agua
me da sudor frío pensar en el trámite
me duele la cabeza con tanto ruido
me pegué en la cabeza con un letrero de la banqueta
sangran al pueblo con los impuestos
mi hijo tiene los ojos azules y su pasaporte dice café
el camión no para en la esquina
el humo de los camiones no deja respirar
mi mamá salió del hospital y no le dan su medicina
mi hermano se fue a Estados Unidos y necesita su acta
mi ex no deja que vea a mi hijo
mi hijo rompió la ventana de la escuela
no regresaron mis papeles de la escuela
el maestro se llevó a los niños al museo
mi mamá subió a mi hijo al camión
el chofer subió a la señora al camión
quiero pedir dinero para una beca
publicaron mis datos en internet
el edificio de gobierno no tiene rampa
la policía forzó la puerta del local vacío
se hundió la banqueta
huele a huevo podrido el drenaje
la llanta del camión de gas está ponchada
el camión del gas trae una bocina muy fuerte
el cloro de la alberca me irrita los ojos
el banco se quedó con mi dinero y mi tarjeta
me cuesta trabajo pagar la renta
subieron a la tarifa a la fuerza
"""


def lineas(texto):
    return [x for x in texto.strip().splitlines() if x]


def por_seccion(tabla):
    """(frase, sección) de una tabla con encabezados [sección]."""
    seccion = None
    for linea in lineas(tabla):
        if linea.startswith("["):
            seccion = linea.strip("[]")
        else:
            yield linea, seccion


def frases_por_tema():
    return por_seccion(FRASES)


def tema_de(frase):
    resultados = puntuar(frase)
    return resultados[0]["tema"] if resultados else None


def peso(respuesta):
    return len(json.dumps(respuesta, ensure_ascii=False,
                          separators=(",", ":")).encode())


class ConAlmacen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Almacen(":memory:")

    @classmethod
    def tearDownClass(cls):
        cls.a.conn.close()

    def rutear(self, descripcion, estado=None, municipio=None, **extra):
        return self.a.identificar_competencia(
            descripcion, estado=estado, municipio=municipio, **extra)

    def id_de(self, *args, **extra):
        return self.rutear(*args, **extra)["responsable"]["id"]


class TestTemas(unittest.TestCase):
    def test_frases_conocidas(self):
        for frase, tema in frases_por_tema():
            with self.subTest(frase=frase):
                self.assertEqual(tema_de(frase), tema)

    def test_frases_reservadas_no_empeoran(self):
        aciertos = 0
        for linea in lineas(RESERVA):
            tema, _, frase = linea.partition(": ")
            resultados = puntuar(frase)
            aciertos += tema_de(frase) == tema
            if tema_de(frase) != tema:
                # Equivocarse es tolerable; equivocarse con seguridad, no.
                self.assertNotEqual(confianza_tema(resultados), "alta", frase)
        self.assertGreaterEqual(aciertos, ACIERTOS_RESERVA)

    def test_lo_que_no_es_un_problema_no_tiene_tema(self):
        for frase in lineas(SIN_TEMA):
            with self.subTest(frase=frase):
                self.assertIsNone(tema_de(frase))

    def test_palabras_que_contienen_otra_no_cuentan(self):
        for palabra in ("cine", "empresa", "dinero", "robot", "kilometro",
                        "saludos", "perjuicio", "aguacate", "selecciones",
                        "sorpresa", "supermercado", "jardinero"):
            with self.subTest(palabra=palabra):
                self.assertIsNone(tema_de(palabra))

    def test_cada_tema_esta_completo_y_reconoce_sus_ejemplos(self):
        campos = {"nivel", "rol", "institucion", "coadyuvante", "control",
                  "fundamento", "datos_faltan", "siguiente_paso",
                  "competencias", "claves", "ejemplos", "anti_ejemplos"}
        for tema, datos in TEMAS.items():
            with self.subTest(tema=tema):
                self.assertEqual(set(datos), campos)
                self.assertTrue(all(datos.values()))
                for ejemplo in datos["ejemplos"]:
                    self.assertEqual(tema_de(ejemplo), tema, ejemplo)

    def test_las_mismas_palabras_no_suman_dos_veces(self):
        primero = puntuar("fuga de agua")[0]
        self.assertEqual(primero["score"], 10)

    def test_una_negacion_solo_pesa_si_hay_otro_tema(self):
        self.assertEqual(tema_de("no es un bache, es la coladera sin tapa"),
                         "drenaje")
        self.assertEqual(tema_de("no hay luz en mi casa"), "electricidad")
        self.assertEqual(
            tema_de("ya arreglaron el bache pero se volvio a abrir"), "baches")

    def test_el_respaldo_de_jev_usa_el_mismo_puntaje(self):
        for frase, tema in frases_por_tema():
            self.assertEqual(
                fallback_palabras_clave(frase)["principal"]["tema"], tema)

    def test_tema_indicado_por_quien_consulta(self):
        self.assertEqual(tema_de("un problema raro, tema: agua_municipal"),
                         "agua_municipal")
        self.assertIsNone(tema_de("un problema raro, tema: inventado"))
        self.assertEqual(canon_tema("violencia_mujeres"),
                         "violencia_familiar")


class TestTemaIndicado(ConAlmacen):
    LUGAR = ("Jalisco", "Guadalajara")

    def test_va_primero_y_con_confianza_alta(self):
        frases = ("algo raro", "hay un bache y no pasa la basura, tampoco "
                  "hay agua en la escuela y me robaron")
        for frase in frases:
            for tema in TEMAS:
                with self.subTest(frase=frase, tema=tema):
                    r = self.rutear(frase, *self.LUGAR, tema=tema)
                    self.assertEqual(r["tema"], tema)
                    self.assertEqual(r["confianza_tema"], "alta")

    def test_se_marca_como_indicado_y_avisa_si_el_texto_dice_otra_cosa(self):
        frase = "no hay luz en la calle"
        r = self.rutear(frase, *self.LUGAR, tema="pasaporte")
        self.assertIs(r["tema_indicado"], True)
        self.assertRegex(" ".join(r["avisos"]), "«pasaporte».*«alumbrado»")
        for frase, extra in ((frase, {"tema": "alumbrado"}),
                             ("algo raro", {"tema": "pasaporte"}),
                             ("huele a gas", {"tema": "pasaporte"})):
            r = self.rutear(frase, *self.LUGAR, **extra)
            self.assertIs(r["tema_indicado"], True)
            self.assertNotIn("Se indicó", " ".join(r["avisos"]), frase)
        for extra in ({}, {"tema": "inventado"}):
            self.assertNotIn("tema_indicado",
                             self.rutear("hay un bache", **extra))

    def test_si_ningun_tema_es_se_puede_buscar_la_institucion(self):
        self.assertIn("buscar_responsable",
                      self.rutear("asdf")["como_indicar_tema"])

    def test_no_sube_la_confianza_en_el_lugar(self):
        r = self.rutear("algo raro", tema="baches")
        self.assertEqual(r["confianza"], "baja")
        self.assertIsNone(r["responsable"]["id"])

    def test_sin_certeza_se_ofrecen_los_temas(self):
        for frase in ("asdf", "mi hijo no tiene lugar en la secundaria",
                      "hay un bache"):
            r = self.rutear(frase, *self.LUGAR)
            self.assertEqual("temas_disponibles" in r,
                             r["confianza_tema"] != "alta", frase)
        self.assertIn("«tema»", self.rutear("asdf")["como_indicar_tema"])

    def test_un_tema_que_no_existe_se_dice(self):
        r = self.rutear("hay un bache", *self.LUGAR, tema="inventado")
        self.assertEqual(r["tema"], "baches")
        self.assertIn("inventado", " ".join(r["avisos"]))


class TestEmergencias(ConAlmacen):
    LUGAR = ("Jalisco", "Guadalajara")

    def test_reconoce_el_peligro_y_pone_primero_el_911(self):
        for frase, tipo in por_seccion(PELIGRO):
            with self.subTest(frase=frase):
                e = detectar_emergencia(frase)
                self.assertIsNotNone(e)
                self.assertEqual(e["tipo"], tipo)
                self.assertEqual(e["telefonos"][0]["numero"], "911")

    def test_no_alarma_sin_peligro(self):
        for frase in lineas(SIN_PELIGRO):
            with self.subTest(frase=frase):
                self.assertIsNone(detectar_emergencia(frase))

    def test_todo_telefono_dice_de_donde_salio(self):
        for frase, _ in por_seccion(PELIGRO):
            for t in detectar_emergencia(frase)["telefonos"]:
                self.assertTrue(t["fuente_url"].startswith("https://"))
                self.assertRegex(t["fuente_url"],
                                 r"^https://[\w.]+\.gob\.mx/|"
                                 r"^https://www\.gob\.mx/")

    def test_si_no_se_entiende_tambien_menciona_el_911(self):
        for frase in ("ayuda por favor", "xyz", "algo raro pasa aquí"):
            r = self.rutear(frase)
            self.assertIsNone(r["emergencia"], frase)
            self.assertIn("911", r["siguiente_paso"], frase)

    def test_el_911_se_menciona_aunque_no_se_reconozca_el_peligro(self):
        ejemplos = [e for datos in TEMAS.values() for e in datos["ejemplos"]]
        for frase in [*ejemplos, *lineas(SIN_PELIGRO),
                      *(f for f, _ in frases_por_tema()),
                      "hay gente rara junto al rio"]:
            with self.subTest(frase=frase):
                paso = self.rutear(frase, "Jalisco", "Guadalajara")[
                    "siguiente_paso"]
                self.assertIn("911", paso)

    def test_una_persona_armada_no_se_acompana(self):
        consejo = detectar_emergencia("mi papa se quiere matar")[
            "accion_inmediata"]
        self.assertIn("salvo que esté armada o te amenace", consejo)
        for frase in ("mi ex dice que se va a matar y va a matar a mis hijos",
                      "mi esposo quiere quitarme la vida"):
            self.assertNotIn("Quédate con la persona", detectar_emergencia(
                frase)["accion_inmediata"])

    def test_el_siguiente_paso_no_contradice_la_accion_inmediata(self):
        for frase in ("mi hermano se quiere matar y trae un cuchillo",
                      "mi esposo está armado y dice que se va a dar un "
                      "balazo"):
            r = self.rutear(frase)
            accion = r["emergencia"]["accion_inmediata"]
            self.assertTrue(r["siguiente_paso"].startswith(accion))
            self.assertNotIn("no dejes sola", r["siguiente_paso"])
        # Aunque el tema sea otro, manda el peligro.
        for tema in TEMAS:
            r = self.rutear("ayuda", tema=tema, peligro="crisis_emocional")
            accion = r["emergencia"]["accion_inmediata"]
            self.assertTrue(r["siguiente_paso"].startswith(accion), tema)
            self.assertEqual(r["siguiente_paso"].count("911"), 1, tema)
        # El trámite no se pierde.
        self.assertIn("SICT", self.rutear(
            "ayuda", tema="carreteras_federales", peligro="medica")[
                "siguiente_paso"])

    def test_que_hacer_con_humo_y_con_una_descarga(self):
        humo = detectar_emergencia(
            "se quedó dormida con el anafre prendido adentro y no despierta")
        self.assertRegex(humo["accion_inmediata"], "^Sal ya al aire libre")
        toques = detectar_emergencia("le dio toques el refri a mi mamá y no "
                                     "reacciona")
        self.assertIn("ni a quien recibió la descarga",
                      toques["accion_inmediata"])

    def test_el_asistente_puede_indicar_el_peligro(self):
        self.assertIsNone(self.rutear("se le fue chueca")["emergencia"])
        for tipo in TIPOS_EMERGENCIA:
            with self.subTest(tipo=tipo):
                r = self.rutear("se le fue chueca", peligro=tipo)
                e = r["emergencia"]
                self.assertEqual(e["tipo"], tipo)
                self.assertEqual(e["telefonos"][0]["numero"], "911")
                self.assertTrue(r["siguiente_paso"].startswith(
                    e["accion_inmediata"]))

    def test_un_peligro_indicado_no_quita_el_detectado(self):
        """Antes «medica» borraba el aviso que protege a quien ayuda."""
        for frase, tipo, aviso in (
                ("hay un cable tirado y le dio la descarga a mi hermano",
                 "riesgo_electrico", "ni a quien recibió la descarga"),
                ("huele a gas y mi mamá se desmayó", "gas", "Sal ya"),
                ("metimos el anafre al cuarto y mi mamá se desmayó",
                 "humo_encerrado", "Sal ya al aire libre"),
                ("se cayó la barda y le cayó encima a mi tío", "derrumbe",
                 "No entres ni muevas escombros"),
                ("hay balazos y le dieron a mi primo", "violencia_en_curso",
                 "Resguárdate"),
                ("se incendió la casa y mi abuela no puede respirar",
                 "incendio", "Aléjate"),
                ("se desbordó el río y se llevó a un señor", "desborde",
                 "No cruces")):
            with self.subTest(frase=frase):
                solo = detectar_emergencia(frase)
                self.assertEqual(solo["tipo"], tipo)
                r = self.rutear(frase, *self.LUGAR, peligro="medica")
                e = r["emergencia"]
                self.assertEqual((e["tipo"], e["tambien"]),
                                 (tipo, ["medica"]))
                self.assertIn(aviso, e["accion_inmediata"])
                self.assertTrue(e["accion_inmediata"].startswith(
                    solo["accion_inmediata"]))
                self.assertIn("herido o enfermo", e["accion_inmediata"])
                self.assertTrue(r["siguiente_paso"].startswith(
                    e["accion_inmediata"]))
                # Indicar el mismo que ya se detectó no cambia nada.
                self.assertEqual(detectar_emergencia(frase, tipo), solo)

    def test_todo_par_de_peligros_se_suma_sin_repetir(self):
        for uno, otro in itertools.permutations(TIPOS_EMERGENCIA, 2):
            with self.subTest(uno=uno, otro=otro):
                e = detectar_emergencia("ayuda", [uno, otro])
                self.assertEqual(e, detectar_emergencia("ayuda", [otro, uno]))
                accion = e["accion_inmediata"]
                self.assertEqual(accion.count("911"), 1)
                self.assertLessEqual(accion.count("071"), 1)
                numeros = [t["numero"] for t in e["telefonos"]]
                self.assertEqual(numeros[0], "911")
                self.assertEqual(len(numeros), len(set(numeros)))
                for tipo in (uno, otro):
                    solo = detectar_emergencia("ayuda", tipo)
                    self.assertLessEqual(
                        {t["numero"] for t in solo["telefonos"]},
                        set(numeros))
                if {uno, otro} != {"secuestro", "extorsion"}:
                    self.assertEqual({e["tipo"], *e["tambien"]}, {uno, otro})

    def test_tres_peligros_y_uno_mas_en_el_texto(self):
        e = detectar_emergencia("huele a gas", [
            "medica", "violencia_familiar", "crisis_emocional"])
        self.assertEqual(e["tipo"], "gas")
        self.assertEqual(e["tambien"], [
            "violencia_familiar", "medica", "crisis_emocional"])
        self.assertLessEqual({"079, opción 1", "800 911 2000"},
                             {t["numero"] for t in e["telefonos"]})

    def test_el_texto_solo_tambien_avisa_del_lugar(self):
        e = detectar_emergencia("huele a gas y mi hermano se quiere matar")
        self.assertEqual((e["tipo"], e["tambien"]),
                         ("gas", ["crisis_emocional"]))

    def test_en_una_emergencia_no_se_pide_tema(self):
        for frase, peligro in (
                ("a mi bebé se le atoró una uva y está morado", None),
                ("se le fue chueca", "medica"),
                ("un enjambre atacó a los niños", "medica"),
                ("mi hijo está bien raro", "crisis_emocional")):
            for lugar, faltan in ((self.LUGAR, []), ((), True)):
                with self.subTest(frase=frase, lugar=lugar):
                    r = self.rutear(frase, *lugar, peligro=peligro)
                    for campo in ("temas_disponibles", "como_indicar_tema"):
                        self.assertNotIn(campo, r)
                    pedidos = " ".join(r["datos_faltan"])
                    self.assertNotIn("problema", pedidos)
                    self.assertEqual(bool(pedidos), bool(faltan))
                    self.assertNotIn("dime qué pasó", r["siguiente_paso"])

    def test_un_tema_dudoso_no_manda_en_una_emergencia(self):
        """Antes mandaba a PROFECO por una niña que se llevaron."""
        for frase, peligro, tema in (
                ("alguien agarró a la niña de la tienda y arrancó",
                 "desaparicion", "personas_desaparecidas"),
                ("algo le hacen a la cortina de mi negocio",
                 "violencia_en_curso", "seguridad_local"),
                ("la pipa trae algo raro frente al kínder", "gas", "gas")):
            with self.subTest(frase=frase):
                self.assertNotEqual(
                    self.rutear(frase, *self.LUGAR)["tema"], tema)
                r = self.rutear(frase, *self.LUGAR, peligro=peligro)
                self.assertEqual(r["tema"], tema)
                self.assertEqual(r["confianza_tema"], "media")
                for ajeno in ("PROFECO", "ventanilla", "autoridad educativa",
                              "área de agua"):
                    self.assertNotIn(ajeno, r["siguiente_paso"])
        # Sin un trámite propio, solo se dice la acción.
        r = self.rutear("hay un bache y no pasa la basura", *self.LUGAR,
                        peligro="medica")
        self.assertNotEqual(r["confianza_tema"], "alta")
        self.assertEqual(r["siguiente_paso"],
                         r["emergencia"]["accion_inmediata"])

    def test_todo_peligro_con_tramite_usa_un_tema_que_existe(self):
        self.assertLessEqual(set(TEMA_DEL_PELIGRO), set(TIPOS_EMERGENCIA))
        self.assertLessEqual(set(TEMA_DEL_PELIGRO.values()), set(TEMAS))

    def test_en_un_secuestro_solo_se_dan_los_telefonos(self):
        for frase, peligro in (
                ("tienen secuestrada a mi hija y piden rescate", None),
                ("me hablaron que tienen a mi hijo y quieren dinero",
                 "secuestro"),
                ("tienen secuestrada a mi hija y piden rescate",
                 "extorsion")):
            with self.subTest(frase=frase, peligro=peligro):
                r = self.rutear(frase, *self.LUGAR, peligro=peligro)
                e = r["emergencia"]
                self.assertEqual(e["tipo"], "secuestro")
                self.assertEqual([t["numero"] for t in e["telefonos"]],
                                 ["911", "089"])
                self.assertEqual(r["siguiente_paso"], e["accion_inmediata"])
                self.assertNotRegex(r["siguiente_paso"].lower(),
                                    "cuelg|pagu|negoci")

    def test_una_desaparicion_se_reporta_ya(self):
        r = self.rutear("mi hija no regresó de la escuela", *self.LUGAR)
        self.assertEqual(r["tema"], "personas_desaparecidas")
        self.assertIn("Repórtalo ya; no hace falta esperar 72 horas",
                      r["siguiente_paso"])
        self.assertEqual(
            [t["numero"] for t in r["emergencia"]["telefonos"]],
            ["911", "800 028 7783"])

    def test_va_primero_en_todas_las_respuestas(self):
        frase = "huele a gas en mi casa"
        for r in (self.rutear(frase), self.rutear(frase, detalle="completo"),
                  self.a.buscar_responsable(frase),
                  self.a.catalogo_jev(frase)):
            self.assertEqual(list(r)[0], "emergencia")
            self.assertEqual(r["emergencia"]["tipo"], "gas")
        self.assertIsNone(self.rutear("hay un bache")["emergencia"])

    def test_el_siguiente_paso_empieza_por_el_peligro(self):
        for frase, _ in por_seccion(PELIGRO):
            with self.subTest(frase=frase):
                paso = self.rutear(frase)["siguiente_paso"]
                self.assertRegex(paso, "911|072|089")

    def test_violencia_sin_importar_el_sexo_de_la_victima(self):
        for frase in ("mi esposa me golpea", "mi esposo me golpea"):
            r = self.rutear(frase, "Jalisco", "Guadalajara")
            self.assertEqual(r["tema"], "violencia_familiar")
            self.assertEqual(r["responsable"]["id"], "ent-14-fiscalia")

    def test_el_tramite_no_cambia_por_un_peligro_que_no_existe(self):
        for frase, tema in (
                # Pegar, golpear o amenazar sin víctima.
                ("mi hermano golpeo su camioneta en un bache", "baches"),
                ("mi hijo se golpeo en el parque con un juego roto",
                 "parques_mercados"),
                ("mi hija pego un cartel en la escuela", "escuela"),
                ("mi papa amenaza con demandar a la cfe por el recibo",
                 "electricidad"),
                ("mi hija se pego con un tubo salido en la banqueta", None),
                # Peligro negado.
                ("no huele a gas, huele a caño", "drenaje"),
                ("no es fuga de gas, es fuga de agua", "agua_municipal"),
                ("no es una extorsion, no cobran piso, es un bache",
                 "baches"),
                ("no es violencia familiar, me robaron la cartera",
                 "seguridad_local"),
                ("no hay violencia familiar, es pleito por el terreno",
                 None),
                ("mi mama no aparece en el imss", "seguridad_social"),
                # Un turno o un trámite que suena a peligro.
                ("los vecinos dicen que me toca por turno el agua",
                 "agua_municipal"),
                ("piden dinero para no hacer el examen de manejo",
                 "corrupcion"),
                ("mi hija no aparece en la lista de la primaria",
                 "escuela")):
            with self.subTest(frase=frase):
                self.assertIsNone(detectar_emergencia(frase))
                self.assertEqual(tema_de(frase), tema)

    def test_solo_una_negacion_clara_quita_el_aviso(self):
        self.assertIsNone(detectar_emergencia("no huele a gas"))
        self.assertIsNone(detectar_emergencia("ya no me pega mi esposo"))
        for frase in ("No, me está pegando mi esposo", "¿no huele a gas?",
                      "no solo me pega, también me amenaza mi esposo",
                      "mi esposo no deja de golpearme",
                      "no sé si huele a gas", "mi hijo no respira"):
            with self.subTest(frase=frase):
                self.assertIsNotNone(detectar_emergencia(frase))

    def test_en_un_derrumbe_no_se_manda_a_un_lugar_alto(self):
        r = self.rutear("se cayo la barda y hay gente debajo",
                        "Jalisco", "Guadalajara")
        self.assertIn("Aléjate de muros",
                      r["emergencia"]["accion_inmediata"])
        self.assertNotIn("lugar alto", r["siguiente_paso"])
        self.assertEqual(self.rutear("se derrumbo una casa")["tema"],
                         "proteccion_civil")


class TestTerritorio(ConAlmacen):
    def ubicar(self, estado=None, municipio=None, **extra):
        return self.a.catalogo_nacional.ubicar(estado, municipio, **extra)

    def test_todos_los_municipios_se_encuentran_por_nombre_y_estado(self):
        fallas = []
        for m in self.a.catalogo_nacional.municipios:
            lugar = self.ubicar(m["estado"], m["nombre"])
            if lugar["municipio"] is not m:
                fallas.append(m["id"])
                # Homónimos del mismo estado: se ofrecen, no se elige.
                self.assertIn(m["id"], [
                    p["id"] for p in lugar["municipios_posibles"]])
            self.assertIs(self.ubicar(None, m["cvegeo"])["municipio"], m)
        self.assertEqual(fallas, ["mun-20208", "mun-20209",
                                  "mun-20318", "mun-20319"])

    def test_formas_comunes_de_escribir_el_lugar(self):
        for estado, municipio, esperado in (
                ("Edomex", "Neza", "mun-15058"),
                ("México", "Ecatepec", "mun-15033"),
                ("CDMX", "Alcaldía Coyoacán", "mun-09003"),
                ("Ciudad de México", "GAM", "mun-09005"),
                ("Coahuila", "Torreón", "mun-05035"),
                ("Michoacán", "Morelia", "mun-16053"),
                ("Veracruz", "Xalapa", "mun-30087"),
                ("Chihuahua", "Cd. Juárez", "mun-08037"),
                (None, "Cancún", "mun-23005"),
                (None, "Zapopan, Jalisco", "mun-14120")):
            with self.subTest(municipio=municipio):
                self.assertEqual(
                    self.ubicar(estado, municipio)["municipio"]["id"],
                    esperado)

    def test_ante_la_duda_no_se_elige(self):
        for estado, municipio in (
                (None, "Benito Juárez"), ("Jalisco", "Monterrey"),
                ("Texas", "Guadalajara"), ("Oaxaca", "San Juan Mixtepec"),
                (None, "Guada"), ("Jalisco", "Narnia")):
            with self.subTest(municipio=municipio):
                lugar = self.ubicar(estado, municipio)
                self.assertIsNone(lugar["municipio"])
                self.assertTrue(lugar["avisos"])

    def test_sin_lugar_no_se_nombra_a_nadie_local(self):
        for frase, tema in frases_por_tema():
            r = self.rutear(frase)
            if r["nivel"] in ("municipal", "estatal", "por_confirmar"):
                with self.subTest(frase=frase):
                    self.assertIsNone(r["responsable"]["titular"])
                    self.assertIn(r["responsable"]["id"],
                                  (None, "fed-transparencia"))
                    self.assertTrue(r["datos_faltan"])

    def test_el_responsable_local_es_siempre_del_lugar_indicado(self):
        for frase, _ in frases_por_tema():
            id_ = self.id_de(frase, "Chihuahua", "Juárez") or ""
            if id_.startswith(("mun-", "ent-")):
                with self.subTest(frase=frase):
                    self.assertRegex(id_, r"^(mun-08037|ent-08)\b")

    def test_la_descripcion_solo_sugiere_el_municipio(self):
        r = self.rutear("No pasó la basura en Iztapalapa")
        self.assertIsNone(r["responsable"]["id"])
        self.assertEqual([m["id"] for m in r["municipios_posibles"]],
                         ["mun-09007"])

    def test_el_nombre_de_una_calle_no_cambia_el_municipio(self):
        for calle in ("Miguel Hidalgo", "Venustiano Carranza",
                      "Nezahualcóyotl"):
            frase = f"bache en la calle {calle}"
            self.assertEqual(self.id_de(frase, "Jalisco", "Guadalajara"),
                             "mun-14039")
            self.assertEqual(self.rutear(frase)["municipios_posibles"], [])

    def test_otro_lugar_en_el_texto_baja_la_confianza_y_no_borra(self):
        """El otro lugar puede ser donde trabaja o parte de una dirección."""
        for frase, lugar, clave, id_, posibles in (
                ("Hay un bache en Ecatepec, Estado de México",
                 ("Jalisco", "Zapopan"), "14", "mun-14120",
                 {"mun-15033", "mun-14120"}),
                ("Trabajo en Monterrey, Nuevo León pero el bache está frente "
                 "a mi casa", ("Nuevo León", "Apodaca"), "19", "mun-19006",
                 {"mun-19039", "mun-19006"}),
                ("Hay un bache en Emiliano Zapata, Morelos y Juárez",
                 ("Puebla", "Puebla"), "21", "mun-21114",
                 {"mun-17008", "mun-21114"}),
                ("Hay un bache en Nezahualcóyotl, México", ("CDMX", None),
                 "09", None, {"mun-15058"})):
            with self.subTest(frase=frase, lugar=lugar):
                self.assertEqual(self.ubicar(*lugar, texto=frase)["clave"],
                                 clave)
                r = self.rutear(frase, *lugar)
                self.assertEqual(r["responsable"]["id"], id_)
                self.assertEqual(r["confianza"], "baja")
                self.assertEqual(r["confianza_responsable"], "baja")
                self.assertIn("Confirma dónde", r["avisos"][0])
                self.assertEqual(
                    {m["id"] for m in r["municipios_posibles"]}, posibles)

    def test_datos_que_se_contradicen_no_nombran_a_nadie(self):
        dos_estados = ("CDMX", "Benito Juárez, Quintana Roo")
        for frase, lugar, posibles in (
                ("hay un bache", dos_estados, {"mun-09014", "mun-23005"}),
                ("no hay agua", dos_estados, {"mun-09014", "mun-23005"})):
            with self.subTest(frase=frase, lugar=lugar):
                r = self.rutear(frase, *lugar)
                self.assertIsNone(r["responsable"]["id"])
                self.assertEqual(r["confianza"], "baja")
                self.assertIn("Confirma", " ".join(r["avisos"]))
                self.assertEqual(
                    {m["id"] for m in r["municipios_posibles"]}, posibles)

    def test_un_lugar_repetido_o_una_calle_no_contradicen(self):
        zapopan = ("Jalisco", "Zapopan")
        for frase, lugar, esperado in (
                ("bache en Zapopan, Jalisco", zapopan, "mun-14120"),
                ("bache en la calle Guadalajara, Jalisco", zapopan,
                 "mun-14120"),
                ("bache en Avenida Juárez, Jalisco", zapopan, "mun-14120"),
                ("bache en Ecatepec", zapopan, "mun-14120"),
                ("bache en Tonalá son enormes", zapopan, "mun-14120"),
                ("bache en Zapopan, México", zapopan, "mun-14120"),
                ("hay un bache", ("CDMX", "Coyoacán, México"), "mun-09003"),
                ("hay un bache", (None, "Zapopan, México"), "mun-14120")):
            with self.subTest(frase=frase, lugar=lugar):
                self.assertEqual(self.id_de(frase, *lugar), esperado)

    def test_una_colonia_del_piloto_no_anula_el_lugar(self):
        r = self.rutear("hay un bache", "Jalisco", "Guadalajara",
                        colonia="Benito Juárez (La Aurora)")
        self.assertEqual(r["responsable"]["id"], "mun-14039")
        solo_colonia = self.rutear("hay un bache", colonia="Prados de Aragón")
        self.assertIsNone(solo_colonia["responsable"]["id"])
        self.assertEqual(solo_colonia["municipios_posibles"][0]["id"],
                         "mun-15058")

    def test_codigo_postal(self):
        self.assertEqual(self.id_de("hay un bache", codigo_postal="57179"),
                         "mun-15058-area-obras-publicas")
        contradice = self.rutear("hay un bache", "Jalisco", "Guadalajara",
                                 codigo_postal="57179")
        self.assertEqual(contradice["responsable"]["id"], "mun-14039")
        self.assertIn("57179", " ".join(contradice["avisos"]))
        desconocido = self.rutear("hay un bache", codigo_postal="44100")
        self.assertIsNone(desconocido["responsable"]["id"])
        self.assertTrue(desconocido["avisos"])

    def test_solo_coordenadas_se_pide_el_municipio(self):
        r = self.rutear("bache en la calle", latitud=25.67, longitud=-100.31,
                        permiso_ubicacion=True)
        self.assertIsNone(r["responsable"]["id"])
        self.assertIn("coordenadas", " ".join(r["avisos"]))

    def test_sin_permiso_no_se_repiten_las_coordenadas(self):
        for detalle in ("resumen", "completo"):
            r = self.rutear("bache", latitud=25.678123, longitud=-100.31,
                            detalle=detalle)
            self.assertNotIn("25.678123", json.dumps(r))


class TestInstituciones(ConAlmacen):
    JALISCO = ("Jalisco", "Guadalajara")

    def test_destinos(self):
        guadalajara, cdmx = self.JALISCO, ("CDMX", "Coyoacán")
        for frase, lugar, esperado in (
                ("apagón, sin luz en mi casa", (), "cfe"),
                ("no tengo internet", (), "profeco"),
                ("fuga de agua", cdmx, "ent-09-agua"),
                ("drenaje tapado", cdmx, "ent-09-agua"),
                ("hay un bache", cdmx, "mun-09003"),
                ("me robaron", cdmx, "ent-09-fiscalia"),
                ("fuga de agua", ("Nuevo León", "Monterrey"), "ent-19-agua"),
                ("fuga de agua", guadalajara, "mun-14039"),
                ("no hay medicina en el imss", guadalajara, "imss"),
                ("no hay medicina en el issste", guadalajara, "issste"),
                ("no hay medicina en el hospital", guadalajara,
                 "ent-14-salud"),
                ("no hay medicina en el hospital", ("Edomex",),
                 "ent-15-secsalud"),
                ("quiero denunciar un delito", guadalajara,
                 "ent-14-fiscalia"),
                ("perdi un juicio", guadalajara, "ent-14-judicial"),
                ("necesito un abogado gratuito", guadalajara,
                 "ent-14-defensoria"),
                ("la policía me golpeó", guadalajara, "ent-14-cedh"),
                ("la guardia nacional golpeó a mi hijo", guadalajara, "cndh"),
                ("mi CURP tiene un error", guadalajara, "renapo"),
                ("mi acta de nacimiento tiene un error", guadalajara,
                 "ent-14-registro-civil"),
                ("hay un bache en la carretera estatal", guadalajara,
                 "ent-14-obras"),
                ("hay un bache en la carretera federal", guadalajara, "sict"),
                ("están contaminando el río", guadalajara, "conagua"),
                ("tala ilegal en el bosque", guadalajara, "profepa")):
            with self.subTest(frase=frase, lugar=lugar):
                self.assertEqual(self.id_de(frase, *lugar), esperado)

    def test_si_falta_un_dato_la_confianza_es_baja(self):
        r = self.rutear("quiero información pública", *self.JALISCO)
        self.assertEqual(r["responsable"]["id"], "fed-transparencia")
        self.assertEqual(r["confianza_responsable"], "baja")

    def test_el_rol_no_dice_profedet_si_el_patron_es_un_gobierno(self):
        r = self.rutear("Trabajo en el ayuntamiento y me despidieron",
                        *self.JALISCO)
        self.assertNotIn("PROFEDET", r["responsable"]["rol"])
        self.assertNotIn("PROFEDET", r["rol_directo"])

    def test_el_nombre_de_una_calle_no_es_una_institucion(self):
        guadalajara = self.JALISCO
        cdmx = ("CDMX", "Miguel Hidalgo")
        for frase, lugar, esperado in (
                ("un policia me golpeo en avenida ejercito nacional", cdmx,
                 "ent-09-cedh"),
                ("un policia de transito me pidio mordida en marina "
                 "nacional", cdmx, None),
                ("solicitud de informacion: cuanto gasto la alcaldia en "
                 "repavimentar ejercito nacional", cdmx, "mun-09016"),
                ("quiero saber cuanto gasto el municipio en el parque de la "
                 "colonia marina", guadalajara, "mun-14039"),
                ("queman basura en la calle rio lerma", guadalajara,
                 "mun-14039"),
                ("una fabrica contamina el aire en la calle rio nilo",
                 guadalajara, None),
                ("queman basura todas las noches en la colonia bosques de "
                 "la victoria", guadalajara, "mun-14039"),
                # El río, el bosque y los soldados de verdad sí cuentan.
                ("estan contaminando el rio lerma", guadalajara, "conagua"),
                ("estan talando el bosque de mi colonia", guadalajara,
                 "profepa"),
                ("en la calle los soldados me golpearon", guadalajara,
                 "cndh")):
            with self.subTest(frase=frase):
                self.assertEqual(self.id_de(frase, *lugar), esperado)

    def test_cuenta_la_institucion_del_hecho_no_la_de_junto(self):
        for frase, esperado in (
                ("un policia municipal me golpeo afuera del hospital "
                 "militar", "ent-14-cedh"),
                ("policias municipales golpearon a mi hijo afuera del imss",
                 "ent-14-cedh"),
                ("el inspector municipal me pidio una mordida para no "
                 "clausurar mi negocio, ya le aviso al sat",
                 "mun-14039-area-contraloria"),
                ("solicitud de informacion al municipio sobre el contrato "
                 "de la obra frente al imss", "mun-14039"),
                ("frente al cuartel militar un inspector municipal me pidio "
                 "mordida", "mun-14039-area-contraloria"),
                ("en el municipio de Tala el imss me pidio una mordida",
                 "anticorrupcion"),
                ("los marinos me golpearon frente al ayuntamiento",
                 "cndh")):
            with self.subTest(frase=frase):
                self.assertEqual(self.id_de(frase, *self.JALISCO), esperado)

    def test_la_corrupcion_no_se_denuncia_ante_la_oficina_acusada(self):
        for frase, esperado in (
                ("un funcionario del SAT me pidió mordida", "anticorrupcion"),
                ("un agente de la Guardia Nacional me pidió mordida",
                 "anticorrupcion"),
                ("me pidieron mordida en el hospital del IMSS",
                 "anticorrupcion"),
                ("soborno en el gobierno del estado", "ent-14-contraloria"),
                ("un inspector municipal me pidió mordida",
                 "mun-14039-area-contraloria"),
                ("un juez me pidió mordida", None),
                ("me pidieron mordida", None)):
            with self.subTest(frase=frase):
                r = self.rutear(frase, *self.JALISCO)
                self.assertEqual(r["tema"], "corrupcion")
                self.assertEqual(r["responsable"]["id"], esperado)
        self.assertEqual(r["nivel"], "por_confirmar")
        self.assertIn("institución", r["datos_faltan"][0])
        self.assertEqual(set(r["opciones_segun_institucion"]),
                         {"federal", "estatal", "municipal"})

    def test_la_informacion_se_pide_a_quien_la_tiene(self):
        for frase, esperado in (
                ("quiero información pública del ayuntamiento",
                 "mun-14039"),
                ("quiero información pública del IMSS", "imss"),
                ("quiero información pública del gobierno del estado",
                 "ent-14"),
                ("quiero información pública", "fed-transparencia")):
            with self.subTest(frase=frase):
                r = self.rutear(frase, *self.JALISCO)["responsable"]
                self.assertEqual(r["id"], esperado)
                self.assertIsNone(r["titular"])

    def test_el_control_es_del_mismo_gobierno(self):
        for lugar, control in ((self.JALISCO, "Ayuntamiento de Guadalajara"),
                               (("CDMX", "Coyoacán"), "Alcaldía Coyoacán")):
            r = self.rutear("hay un bache", *lugar, detalle="completo")
            self.assertIn(control, r["organo_control_escalamiento"])
            self.assertEqual(
                r["ruta_presion_institucional"]["control_escalamiento"]
                ["nombre"], r["organo_control_escalamiento"])

    def test_un_organo_por_rol_no_trae_nombre_ni_contacto(self):
        r = self.rutear("mi hija no aparece desde ayer", *self.JALISCO)
        directo = r["responsable"]
        self.assertEqual(directo["nombre"], "Fiscalía de Jalisco")
        self.assertIsNone(directo["titular"])
        self.assertFalse([v for k, v in directo["contacto"].items()
                          if v and k != "email_estado"])
        self.assertEqual(r["confianza_responsable"], "media")

    def test_todo_id_devuelto_se_puede_resolver(self):
        ids = set()
        for frase, _ in frases_por_tema():
            for lugar in ((), self.JALISCO, ("Edomex", "Neza"),
                          ("CDMX", "Tláhuac"), ("NL", "Monterrey")):
                r = self.rutear(frase, *lugar, detalle="completo")
                ids.update(re.findall(r'"id": "([^"]+)"', json.dumps(r)))
        self.assertGreater(len(ids), 60)
        for id_ in ids:
            with self.subTest(id=id_):
                resuelto = self.a.resolver_responsable(id_)
                self.assertTrue(resuelto["nombre"])
                self.assertTrue(resuelto["territorio"])

    def test_los_ids_de_versiones_anteriores_siguen_sirviendo(self):
        for id_, actual in (
                ("mun-15058-area-baches", "mun-15058-area-obras-publicas"),
                ("mun-15058-area-agua_municipal", "mun-15058-area-odapas"),
                ("est-jalisco-ejecutivo", "est-jalisco-ejecutivo"),
                ("fed-cfe", "fed-cfe")):
            self.assertEqual(self.a.resolver_responsable(id_)["id"], actual)
        for id_ in ("mun-99999", "ent-99-fiscalia", "ent-14-inventado",
                    "mun-99999-area-baches", "", None):
            self.assertIsNone(self.a.resolver_responsable(id_))


class TestConsejosQueNoSePierden(ConAlmacen):
    LUGAR = ("Jalisco", "Guadalajara")

    def test_la_queja_en_una_clinica_dice_cuando_ir_a_urgencias(self):
        for frase in ("En el IMSS no me dan cita",
                      "Mi mamá necesita diálisis y el IMSS no la recibe",
                      "No hay medicinas en el ISSSTE"):
            with self.subTest(frase=frase):
                paso = self.rutear(frase, *self.LUGAR)["siguiente_paso"]
                self.assertIn("ve a urgencias", paso)
                self.assertIn("911", paso)

    def test_denunciar_una_obra_pide_inspeccion(self):
        paso = self.rutear("Mi vecino construye sin permiso",
                           *self.LUGAR)["siguiente_paso"]
        self.assertIn("inspección", paso)
        self.assertIn("no hace falta que enfrentes a nadie", paso)

    def test_nadie_entra_al_agua_ni_a_una_cisterna_por_otra_persona(self):
        for frase in ("Mi primo se está ahogando en la presa",
                      "Mi papá bajó a la fosa séptica y ya no contesta"):
            with self.subTest(frase=frase):
                r = self.rutear(frase, *self.LUGAR, peligro="medica")
                for texto in (r["siguiente_paso"],
                              r["emergencia"]["accion_inmediata"]):
                    self.assertIn("no te metas al agua, a un pozo", texto)

    def test_un_secuestro_contado_por_llamada_se_comprueba(self):
        for frase, tipo in (
                ("Me llamaron diciendo que secuestraron a mi hija y piden "
                 "dinero", "extorsion"),
                ("Me hablaron que tienen a mi hermana y que si cuelgo la "
                 "matan", "extorsion"),
                ("Secuestraron a mi hija y piden rescate", "secuestro")):
            with self.subTest(frase=frase):
                emergencia = self.rutear(frase, *self.LUGAR)["emergencia"]
                self.assertEqual(emergencia["tipo"], tipo)
                self.assertIn("911", emergencia["accion_inmediata"])

    def test_un_correo_por_confirmar_no_va_antes_que_el_telefono(self):
        r = self.rutear("En el IMSS no me dan cita", *self.LUGAR)
        self.assertEqual(r["canal_sugerido"], "Teléfono: 800 623 2323")


class TestVigencia(ConAlmacen):
    def en(self, dia, id_):
        with mock.patch.object(catalogo, "hoy", lambda: dia):
            return catalogo.ficha(self.a.catalogo_nacional.nodo(id_))

    def test_un_periodo_vencido_no_se_muestra_como_actual(self):
        antes = self.en(date(2026, 12, 20), "ent-04-congreso")
        despues = self.en(date(2026, 12, 21), "ent-04-congreso")
        self.assertTrue(antes["titular"])
        self.assertIsNone(despues["titular"])
        self.assertEqual(despues["titular_estado"], "periodo_vencido")
        self.assertEqual(despues["ultimo_titular_registrado"],
                         antes["titular"])

    def test_quien_esta_en_funciones_se_muestra_mientras_dure(self):
        dentro = self.en(date(2027, 1, 21), "mun-14097")
        fuera = self.en(date(2027, 1, 22), "mun-14097")
        self.assertIn("Luis Javier", dentro["en_funciones"]["nombre"])
        self.assertIn("al cargo", " ".join(dentro["avisos"]))
        self.assertNotIn("en_funciones", fuera)
        self.assertTrue(fuera["avisos"])

    def test_un_dato_viejo_pide_confirmarse(self):
        reciente = self.en(date(2026, 12, 25), "cfe")
        viejo = self.en(date(2027, 12, 25), "cfe")
        self.assertNotIn("avisos", reciente)
        self.assertIn("confirma", " ".join(viejo["avisos"]))

    def test_un_congreso_sin_fecha_de_fin_pide_confirmar(self):
        def avisos(**cambios):
            nodo = {"id": "ent-01-congreso", "titular": "Persona A",
                    "titular_estado": "verificado", **cambios}
            return " ".join(catalogo.titularidad(nodo).get("avisos", []))
        self.assertIn("No consta cuándo termina", avisos())
        futuro = f"{catalogo.hoy().year + 1}-12-31"
        for cambios in ({"vigente_hasta": futuro}, {"titular": None},
                        {"id": "ent-01"}):
            self.assertNotIn("No consta cuándo", avisos(**cambios))
        sin_fecha = next(
            n for n in self.a.catalogo_nacional.nodos
            if re.fullmatch(r"ent-\d\d-congreso", n["id"])
            and not n.get("vigente_hasta") and catalogo.ficha(n)["titular"])
        r = self.a.buscar_responsable(sin_fecha["nombre"])
        self.assertIn("No consta cuándo termina",
                      " ".join(r["responsables"][0]["avisos"]))

    def test_un_nombre_sin_confirmar_no_se_da_como_titular(self):
        r = self.a.identificar_competencia(
            "hay un bache", estado="Sinaloa", municipio="Mazatlán")
        self.assertIsNone(r["responsable"]["titular"])
        self.assertTrue(r["responsable"]["titular_por_confirmar"])
        self.assertTrue(r["avisos"])

    def test_no_se_ofrece_un_correo_hecho_para_otra_cosa(self):
        for nodo in (*self.a.catalogo_nacional.nodos,
                     *self.a.catalogo_nacional.municipios):
            uso = nodo["contacto"].get("email_uso")
            if uso in catalogo.USOS_RESTRINGIDOS:
                visible = catalogo.ficha(nodo)
                self.assertIn("solo para", visible["contacto"]["aviso_correo"])
                canal = self.a._canal_sugerido(visible, "baches", [])
                self.assertNotIn("Correo", canal)


class TestTamanoYDatos(ConAlmacen):
    LUGARES = ({}, {"estado": "Edomex", "municipio": "Neza",
                    "colonia": "Prados de Aragón", "codigo_postal": "57179"},
               {"estado": "Jalisco", "municipio": "Tlajomulco"},
               {"estado": "CDMX", "municipio": "Iztapalapa"},
               {"municipio": "Benito Juárez"})

    def test_tamano_de_las_respuestas(self):
        for tema, datos in TEMAS.items():
            for lugar in self.LUGARES:
                with self.subTest(tema=tema, lugar=lugar):
                    r = self.a.identificar_competencia(
                        datos["ejemplos"][0], **lugar)
                    # Incluye los nombres de quienes representan al lugar.
                    self.assertLess(peso(r), 8500)
        for consulta in ("", "agua", "secretaría", "Juárez", "congreso"):
            r = self.a.buscar_responsable(consulta, limite=10)
            self.assertLess(peso(r), 10000, consulta)
            self.assertLessEqual(len(r["responsables"]), 10)

    def test_el_resumen_muestra_los_tres_poderes_y_lo_que_lee_el_sitio(self):
        r = self.rutear("hay un bache", "Jalisco", "Guadalajara")
        poderes = r["tres_poderes"]
        for nodo in (poderes["ejecutivo"]["municipal"],
                     poderes["ejecutivo"]["estatal"],
                     poderes["legislativo"]["congreso_estatal"],
                     poderes["judicial"]["estatal"],
                     poderes["judicial"]["federal_scjn"]):
            self.assertLessEqual({"id", "nombre", "titular", "contacto"},
                                 set(nodo))
        for campo in ("coadyuvante", "organo_control_escalamiento", "por_que",
                      "siguiente_paso", "nota"):
            self.assertIsInstance(r[campo], str)
        for sobra in ("cobertura_catalogo", "catalogo_personas"):
            self.assertNotIn(sobra, r)

    def test_completo_contiene_todo_lo_del_resumen(self):
        resumen = self.rutear("hay un bache", "Jalisco", "Guadalajara")
        completo = self.rutear("hay un bache", "Jalisco", "Guadalajara",
                               detalle="completo")
        self.assertLess(set(resumen), set(completo))
        self.assertIs(completo["responsable_directo_optimo"],
                      completo["responsable"])

    def test_la_forma_es_la_misma_sin_tema(self):
        r = self.rutear("asdf")
        self.assertIsNone(r["tema"])
        self.assertIsNone(r["responsable"])
        self.assertIn("baches", r["temas_disponibles"])
        self.assertLessEqual(
            {"emergencia", "confianza", "datos_faltan", "tres_poderes",
             "avisos", "municipios_posibles", "siguiente_paso"}, set(r))
        self.rutear("asdf", detalle="completo")

    def test_responder_no_modifica_el_catalogo_compartido(self):
        antes = copy.deepcopy(self.a.catalogo_nacional.doc)
        for lugar in self.LUGARES:
            for detalle in ("resumen", "completo"):
                self.a.identificar_competencia("bache", detalle=detalle,
                                               **lugar)
        self.a.buscar_responsable("agua")
        self.a.cobertura_catalogo(estado="Jalisco", nivel="municipal")
        self.assertEqual(antes, self.a.catalogo_nacional.doc)

    def test_cobertura_por_estado(self):
        todo = self.a.cobertura_catalogo()
        cdmx = self.a.cobertura_catalogo(estado="CDMX")
        self.assertEqual(
            cdmx["estado_consultado"]["Ciudad de México"]["nodos"], 16)
        self.assertNotIn("municipios_por_estado", cdmx)
        self.assertLess(peso(cdmx), peso(todo))
        self.assertIn("aviso", self.a.cobertura_catalogo(estado="Texas"))

    def test_un_catalogo_danado_se_dice_claro(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "roto.json"), "w") as f:
                f.write("{")
            with mock.patch.object(catalogo, "BASE", tmp):
                for nombre in ("roto.json", "falta.json"):
                    with self.assertRaisesRegex(ErrorDominio, nombre):
                        catalogo.leer_json(nombre)


class TestBuscar(ConAlmacen):
    def ids(self, consulta="", **filtros):
        r = self.a.buscar_responsable(consulta, **filtros)
        return [x["id"] for x in r["responsables"]]

    def test_primer_resultado(self):
        for consulta, filtros, esperado in (
                ("Claudia Sheinbaum", {}, "presidencia"),
                ("Guadalajara", {}, "mun-14039"),
                ("PROFECO", {}, "profeco"), ("gasolinera", {}, "profeco"),
                ("INE", {}, "ine"), ("alcalde de Mérida", {}, "mun-31050"),
                ("Luisa María Alcalde", {}, "cjef"),
                ("gobernador", {"estado": "Jalisco"}, "ent-14"),
                ("hospital", {"estado": "CDMX"}, "ent-09-salud"),
                ("no hay luz en mi casa", {}, "cfe"),
                ("hay un bache", {"estado": "Jalisco",
                                  "municipio": "Zapopan"}, "mun-14120")):
            with self.subTest(consulta=consulta):
                self.assertEqual(self.ids(consulta, **filtros)[0], esperado)

    def test_filtra_por_estado_municipio_y_nivel(self):
        for id_ in self.ids(estado="México", limite=50):
            self.assertRegex(id_, "^(ent-15|mun-15)")
        locales = [i for i in self.ids("Juárez", estado="Chihuahua",
                                       municipio="Juárez", limite=50)
                   if i.startswith("mun-")]
        self.assertEqual(locales, ["mun-08037"])
        for x in self.a.buscar_responsable(nivel="federal")["responsables"]:
            self.assertEqual(x["nivel"], "federal")

    def test_un_problema_local_sin_lugar_pide_el_lugar(self):
        r = self.a.buscar_responsable("hay un bache")
        self.assertFalse([x for x in r["responsables"]
                          if x["nivel"] == "municipal"])
        self.assertIn("municipio", " ".join(r["avisos"]))


class TestRutaDeLaBase(unittest.TestCase):
    def ruta(self, raiz, **entorno):
        base = {"HOME": "/casa", **entorno}
        with mock.patch.dict(os.environ, base, clear=True), \
                mock.patch.object(store, "RAIZ", raiz), \
                mock.patch.object(sys, "platform", "linux"):
            return store.ruta_db_por_defecto()

    def test_variable_de_entorno(self):
        self.assertEqual(self.ruta("/x", MCP_CIUDADANO_DB="~/c.sqlite3"),
                         "/casa/c.sqlite3")
        self.assertEqual(self.ruta("/x", MCP_CIUDADANO_DB=":memory:"),
                         ":memory:")

    def test_en_el_repositorio_o_instalado(self):
        with tempfile.TemporaryDirectory() as raiz:
            instalado = "/casa/.local/share/mcp-ciudadano-mexico/casos.sqlite3"
            en_raiz = os.path.join(raiz, "data", "casos.sqlite3")
            self.assertEqual(self.ruta(raiz), instalado)
            self.assertEqual(
                self.ruta(raiz, XDG_DATA_HOME="/datos"),
                "/datos/mcp-ciudadano-mexico/casos.sqlite3")
            # Una base de una versión anterior no se abandona.
            os.makedirs(os.path.dirname(en_raiz))
            open(en_raiz, "w").close()
            self.assertEqual(self.ruta(raiz), en_raiz)
            os.remove(en_raiz)
            open(os.path.join(raiz, "pyproject.toml"), "w").close()
            self.assertEqual(self.ruta(raiz), en_raiz)

    @unittest.skipIf(os.name == "nt", "permisos de Unix")
    def test_la_carpeta_nueva_es_privada(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = os.path.join(tmp, "nueva")
            Almacen(os.path.join(carpeta, "c.sqlite3")).conn.close()
            self.assertEqual(os.stat(carpeta).st_mode & 0o777, 0o700)


if __name__ == "__main__":
    unittest.main()
