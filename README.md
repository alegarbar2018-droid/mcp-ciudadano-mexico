# MCP Ciudadano de México

Ayuda a cualquier persona en México a saber **qué autoridad debe atender un
problema**, a **escribirle** con claridad y respeto, y a **darle seguimiento**
hasta tener respuesta. Se usa desde Claude u otro asistente compatible con
[MCP](https://modelcontextprotocol.io).

> **¿Hay alguien en peligro? Llama al 911.** Esta herramienta es para
> trámites y no sustituye a los servicios de emergencia.

- **No envía nada.** Prepara el texto; tú lo revisas y lo mandas por el canal
  oficial.
- **No inventa datos.** Si un nombre, correo o teléfono no consta en una
  fuente, dice `pendiente_verificacion`.
- **Es imparcial.** Aplica las mismas reglas a todas las instituciones,
  gobiernos y partidos.
- **No es asesoría legal** ni una página del gobierno.

**¿Solo quieres hacer tu carta?** Abre
[la página](https://mcp-ciudadano-mexico.vercel.app/), di qué pasa y dónde, y
sale lista para copiar, imprimir o abrir en tu correo. No hay que instalar nada
ni registrarse.

## Empezar

Hay dos formas de conectarlo. El servidor público sirve para encontrar a la
autoridad y redactar. La versión local agrega el registro de tus casos, que se
guardan solo en tu computadora.

### Servidor público: sin instalar

Agrega esta dirección como conector o servidor MCP remoto (HTTP), sin
autenticación:

```text
https://mcp-ciudadano-mexico.vercel.app/mcp
```

En Muse u otro asistente, busca dónde agregar un conector o servidor MCP.

En Claude: **Personalizar → Conectores → Agregar conector personalizado**
(*Customize → Connectors → Add custom connector*), y pega la dirección. Los
nombres del menú pueden cambiar; está en la
[ayuda de Claude](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp).

En Claude Code:

```bash
claude mcp add --transport http ciudadano-mexico https://mcp-ciudadano-mexico.vercel.app/mcp
```

### Versión local: para llevar tus casos

Necesitas Python 3.10 o superior. No usa otras dependencias.

```bash
git clone https://github.com/alegarbar2018-droid/mcp-ciudadano-mexico
cd mcp-ciudadano-mexico
python3 -m venv .venv
.venv/bin/pip install -e .
```

Después agrega esto a la configuración de tu cliente MCP, con tus rutas
completas:

```json
{
  "mcpServers": {
    "ciudadano-mexico": {
      "command": "/ruta/a/mcp-ciudadano-mexico/.venv/bin/mcp-ciudadano-mexico",
      "env": {
        "MCP_CIUDADANO_DB": "/ruta/a/mis-casos.sqlite3"
      }
    }
  }
}
```

En Windows el programa queda en
`.venv\Scripts\mcp-ciudadano-mexico.exe`.

`MCP_CIUDADANO_DB` es el archivo donde se guardan tus casos. Si la quitas, con
esta instalación se guardan en `data/casos.sqlite3`, dentro de la carpeta que
clonaste: respáldalo antes de borrar o limpiar esa carpeta (`git clean -x`
también lo borra). Si instalaste el paquete sin clonar, se usa la carpeta de
datos de tu usuario. No compartas ese archivo: puede tener datos personales.

## Un ejemplo

Escríbele a tu asistente como hablas:

> Hay un bache enorme en mi calle, en la colonia Americana, Guadalajara,
> Jalisco.

1. **A quién le toca.** `identificar_competencia` responde qué autoridad es
   la responsable, por qué, con qué confianza, por qué canal acudir y qué
   datos faltan o están sin verificar.
   También dice **quién representa a ese lugar** (cabildo, diputaciones y
   senadurías) y qué puede hacer por ti según su cargo: gestionar, supervisar,
   exhortar, presupuestar o legislar. No ejecuta obras; por eso conviene llevarle el folio del reporte.
2. **El texto.** No necesitas saber redactar ni conocer leyes: cuéntalo como
   puedas, también por voz. `crear_borrador` arma el escrito con lo que
   contaste, en párrafos cortos: qué pides, qué pasa, qué mejoraría y la ley
   que lo respalda. El primero es cordial; si no contestan, el tono
   sube. También trae una versión corta para formularios o para decirla por
   teléfono, y puede ir a quien te representa. Lo corriges hasta que digas que
   está bien.
3. **A quién va.** Te da las líneas *Para* y *CC* listas para pegar: la
   autoridad responsable y copia a quienes pueden ayudar, como las senadurías
   de tu estado. Solo usa correos verificados. Quien recibe copia ve tu nombre
   y todo el texto: tú decides. En los asuntos delicados te pregunta antes si
   quieres contarlos; salen sin copias, y si señalas a una autoridad te dice
   quién más puede recibir tu escrito.
4. **El envío lo haces tú**, por el canal oficial. Anota el folio.
5. **El caso** (versión local). Cuando confirmas que ya lo enviaste,
   `crear_caso` y `registrar_envio` lo guardan con fecha y folio.
6. **El seguimiento.** Días después dices «¿cómo va mi reporte del bache?».
   `consultar_caso` te dice qué sigue y `preparar_seguimiento` redacta el
   recordatorio con tu folio. Un acuse de recibo no cuenta como respuesta.

El campo `deber_ser` ya trae el proceso aprendido: en un parque, fotos, mapa
marcado, ficha del predio y propuesta a consideración de la autoridad; en
transparencia, pedir la información tal como obre, dividir solicitudes
grandes, anticipar registro en portales como SAIMEX sin pedir contraseña en
chat, y escalar con folio si no hay respuesta sustantiva.

Si tu cliente muestra *prompts*, también puedes empezar con
`reportar_problema`, `pedir_informacion` o `dar_seguimiento` (este último,
solo en la versión local).

La misma consulta, como la envía un programa:

```json
{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
 "params": {"name": "identificar_competencia",
            "arguments": {"descripcion": "Hay un bache enorme en mi calle",
                          "estado": "Jalisco", "municipio": "Guadalajara",
                          "colonia": "Americana"}}}
```

## Herramientas

| Herramienta | Para qué | Público | Local |
|---|---|:-:|:-:|
| `identificar_competencia` | Saber qué autoridad atiende un problema y qué sigue | sí | sí |
| `buscar_responsable` | Buscar instituciones, cargos y titulares | sí | sí |
| `cobertura_catalogo` | Ver qué tan completo está el catálogo | sí | sí |
| `crear_borrador` | Redactar una petición, reporte, propuesta o solicitud, y saber a quién mandarla y copiarla | sí | sí |
| `solicitar_directorio` | Averiguar quién atiende y su correo: primero, cómo investigarlo; si no aparece, la solicitud de transparencia | sí | sí |
| `investigar_sitio_oficial` | Revisar a fondo el sitio oficial: qué secciones abrir, qué anotar y lo que ya se encontró | sí | sí |
| `reclamar_transparencia` | Escrito para reclamar que no publican, no contestan o niegan información: quién lo revisa, dónde, hasta cuándo y qué sigue | sí | sí |
| `catalogo_jev` | Clasificar un problema; para integradores | sí | sí |
| `estadisticas_publicas` | Contar casos enviados, respondidos, resueltos y vencidos | solo avisa que no hay casos | sí |
| `crear_caso` | Guardar un caso y recibir su escrito | no | sí |
| `registrar_envio` | Anotar que ya lo enviaste, o corregir ese registro | no | sí |
| `registrar_folio` | Agregar el folio si te lo dieron después, o corregirlo | no | sí |
| `registrar_respuesta` | Anotar lo que contestó la autoridad | no | sí |
| `anular_respuesta` | Corregir una respuesta mal registrada | no | sí |
| `confirmar_resultado` | Decir si el problema se resolvió | no | sí |
| `consultar_caso` | Ver un caso con su historial | no | sí |
| `listar_casos` | Encontrar tus casos o exportarlos | no | sí |
| `preparar_seguimiento` | Redactar un recordatorio, con el tono que toca | no | sí |
| `calificar_caso` | Calificar la atención, si tú quieres | no | sí |
| `eliminar_caso` | Borrar un caso para siempre | no | sí |

## Skill

[`ciudadano-mexico`](.claude/skills/ciudadano-mexico/SKILL.md) enseña a un
asistente a usar todo junto: entender el problema, investigar a fondo el sitio
oficial, redactar y decir a quién copiar. Sirve para cualquier asistente:

- **Muse y otros:** conecta el servidor público y, si tu asistente abre páginas
  o acepta instrucciones propias, dale
  [esta guía](https://raw.githubusercontent.com/alegarbar2018-droid/mcp-ciudadano-mexico/main/.claude/skills/ciudadano-mexico/SKILL.md).
  Sin ella también funciona: las herramientas le dicen qué hacer.
- **Claude Code** la reconoce al abrir este repositorio; en otro proyecto, copia
  esa carpeta en `~/.claude/skills/`.

## Lo que todavía no hace

- **No hay una cuenta pública nacional.** El servidor público no guarda casos
  y cada instalación local cuenta solo los suyos. Tampoco hay calificaciones
  compartidas entre personas.
- **El catálogo está incompleto.** La estructura abarca todo el país, pero la
  mayoría de los municipios aún no tiene titular ni correo verificado. Los
  cargos cambian: confirma en la fuente que acompaña a cada dato.
- **La orientación puede fallar.** Reconoce palabras y frases comunes; si la
  confianza es baja, agrega detalles o confirma con la institución.
- **Los plazos suelen ser referencias** para dar seguimiento. Solo se llama
  legal a un plazo que trae su fundamento; confírmalo antes de impugnar. Si
  hay dudas, se muestra la fecha más temprana. En transparencia federal, una
  prórroga justificada dura hasta 10 días hábiles más (artículo 134).
- **Casi ningún municipio tiene un correo útil todavía.** El escrito dice
  entonces por qué otro canal entregarlo; nunca se deduce un correo. Con
  `solicitar_directorio` tu asistente sabe dónde investigarlo y, si no aparece,
  te redacta la solicitud de transparencia. La presentas tú, y lo que se
  encuentre no llega solo al catálogo.
- **Un escrito no es una denuncia penal** ni detiene ningún plazo. Reconoce
  muchas formas de contar un delito, no todas: léelo antes de enviarlo.
- **Las leyes cambian.** Las citas se cotejaron con el texto oficial de la
  Cámara de Diputados el 24 de diciembre de 2026. Cada una trae su enlace:
  ábrelo si vas a apoyarte en ella.
- **Tus representantes, hasta donde consta.** Trae las 500 diputaciones
  federales y las 128 senadurías; 115 senadurías tienen correo oficial
  comprobado y 332 diputaciones federales, uno por confirmar: se vio en el
  buscador, en la página de la Cámara, pero no se pudo abrir. El escrito da el
  enlace para comprobarlo y no lo pone solo en «Para» ni en «CC». También trae los 679 distritos locales, pero
  sin nombres: faltan los de los congresos locales y casi todos los
  cabildos (ya está el de Nezahualcóyotl)
  ([cómo se arma](docs/padron-representantes.md)). Si tu municipio tiene varios
  distritos, hace falta la sección electoral: la colonia no basta. Puede haber
  suplencias recientes: confirma en la fuente.

## Estado de los datos

No ponemos conteos aquí porque cambian. Pide «¿qué tan completo está el
catálogo en mi estado?» o llama a `cobertura_catalogo` para ver cuántos
titulares y correos están verificados y cuántos faltan. Cada nombre y correo
dice además qué tan firme es su evidencia, con fuente y fecha.

- De dónde sale y cómo se arma: [docs/catalogo-nacional.md](docs/catalogo-nacional.md).
- Cómo verificar o completar funcionarios por estado:
  [docs/verificacion-por-estado.md](docs/verificacion-por-estado.md).
- Qué cambió en cada versión: [CHANGELOG.md](CHANGELOG.md).

## Privacidad

- El servidor público no guarda tus consultas, pero tu asistente y el
  proveedor de alojamiento tienen sus propias reglas. No escribas claves,
  números de identificación ni datos de otras personas.
- La versión local guarda los casos sin cifrar en tu computadora. Puedes
  exportarlos con `listar_casos` y borrarlos con `eliminar_caso`.
- `identificar_competencia` usa reglas escritas en el código: el servidor no
  manda tu texto a ninguna inteligencia artificial.
- La clasificación con inteligencia artificial de un tercero (Jev, por
  OpenRouter) solo existe en `catalogo_jev` y está apagada. Solo la activa quien
  opera el servidor, y entonces la descripción que se manda a esa herramienta
  sale a ese servicio: [docs/jev-openrouter.md](docs/jev-openrouter.md).

## Para quien desarrolla u opera un servidor

- **Transporte:** stdio, y Streamable HTTP sin sesión en `POST /mcp`.
  Mensajes de hasta 64 KB por HTTP.
- **Protocolo:** 2025-11-25, 2025-06-18, 2025-03-26 y 2024-11-05. La versión
  2026-07-28 **no** está implementada; un cliente que la use debe poder
  empezar con `initialize`.
- **Variables de entorno**, todas opcionales:

| Variable | Uso |
|---|---|
| `MCP_CIUDADANO_DB` | Archivo SQLite de los casos (solo local) |
| `OPENROUTER_API_KEY` y `MCP_JEV_ENABLED=1` | Clasificación en vivo en local, solo en `catalogo_jev` |
| `MCP_JEV_REMOTO=1` | Permite lo anterior también en el remoto. Cualquiera podría gastar tu saldo: pon antes un límite de uso |
| `MCP_ORIGENES_PERMITIDOS` | Lista de orígenes web separados por coma. Sin ella entra cualquiera; si la usas, incluye el de tu propio sitio |

- **Sitio:** `site/index.html`, estático; ver [docs/sitio.md](docs/sitio.md).
- **Colaborar:** [CONTRIBUTING.md](CONTRIBUTING.md). Las reglas del proyecto
  están en la [guía ciudadana](docs/guia-ciudadana.md).

## Otros proyectos

- [legismex](https://github.com/lehcimhdz/legismex) (Michel Cano, licencia MIT):
  se comparó su lista de fuentes con la de la Cámara de Diputados para reunir el
  periódico oficial de las 32 entidades. No se copió su código. No trae nombres
  ni correos de quienes atienden.
- [QuienEsQuien.wiki](https://github.com/ProjectPODER/quienesquien) (PODER): se
  revisó y no se usa. Su repositorio no declara licencia y solo trae datos de
  prueba de 2018.

Licencia Apache-2.0; ver [LICENSE](LICENSE).
