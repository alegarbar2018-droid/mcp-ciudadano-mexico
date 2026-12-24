# Prados de Aragón — piloto GIS nacional

Prados de Aragón (Nezahualcóyotl, CP 57179) es el piloto replicable del mapa
nacional: geometría real de calles, capas GIS, ficha del punto e información
pública, conectado al MCP ciudadano para encontrar responsable, 3 poderes,
instancias y correo institucional verificado.

- Sitio/360: `/prados` (`site/prados.html`), arrastre, zoom, giro 360°,
  capas INEGI/OSM/parques/equipamiento y ficha al tocar un punto.
- Datos canónicos completos: `prados/output/*.geojson` + `resumen.json`.
- Capas web minificadas: `prados/output/*.min.geojson`, servidas desde
  GitHub raw con respaldo same-origin `/prados/data/<archivo>`; se regeneran
  con `prados/scripts/minificar_geojson_web.py` sin recortar los canónicos.
- Extracción reproducible: `prados/scripts/extraer_prados_aragon.py` y
  `prados/scripts/overpass_prados_aragon.overpassql`.
- Mediciones en **EPSG:32614** (WGS 84 / UTM 14N); GeoJSON en CRS84.

## Fuentes

- INEGI Marco Geoestadístico 2024 (municipio 058, AGEB, ejes viales).
- OpenStreetMap / Overpass (ODbL, © OpenStreetMap contributors).
- open-mexico/mexico-geojson (polígonos postales; datos SEPOMEX según repo).
- qgismexico/mexico_geo_data (directorio de fuentes GIS).
- NextGIS y neza.gob.mx verificados; sin capa GIS directa en esta corrida.

## Ficha del punto / información pública

Coordenadas, colonia/CP, calle más cercana, parque/equipamiento, AGEB y
enlaces públicos. La clave catastral y el propietario **no** están en datos
abiertos y no se inventan: se consultan en catastro municipal/estatal.
El polígono postal CP 57179 no es límite legal de colonia.

## Límites

Manzana geoestadística INEGI no expuesta en el servicio consultado (AGEB
oficial + landuse OSM aproximado). Sin polígono exacto de parque/predio.
Suelo lacustre y cimentación son criterios de diseño, no estudio geotécnico.
