# Presión social ética y objetiva

La mejor presión no es gritar más fuerte ni atacar un partido. Es hacer
imposible ignorar un problema bien probado, con responsable claro,
solución posible, folio, plazo y tablero público.

**Fórmula:** evidencia verificable + responsable por competencia +
propuesta de solución + canal institucional + folio y plazo + tablero
público + escalamiento legal + reconocimiento cuando resuelven.

**Frase de diseño:** no buscamos culpables para linchar; buscamos
responsables para resolver, con evidencia, plazo y memoria pública.

## Cómo quedó en el MCP

La herramienta `presion_social_etica` devuelve, en una sola llamada:

- `diseno`: fórmula, principios, estados, escalamiento, salvaguardas y
  métricas de bienestar.
- `tablero`: creados, borradores, enviados, con folio, respondidos,
  respondidos en plazo, resueltos y vencidos sin respuesta, con tasas y
  días medianos de respuesta. Solo agregados; sin nombres ni datos
  personales. Con `para_publicar=true` agrupa los conteos pequeños.
- `reconocimiento`: instituciones que responden en plazo o resuelven,
  con la misma regla para todas. No hay ranking de peores personas.
- `sin_respuesta_en_plazo`: instituciones con casos vencidos, para
  escalar citando el folio, no para atacar a una persona.
- `revision_texto` (si se pasa `texto_a_revisar`): salvaguardas contra
  campaña o propaganda, insultos, amenazas, teléfonos personales y
  envíos masivos.

En el servidor público, que no guarda casos, devuelve el diseño y dice
que no hay datos: nunca inventa ceros ni una cuenta nacional.

## Estados que nunca se mezclan

Registro, folio, respuesta sustantiva y resolución son estados
distintos. Un acuse de registro o automático **no** es folio ni
respuesta. Una resolución de la autoridad cuenta como respuesta y se
cuenta aparte de resuelto, porque también puede negar lo pedido.
Resuelto es lo que la persona confirmó.

## Escalamiento

Solo por plazo vencido y silencio documentado, nunca por enojo, y
siempre citando el mismo folio y el mismo expediente:

1. Recordatorio amable citando folio y plazo.
2. Jefe inmediato o coadyuvante.
3. Contraloría u órgano de control interno por no respuesta.
4. Transparencia: solicitud separada por custodio y tema, pidiendo los
   registros tal como obran.
5. Denuncia por incumplimiento de obligaciones de transparencia, solo
   si la verificación en vivo del mismo día lo prueba.
6. Representantes para gestión y control político; no ejecutan
   directamente.
7. Recurso de revisión, queja competente o denuncia formal, con
   evidencia y asesoría cuando aplique.

## Salvaguardas

- **Anti-partidismo:** prohibido usar el MCP para campaña, propaganda,
  ataques a candidatos o selección sesgada de casos.
- **Anti-acoso:** un caso, un expediente, recordatorios por plazo. Se
  mide a la oficina y al rol, no se persigue a la persona.
- **Anti-desinformación:** fuente, fecha y método en cada afirmación;
  lo estimado se etiqueta estimado y lo no verificado,
  `pendiente_verificacion`.
- **Corrección pública:** si una verificación cambia el reclamo, se
  corrige con la misma visibilidad: qué cambió, qué sigue cierto y qué
  se decide.
- **Derecho de réplica:** la institución puede aportar folio, fecha y
  evidencia de resolución; el tablero se actualiza y el reconocimiento
  se publica.
- **Comunidad:** adherirse a un caso existente en vez de mandar correos
  iguales; calificar ideas o resultados solo con aprobación de la
  persona y texto exacto.

## Métricas de bienestar, no de ruido

Porcentaje con folio, porcentaje de respuesta sustantiva en plazo,
tiempo mediano a folio, respuesta y resolución, problemas recurrentes
por colonia agregada, obra recibida con acta y garantía, mantenimiento
a 90 y 180 días, fracciones de transparencia completas (no solo
actualizadas con campos vacíos) y confianza ciudadana.

La presión nace de la comparación justa: no «este partido es malo»,
sino «esta dependencia tarda 40 días y aquella 6, con la misma regla».
