#!/usr/bin/env python3
"""Compara cada cita de fundamentos.json y reclamos.json con el texto oficial de la ley.

Baja los PDF de https://www.diputados.gob.mx/LeyesBiblio/pdf/ (la dirección
está en «fuente_url»), conviértelos con pdftotext y corre:

    python3 scripts/cotejar_leyes.py CARPETA_CON_LOS_TXT

Revisa que la cita esté, palabra por palabra, dentro de su artículo, y que la
fecha de última reforma sea la que se guardó. La fracción y si el resumen es
fiel los revisa una persona.
"""

import json
import os
import re
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FUNDAMENTOS = [os.path.join(RAIZ, "src", "mcp_ciudadano_mexico", nombre)
               for nombre in ("fundamentos.json", "reclamos.json")]
# Encabezados, pies de página y notas de reforma que parten las frases.
_AJENO = re.compile(
    r"\s*(?:CÁMARA DE DIPUTADOS.*|Secretar[ií]a (?:General|de Servicios).*|"
    r"\d+ de \d+|Última Reforma DOF.*|Nueva Ley DOF.*|LEY [A-ZÁÉÍÓÚÑ ]+|"
    r"CONSTITUCIÓN POLÍTICA DE LOS ESTADOS UNIDOS MEXICANOS|"
    r"(?:Párrafo|Fracción|Inciso|Artículo|Apartado) \w+ DOF.*)\s*")
_SIGUIENTE = re.compile(r" Art[íi]culo \d+o?\.?(?: Bis)?[ .\-]+(?=[A-ZÁÉÍÓÚ])")


def limpiar(texto):
    lineas = texto.replace("\f", "\n").split("\n")
    return re.sub(r"\s+", " ", " ".join(
        x for x in lineas if not _AJENO.fullmatch(x)))


def articulos(texto, nombre):
    """Lo que sigue a cada mención del artículo, hasta el siguiente."""
    numero, bis = re.match(r"Artículo (\d+)o?\.?( Bis)?", nombre).groups()
    inicio = re.compile(rf"Art[íi]culo {numero}o?\.?"
                        + (r" Bis" if bis else r"(?! Bis)") + r"[ .\-]", re.I)
    for m in inicio.finditer(texto):
        fin = _SIGUIENTE.search(texto, m.end())
        yield texto[m.start():fin.start() if fin else m.end() + 9000]


def problema(fundamento, crudo):
    """Qué no coincide, o None."""
    dia = "-".join(reversed(fundamento["ultima_reforma"].split("-")))
    if not re.search(rf"(?:Última Reforma|Nueva Ley) DOF {dia}", crudo):
        return "la ley cambió: revisa la cita y actualiza «ultima_reforma»"
    partes = [p.strip(" .") for p in fundamento["cita"].split("[...]")]
    if not any(all(p in a for p in partes)
               for a in articulos(limpiar(crudo), fundamento["articulo"])):
        return "la cita no está, tal cual, en ese artículo"
    return None


def main(argumentos):
    if len(argumentos) != 1:
        sys.exit(__doc__)
    fundamentos = []
    for ruta in FUNDAMENTOS:
        with open(ruta, encoding="utf-8") as f:
            fundamentos += json.load(f)["fundamentos"]
    errores = 0
    for x in fundamentos:
        nombre = os.path.basename(x["fuente_url"])[:-len(".pdf")] + ".txt"
        try:
            with open(os.path.join(argumentos[0], nombre),
                      encoding="utf-8") as f:
                falla = problema(x, f.read())
        except FileNotFoundError:
            falla = f"falta {nombre}"
        if falla:
            errores += 1
            print(f"ERROR {x['id']}: {falla}")
    print(f"{len(fundamentos) - errores} de {len(fundamentos)} citas coinciden")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
