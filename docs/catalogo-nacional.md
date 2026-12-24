# Catálogo nacional por fases (v0.5.0)

Información transparente, sin inventar. Cada nodo trae: id, nombre, nivel
(federal/estatal/municipal/colonia), poder, rol, titular o
`pendiente_verificacion`, territorio, estado, clave de entidad, cvegeo INEGI,
cabecera, población Censo 2020, temas/competencias, foto verificada o
pendiente, contacto (correo institucional verificado o pendiente, teléfono,
sitio, formulario, cuenta pública institucional verificada o pendiente),
fuente, fuente_url, verificado_en, fase, prioridad (capital / grande_500k) y
nota. Las palabras clave por tema viven en la ontología de competencia y se
devuelven en `identificar_competencia`.

## Fases

1. **Federal:** 82 nodos del mapa (Presidencia, gabinete, cámaras, SCJN,
   autónomos y dependencias), 33 con titular y foto verificada.
2. **Estatal:** 96 nodos = 32 gobiernos + 32 congresos + 32 poderes
   judiciales. 32 gubernaturas con titular/foto; congresos y judiciales con
   titular pendiente.
3. **Municipal:** 2,478 municipios/alcaldías INEGI como nodos territoriales
   aunque el titular esté pendiente. 31 capitales marcadas (CDMX son
   alcaldías) y 34 municipios grandes ≥500 mil habitantes no capitales.
   Titular verificado hoy: 21 (16 alcaldías CDMX, Nezahualcóyotl y
   Guadalajara, Monterrey, Mérida, Tijuana desde sitio oficial municipal,
   con nota de licencia/suplencia cuando consta). Correo institucional
   municipal verificado: 1 (Mérida, directorio oficial). El resto:
   pendiente, ruta oficialía de partes + gobierno estatal coadyuvante.
4. **Colonias:** 97 piloto Nezahualcóyotl (SEPOMEX vía mapa, con C.P.).
   Resto del país por entidad con SEPOMEX/INEGI localidades.

## Pipeline

```bash
python3 scripts/build_catalogo_nacional.py          # INEGI API gaia + mapa + personas + prioritarios
python3 scripts/build_catalogo_nacional.py --sin-red # reusa data/inegi-mgem.json
```

Entradas en `data/`: `inegi-mgem.json` (cache INEGI), 
`mapa-overview-2026-12-24.json`, `mapa-colonias-neza-2026-12-24.json`,
`prioritarios_verificados.json`. Salida:
`src/mcp_ciudadano_mexico/catalogo_nacional.json.gz`.

Para cargar un titular nuevo: verificar en sitio/directorio oficial,
agregarlo a `prioritarios_verificados.json` por cvegeo con fuente, URL,
fecha y nota (licencia/suplencia si aplica), reconstruir y correr pruebas.
Correo solo institucional publicado oficialmente; foto solo verificada con
crédito/fuente; cuenta pública solo institucional verificada en sitio
oficial, nunca personal ni handle adivinado.

## Ruta de presión segura

`identificar_competencia` devuelve `ruta_presion_institucional`: directo,
coadyuvante (gobierno estatal en temas municipales), control/escalamiento
(congreso local en temas municipales; contraloría según tema), etiquetas
solo de cuentas institucionales verificadas (hoy lista vacía honesta:
ninguna cuenta cargada sin verificación) y reglas: un mensaje con folio,
sin spam, sin insultos/amenazas, sin datos personales, escalar citando el
mismo folio si vence el plazo de medición. Acuse automático no cuenta
como respuesta. El MCP no envía mensajes a autoridades.


## Ampliación 2026-12-24 (v0.5.0)

2,766 nodos: 90 federales (49 titular, 22 correo, 5 cuenta pública
verificada), 101 estatales (100 titular, 31 correo, 59 foto), 2,478
municipios/alcaldías (75 titular, 26 correo) y 97 colonias piloto.
78 correos institucionales nuevos verificados con URL oficial y fecha
(25 municipal capitales/grandes, 31 estatal, 22 federal). Fragmentos
fuente en `data/fragmento_capitales_grandes.json`,
`data/fragmento_estatal.json` y `data/fragmento_federal_legislativo.json`;
personas sincronizadas con `scripts/sync_personas.py` (240, 92 con correo).
Guía de 3 poderes, instancias, ubicación, tono y transparencia:
`docs/guia-ciudadana.md`.
