#!/usr/bin/env python3
"""Regenera y valida todo el catálogo, en el orden correcto.

data/ -> catalogo_nacional.json -> personas.json -> catalogo_jev.json

Uso: python3 scripts/pipeline.py --sin-red        (sin internet, reproducible)
     python3 scripts/pipeline.py [--fecha AAAA-MM-DD]  (vuelve a bajar INEGI)
"""
import sys

import build_catalogo_jev
import build_catalogo_nacional
import sync_personas
import validate_catalogo_jev
import validate_datos


def main(argv=None):
    build_catalogo_nacional.main(argv)
    sync_personas.main()
    build_catalogo_jev.main()
    return validate_datos.main([]) or validate_catalogo_jev.main()


if __name__ == "__main__":
    sys.exit(main())
