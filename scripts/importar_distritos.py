#!/usr/bin/env python3
"""Convierte el Catálogo de Secciones del INE (TXT/CSV) en distritos_ine.json.

El INE numera los municipios distinto que el INEGI, así que se enlazan por
entidad y nombre. Si algún municipio no coincide el script se detiene y lo
lista: corrige con --equivalencias, un JSON {"15|NOMBRE INE": "15058"}. Si dos
municipios del estado se llaman igual, indica también el distrito federal:
{"20|SAN JUAN MIXTEPEC|6": "20208", "20|SAN JUAN MIXTEPEC|10": "20209"}.

Uso: python3 scripts/importar_distritos.py ARCHIVO.txt [MÁS.txt] --corte 2026-10-15
         --fuente URL [--equivalencias eq.json]
         [--columnas entidad=ENTIDAD,municipio=NOMBRE_MUNICIPIO,...]
"""
import argparse, csv, json, os, sys
from collections import defaultdict

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "src"))
from mcp_ciudadano_mexico.representacion import DISTRITOS
from mcp_ciudadano_mexico.territorio import norm

CATALOGO = os.path.join(RAIZ, "src", "mcp_ciudadano_mexico", "catalogo_nacional.json")
CANDIDATAS = {
    "entidad": ["entidad", "clave entidad", "id entidad", "cve entidad"],
    "seccion": ["seccion", "clave seccion"],
    "federal": ["distrito federal", "distrito fed", "distrito f", "distrito"],
    "local": ["distrito local", "distrito loc", "distrito l"],
    "municipio": ["nombre municipio", "nombre de municipio", "municipio nombre", "nom municipio"],
}


def abrir(ruta):
    with open(ruta, "rb") as f:
        crudo = f.read()
    try:
        texto = crudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = crudo.decode("cp1252")
    lineas = texto.splitlines()
    separador = max("|\t,;", key=lineas[0].count)
    return csv.DictReader(lineas, delimiter=separador)


def elegir_columnas(campos, forzadas):
    por_norma = {norm(c): c for c in campos}
    columnas = dict(forzadas)
    for clave, nombres in CANDIDATAS.items():
        if clave not in columnas:
            columnas[clave] = next((por_norma[n] for n in nombres if n in por_norma), None)
    faltan = [k for k, v in columnas.items() if v not in campos and k != "local"]
    if faltan:
        sys.exit(f"No encuentro columnas para {faltan}. Hay: {campos}. Usa --columnas.")
    return columnas


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archivos", nargs="+")
    p.add_argument("--corte", required=True)
    p.add_argument("--fuente", required=True)
    p.add_argument("--equivalencias")
    p.add_argument("--columnas", default="")
    p.add_argument("--salida", default=DISTRITOS)
    a = p.parse_args(argv)
    with open(CATALOGO, encoding="utf-8") as f:
        homonimos = defaultdict(list)
        for m in json.load(f)["municipios"]:
            homonimos[m["clave_entidad"], norm(m["nombre"])].append(m["cvegeo"])
    # Con dos municipios del mismo nombre, el nombre solo no basta.
    cvegeo = {k: v[0] for k, v in homonimos.items() if len(v) == 1}
    if a.equivalencias:
        with open(a.equivalencias, encoding="utf-8") as f:
            for llave, valor in json.load(f).items():
                ent, nombre, *distrito = llave.split("|")
                cvegeo[(ent, norm(nombre), *map(int, distrito))] = valor
    forzadas = dict(x.split("=", 1) for x in a.columnas.split(",") if x)
    municipios = defaultdict(lambda: {"federal": set(), "local": set()})
    secciones, sin_enlace = defaultdict(dict), set()
    for ruta in a.archivos:
        filas = abrir(ruta)
        col = elegir_columnas(filas.fieldnames, forzadas)
        for fila in filas:
            ent = f"{int(fila[col['entidad']]):02d}"
            fed = int(fila[col["federal"]])
            lugar = (ent, norm(fila[col["municipio"]]))
            clave = cvegeo.get((*lugar, fed)) or cvegeo.get(lugar)
            if not clave:
                nombre = f"{ent}|{fila[col['municipio']].strip()}"
                sin_enlace.add(f"{nombre}|{fed} (nombre repetido)"
                               if len(homonimos[lugar]) > 1 else nombre)
                continue
            loc = int(fila[col["local"]]) if col.get("local") else None
            municipios[clave]["federal"].add(fed)
            if loc:
                municipios[clave]["local"].add(loc)
            secciones[ent][str(int(fila[col["seccion"]]))] = [fed, loc, clave]
    if sin_enlace:
        sys.exit("Municipios sin enlace con INEGI:\n" + "\n".join(sorted(sin_enlace)))
    doc = {"corte": a.corte, "fuente_url": a.fuente,
           "municipios": {k: {t: sorted(v[t]) for t in v} for k, v in sorted(municipios.items())},
           "secciones": secciones}
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        f.write("\n")
    federales = {(k[:2], d) for k, v in municipios.items() for d in v["federal"]}
    locales = {(k[:2], d) for k, v in municipios.items() for d in v["local"]}
    print(f"{len(municipios)} municipios, {sum(map(len, secciones.values()))} secciones, "
          f"{len(federales)} distritos federales, {len(locales)} locales")


if __name__ == "__main__":
    main()
