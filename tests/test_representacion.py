"""Datos ficticios: ningún nombre corresponde a una persona real."""
import json, os, sys, tempfile, unittest
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(RAIZ, "src"), os.path.join(RAIZ, "scripts")]
import importar_distritos
from mcp_ciudadano_mexico.representacion import representantes
from mcp_ciudadano_mexico.store import Almacen
from validar_padron import validar

F = {"fuente_url": "https://web.diputados.gob.mx/x", "verificado_en": "2026-12-24"}
PADRON = {
    "senadurias": [
        {"id": "sen-15-1", "nombre": "Persona A", "principio": "mayoria", "clave_entidad": "15", **F},
        {"id": "sen-14-1", "nombre": "Persona B", "principio": "mayoria", "clave_entidad": "14", **F},
        {"id": "sen-rp-1", "nombre": "Persona C", "principio": "proporcional", "clave_entidad": "15", **F}],
    "diputaciones_federales": [
        {"id": "dip-15-29", "nombre": "Persona D", "principio": "mayoria", "clave_entidad": "15", "distrito": 29, **F},
        {"id": "dip-14-29", "nombre": "Persona E", "principio": "mayoria", "clave_entidad": "14", "distrito": 29, **F}]}
TXT = ("ENTIDAD|DISTRITO FEDERAL|DISTRITO LOCAL|NOMBRE MUNICIPIO|SECCION\n"
       "15|29|41|NEZAHUALCOYOTL|100\n15|31|25|NEZAHUALCOYOTL|0200\n15|1|13|JILOTEPEC|300\n")


class TestRepresentantes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        ruta = lambda n: os.path.join(self.tmp.name, n)
        with open(ruta("p.json"), "w") as f: json.dump(PADRON, f)
        with open(ruta("ine.txt"), "w", encoding="cp1252") as f: f.write(TXT)
        importar_distritos.main([ruta("ine.txt"), "--corte", "2026-10-15", "--fuente", "https://ine.mx",
                                 "--salida", ruta("d.json")])
        self.rutas = (ruta("p.json"), ruta("d.json"))

    def pedir(self, **kw):
        return representantes(rutas=self.rutas, **kw)

    def test_municipio_con_varios_distritos_no_adivina(self):
        r = self.pedir(clave_entidad="15", cvegeo="15058")
        fed = r["diputacion_federal"]
        self.assertEqual(fed["estado"], "varias_posibles")
        self.assertEqual([o["distrito"] for o in fed["opciones"]], [29, 31])
        self.assertIsNone(fed["opciones"][1]["nombre"])
        self.assertIn("lugar del problema", fed["como_precisar"])

    def test_seccion_o_distrito_precisan(self):
        r = self.pedir(clave_entidad="15", cvegeo="15058", seccion="0100")
        self.assertEqual(r["diputacion_federal"]["opciones"][0]["nombre"], "Persona D")
        self.assertEqual(r["diputacion_local"]["estado"], "distrito_sin_nombre")
        r = self.pedir(clave_entidad="14", distrito_federal="Distrito 29")
        self.assertEqual(r["diputacion_federal"]["opciones"][0]["nombre"], "Persona E")

    def test_municipio_con_un_solo_distrito(self):
        r = self.pedir(clave_entidad="15", cvegeo="15045")
        self.assertEqual([o["distrito"] for o in r["diputacion_federal"]["opciones"]], [1])

    def test_manda_el_lugar_del_problema(self):
        r = self.pedir(clave_entidad="15", cvegeo="15058", seccion=300)
        self.assertEqual(r["diputacion_federal"]["estado"], "varias_posibles")
        self.assertTrue(r["avisos"])

    def test_senadurias_solo_de_la_entidad(self):
        r = self.pedir(clave_entidad="15")
        self.assertEqual([p["nombre"] for p in r["senadurias"]["opciones"]], ["Persona A"])
        self.assertEqual(r["diputacion_federal"]["estado"], "pendiente")

    def test_sin_datos_ni_ubicacion_no_inventa(self):
        r = representantes(clave_entidad="15", cvegeo="15058", rutas=("/no", "/no"))
        self.assertEqual(r["senadurias"]["opciones"], [])
        self.assertEqual(representantes()["estado"], "falta_ubicacion")

    def test_municipio_desconocido_detiene_la_importacion(self):
        ruta = os.path.join(self.tmp.name, "malo.txt")
        with open(ruta, "w") as f: f.write(TXT + "15|1|1|NO EXISTE|400\n")
        with self.assertRaises(SystemExit) as e:
            importar_distritos.main([ruta, "--corte", "x", "--fuente", "y", "--salida", ruta + ".json"])
        self.assertIn("15|NO EXISTE", str(e.exception))


class TestEnHerramientas(unittest.TestCase):
    def setUp(self):
        self.a = Almacen(":memory:"); self.addCleanup(self.a.conn.close)

    def test_competencia_y_busqueda_dicen_quien_representa(self):
        r = self.a.identificar_competencia(
            "bache en mi calle", estado="Estado de México", municipio="Nezahualcóyotl",
            distrito_federal="29")
        opcion = r["representantes"]["diputacion_federal"]["opciones"][0]
        self.assertEqual(opcion["id"], "dip-15-29")
        self.assertTrue(r["responsable"]["id"].startswith("mun-15058"))
        self.assertEqual(self.a.buscar_responsable("¿Quiénes son mis senadores?")
                         ["representantes"]["estado"], "falta_ubicacion")
        self.assertNotIn("representantes", self.a.buscar_responsable("bache"))

    def test_borrador_a_representante_pide_gestion_y_folio(self):
        b = self.a.crear_borrador("arreglar", "El bache sigue abierto", "dip-15-29")
        self.assertTrue(b["texto"].startswith("Diputación federal del distrito 29"))
        self.assertIn("gestione este asunto", b["texto"])
        self.assertIn("Folio de mi reporte", b["texto"])
        self.assertNotIn("reparación o atención de lo descrito", b["texto"])

    def test_ids_imposibles_no_se_resuelven(self):
        for id_ in ("dip-99-1", "dip-15-0", "dip-15-99", "loc-15-x", "sen-15-1", "dip-"):
            self.assertIsNone(self.a.resolver_responsable(id_), id_)

    def test_emergencia_va_primero_en_borrador_y_caso(self):
        for r in (self.a.crear_borrador("reportar", "huele a gas en mi casa"),
                  self.a.crear_caso("reportar", "Fuga", "huele a gas en mi casa")):
            self.assertEqual(next(iter(r)), "emergencia")
            self.assertEqual(r["emergencia"]["telefonos"][0]["numero"], "911")


class TestValidar(unittest.TestCase):
    def test_acepta_y_rechaza(self):
        self.assertEqual(validar(PADRON)[0], [])
        base = PADRON["diputaciones_federales"][0]
        for cambio in ({"partido": "X"}, {"fuente_url": "https://es.wikipedia.org/x"}, {"distrito": None},
                       {"email": "a@gmail.com", "email_fuente_url": F["fuente_url"]},
                       {"email": "a@diputados.gob.mx"}, {"verificado_en": None}):
            self.assertTrue(validar({"diputaciones_federales": [{**base, **cambio}]})[0], cambio)
        self.assertTrue(validar({"diputaciones_federales": [base, base]})[0])


if __name__ == "__main__":
    unittest.main()
