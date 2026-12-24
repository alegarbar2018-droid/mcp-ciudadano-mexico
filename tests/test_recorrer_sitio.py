"""El recorredor de sitios oficiales, sin tocar la red."""

import importlib.util
import json
import os
import tempfile
import unittest

_RUTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                     "scripts", "recorrer_sitio.py")
_esp = importlib.util.spec_from_file_location("recorrer_sitio", _RUTA)
rs = importlib.util.module_from_spec(_esp)
_esp.loader.exec_module(rs)

SITIO = "https://www.prueba.gob.mx"
PAGINAS = {
    "/robots.txt": "User-agent: *\nDisallow: /privado/",
    "/": """<title>Ayuntamiento</title><a href="obras.php">Obras</a>
        <a href="http://prueba.gob.mx//obras.php#x">Otra vez</a>
        <a href="/privado/a.php">No</a><a href="foto.jpg">Foto</a>
        <a href="https://otro.com/x">Fuera</a><a href="mailto:a@b.mx">m</a>
        <a href="agenda.php?mes=3">Agenda</a><a href="rota.php">Rota</a>
        <iframe src="docs/Decálogo 2026.pdf"></iframe>""",
    "/obras.php": """<title>Obras</title><script>var x="<a href='z.php'>"
        </script><p>Programa anual</p>
        <a href="docs/PROGRAMA_DE_OBRA-2026.pdf">Ver</a><a href="/">Ir</a>""",
}


class Red:
    def __init__(self, frenos=()):
        self.pedidas, self.frenos, self.pausas = [], list(frenos), []

    def abrir(self, url):
        ruta = url.removeprefix(SITIO)
        self.pedidas.append(ruta)
        if ruta != "/robots.txt" and self.frenos:
            return self.frenos.pop(0), "text/html", b"", url
        if ruta not in PAGINAS:
            return 404, "text/html", b"", url
        return 200, "text/html; charset=utf-8", PAGINAS[ruta].encode(), url


class TestRecorrido(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.carpeta = carpeta.name

    def recorrido(self, red, **mas):
        return rs.Recorrido(f"{SITIO}/", self.carpeta, abrir=red.abrir,
                            dormir=red.pausas.append, **mas)

    def test_sigue_todo_el_sitio_y_nada_mas(self):
        red = Red()
        r = self.recorrido(red)
        self.assertTrue(r.recorrer(50, 1))
        self.assertEqual(red.pedidas,
                         ["/robots.txt", "/", "/obras.php", "/rota.php"])
        self.assertEqual(list(r.estado["fallas"].values()), [404])
        self.assertEqual(r.estado["robots_no"], [f"{SITIO}/privado/a.php"])
        self.assertIn("https://otro.com/x", r.estado["fuera"])
        docs = {d["nombre"]: d["asuntos"]
                for d in r.estado["documentos"].values()}
        self.assertEqual(docs, {"Decálogo 2026.pdf": ["normas"],
                                "PROGRAMA_DE_OBRA-2026.pdf": ["obra"]})
        obras = r.estado["paginas"][f"{SITIO}/obras.php"]
        with open(os.path.join(self.carpeta, obras["texto"]),
                  encoding="utf-8") as f:
            texto = f.read()
        self.assertIn("Programa anual", texto)
        self.assertNotIn("var x", texto)

    def test_hace_pausa_entre_visitas(self):
        red = Red()
        self.recorrido(red, pausa=4.0).recorrer(50, 1)
        self.assertEqual(len(red.pausas), len(red.pedidas) - 1)
        self.assertTrue(all(3 < p <= 4 for p in red.pausas))

    def test_si_piden_parar_espera_y_luego_se_detiene(self):
        for codigo in (409, 429, 503):
            with self.subTest(codigo):
                red = Red([codigo] * 9)
                r = self.recorrido(red)
                with self.assertRaises(rs.Freno):
                    r.recorrer(50, 1)
                # robots.txt, cuatro esperas y la quinta seguida.
                self.assertEqual(len(red.pedidas), 6)
                self.assertIn(300, red.pausas)
                self.assertGreater(r.pausa, 4)  # sigue más despacio
                # No se pierde: la página sigue por ver.
                self.assertIn(f"{SITIO}/", r.estado["por_ver"])

    def test_una_pagina_que_no_abre_no_detiene_lo_demas(self):
        class Terca(Red):
            def abrir(self, url):
                if url.endswith("obras.php"):
                    self.pedidas.append("obras")
                    return 409, "text/html", b"", url
                return super().abrir(url)

        red = Terca()
        r = self.recorrido(red)
        self.assertTrue(r.recorrer(50, 1))
        self.assertEqual(red.pedidas.count("obras"), rs.INTENTOS)
        self.assertEqual(r.estado["fallas"][f"{SITIO}/obras.php"], 409)
        self.assertIn("/rota.php", red.pedidas)

    def test_continua_donde_se_quedo(self):
        self.assertFalse(self.recorrido(Red()).recorrer(1, 1))
        red = Red()
        self.assertTrue(self.recorrido(red).recorrer(50, 1))
        self.assertNotIn("/", red.pedidas)
        with open(os.path.join(self.carpeta, "inventario.json"),
                  encoding="utf-8") as f:
            self.assertEqual(json.load(f)["por_ver"], [])

    def test_solo_sitios_oficiales(self):
        for url in ("https://ejemplo.com/", "https://falsogob.mx/", "x"):
            with self.subTest(url), self.assertRaises(ValueError):
                rs.Recorrido(url, self.carpeta)


class TestAsuntos(unittest.TestCase):
    def test_se_reconocen_por_su_nombre(self):
        for nombre, asunto in (
                ("ORGANIGRAMA%20GENERAL.pdf", "directorio"),
                ("Acta_de_Cabildo_12.pdf", "cabildo"),
                ("FAISMUN-2026.pdf", "obra"), ("PAE 2026.pdf", "metas"),
                ("Contraloría Social 2026", "participar"),
                ("ATLAS DE RIESGO 2023.pdf", "riesgos")):
            self.assertIn(asunto, rs.asuntos(nombre), nombre)


if __name__ == "__main__":
    unittest.main()
