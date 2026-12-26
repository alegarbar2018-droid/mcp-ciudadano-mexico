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
import sys

from .casos import CasosMixin
from .catalogo import catalogo_compartido, leer_json
from .destinatarios import DestinatariosMixin
from .directorio import DirectorioMixin
from .errores import ErrorDominio  # noqa: F401  (se importa desde aquí)
from .investigar import InvestigarMixin
from .presion_social import PresionSocialMixin
from .reclamar import ReclamarMixin
from .responsables import ResponsablesMixin
from .seed import nodos_semilla

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _carpeta_de_datos():
    """Carpeta de datos de la persona en su sistema operativo."""
    casa = os.path.expanduser("~")
    if sys.platform == "win32":
        base = (os.environ.get("LOCALAPPDATA")
                or os.path.join(casa, "AppData", "Local"))
    elif sys.platform == "darwin":
        base = os.path.join(casa, "Library", "Application Support")
    else:
        base = (os.environ.get("XDG_DATA_HOME")
                or os.path.join(casa, ".local", "share"))
    return os.path.join(base, "mcp-ciudadano-mexico")


def ruta_db_por_defecto():
    """MCP_CIUDADANO_DB; si no, data/ del repositorio; si no, la carpeta de
    datos de la persona.

    Instalado con pip, el paquete vive junto a otras librerías: ahí no se
    guardan casos nuevos, porque se perderían al actualizar. Si ya hay unos
    guardados ahí por una versión anterior, se siguen usando.
    """
    indicada = os.environ.get("MCP_CIUDADANO_DB")
    if indicada:
        return indicada if indicada == ":memory:" else (
            os.path.expanduser(indicada))
    del_repo = os.path.join(RAIZ, "data", "casos.sqlite3")
    es_repo = os.path.isfile(os.path.join(RAIZ, "pyproject.toml"))
    if es_repo or os.path.isfile(del_repo):
        return del_repo
    return os.path.join(_carpeta_de_datos(), "casos.sqlite3")


class Almacen(ResponsablesMixin, DestinatariosMixin, DirectorioMixin,
              InvestigarMixin, ReclamarMixin, CasosMixin,
              PresionSocialMixin):
    def __init__(self, ruta=None):
        self.ruta = ruta or ruta_db_por_defecto()
        self.catalogo_nacional = catalogo_compartido()
        personas = leer_json("personas.json")
        self.personas = personas["personas"]
        self.catalogo_personas = {
            k: v for k, v in personas.items() if k != "personas"}
        self.nodos = {n["id"]: n for n in nodos_semilla()}
        self._conn = None

    @property
    def conn(self):
        """La base se abre al usarla: orientar y redactar no la necesitan."""
        if self._conn is None:
            if self.ruta != ":memory:":
                # 0o700: los casos pueden traer datos personales.
                os.makedirs(os.path.dirname(os.path.abspath(self.ruta)),
                            mode=0o700, exist_ok=True)
            self._conn = sqlite3.connect(self.ruta)
            try:
                self._conn.row_factory = sqlite3.Row
                self._crear_esquema()
            except BaseException:
                self.cerrar()
                raise
        return self._conn

    def cerrar(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = None
