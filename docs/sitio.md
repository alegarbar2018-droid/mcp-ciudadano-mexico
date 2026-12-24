# Sitio: Mapa completo de México

Sitio estático open source en `site/index.html`, conectado en vivo al MCP
ciudadano público. Es la versión en repo del Space de Muse
`mapa-completo-de-mexico` (fullstack, no exportable a un solo HTML): misma
idea y datos, reconstruida como página estática sin secretos ni datos
personales.

- Producción: https://mcp-ciudadano-mexico.vercel.app/ (sitio) y
  https://mcp-ciudadano-mexico.vercel.app/mcp (MCP Streamable HTTP).
- Sin build: HTML/CSS/JS en un archivo. En GitHub Pages u otro hosting
  estático, el JS cae al MCP público de Vercel.
- Herramientas MCP que consume: `identificar_competencia` (responsable
  óptimo, 3 poderes, instancias según problema, transparencia, ruta de
  presión institucional), `cobertura_catalogo` (conteos honestos por nivel)
  y `estadisticas_publicas` (cuenta pública; acuse automático no cuenta).
- Búsqueda por problema + estado/municipio/alcaldía/colonia/CP y ubicación
  del navegador solo con permiso; público agregado por colonia/municipio,
  nunca domicilio exacto sin consentimiento.
- Organigrama horizontal: Ejecutivo, Legislativo,
  Judicial e instancias (PROFECO, CONDUSEF, CNDH, INE, transparencia…) en
  filas que bajan un nivel, con titular/correo institucional verificado o
  `pendiente_verificacion`. Nada inventado ni personal.
- Jev/OpenRouter clasifica cuando está activado en el servidor; el catálogo
  verificado pone persona, rol y contacto. Sin llave: fallback palabras clave.
- Prados de Aragón (Nezahualcóyotl) es el piloto GIS replicable por fases;
  el sitio no afirma ese detalle para todo el país.
- Tono ciudadano firme y profesional, sin insultos: hechos, petición
  concreta, folio/plazo, respuesta o solución esperada y escalamiento
  institucional. El sitio/MCP no envía mensajes a autoridades.

- Quién representa al lugar y qué puede hacer cada cargo, con la sección
  electoral como dato opcional. Las señales de peligro van antes que todo.

Límites: cobertura de titulares/correos por fases (ver
`docs/catalogo-nacional.md`), sin padrón legislativo completo por distrito
todavía, sin casos persistentes en el remoto público y sin calificaciones
comunitarias implementadas aún (diseño en `docs/guia-ciudadana.md`).
