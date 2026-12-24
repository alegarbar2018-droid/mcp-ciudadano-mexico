import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import aplicar_verificacion as av
import build_catalogo_nacional as bc


def registro(**kw):
    r = {"id": "mun-18017", "veredicto": "cambio", "titular": "Ana Pérez Ruiz", "rol": "Presidenta Municipal",
         "fuente_url": "https://www.tepic.gob.mx/cabildo", "email": None, "email_fuente_url": None,
         "verificacion": {"titular_verificado": True, "titular_cita": "Presidenta Municipal ANA PEREZ RUIZ",
                          "email_verificado": False, "email_cita": None}}
    v = kw.pop("v", {})
    r.update(kw); r["verificacion"].update(v)
    return r


class TestRevisar(unittest.TestCase):
    def test_aprueba_solo_con_fuente_oficial_y_cita(self):
        self.assertEqual(av.revisar(registro(), set())[0]["titular"], "Ana Pérez Ruiz")
        for malo in (registro(veredicto="contradictorio"),
                     registro(fuente_url="https://periodico.mx/nota"),
                     registro(fuente_url="https://gob.mx.sitio-falso.com/x"),
                     registro(v={"titular_verificado": False}),
                     registro(v={"titular_cita": "Presidenta Municipal"}),
                     {**registro(), "verificacion": None}):
            ok, no = av.revisar(malo, set())
            self.assertEqual(ok, {}); self.assertTrue(no)

    def test_correo(self):
        base = dict(email_fuente_url="https://tepic.gob.mx/d")
        ok, _ = av.revisar(registro(email="presidencia@tepic.gob.mx", **base,
            v={"email_verificado": True, "email_cita": "Correo: Presidencia@tepic.gob.mx"}), set())
        self.assertEqual(ok["email"], "presidencia@tepic.gob.mx")
        for correo, cita in (("ana@gmail.com", "ana@gmail.com"), ("x@tepic.gob.mx", "sin correo")):
            ok, no = av.revisar(registro(email=correo, **base,
                v={"email_verificado": True, "email_cita": cita}), set())
            self.assertNotIn("email", ok); self.assertTrue(no)

    def test_escribe_fragmento_y_rechaza_ids_ajenos(self):
        with tempfile.TemporaryDirectory() as t:
            ent, sal, rep = (os.path.join(t, x) for x in ("r.json", "f.json", "p.json"))
            with open(ent, "w") as f:
                json.dump([{"lote": "x", "registros": [registro(), registro(id="ent-18-salud"),
                    registro(id="ent-18-salud-nota-dummy"), registro(id="mun-99999")]},
                    {"lote": "y", "registros": None}], f)
            av.main([ent, "--fecha", "2026-12-24", "--salida", sal, "--reporte", rep])
            with open(sal) as f: regs = json.load(f)["registros"]
            with open(rep) as f: self.assertEqual(len(json.load(f)), 2)
        self.assertEqual(set(regs), {"mun-18017", "ent-18-salud"})
        self.assertEqual(regs["ent-18-salud"]["temas"], ["salud"])


class TestCambioDeTitular(unittest.TestCase):
    def test_no_hereda_datos_de_la_persona_anterior(self):
        def nodo(email):
            n = bc.nodo_base(id="mun-1", titular="Norma Bustamante", foto={"verificada": True})
            n["contacto"].update(email=email, email_estado="verificado"); return n
        ov = {"titular": "Ana Pérez", "fuente": "f", "fuente_url": "u", "verificado_en": "2026-12-24"}
        n = nodo("nbustamante@x.gob.mx"); bc.aplicar_verificado(n, ov)
        self.assertIsNone(n["contacto"]["email"]); self.assertFalse(n["foto"]["verificada"])
        n = nodo("oficialia@x.gob.mx"); bc.aplicar_verificado(n, ov)
        self.assertEqual(n["contacto"]["email"], "oficialia@x.gob.mx")


if __name__ == "__main__":
    unittest.main()
