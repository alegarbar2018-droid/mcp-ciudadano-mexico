"""Persistencia SQLite y reglas del dominio.

Principios aplicados en código:
- Justo e imparcial: las mismas definiciones y métricas para todas las
  instituciones, niveles y partidos. No hay campos de partido en métricas.
- Transparente: cada caso guarda su historial de eventos; las estadísticas
  públicas son agregados reproducibles desde los casos.
- Privacidad: las estadísticas públicas nunca incluyen datos personales.
- Un acuse automático NO cuenta como respuesta válida.
- Registrar un envío exige confirmación humana explícita.
"""

import os
import sqlite3

from .casos import CasosMixin
from .catalogo import CatalogoNacional
from .errores import ErrorDominio  # noqa: F401  (se importa desde aquí)
from .responsables import ResponsablesMixin
from .seed import nodos_semilla


def ruta_db_por_defecto():
    env = os.environ.get("MCP_CIUDADANO_DB")
    if env:
        return env
    base = os.path.join(os.path.dirname(__file__), "..", "..", "data")
    return os.path.normpath(os.path.join(base, "casos.sqlite3"))


class Almacen(ResponsablesMixin, CasosMixin):
    def __init__(self, ruta=None):
        self.ruta = ruta or ruta_db_por_defecto()
        if self.ruta != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.ruta)),
                        exist_ok=True)
        self.conn = sqlite3.connect(self.ruta)
        self.conn.row_factory = sqlite3.Row
        self._crear_esquema()
        self.nodos = {n["id"]: n for n in nodos_semilla()}
        try:
            import json as _json
            _ruta = os.path.join(os.path.dirname(__file__), "personas.json")
            with open(_ruta, encoding="utf-8") as _f:
                _datos = _json.load(_f)
            self.personas = _datos.get("personas", [])
            self.catalogo_personas = {k: v for k, v in _datos.items() if k != "personas"}
        except Exception:
            self.personas = []
            self.catalogo_personas = {"conteo_personas_cargadas": 0}
        self.catalogo_nacional = CatalogoNacional()
