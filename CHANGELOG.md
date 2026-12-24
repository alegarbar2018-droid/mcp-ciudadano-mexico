# Historial de cambios

Las cifras de cada versión son las de ese momento. Las actuales se consultan
con `cobertura_catalogo`.

## 0.6.0 — sin publicar

### Para la persona que lo usa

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
  diputaciones federales, las 128 senadurías y los 300 distritos del INE.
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

- `aplicar_verificacion.py` es más estricto: no acepta correos parciales,
  «Vacante» ni cargos como nombre, ni cambia un correo sin saber para qué sirve.
  Las fuentes de un año anterior y el mismo nombre escrito distinto van a
  revisión humana.
- Los congresos sin fecha de fin del encargo piden confirmar quién preside.
- Quedan por confirmar la ASF, la presidencia de cinco congresos y seis correos
  cuya fuente es vieja o no dice cuándo termina el encargo.

### Servidor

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
