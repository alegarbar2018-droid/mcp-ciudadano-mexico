# Prados de Aragón — piloto GIS nacional

Prados de Aragón (Nezahualcóyotl, CP 57179) es el piloto replicable del mapa
nacional: geometría real de calles, capas GIS, ficha del punto e información
pública, conectado al MCP ciudadano para encontrar responsable, 3 poderes,
instancias y correo institucional verificado.

- Página: `/prados` (`site/prados.html`), enlazada desde la principal. Se toca
  una calle o se escoge en la lista, y «Pedir algo en este lugar» abre la
  página principal con el lugar puesto. El lugar viaja después de `#`: se queda
  en el navegador, no llega al servidor. El mapa se arrastra, se acerca y gira.
- Datos canónicos completos: `prados/output/*.geojson` + `resumen.json`.
- Capas web minificadas: `prados/output/*.min.geojson`, servidas desde
  `/prados/data/<archivo>`, con GitHub raw de respaldo; se regeneran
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

La página muestra la calle o el parque, la colonia y el código postal. Solo
pone la colonia si el punto cae dentro del CP 57179, y el municipio si cae
dentro del límite del INEGI; si no, la persona los elige. Los datos incluyen
además AGEB, equipamiento y manzanas aproximadas. La clave catastral y el propietario **no** están en datos
abiertos y no se inventan: se consultan en catastro municipal/estatal.
El polígono postal CP 57179 no es límite legal de colonia.

## Límites

Manzana geoestadística INEGI no expuesta en el servicio consultado (AGEB
oficial + landuse OSM aproximado). Sin polígono exacto de parque/predio.
Suelo lacustre y cimentación son criterios de diseño, no estudio geotécnico.
