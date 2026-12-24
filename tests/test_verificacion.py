import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import aplicar_verificacion as av

FECHA = "2026-12-30"


def registro(**kw):
    r = {"id": "mun-18017", "veredicto": "cambio",
         "titular": "Ana Pérez Ruiz", "rol": "Presidenta Municipal",
         "fuente_url": "https://www.tepic.gob.mx/cabildo",
         "email": None, "email_fuente_url": None,
         "verificacion": {
             "titular_verificado": True,
             "titular_cita": "Presidenta Municipal ANA PEREZ RUIZ",
             "email_verificado": False, "email_cita": None}}
    v = kw.pop("v", {})
    r.update(kw)
    r["verificacion"].update(v)
    return r


def con_correo(correo="presidencia@tepic.gob.mx", cita=None, **kw):
    return registro(email=correo, email_fuente_url="https://tepic.gob.mx/d",
                    v={"email_verificado": True, "email_cita": cita or correo}, **kw)


class TestRevisar(unittest.TestCase):
    def test_aprueba_solo_con_fuente_oficial_y_cita(self):
        self.assertEqual(av.revisar(registro())[0]["titular"], "Ana Pérez Ruiz")
        for malo in (registro(veredicto="contradictorio"),
                     registro(fuente_url="https://periodico.mx/nota"),
                     registro(fuente_url="https://gob.mx.sitio-falso.com/x"),
                     registro(v={"titular_verificado": False}),
                     registro(v={"titular_cita": "Presidenta Municipal"}),
                     {**registro(), "verificacion": None}):
            ok, motivos = av.revisar(malo)
            self.assertEqual(ok, {})
            self.assertTrue(motivos)

    def test_un_sitio_del_catalogo_no_se_vuelve_oficial_por_estar_ahi(self):
        """Antes bastaba que el dominio fuera el 'sitio' de algún nodo."""
        self.assertEqual(av.revisar(registro(fuente_url="https://congresomich.site/x"))[0], {})

    def test_correo(self):
        ok, _ = av.revisar(con_correo(cita="Correo: Presidencia@tepic.gob.mx"))
        self.assertEqual(ok["email"], "presidencia@tepic.gob.mx")
        for malo in (con_correo("ana@gmail.com"),
                     con_correo("x@tepic.gob.mx", cita="sin correo")):
            ok, motivos = av.revisar(malo)
            self.assertNotIn("email", ok)
            self.assertTrue(motivos)


class TestFusionar(unittest.TestCase):
    """Correr el workflow varias veces no debe mezclar evidencias."""

    def fusionar(self, previo, r, nodo=None, fecha=FECHA):
        return av.fusionar(previo, av.revisar(r)[0], nodo or {}, fecha)

    def test_confirmar_solo_el_correo_no_vuelve_a_fechar_al_titular(self):
        previo = self.fusionar({}, registro(), fecha="2026-01-01")
        nuevo = self.fusionar(previo, con_correo(titular=None))
        self.assertEqual(nuevo["titular"], "Ana Pérez Ruiz")
        self.assertEqual(nuevo["verificado_en"], "2026-01-01")
        self.assertEqual(nuevo["contacto"]["email_verificado_en"], FECHA)

    def test_otra_persona_no_hereda_el_correo(self):
        previo = self.fusionar({"nombre": "Secretaría", "estado": "Nayarit",
                                "temas": ["salud"]}, con_correo())
        self.assertIn("contacto", previo)
        nuevo = self.fusionar(previo, registro(
            titular="Luis Soto Mora", v={"titular_cita": "Luis Soto Mora"}))
        self.assertNotIn("contacto", nuevo)
        self.assertEqual(nuevo["nombre"], "Secretaría")

    def test_correo_confirmado_antes_sigue_si_la_persona_es_la_misma(self):
        nodo = {"titular": "Ana Pérez Ruiz"}
        previo = self.fusionar({}, con_correo(titular=None), nodo)
        self.assertIn("contacto", self.fusionar(previo, registro(), nodo))

    def test_reconfirmar_borra_solo_una_vigencia_vencida(self):
        for hasta, queda in (("2026-12-20", True), ("2027-05-01", False)):
            nodo = {"titular": "Ana Pérez Ruiz", "vigente_hasta": hasta}
            nuevo = self.fusionar({}, registro(), nodo)
            self.assertEqual("vigente_hasta" in nuevo, queda)
            self.assertIsNone(nuevo.get("vigente_hasta"))


class TestProcesar(unittest.TestCase):
    def test_avisa_si_un_correo_confirmado_no_puede_entrar(self):
        catalogo = {"nodos_federales_estatales": [], "municipios": [],
                    "entidades": {"18": "Nayarit"}}
        lote = {"registros": [{**con_correo(titular=None), "id": "ent-18-educacion"}]}
        registros, pendientes, _, _ = av.procesar([lote], catalogo, {}, FECHA)
        self.assertEqual(registros, {})
        self.assertIn("correo confirmado, sin cargar", pendientes[0]["motivos"][0])


class TestMain(unittest.TestCase):
    def test_escribe_fragmento_y_rechaza_ids_ajenos(self):
        with tempfile.TemporaryDirectory() as t:
            entrada, salida, reporte = (
                os.path.join(t, x) for x in ("r.json", "f.json", "p.json"))
            with open(entrada, "w") as f:
                json.dump([{"lote": "x", "registros": [
                    registro(), registro(id="ent-18-salud"),
                    registro(id="ent-18-salud-nota-dummy"),
                    registro(id="mun-99999")]},
                    {"lote": "y", "registros": None}], f)
            av.main([entrada, "--fecha", FECHA, "--salida", salida,
                     "--reporte", reporte])
            with open(salida) as f:
                registros = json.load(f)["registros"]
            with open(reporte) as f:
                self.assertEqual(len(json.load(f)), 2)
        self.assertEqual(set(registros), {"mun-18017", "ent-18-salud"})
        self.assertEqual(registros["ent-18-salud"]["temas"], ["salud"])


if __name__ == "__main__":
    unittest.main()
