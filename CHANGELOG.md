# Historial de cambios

Las cifras de cada versión son las de ese momento. Las actuales se consultan
con `cobertura_catalogo`.

## 0.6.0 — sin publicar

- Presión social ética y objetiva (`presion_social_etica`): diseño ejecutable con fórmula evidencia + responsable + solución + folio y plazo + tablero público enviado/respondido/resuelto/vencido, reconocimiento a quien responde o resuelve, escalamiento legal solo con plazo vencido y silencio documentado, corrección pública y salvaguardas anti-partidismo, anti-acoso y anti-desinformación. Registro, folio, respuesta y resolución son estados distintos: un acuse no es respuesta. El sitio muestra el tablero. Ver `docs/presion-social-etica.md`. Incluye ruta internacional por competencia con canales oficiales verificados (CIDH/OEA, OACNUDH/ONU, OCDE PNC México, Banco Mundial, BID MICI, ONU-Habitat, OPS/OMS, UNESCO y OIT), siempre con folio y vía nacional primero y con el límite de cada mandato.

- Aprendizaje 2026-12-25: verificar publicación en PNT/portal estatal en
  navegador humano antes de denunciar (una lectura de texto vieja no
  prueba incumplimiento); fracción actualizada con campos en blanco no
  cumple; denuncia con nombre opcional/seudónimo, correo de
  notificaciones, vía PNT si el sistema estatal está caído, y acuse de
  registro que no es folio ni respuesta. Parque: evidencia en un solo
  PDF y senadurías que gestionan, no ejecutan.

- Aprendizaje ejecutable de casos reales: `crear_borrador` y
  `reclamar_transparencia` devuelven `deber_ser`. Parque/espacio público con
  fotos, mapa marcado, ficha del predio y propuesta a consideración (la
  autoridad decide); transparencia tal como obre, dividida si es grande para
  evitar consulta directa; SAIMEX sin cuenta con registro seguro, aviso de
  privacidad y sin prometer anonimato; Para/CC/escalamiento, folio, plazos,
  recurso y cuenta pública donde el acuse no cuenta como respuesta.

- Encabezado de correo explícito para que nadie tenga que corregirlo:
  `identificar_competencia` devuelve `para`, `copias_cc` y `escalamiento`
  en la ruta institucional, y `crear_borrador` repite `copias_cc` y
  `encabezado_correo` (Para/CC/asunto) junto a `linea_para`/`linea_cc`.
  Solo correos institucionales verificados; sin verificar,
  `pendiente_verificacion`. El escalamiento se usa citando el mismo
  folio si no hay respuesta sustantiva.

### Para la persona que lo usa

- Nezahualcóyotl: el problema va a la oficina que dice su reglamento, con el
  artículo. Mercados, tianguis y licencias de negocio a Fomento Económico;
  puestos en la banqueta y coches abandonados a Movilidad; semáforos y multas a
  la Comisaría; animales a Medio Ambiente; panteón a la Secretaría del
  Ayuntamiento, y rayas de los cruces a Servicios Públicos. Antes varios iban a
  otra oficina. Los demás municipios no cambian: para sumar uno se
  agrega su reglamento en `reparto_local.json`.
- Al denunciar corrupción explica qué sigue: puede ser anónima, qué datos
  ayudan y los 5 días hábiles para inconformarse si dicen que la falta no es
  grave.
- En Nezahualcóyotl explica cómo hablar en persona ante el cabildo: hasta diez
  minutos, con qué requisitos y dónde inscribirse.
- En Nezahualcóyotl dice cómo formar un comité que vigile una obra o un programa:
  quiénes, con qué papeles y qué pueden pedir.
- En Nezahualcóyotl avisa si en esa calle ya hubo una obra en 2025, para
  preguntar si sigue en garantía. Son las 28 obras que el ayuntamiento ubica por
  calle o colonia; si no es seguro que sea la misma, no dice nada.
- También enseña el formato de la Contraloría para reportar una obra mal hecha
  o un apoyo que no llegó.
- «¿Quién es mi regidor?» ya no se toma por un problema: da el cabildo, las
  diputaciones, las senadurías y quién encabeza el gobierno.
- Lo que se pide en el DIF va al DIF; un riesgo para una niña o un niño sigue
  yendo a la procuraduría de protección.
- Entiende más palabras de la calle: «bachesote», «hoyote», «no ay agua»,
  «Mexibús». En Nezahualcóyotl, una calle cerrada con pluma o reja va a
  Movilidad, y una mordida de una patrulla ya no se trata como extorsión.
- El índice del sitio de Nezahualcóyotl suma nueve documentos, como la
  «Protesta Ciudadana» para cuando niegan un trámite, y dice qué no abrió.
- En un asunto delicado, `deber_ser` ya no habla de poner copias.
- En Nezahualcóyotl, las cartas de agua, drenaje, alumbrado y basura pueden
  citar el artículo 215 del bando.
- Herramienta nueva `solicitar_directorio`: si no consta quién atiende o su
  correo, primero dice cómo investigarlo (qué área, dónde y qué cuenta como
  prueba). Si no queda claro, redacta la solicitud de transparencia para
  pedirlo, con la ley que hace público ese directorio. Los
  resultados y las cartas avisan cuándo conviene, salvo en una emergencia o un
  asunto delicado. En la página es un botón.
- Herramienta nueva `reclamar_transparencia`, también en la página: escribe la
  denuncia si una institución no publica lo que debe, o el recurso de revisión
  si no contestó, negó la información o la dio incompleta. Dice quién lo
  revisa, dónde se presenta, hasta cuándo y qué sigue.
- Estado de México: avisa que el INFOEM ya no existe, que las solicitudes siguen
  por SAIMEX y que puede haber plazos suspendidos.
- Al reclamar, las comisiones estatales de derechos humanos ya no se mandan a la
  contraloría del gobierno: tienen su propio órgano de control. En fiscalías y
  defensorías se dice que depende del estado.
- El recurso de revisión se puede entregar en la misma oficina que no contestó;
  antes solo se decía que faltaba saber ante quién.
- Las instrucciones sirven para Muse, Claude o cualquier asistente: le dicen que
  recorra él los sitios oficiales, qué hacer si no puede abrir páginas y que
  nunca presente nada por la persona. La página explica cómo conectarlo.
- Si se trata de una obra o un programa social, explica cómo vigilarlo entre
  vecinos (contraloría social), con su ley y sus límites.
- Usa documentos que casi nadie consulta: si el ayuntamiento publicó un
  compromiso o la obligación de tener algo en su página, lo ofrece junto a la
  carta con cita y enlace. Empieza con tres de Nezahualcóyotl.
- Herramienta nueva `investigar_sitio_oficial`: para revisar a fondo el sitio
  de un municipio, alcaldía, estado, congreso o dependencia. Da las secciones
  que hay que abrir, qué anotar y lo que ya se encontró. Empieza con
  Nezahualcóyotl.
- Nezahualcóyotl: el directorio se cotejó con su página oficial. Se agregaron
  doce áreas y los correos de la presidencia, de ODAPAS y de la Secretaría del
  Ayuntamiento.
- Cabildo de Nezahualcóyotl: sus dos sindicaturas y doce regidurías con correo
  oficial. Se ofrecen aparte de las copias, todas o ninguna y sin decir su
  partido. No aparecen en delitos ni asuntos delicados.
- Skill `ciudadano-mexico` (`.claude/skills/`): el camino completo, de entender
  el problema a investigar el sitio oficial, redactar y saber a quién copiar.
- `scripts/recorrer_sitio.py` recorre un sitio oficial, despacio y sin evadir
  bloqueos, y guarda la lista de sus páginas y documentos.
- Al investigar un cargo, pide abrir los PDF oficiales: organigrama, gaceta,
  reglamento y programa de obra.
- Periódico oficial de las 32 entidades, según la Cámara de Diputados y
  comparado con legismex.
- Escritos: ya no hace falta saber redactar ni conocer leyes. El escrito se
  arma con lo que contó la persona, pide lo que toca en ese tema, cita una o
  dos normas explicadas en una frase y omite lo que no se sabe, en lugar de
  dejar muchos corchetes.
- El escrito se lee como carta y no como formulario: el pedido va en la primera
  frase, los hechos en prosa y, al final, se agradecen folio, fecha estimada y
  respuesta con su base legal. Solo se numera si hay varias cosas que pedir.
- Campos nuevos: `asunto` (lo redacta el asistente con los hechos) y
  `ofrece_fotos`. Ya no se ofrecen fotos si la persona no dijo que las tiene.
- Campo nuevo `beneficio`: qué mejoraría en ese caso, redactado por el
  asistente. No se copia si trae cifras que la persona no contó.
- Campo nuevo `delicado`, que marca el asistente si alguien daña a otra persona
  o hay miedo a represalias. Con esa marca, ningún escrito del caso lleva
  copias. Es obligatorio en `crear_borrador` y `crear_caso`: no se redacta sin
  decidirlo, porque ninguna lista de palabras reconoce todos los rodeos.
- En un asunto delicado no hay escrito hasta preguntar a la persona si quiere
  contarlo a la autoridad o solo pedir el trámite (`quiere_denunciar`). Si es
  solo el trámite, lo delicado no va en la carta ni se guarda en el caso.
- En un asunto delicado, avisa si el texto deja saber quién dio la información
  («según mi cuñado, que trabaja ahí») y pide quitarlo antes de enviar.
- Las 29 citas de leyes se cotejaron con el PDF oficial de la Cámara de
  Diputados; `scripts/cotejar_leyes.py` lo repite y avisa si una ley cambió.
- Transparencia federal: una prórroga dura hasta 10 días hábiles más (artículo
  134). Si la autoridad avisa más, se dice que se pasa del máximo.
- Mapa de Prados de Aragón: se toca una calle y la carta sale con el lugar ya
  puesto. Tiene lista de calles para quien no usa el mapa y se enlaza desde la
  página principal; antes ninguna página llevaba a él.
- La página se rediseñó: el formulario va primero, la carta se ve como hoja
  con sus copias y la autoridad responsable es lo más grande del resultado.
  Los errores salen junto a su campo. Sin fallas en la revisión automática de
  accesibilidad (axe, WCAG 2.1 AA) a 1280, 390 y 320 px.
- La página ya hace la carta: pregunta primero si el asunto es delicado, deja
  elegir a la autoridad o a quien te representa, y la carta se puede editar,
  copiar, imprimir o abrir en el correo. El nombre no sale del navegador. Si la
  persona no quiere contar lo delicado, eso no aparece en la carta ni en el
  destinatario.
- Página en palabras comunes, con instrucciones para usarlo con Claude.
- Un correo comprobado hace más de un año vuelve a salir por confirmar, y al
  terminar el periodo de una legislatura dejan de darse sus nombres.
- Formularios para corregir un dato o avisar de una orientación equivocada.
- Correos por confirmar de 332 diputaciones federales y 20 municipios de los
  más poblados. Se vieron en el buscador, en páginas oficiales que no se
  pudieron abrir. El escrito los muestra aparte, con su enlace, y pide
  comprobarlos antes de usarlos.
- Mapa piloto de Prados de Aragón en `/prados`; su ejemplo usa los campos
  actuales.
- `preparar_seguimiento` recuerda el peligro del caso, acepta `peligro` y
  `delicado`, da primero la emergencia y revisa `que_falta` como todo lo demás.
- Si la mandaron a otra oficina, prepara el primer escrito para esa. Si se venció
  el plazo que le informaron, lo dice con su fecha.
- Una propuesta abre con la idea; dos pedidos cortos van en una sola frase, y el
  lugar no se repite.
- Una queja contra personal de una oficina va a quien la revisa, no a esa misma
  oficina. Golpes y venta de droga se separan del servicio que falla.
- Los datos que identifican a una niña o niño (nombre, edad, grado, grupo) no
  llegan a la carta. Se avisa de más datos personales: domicilio, salud,
  antecedentes y horarios.
- Una falla de salud para todos ya no se trata como asunto privado, y el
  internet propio sí.
- El primer escrito invita a resolver y dice qué mejoraría; si no contestan,
  el tono sube a recordatorio y luego a formal. Los asuntos delicados son
  sobrios y las solicitudes de información, neutras.
- Cada petición trae las líneas *Para* y *CC* con correos verificados, dice por
  qué se copia a cada quien y qué canal usar si no hay correo. Los asuntos
  personales o delicados salen sin copias, salvo que la persona las quiera.
- Además del texto: una versión corta de 500 caracteres, hasta tres preguntas
  sencillas, qué adjuntar y por qué se eligió ese tono.
- Un delito, un abuso o el miedo a represalias vuelven sobrio el escrito aunque
  el tema sea otro: sin copias, con la opción de no dar el nombre y diciendo
  que no es una denuncia. Si se señala a una autoridad, dice quién más puede
  recibirlo.
- Un insulto o una amenaza no se copia al escrito ni se llenan las líneas para
  enviarlo, y se dice por qué. De ofertas de votos y datos personales se avisa.
- Un posible abuso a una niña, niño o adolescente (que lo toquen, le manden
  mensajes, le pidan fotos o lo encierren) da primero la orientación urgente. El
  escrito va después y quita el nombre cuando lo reconoce.
- Que alguien se caiga frente a una casa ya no se toma por un derrumbe.
- Si no se indica la institución, propone una según el tema y el lugar, o
  pregunta lo que falta y muestra las opciones. El caso guardado y su
  seguimiento van a esa misma institución.
- El nombre del ayuntamiento ya no se repite en el de sus áreas.
- De cada destinatario se dice siempre la institución y el canal.
- Un cobro o un corte en una sola casa ya no se trata como una falla de la
  calle, y ante PROFECO o CONDUSEF se presenta una queja contra la empresa.
- A quien representa se le dice ante qué autoridad gestionar.
- Si lo negaron, pide que se revise y avisa que puede haber un recurso con
  plazo. Si no contestaron una solicitud de información, prepara los datos del
  recurso de revisión.
- Pedir datos propios o de un familiar se trata como acceso a datos personales.
- El seguimiento repite los hechos, el lugar y la petición.
- Una pregunta como «quiero saber cuánto gastaron» se convierte en documentos:
  contrato, monto, facturas, fechas y responsable.
- Casos: se pueden listar, exportar y eliminar; agregar el folio después;
  anular una respuesta mal registrada; confirmar si el problema se resolvió;
  redactar un seguimiento, y calificar la atención (solo en la base propia).
- Se puede anotar la fecha real del envío y de la respuesta.
- Tres conversaciones guiadas (prompts): `reportar_problema`,
  `pedir_informacion` y `dar_seguimiento`.
- El servidor da al asistente las reglas de la guía ciudadana: emergencia
  primero, permiso para la ubicación, nada se envía sin aprobar el texto
  exacto y ningún resultado prometido.
- El servidor público dice claramente que no guarda casos, en lugar de
  mostrar ceros como si fueran una cuenta nacional.
- Además de la autoridad responsable, dice quién representa al lugar y qué
  puede hacer cada cargo, y redacta la petición de apoyo. Incluye las 500
  diputaciones federales, las 128 senadurías y los distritos del INE: 300
  federales y 679 locales. De los locales faltan los nombres.
- Las señales de peligro (gas, incendio, violencia, crisis emocional y otras)
  se avisan antes que el trámite, también en borradores y casos. Los teléfonos
  de ayuda citan una página oficial.
- Sin municipio y estado claros ya no se nombra a una persona de otro lugar: se
  pide el dato que falta.
- Cada nombre y correo dice qué tan firme es su evidencia.
- Se reconocen muchas más formas de contar un peligro, incluido un derrumbe. Una
  negación clara («no huele a gas») ya no cambia el trámite, y toda respuesta
  sobre a quién acudir menciona el 911.
- El nombre de una calle o colonia ya no cambia a la autoridad, ni tampoco la
  institución donde trabaja o se atiende la persona.
- El asistente puede indicar el `tema` y el `peligro` que entendió (hasta tres
  peligros). Nunca borra una advertencia ya detectada: se dan todas, primero la
  que protege a quien ayuda. `emergencia.tambien` es una lista de tipos.
- Tipos nuevos de peligro: humo en un lugar cerrado, derrame químico y
  secuestro. Una desaparición se reporta ya, sin esperar 72 horas.
- En una emergencia no se pide aclarar el tema ni se ofrece un trámite dudoso.
- Agua: si no consta quién da el servicio, se empieza por el ayuntamiento con
  confianza baja y se pide ver el recibo. Querétaro, Tijuana y Playas de
  Rosarito nombran a su organismo.
- Un robo o una amenaza ya ocurridos van a la fiscalía; un desalojo sin orden
  de juez, a la defensoría.
- Trabajo: PROFEDET para empresas, IMSS, Pemex, INFONAVIT, Correos y CFE. Para
  gobiernos, la autoridad laboral queda por confirmar.
- Si el texto nombra otro municipio se conserva el indicado y se pide
  confirmarlo. Se reconocen 13 ciudades cuyo municipio se llama distinto.
- Un correo por confirmar ya no se sugiere si hay teléfono.
- Un daño de hace tiempo se trata como reparación, no como emergencia.
- Las fechas del recurso de revisión se calculan por respuesta y ante la duda se
  da la más temprana. Con una prórroga avisada se dan las dos posibles.
- Una solicitud estatal o municipal negada o sin respuesta menciona el recurso
  de revisión, sin inventar su plazo.
- Los escritos a un área municipal dicen de qué ayuntamiento es.
- La orientación y los borradores funcionan aunque la base de casos no abra.
- Una solicitud de información a una diputación va a su cámara o congreso.
- Dentro de una misma cuenta para publicar ya no se puede deducir un caso; al
  comparar dos versiones sí, y ahora se advierte. Se cuentan aparte los de fecha
  supuesta (`con_fecha_supuesta`) y los resueltos sin carta
  (`resueltos_sin_respuesta_escrita`).
- Sitio: el 911 está siempre a la vista, Enter busca, una respuesta tardía no
  borra la actual, se muestran los avisos de cada cargo y otras opciones si hay
  duda. Los contadores solo suman lo que tiene fuente oficial. Ya no pide la
  ubicación, porque no servía para encontrar a la autoridad.

### Datos

- `fundamentos.json`: 26 normas con cita, fuente, fecha, temas y nivel; el
  validador las revisa.
- `lista_trabajo_funcionarios.py --sin-correo` ordena por población los
  municipios sin un correo útil.
- `aplicar_verificacion.py` es más estricto: no acepta correos parciales,
  «Vacante» ni cargos como nombre, ni cambia un correo sin saber para qué sirve.
  Las fuentes de un año anterior y el mismo nombre escrito distinto van a
  revisión humana.
- Los congresos sin fecha de fin del encargo piden confirmar quién preside.
- Quedan por confirmar la ASF, la presidencia de cinco congresos y seis correos
  cuya fuente es vieja o no dice cuándo termina el encargo.

### Servidor

- Módulos nuevos: `escritos.py` (redacción), `textos_por_tema.py` (cómo se dice
  cada tema), `senales.py` (lo que pide más cuidado) y `destinatarios.py`
  (copias).
- La base de casos pasa a la versión 4: guarda lo contado por partes, a quién
  se copió, el asunto y si se ofrecieron fotos. La migración es automática y no cambia los casos anteriores.
- `tono` ya no es siempre «firme_y_respetuoso»: dice `cordial`,
  `recordatorio`, `formal`, `sobrio` o `neutral`.
- Ningún mensaje mal formado, tipo inesperado o error interno cierra el
  servidor: siempre hay una respuesta JSON-RPC.
- Los argumentos se revisan contra el esquema de cada herramienta, con
  mensajes en español. Los permisos y confirmaciones solo aceptan `true` o
  `false`, sin convertir texto.
- Entrada y salida en UTF-8 aunque la consola use otra codificación.
- Se negocia la versión del protocolo entre las que de verdad se atienden, y
  una herramienta desconocida es un error `-32602`.
- Títulos, anotaciones y una descripción por parámetro en cada herramienta.

### Servidor remoto

- `tools/list` solo muestra lo que el remoto puede hacer.
- No usa la llave de OpenRouter de quien lo publica, salvo que ponga además
  `MCP_JEV_REMOTO=1`.
- Mensajes de hasta 64 KB. Respuestas correctas a `HEAD`, `OPTIONS`,
  `DELETE` y a la apertura de un canal de eventos.

### Cambios que pueden afectar a integraciones

- Parámetros nuevos: `plazo_en_dias_habiles` en `registrar_respuesta` y
  `corregir` en `registrar_envio` y `registrar_folio`.
- El seguimiento agrega `duda_plazo` y `fecha_limite_mas_tardia`, y
  `limite_recurso` agrega `contada_desde` y `todas_las_fechas`.
- `identificar_competencia` devuelve un resumen. Campos como
  `responsable_directo_optimo`, `canal_contacto` y
  `ruta_presion_institucional` solo vienen con `detalle="completo"`; usa
  `responsable` en su lugar.
- `estadisticas_publicas` en el remoto devuelve `datos_disponibles: false` y
  `totales: null`, con una explicación.
- Un caso solo pasa a `resuelto` cuando la persona lo confirma; antes bastaba
  una resolución de la autoridad.
- Un parámetro que no existe se rechaza con la lista de los válidos.

## 0.5.0 — 2026-12-24

- Tres poderes por lugar, instancias según el problema (PROFECO, CONDUSEF,
  CNDH, INE, transparencia) y ruta del recurso de revisión.
- Ubicación confirmada con permiso y borradores con tono firme y respetuoso.
- Temas nuevos: consumo, servicios financieros, elecciones y justicia.
- Catálogo: de 2,753 a 2,766 nodos, de 86 a 224 con titular y de 1 a 79 con
  correo institucional. Personas: de 98 a 240.
- Sitio «Mapa completo de México» en `site/`.
- Flujo para verificar funcionarios por estado
  (`docs/verificacion-por-estado.md`).

## 0.4.0

- Catálogo para Jev por OpenRouter (`catalogo_jev`), con respaldo por
  palabras clave cuando no hay llave, hay error o la confianza es baja.

## 0.3.0

- Catálogo nacional por fases: federal, 32 entidades, 2,478 municipios y
  alcaldías del INEGI y 97 colonias piloto de Nezahualcóyotl.
- `cobertura_catalogo` y ruta de seguimiento institucional.

## 0.2.0

- Reconocimiento del problema por palabras clave y sinónimos de México.
- 98 titulares cargados desde el mapa del proyecto.

## 0.1.0

- Primera versión: buscar responsables, borradores, casos con folio y cuenta
  pública en SQLite local.
