#!/usr/bin/env python3
"""Genera capas web .min.geojson sin tocar los GeoJSON canónicos completos.

Compacta JSON, redondea coordenadas a 6 decimales (~0.1 m) y conserva solo
propiedades necesarias para dibujar/ficha en las capas grandes. Las capas
chicas conservan todas sus propiedades.
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "output"
KEEP = {
    "inegi_ejes_viales.geojson": {"nomvial", "tipovial", "longitud_m"},
    "osm_calles.geojson": {"name", "highway", "longitud_m"},
}
LAYERS = [
    "colonia_cp.geojson",
    "inegi_ejes_viales.geojson",
    "osm_calles.geojson",
    "osm_parques_areas_verdes.geojson",
    "osm_equipamiento.geojson",
]

def round_coords(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, list):
        return [round_coords(item) for item in value]
    return value

for name in LAYERS:
    data = json.loads((BASE / name).read_text(encoding="utf-8"))
    keep = KEEP.get(name)
    for feature in data.get("features", []):
        geometry = feature.get("geometry") or {}
        if "coordinates" in geometry:
            geometry["coordinates"] = round_coords(geometry["coordinates"])
        if keep is not None:
            props = feature.get("properties") or {}
            feature["properties"] = {k: props[k] for k in keep if k in props}
    out = BASE / name.replace(".geojson", ".min.geojson")
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(out.name, out.stat().st_size)
