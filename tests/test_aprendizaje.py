import os
import sys
import tempfile
import unittest

RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "src"))

from mcp_ciudadano_mexico.aprendizaje import (
    TEMAS_ESPACIO_PUBLICO, deber_ser_espacio_publico, deber_ser_transparencia,
    deber_ser_transparencia_resumen, verificacion_publicacion_y_denuncia)
from mcp_ciudadano_mexico.server import INSTRUCCIONES_LOCAL, INSTRUCCIONES_REMOTO
from mcp_ciudadano_mexico.store import Almacen
from mcp_ciudadano_mexico.temas import TEMAS


class AprendizajeTest(unittest.TestCase):
    def test_parque_evidencia_propuesta_autoridad_decide(self):
        d = deber_ser_espacio_publico()
        texto = str(d)
        for frase in ("Fotos actuales", "mapa", "Ficha del punto",
                      "a consideración", "autoridad valida",
                      "cc", "acuse"):
            self.assertIn(frase, texto)
        self.assertIn("pendiente_verificacion", texto)

    def test_transparencia_dividir_tal_como_obre_saimex(self):
        d = deber_ser_transparencia("15")
        texto = str(d)
        for frase in ("tal como obre", "consulta directa",
                      "solicitudes_independientes", "SAIMEX",
                      "no tener cuenta", "nunca pedirla en chat",
                      "no prometer anonimato", "recurso de revisión",
                      "fiscalía"):
            self.assertIn(frase, texto)

    def test_borrador_parque_e_informacion_traen_deber_ser(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        app = Almacen(os.path.join(carpeta.name, "casos.sqlite3"))
        self.addCleanup(lambda: app._conn and app._conn.close())
        parque = app.crear_borrador(
            "reportar",
            "El parque frente a mi casa está descuidado, sin aros y con "
            "vidrios rotos en Prados de Aragón, Nezahualcóyotl, Estado de "
            "México.",
            estado="Estado de México", municipio="Nezahualcóyotl",
            tema="parques_mercados", delicado=False)
        self.assertEqual(parque["deber_ser"]["tipo"],
                         "solicitud_ciudadana_con_evidencia_y_propuesta")
        info = app.crear_borrador(
            "informacion",
            "Quiero contratos y gasto de parques 2024 a 2026 en "
            "Nezahualcóyotl, Estado de México.",
            estado="Estado de México", municipio="Nezahualcóyotl",
            delicado=False)
        self.assertEqual(info["deber_ser"]["tipo"],
                         "solicitud_de_informacion_publica")
        self.assertIn("estado_de_mexico_saimex", info["deber_ser"])
        self.assertIn("tal como obre", info["texto"])

    def test_en_un_asunto_delicado_no_sugiere_copias(self):
        app = Almacen(":memory:")
        for texto, tema in (
                ("El director de obras me pide mordida", "corrupcion"),
                ("Un policía me amenazó por quejarme del parque",
                 "parques_mercados")):
            b = app.crear_borrador(
                "reportar", texto, estado="Estado de México",
                municipio="Nezahualcóyotl", tema=tema, delicado=True,
                quiere_denunciar=True)
            self.assertFalse(b["destinatarios"]["con_copia"])
            self.assertIn("sin copias", b["deber_ser"]["principio"])
            self.assertNotIn("encabezado_correo", b["deber_ser"])

    def test_verificar_pnt_ipomex_antes_de_denunciar(self):
        texto = str(verificacion_publicacion_y_denuncia())
        for frase in ("navegador humano", "lectura de texto",
                      "no prueban", "fracción por fracción",
                      "PNT sin resultados", "campos sustantivos en blanco",
                      "Nombre opcional", "Denunciante",
                      "Correo de notificaciones", "502", "vía de la PNT",
                      "no es folio ni respuesta sustantiva"):
            self.assertIn(frase, texto)
        # También llega por deber_ser completo y resumen (reclamar).
        self.assertIn("verificacion_y_denuncia",
                      deber_ser_transparencia("15"))
        self.assertIn("navegador humano",
                      str(deber_ser_transparencia_resumen("15")))

    def test_parque_pdf_unico_y_senadores_gestionan_no_ejecutan(self):
        texto = str(deber_ser_espacio_publico())
        for frase in ("un solo PDF", "enlace temporal solo como respaldo",
                      "pueden gestionar", "no ejecutan la obra",
                      "gestión, no ejecución"):
            self.assertIn(frase, texto)

    def test_solo_nombra_temas_que_existen(self):
        self.assertLessEqual(TEMAS_ESPACIO_PUBLICO, set(TEMAS))

    def test_instrucciones_cortas_y_con_deber_ser(self):
        for texto in (INSTRUCCIONES_LOCAL, INSTRUCCIONES_REMOTO):
            self.assertLess(len(texto), 2000)
            self.assertIn("deber_ser", texto)
            self.assertIn("contraseña en chat", texto)


if __name__ == "__main__":
    unittest.main()
