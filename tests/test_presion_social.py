"""Presión social ética: tablero, reconocimiento y salvaguardas."""

import unittest

from mcp_ciudadano_mexico.presion_social import (
    PresionSocialMixin, clasificar_acuse, correccion_publica, diseno,
    revisar_texto, ruta_internacional, siguiente_escalamiento,
    tablero_desde_cuenta)


CUENTA = {
    "datos_disponibles": True,
    "alcance": "Base local.",
    "totales": {"casos": 12, "borradores": 2, "enviados": 10,
                "con_folio": 8, "respondidos_validos": 6,
                "respondidos_en_plazo": 5, "resueltos": 4,
                "vencidos_sin_respuesta": 2, "tasa_respuesta": 0.6,
                "tasa_respuesta_en_plazo": 0.625,
                "dias_medianos_respuesta": 6.0},
    "por_institucion": {
        "a": {"institucion": "Servicios Públicos", "resueltos": 3,
              "respondidos_en_plazo": 4, "vencidos_sin_respuesta": 0,
              "dias_medianos_respuesta": 5.0},
        "b": {"institucion": "Obras Públicas", "resueltos": 0,
              "respondidos_en_plazo": 0, "vencidos_sin_respuesta": 2},
        "otros_agrupados": {"resueltos": 1,
                            "respondidos_en_plazo": 1,
                            "vencidos_sin_respuesta": 0}},
    "definiciones": {"respuesta_valida": "Un acuse NO cuenta."},
}


class TestDiseno(unittest.TestCase):
    def test_formula_y_principios(self):
        d = diseno()
        self.assertIn("evidencia verificable", d["formula"])
        self.assertIn("reconocimiento", d["formula"])
        self.assertTrue(any("Acuse no es respuesta" in p
                            for p in d["principios"]))
        self.assertIn("anti_partidismo", d["salvaguardas"])
        self.assertIn("anti_acoso", d["salvaguardas"])

    def test_acuse_no_es_respuesta(self):
        for tipo in ("registro", "acuse_automatico", "folio"):
            self.assertFalse(
                clasificar_acuse(tipo)["cuenta_como_respuesta"], tipo)
        self.assertTrue(
            clasificar_acuse("respuesta")["cuenta_como_respuesta"])
        self.assertEqual(clasificar_acuse("inventado")["estado"],
                         "sin_clasificar")

    def test_escalamiento_solo_con_plazo_vencido(self):
        self.assertFalse(siguiente_escalamiento("enviado")["escalar"])
        paso = siguiente_escalamiento("enviado", vencido=True)
        self.assertTrue(paso["escalar"])
        self.assertEqual(paso["paso"], 1)
        self.assertEqual(
            siguiente_escalamiento("enviado", vencido=True,
                                   recordatorios=2)["paso"], 3)
        self.assertFalse(
            siguiente_escalamiento("resuelto", vencido=True)["escalar"])

    def test_correccion_publica_tres_frases(self):
        c = correccion_publica("antes", "ahora", "decidir")
        self.assertEqual(c["que_cambio"], "antes")
        self.assertEqual(c["que_sigue_cierto"], "ahora")
        self.assertEqual(c["decision"], "decidir")

    def test_revisar_texto(self):
        self.assertTrue(revisar_texto(
            "Solicitamos inspección, folio y fecha de respuesta.")["apto"])
        self.assertFalse(revisar_texto("Voten por el candidato")["apto"])
        self.assertFalse(revisar_texto("Eres un idiota")["apto"])
        self.assertFalse(revisar_texto("Llámalo al 55 1234 5678")["apto"])


class TestTablero(unittest.TestCase):
    def test_tablero_estados_y_reconocimiento(self):
        r = tablero_desde_cuenta(CUENTA)
        t = r["tablero"]
        self.assertEqual(
            (t["enviados"], t["con_folio"], t["respondidos"],
             t["resueltos"], t["vencidos_sin_respuesta"]),
            (10, 8, 6, 4, 2))
        self.assertTrue(t["acuse_no_es_respuesta"])
        self.assertEqual([x["institucion"] for x in r["reconocimiento"]],
                         ["Servicios Públicos"])
        self.assertEqual(
            [x["institucion"] for x in r["sin_respuesta_en_plazo"]],
            ["Obras Públicas"])

    def test_sin_datos_no_inventa_ceros(self):
        r = tablero_desde_cuenta({"datos_disponibles": False,
                                  "totales": None,
                                  "alcance": "No guarda casos."})
        self.assertFalse(r["datos_disponibles"])
        self.assertIsNone(r["tablero"])


class TestRutaInternacional(unittest.TestCase):
    def test_parque_va_a_onu_habitat_sin_promesa(self):
        r = ruta_internacional(problema="parque abandonado en la colonia")
        instituciones = [x["institucion"] for x in r["rutas"]]
        self.assertIn("ONU-Habitat México", instituciones)
        hab = next(x for x in r["rutas"]
                   if x["institucion"] == "ONU-Habitat México")
        self.assertEqual(hab["correo_oficial"], "unhabitat-mexico@un.org")
        self.assertIn("No es mecanismo de queja", hab["limite"])
        self.assertIn("Primero folio", r["regla"])

    def test_derechos_y_trabajo_y_empresa(self):
        r = ruta_internacional(problema="abuso policial e impunidad")
        self.assertIn("CIDH / OEA",
                      [x["institucion"] for x in r["rutas"]])
        r = ruta_internacional(problema="sindicato y despido laboral")
        self.assertIn("OIT", [x["institucion"] for x in r["rutas"]])
        r = ruta_internacional(problema="empresa multinacional contamina")
        self.assertTrue(any("OCDE" in x["institucion"]
                            for x in r["rutas"]))

    def test_sin_tema_no_inventa(self):
        r = ruta_internacional(problema="algo raro")
        self.assertEqual(r["rutas"], [])
        self.assertIsNotNone(r["sin_ruta"])


class _Falso(PresionSocialMixin):
    def estadisticas_publicas(self, **filtros):
        return CUENTA


class TestHerramienta(unittest.TestCase):
    def test_presion_social_etica(self):
        r = _Falso().presion_social_etica(
            texto_a_revisar="Solicitamos inspección y folio.")
        self.assertEqual(r["tablero"]["enviados"], 10)
        self.assertTrue(r["revision_texto"]["apto"])
        self.assertIn("diseno", r)


if __name__ == "__main__":
    unittest.main()
