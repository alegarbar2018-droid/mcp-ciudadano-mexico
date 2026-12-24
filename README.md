# MCP Ciudadano de México

Servidor MCP open source para que, desde Muse u otro cliente MCP, una persona
ciudadana en México pueda:

- encontrar a la institución responsable según tema, rol, competencia y
  territorio (federal, estatal, municipal);
- preparar borradores para **arreglar** algo, **proponer** un proyecto,
  **reportar** o **sugerir**;
- registrar casos, envíos con folio y respuestas;
- consultar una **cuenta pública y transparente** de cuántos casos enviados
  han sido respondidos.

## Principios

- **Justo e imparcial:** las mismas definiciones y métricas para todas las
  instituciones, niveles de gobierno y partidos. No hay trato preferente.
- **Transparente:** cada caso guarda su historial de eventos; las
  estadísticas públicas son agregados reproducibles.
- **Open source:** licencia Apache-2.0 para este MCP/SDK (ver `LICENSE`).
- **Respuesta válida:** solo cuentan respuesta sustantiva, resolución,
  negativa fundada o canalización con datos. **Un acuse automático o un
  acuse con folio no cuenta como respuesta.**
- **Confirmación humana:** registrar un envío como enviado exige
  `confirmacion_humana=true`.
- **Privacidad:** las estadísticas públicas no incluyen datos personales.
- **Honestidad de datos:** el catálogo semilla no inventa titulares ni
  contactos personales; el contacto directo se marca
  `pendiente_verificacion` hasta constar en una fuente oficial.

> **El MVP no envía mensajes reales a autoridades.** Prepara borradores y
> registra el envío que la persona ciudadana hizo por el canal oficial,
> junto con su folio y seguimiento. No es asesoría legal.

## Requisitos e instalación

Python 3.10 o superior. Sin dependencias externas (solo biblioteca estándar).

```bash
cd mcp-ciudadano-mexico
python3 -m venv .venv
.venv/bin/pip install -e .
```

O sin instalar, usando `PYTHONPATH=src`.

## Uso desde un cliente MCP

Configura tu cliente MCP con un servidor stdio equivalente a:

```json
{
  "mcpServers": {
    "ciudadano-mexico": {
      "command": "/ruta/a/mcp-ciudadano-mexico/.venv/bin/mcp-ciudadano-mexico",
      "env": {
        "MCP_CIUDADANO_DB": "/ruta/a/mcp-ciudadano-mexico/data/casos.sqlite3"
      }
    }
  }
}
```

La base de datos es SQLite local. Si no defines `MCP_CIUDADANO_DB`, se usa
`data/casos.sqlite3` dentro del proyecto.

## Herramientas

| Herramienta | Para qué |
|---|---|
| `buscar_responsable` | Buscar instituciones por texto, tema, nivel o estado |
| `identificar_competencia` | Responsable óptimo, coadyuvante, control, ruta de presión segura y cobertura |
| `cobertura_catalogo` | Conteos nacionales cargados vs pendientes por nivel/estado y faltantes por fase |
| `catalogo_jev` | Catálogo Jev/OpenRouter: resumen, request Choice/Score/Noul sin llave, clasificación con fallback palabras clave |
| `crear_borrador` | Borrador de petición/propuesta/reporte/sugerencia |
| `crear_caso` | Crear caso en borrador (con `idempotency_key` opcional) |
| `registrar_envio` | Registrar envío hecho por la persona; exige confirmación humana |
| `registrar_respuesta` | Registrar respuesta; el acuse automático no cuenta |
| `consultar_caso` | Caso con historial y respuestas |
| `estadisticas_publicas` | Cuenta pública: enviados, respondidos, resueltos, vencidos |

## Ejemplos de llamadas

Identificar competencia:

```json
{"name": "identificar_competencia",
 "arguments": {"descripcion": "Hay una fuga de agua y el drenaje está tapado",
               "estado": "Estado de México", "municipio": "Nezahualcóyotl"}}
```

Crear un caso y registrar su envío (después de enviarlo tú por el canal
oficial y revisarlo):

```json
{"name": "crear_caso",
 "arguments": {"tipo": "arreglar", "titulo": "Alumbrado apagado",
               "descripcion": "Tres luminarias apagadas en la calle",
               "tema": "alumbrado",
               "responsable_id": "mun-ayuntamiento-generico",
               "idempotency_key": "alumbrado-2026-001"}}

{"name": "registrar_envio",
 "arguments": {"caso_id": "caso-…", "canal": "oficialía de partes",
               "folio": "F-123", "confirmacion_humana": true}}
```

Cuenta pública:

```json
{"name": "estadisticas_publicas", "arguments": {"nivel": "municipal"}}
```

## Pruebas

```bash
python3 -m unittest discover -s tests -v
```

## Limitaciones del MVP

- Catálogo semilla: instituciones federales principales, gobiernos/congresos/
  poderes judiciales de las 32 entidades como nodos genéricos y ayuntamiento/
  cabildo genéricos. Titulares y contactos directos quedan pendientes de
  verificación con fuentes oficiales.
- Las reglas de competencia son orientativas, no asesoría legal.
- El plazo de 20 días para marcar “vencido sin respuesta” es una referencia
  operativa configurable en código, no un plazo legal universal.
- No hay envío automático a autoridades ni publicación en internet.

## Servidor remoto público (Muse)

Endpoint Streamable HTTP sin auth: `https://mcp-ciudadano-mexico.vercel.app/mcp`

Herramientas remotas: `buscar_responsable`, `identificar_competencia`,
`cobertura_catalogo`, `crear_borrador` y `estadisticas_publicas` (semilla, agregados sin datos
personales). Los casos persistentes (`crear_caso`, `registrar_envio`,
`registrar_respuesta`, `consultar_caso`) quedan en el servidor local stdio
con tu SQLite, porque el remoto público no guarda datos personales ni tiene
base externa. El remoto no envía mensajes a autoridades.

Conectar en Muse: conector custom `custom.ciudadano-mexico` en
`~/workspace/custom-connectors/custom.ciudadano-mexico/`, cliente
`bin/client.py list-tools` / `call-tool`. Otros clientes MCP: usa la URL
remota como servidor HTTP, o el comando stdio local para casos completos.

## Ontología de competencia y personas (v0.2.0)

`identificar_competencia` ahora entiende palabras clave y sinónimos es-MX
(fuga, luminaria, bache, basura, inseguridad, escuela, hospital, transporte,
mordida/corrupción, permiso de negocio, ruido, poda, drenaje, predial, acta,
carretera federal, apagón/CFE, internet) con scoring transparente: devuelve
tema, nivel, score, palabras clave detectadas, responsable directo óptimo,
rol directo, coadyuvante, órgano de control/escalamiento, canal institucional
verificado o pendiente, por qué, confianza, datos faltantes y siguiente paso.
Acepta `colonia` y `codigo_postal` además de estado/municipio.

Catálogo de personas: 98 titulares cargados desde el Space
`mapa-completo-de-mexico` el 2026-12-24: 65 principales (33 federales y 32
gobernadoras/gobernadores, con foto verificada donde el mapa la marcó), 16
alcaldías CDMX y 17 de Nezahualcóyotl (presidente y áreas por tema, con
correos institucionales verificados donde constan). Cada persona trae rol,
institución, territorio, foto solo si verificada, fuente y fecha, y contacto
institucional o `pendiente_verificacion`. Nunca correos personales.

Faltantes por fase: titulares del resto de municipios, áreas por tema fuera
de Nezahualcóyotl/CDMX, fotos de alcaldías/Neza y correos donde el directorio
oficial no los publica. El mapa reportó cobertura total 2,786 nodos, 99 con
titular, 65 con foto, 14 con correo y 97 colonias piloto; esta carga recupera
98 personas verificables por las acciones del Space.

Ejemplos verificados localmente: fuga en Neza → ODAPAS, Ricardo Armando
Ordiano Pérez, correo pendiente y teléfono institucional; luminaria en
Prados de Aragón → Servicios Públicos, Bulfrano Martínez Soto,
serviciospublicos@neza.gob.mx; basura en Iztapalapa → Aleida Alavez Ruiz,
canal SUAC/Locatel con folio y correo pendiente.


## Catálogo nacional por fases (v0.3.0)

2,753 nodos cargados: 82 federales (33 con titular/foto verificada), 96
estatales (32 gobiernos con titular/foto + 32 congresos + 32 poderes
judiciales con titular pendiente), **2,478 municipios/alcaldías INEGI**
como nodos territoriales (21 con titular verificado: 16 alcaldías CDMX,
Nezahualcóyotl, Guadalajara, Monterrey, Mérida y Tijuana desde sitio
oficial, con nota de licencia/suplencia cuando consta; 1 correo en nodo municipal
cabecera, Mérida; 14 personas con correo institucional en personas.json
incluyendo áreas de Nezahualcóyotl) y 97 colonias piloto Nezahualcóyotl
(SEPOMEX). 31 capitales y 34 municipios grandes ≥500 mil marcados como
prioridad. Cuentas públicas institucionales verificadas: 0 cargadas; las
etiquetas de presión quedan vacías hasta verificarlas en sitio oficial,
nunca se etiquetan cuentas personales ni handles adivinados.

`cobertura_catalogo` devuelve conteos reales vs pendientes por nivel y
estado y faltantes por fase. `identificar_competencia` devuelve además
`ruta_presion_institucional` (directo → coadyuvante → control, un mensaje
con folio, sin spam) y cobertura. Pipeline reproducible:
`python3 scripts/build_catalogo_nacional.py` (INEGI API gaia + mapa +
personas + prioritarios verificados). Detalle y esquema:
`docs/catalogo-nacional.md`.

## Catálogo Jev vía OpenRouter (v0.4.0)

Jev (TypeSafe) decide tema/nivel/urgencia/riesgo; el catálogo verificado
pone funcionario, rol, contacto y fuente. Modelo `typesafe/jev-1.16`,
endpoint principal `https://openrouter.ai/api/v1/decisions`, alternativo
`https://openrouter.ai/api/v1/systemone`. La llave va solo en
`OPENROUTER_API_KEY` (entorno local o Vercel), nunca en repo/chat, y la
llamada en vivo exige además `MCP_JEV_ENABLED=1` para no gastar en el
remoto público. Sin llave, con error o baja confianza (<0.60): fallback
por palabras clave.

`catalogo_jev.json`: 22 temas, 143 roles, 492 palabras clave/sinónimos
es-MX, 58 ejemplos, 66 anti-ejemplos, 102 funcionarios enlazados por id
(98 de personas.json + 4 prioritarios verificados), 2,753 nodos
nacionales, 2,667 titulares pendientes honestos. Preguntas Choice/Score/
Noul ≤255 opciones con estrategia de dos etapas. Reproducible con
`scripts/build_catalogo_jev.py`, validado con
`scripts/validate_catalogo_jev.py`. Detalle: `docs/jev-openrouter.md`.

## Llenado nacional, 3 poderes e instancias (v0.5.0, 2026-12-24)

Guía completa y memoria del proyecto: `docs/guia-ciudadana.md` (3 poderes y
representación legislativa por lugar, instancias PROFECO/CONDUSEF/CNDH/INE/
transparencia según problema, correos verificados con info pública oficial,
secretario particular/oficialía, ubicación con permiso y modelo Prados de
Aragón replicable, tono firme y respetuoso sin insultos, comunidad Muse que
califica preguntando al usuario, presión institucional segura, Jev/OpenRouter,
seguridad del ciudadano y cuenta pública).

Conteos honestos antes → después (2026-12-24):

| Nivel | Nodos | Titular | Correo institucional | Foto verificada | Cuenta pública |
|---|---|---|---|---|---|
| Federal | 82 → 90 | 33 → 49 | 0 → 22 | 33 | 0 → 5 |
| Estatal | 96 → 101 | 32 → 100 | 0 → 31 | 32 → 59 | 0 |
| Municipal | 2,478 | 21 → 75 | 1 → 26 | 0 | 0 |
| Colonia | 97 piloto | 0 | 0 | 0 | 0 |
| **Total** | **2,753 → 2,766** | **86 → 224** | **1 → 79** | **65 → 92** | **0 → 5** |

Correos verificados nuevos con URL oficial y fecha: **78** (25 capitales/
municipios grandes, 31 congresos/judiciarios/secretarías estatales, 22
instancias federales). Personas sincronizadas: 98 → 240, 92 con correo
institucional. Pendientes honestos: 2,403 municipios sin titular, 41 nodos
federales y 1 estatal sin titular, correos/fotos/cuentas por verificar,
padrón legislativo completo 500+128 y distritos locales por extraer de
datasets oficiales, secretarías estatales del resto de entidades y colonias
fuera del piloto Nezahualcóyotl. Nada inventado ni personal.

`identificar_competencia` acepta ubicación confirmada con permiso
(colonia/municipio/CP/pin/coordenadas, sección y distrito) y devuelve
`tres_poderes` (ejecutivo, legislativo con regla de representación, judicial,
instancias según problema y ruta de transparencia con recurso de revisión) y
`ubicacion_confirmada` (público agregado por colonia/municipio, nunca
domicilio exacto sin consentimiento). Temas nuevos: consumo (PROFECO),
servicios financieros (CONDUSEF), elecciones (INE) y justicia
(fiscalía/poder judicial/defensoría). Borradores con tono firme y respetuoso:
inconformidad con hechos, petición concreta, folio/plazo y escalamiento
institucional sin insultos, amenazas ni spam.

Pipeline: fragmentos verificados en `data/fragmento_*.json` →
`scripts/build_catalogo_nacional.py --sin-red` → `scripts/sync_personas.py` →
`scripts/build_catalogo_jev.py` → `scripts/validate_catalogo_jev.py`.

Para verificar o completar funcionarios con agentes por estado:
`docs/verificacion-por-estado.md`.
## Sitio: Mapa completo de México

El mapa/sitio vive en este repo en `site/index.html` (estático, sin build,
Apache-2.0) y se sirve en https://mcp-ciudadano-mexico.vercel.app/ conectado
en vivo al MCP público (`identificar_competencia`, `cobertura_catalogo`,
`estadisticas_publicas`): búsqueda por problema y territorio, ubicación con
permiso, organigrama horizontal, 3 poderes y representación legislativa por
lugar, instancias según problema (PROFECO, CONDUSEF, CNDH, INE,
transparencia), correos institucionales verificados o pendiente honesto,
cobertura nacional y cuenta pública. Es la versión en repo del Space de
Muse `mapa-completo-de-mexico`, que al ser fullstack no se exporta a un
solo HTML. Detalle y límites: `docs/sitio.md`.
