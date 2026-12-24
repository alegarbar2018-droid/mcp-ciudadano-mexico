# Prados de Aragón — extracción GIS reproducible

Extracción para Prados de Aragón, Nezahualcóyotl, Estado de México
(municipio INEGI **058**), ejecutada el 2026-12-24.

## Reproducir

```bash
python3 scripts/extraer_prados_aragon.py
```

Sin GeoPandas en el entorno: Python stdlib + `requests`. GeoJSON de salida en
CRS84/EPSG:4326 para interoperabilidad; **todas las longitudes y áreas se
midieron proyectando a EPSG:32614** (WGS 84 / UTM zona 14N) y van en
`longitud_m` / `area_m2` por feature. Consulta Overpass guardada en
`scripts/overpass_prados_aragon.overpassql`.

## Fuentes usadas

| Fuente | Uso | Licencia / nota |
|---|---|---|
| https://github.com/open-mexico/mexico-geojson | `15-Mex.geojson`: polígonos postales CP 57179 (principal) y 57170 (contexto citado) | Repo MIT; README atribuye datos a SEPOMEX/Correos de México |
| https://github.com/qgismexico/mexico_geo_data | Directorio de fuentes; enlaza INEGI Marco Geoestadístico | Directorio de enlaces |
| INEGI Marco Geoestadístico 2024, ArcGIS oficial `lcidsig.inegi.org.mx` | Municipio 058, AGEB 2024, ejes viales `Vialidades_INEGI` filtrados `cve_ent=15 AND cve_mun=058` | Fuente oficial INEGI; citar INEGI |
| OpenStreetMap / Overpass | Calles, parques/áreas verdes, equipamiento, landuse, lugares | ODbL 1.0, © OpenStreetMap contributors |
| NextGIS Data MX-CITY-010 | Página verificada HTTP 200; descarga puede requerir cuenta/producto | Se usó Overpass como equivalente abierto |
| https://www.neza.gob.mx/ | Portal oficial verificado HTTP 200 | PMDU/Atlas: sin capa GIS descargable directa localizada en esta corrida; no se digitalizó zonificación desde PDF |

## Salidas (`output/`)

- `colonia_cp.geojson` — 2 polígonos postales. CP 57179: **301,754.54 m²**.
  CP 57170: 2,028,316.45 m². Ojo: polígono postal ≠ límite legal de colonia;
  57179 es el CP asociado a Prados de Aragón en el catálogo previo y 57170 se
  conserva como contexto porque fue el CP citado en el encargo.
- `inegi_municipio_058.geojson` — 1 municipio, 63,216,456.91 m².
- `inegi_ageb_2024.geojson` — 17 AGEB que intersectan el bbox de estudio.
- `inegi_ejes_viales.geojson` — 1,131 segmentos, 61,521.14 m en bbox de estudio.
- `osm_calles.geojson` — 1,022 vías, 165,300.36 m en bbox de estudio
  (incluye contexto Bosques/Plazas y calzadas separadas; no es longitud neta
  de calles de la colonia).
- `osm_parques_areas_verdes.geojson` — 142 elementos, 152,533.02 m² en bbox.
- `osm_equipamiento.geojson` — 50 elementos.
- `osm_manzanas_aproximadas.geojson` — 30 polígonos `landuse` OSM.
- `osm_lugares.geojson` — 6 nodos de colonia.
- `resumen.json` — conteos, commits, bbox, fuentes y límites de la corrida.

Bbox CP 57179: `[-99.0485118, 19.467071, -99.040041, 19.4735198]`.
Bbox de estudio = CP 57179 + ~350 m:
`[-99.0520118, 19.463871, -99.036541, 19.4767198]`.

### Dentro del polígono postal 57179 (centroide de vértices)

- Ejes viales INEGI: **108 segmentos, 8,082.96 m**.
- Calles OSM: 119 vías, 21,081.80 m (sobreconteo por calzadas/andadores).
- Parques/áreas verdes OSM: **8 elementos, 20,119.63 m²**.
- Equipamiento OSM: 6 elementos, 8,973.99 m².
- Manzanas aproximadas OSM: 6 polígonos, 64,540.32 m².

## Límites honestos

- **No se inventó polígono de parque.** Falta el polígono exacto del proyecto
  (GeoJSON/DXF) para diseño, áreas netas y normativa aplicable al predio.
- Manzanas INEGI: el servicio ArcGIS oficial consultado no expone capa nacional
  de manzanas; se entregan AGEB 2024 oficiales y `landuse` OSM aproximado, sin
  equipararlo a manzana geoestadística. Para manzana oficial hay que descargar
  el paquete Marco Geoestadístico por entidad desde INEGI y filtrar 15058.
- NextGIS: accesible, pero extracto puede requerir cuenta/producto.
- Neza PMDU/Atlas de Riesgos: portal accesible; zonificación/riesgo del predio
  no verificados en capa GIS en esta corrida.
- Suelo lacustre, nivel freático, salinidad y cimentación: criterios de diseño
  del encargo, no verificados con estudio geotécnico en esta extracción.

## Sitio / 360 en este repo

`/prados` sirve `site/prados.html`: vista interactiva con geometría GIS real,
arrastre, zoom, giro 360°, capas y ficha del punto. Ver
`docs/prados-piloto-gis.md`.
