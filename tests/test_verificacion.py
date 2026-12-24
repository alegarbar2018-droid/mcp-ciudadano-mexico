import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import aplicar_verificacion as av
import fuentes

RAIZ = os.path.join(os.path.dirname(__file__), "..")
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

    def rechaza(self, r, motivo, nodo=None):
        ok, motivos = av.revisar(r, nodo)
        self.assertIn(motivo, " | ".join(motivos))
        return ok

    def test_el_correo_debe_constar_completo(self):
        cita = "Unidad unidad.transparencia@tepic.gob.mx."
        for correo in ("transparencia@tepic.gob.mx",
                       "unidad.transparencia@tepic.gob",
                       "unidad.transparencia@gob.mx"):
            self.rechaza(con_correo(correo, cita=cita), "correo:")
        ok, _ = av.revisar(con_correo("unidad.transparencia@tepic.gob.mx",
                                      cita=cita))
        self.assertTrue(ok["email"])

    def test_el_correo_debe_ser_de_un_dominio_oficial(self):
        for correo in ("tesoreria.tepic@msn.com", "contacto@evil.example"):
            self.rechaza(con_correo(correo), "dominio oficial")

    def test_un_cargo_o_una_vacante_no_es_un_nombre(self):
        for falso in ("N/A", "Vacante", "Por definir", "Sin titular",
                      "Presidente Municipal", "Hermenegildo"):
            with self.subTest(falso):
                r = registro(titular=falso, v={"titular_cita": falso})
                self.assertEqual(self.rechaza(r, "no parece un nombre"), {})

    def test_el_nombre_va_seguido_en_la_cita(self):
        for cita in ("Asistieron Ana Pérez y Luis Ruiz",
                     "PÉREZ RUIZ ANA, Presidenta Municipal"):
            r = registro(v={"titular_cita": cita})
            self.assertEqual(self.rechaza(r, "completo y seguido"), {})
        ok, _ = av.revisar(registro(v={
            "titular_cita": "Lic. ANA PÉREZ RUIZ, alcaldesa"}))
        self.assertTrue(ok)

    def test_solo_aprueba_veredictos_que_proponen_a_alguien(self):
        self.rechaza(registro(veredicto="no_encontrado"), "no propone")

    def test_no_cambia_un_correo_por_otro_que_no_sirve_para_lo_mismo(self):
        nodo = {"titular": "Ana Pérez Ruiz", "contacto": {
            "email": "atencion@tepic.gob.mx",
            "email_uso": "atencion_ciudadana"}}
        for uso in (None, "lo que sea", "transparencia", "quejas_oic"):
            with self.subTest(uso):
                ok = self.rechaza(con_correo(email_uso=uso),
                                  "reemplazaría a atencion@", nodo)
                self.assertNotIn("email", ok)
        ok, _ = av.revisar(con_correo(email_uso="general"), nodo)
        self.assertEqual(ok["email_uso"], "general")
        # El mismo correo conserva el uso que ya constaba.
        ok, _ = av.revisar(con_correo("Atencion@tepic.gob.mx"), nodo)
        self.assertEqual(ok["email_uso"], "atencion_ciudadana")

    def test_el_correo_de_un_titular_rechazado_no_entra(self):
        nodo = {"titular": "Luis Soto Mora"}
        sin_nombre = {"titular_verificado": False}
        for uso, entra in ((None, False), ("titular", False),
                           ("general", True)):
            r = con_correo(email_uso=uso)
            r["verificacion"].update(sin_nombre)
            ok, motivos = av.revisar(r, nodo)
            self.assertEqual("email" in ok, entra)
            self.assertEqual("depende de un titular" in str(motivos),
                             not entra)
        r = con_correo()
        r["verificacion"].update(sin_nombre)
        self.assertIn("email", av.revisar(r, {"titular": r["titular"]})[0])

    def test_con_suplencia_registrada_decide_una_persona(self):
        """Confirmar al titular no prueba que su licencia terminó."""
        nodo = {"titular": "Ana Pérez Ruiz",
                "en_funciones": {"nombre": "Luis Soto Mora"}}
        self.assertEqual(self.rechaza(registro(), "suplencia", nodo), {})

    def test_otra_persona_no_hereda_el_rol(self):
        nodo = {"titular": "Luis Soto Mora", "rol": "Presidente provisional"}
        self.assertEqual(self.rechaza(registro(rol=None), "su rol", nodo), {})
        nodo["titular"] = "Ana Pérez Ruiz"
        ok, _ = av.revisar(registro(rol=None), nodo)
        self.assertEqual(ok["rol"], "Presidente provisional")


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

    def test_lo_ya_aprobado_cuenta_aunque_falte_reconstruir(self):
        """Dos resultados seguidos se comparan entre sí, no con lo viejo."""
        catalogo = {"nodos_federales_estatales": [], "entidades": {},
                    "municipios": [{"id": "mun-18017",
                                    "titular": "Luis Soto Mora"}]}
        previos = av.procesar(
            [{"registros": [con_correo(email_uso="general")]}],
            catalogo, {}, FECHA)[0]
        otro = con_correo("sin.uso@tepic.gob.mx")
        registros, pendientes, cambios, _ = av.procesar(
            [{"registros": [otro]}], catalogo, previos, FECHA)
        self.assertEqual(registros["mun-18017"]["contacto"]["email"],
                         "presidencia@tepic.gob.mx")
        self.assertIn("reemplazaría", pendientes[0]["motivos"][0])
        self.assertEqual(cambios, [])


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

    def test_sin_reporte_lo_pendiente_sale_en_pantalla(self):
        with tempfile.TemporaryDirectory() as t:
            entrada = os.path.join(t, "r.json")
            with open(entrada, "w") as f:
                json.dump([{"registros": [registro(titular="Vacante")]}], f)
            pantalla = io.StringIO()
            with contextlib.redirect_stdout(pantalla):
                av.main([entrada, "--fecha", FECHA,
                         "--salida", os.path.join(t, "f.json")])
        self.assertIn("a revisión: mun-18017", pantalla.getvalue())


class TestWorkflow(unittest.TestCase):
    def test_los_agentes_dicen_para_que_sirve_cada_correo(self):
        ruta = os.path.join(RAIZ, ".claude", "workflows",
                            "funcionarios-por-estado.js")
        with open(ruta, encoding="utf-8") as f:
            codigo = f.read()
        usos = re.search(r"const USOS = \[(.*?)\]", codigo)[1]
        self.assertEqual(re.findall(r"'(\w+)'", usos),
                         list(fuentes.USOS_EMAIL))
        exigidos = re.findall(r"required: \['id'.*?\]", codigo)
        self.assertEqual(len(exigidos), 2)
        for lista in exigidos:
            self.assertIn("'email_uso'", lista)


if __name__ == "__main__":
    unittest.main()
