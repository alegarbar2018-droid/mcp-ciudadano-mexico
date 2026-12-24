# Sitio: ¿A quién le toca?

Sitio estático open source en `site/index.html`, conectado en vivo al MCP
ciudadano público. Es la versión en repo del Space de Muse
`mapa-completo-de-mexico` (fullstack, no exportable a un solo HTML): misma
idea y datos, reconstruida como página estática sin secretos ni datos
personales.

- Producción: https://mcp-ciudadano-mexico.vercel.app/ (sitio) y
  https://mcp-ciudadano-mexico.vercel.app/mcp (MCP Streamable HTTP).
- Sin build: HTML/CSS/JS en un archivo. En GitHub Pages u otro hosting
  estático, el JS usa el MCP público de Vercel: solo cambia a él si `/mcp`
  contesta 404, 405, 501 o algo que no es JSON. Ante otra falla no reenvía
  el texto de la persona a otro servidor.
- «¿Alguien corre peligro? Llama al 911» va fijo en el HTML, antes de todo.
  Se ve aunque falle la red o no haya JavaScript.
- **La carta** (`crear_borrador`). Antes pregunta si el asunto es delicado. Si
  la persona no quiere contarlo, el tema y el destinatario se buscan de nuevo
  solo con lo que quiere pedir, para que la carta no lo delate. No se le pide
  el nombre: lo escribe en la carta y no sale del navegador. Un correo por
  confirmar no se usa hasta que la persona marca que abrió su página oficial.
  La página no envía nada: abre el correo de la persona con el texto puesto.
- **Buscar quién atiende** (`solicitar_directorio`). Sale un botón junto a la
  autoridad o la diputación local si no consta su nombre o su correo. Primero
  da páginas oficiales y búsquedas listas; si la persona no lo encuentra,
  escribe la solicitud de transparencia. Solo
  viaja el id de esa oficina, nada de lo que contó la persona. Si hay una carta
  abierta, pregunta antes de reemplazarla.
- **Reclamar** (`reclamar_transparencia`). Formulario aparte, con la tabla de
  quién revisa y el orden que conviene. La institución de la última búsqueda se
  agrega a la lista. Solo viaja lo que se llena ahí, no el problema contado
  arriba.
- Herramientas MCP que consume: `identificar_competencia` (responsable
  óptimo, 3 poderes, instancias según problema, transparencia, ruta de
  presión institucional), `cobertura_catalogo` (conteos honestos por nivel)
  y `estadisticas_publicas` (cuenta pública; acuse automático no cuenta).
- Búsqueda por problema + estado/municipio/alcaldía/colonia/CP. No pide la
  ubicación del navegador: el servidor no convierte coordenadas en municipio.
- Si el tema no es seguro (`confianza_tema` distinta de `alta`), ofrece las
  `alternativas` como botones que repiten la búsqueda con el parámetro
  `tema`; el texto de la persona va igual. En una emergencia no se ofrecen.
- Diseño: la carta es una hoja con una copia de color por cada persona que la
  recibe, y la lista «Con copia a» usa los mismos colores. La letra (Archivo,
  licencia SIL OFL 1.1) va dentro del archivo para no llamar a otro servidor.
- El naranja se reserva para lo que falta confirmar. Quién dirige cada poder
  (Ejecutivo, Legislativo, Judicial e instancias) va plegado, debajo de quién
  representa al lugar. Nada inventado ni personal.
- Accesibilidad: cada error sale junto a su campo y lleva ahí el foco; al
  terminar, el foco pasa al resultado. Al cambiar la página, revisa contraste,
  teclado y que quepa a 320 px.
- La orientación usa reglas por palabras clave y el catálogo verificado. El
  sitio no envía el texto a ninguna IA: Jev solo actúa en `catalogo_jev`, que
  el sitio no llama (ver [jev-openrouter.md](jev-openrouter.md)).
- Prados de Aragón (Nezahualcóyotl) es la primera colonia con mapa
  (`/prados`, ver [prados-piloto-gis.md](prados-piloto-gis.md)), replicable por fases;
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
