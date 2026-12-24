import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import aplicar_verificacion as av
import fuentes

RAIZ = os.path.join(os.path.dirname(__file__), "..")
FECHA = "2026-12-30"


def revisar(r, nodo=None, fecha=FECHA):
    return av.revisar(r, nodo or {}, fecha)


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
        self.assertEqual(revisar(registro())[0]["titular"], "Ana Pérez Ruiz")
        for malo in (registro(veredicto="contradictorio"),
                     registro(fuente_url="https://periodico.mx/nota"),
                     registro(fuente_url="https://gob.mx.sitio-falso.com/x"),
                     registro(v={"titular_verificado": False}),
                     registro(v={"titular_cita": "Presidenta Municipal"}),
                     {**registro(), "verificacion": None}):
            ok, motivos = revisar(malo)
            self.assertEqual(ok, {})
            self.assertTrue(motivos)

    def test_un_sitio_del_catalogo_no_se_vuelve_oficial_por_estar_ahi(self):
        """Antes bastaba que el dominio fuera el 'sitio' de algún nodo."""
        self.assertEqual(revisar(registro(fuente_url="https://congresomich.site/x"))[0], {})

    def test_correo(self):
        ok, _ = revisar(con_correo(cita="Correo: Presidencia@tepic.gob.mx"))
        self.assertEqual(ok["email"], "presidencia@tepic.gob.mx")
        for malo in (con_correo("ana@gmail.com"),
                     con_correo("x@tepic.gob.mx", cita="sin correo")):
            ok, motivos = revisar(malo)
            self.assertNotIn("email", ok)
            self.assertTrue(motivos)

    def rechaza(self, r, motivo, nodo=None):
        ok, motivos = revisar(r, nodo)
        self.assertIn(motivo, " | ".join(motivos))
        return ok

    def test_el_correo_debe_constar_completo(self):
        cita = "Unidad unidad.transparencia@tepic.gob.mx."
        for correo in ("transparencia@tepic.gob.mx",
                       "unidad.transparencia@tepic.gob",
                       "unidad.transparencia@gob.mx"):
            self.rechaza(con_correo(correo, cita=cita), "correo:")
        ok, _ = revisar(con_correo("unidad.transparencia@tepic.gob.mx",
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
        ok, _ = revisar(registro(v={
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
        ok, _ = revisar(con_correo(email_uso="general"), nodo)
        self.assertEqual(ok["email_uso"], "general")
        # El mismo correo conserva el uso que ya constaba.
        ok, _ = revisar(con_correo("Atencion@tepic.gob.mx"), nodo)
        self.assertEqual(ok["email_uso"], "atencion_ciudadana")

    def test_el_correo_de_un_titular_rechazado_no_entra(self):
        nodo = {"titular": "Luis Soto Mora"}
        sin_nombre = {"titular_verificado": False}
        for uso, entra in ((None, False), ("titular", False),
                           ("general", True)):
            r = con_correo(email_uso=uso)
            r["verificacion"].update(sin_nombre)
            ok, motivos = revisar(r, nodo)
            self.assertEqual("email" in ok, entra)
            self.assertEqual("depende de un titular" in str(motivos),
                             not entra)
        r = con_correo()
        r["verificacion"].update(sin_nombre)
        self.assertIn("email", revisar(r, {"titular": r["titular"]})[0])

    def test_con_suplencia_registrada_decide_una_persona(self):
        """Confirmar al titular no prueba que su licencia terminó."""
        nodo = {"titular": "Ana Pérez Ruiz",
                "en_funciones": {"nombre": "Luis Soto Mora"}}
        self.assertEqual(self.rechaza(registro(), "suplencia", nodo), {})

    def test_otra_persona_no_hereda_el_rol(self):
        nodo = {"titular": "Luis Soto Mora", "rol": "Presidente provisional"}
        self.assertEqual(self.rechaza(registro(rol=None), "su rol", nodo), {})
        nodo["titular"] = "Ana Pérez Ruiz"
        ok, _ = revisar(registro(rol=None), nodo)
        self.assertEqual(ok["rol"], "Presidente provisional")

    def test_un_documento_de_un_anio_anterior_lo_decide_una_persona(self):
        """Un correo de 2023 se publicaba como verificado hoy."""
        vieja = "https://tepic.gob.mx/uploads/2023/directorio.pdf"
        for datos, v in (({"email_fuente_url": vieja}, {}),
                         ({}, {"email_fecha": "2023-05-02"}),
                         ({"titular": None, "fecha_fuente": "2023"}, {})):
            with self.subTest(datos=datos, v=v):
                r = con_correo(email_uso="general")
                r.update(datos)
                r["verificacion"].update(v)
                ok = self.rechaza(
                    r, "correo: la fuente es de un año anterior (2023)")
                self.assertNotIn("email", ok)
        for datos, v in (({"fuente_url": vieja}, {}),
                         ({}, {"titular_fecha": "2023"}),
                         ({"fecha_fuente": "mayo de 2023"}, {})):
            with self.subTest(datos=datos, v=v):
                self.assertEqual(self.rechaza(
                    registro(v=v, **datos),
                    "titular: la fuente es de un año anterior (2023)"), {})

    def test_la_fecha_vieja_de_otro_documento_no_estorba(self):
        """fecha_fuente habla de la página propuesta, no de la confirmada."""
        r = con_correo(fecha_fuente="2023", email_uso="titular",
                       fuente_propuesta="https://tepic.gob.mx/boletin")
        ok, motivos = revisar(r)
        self.assertEqual(motivos, [])
        self.assertTrue(ok["titular"] and ok["email"])
        r["verificacion"].update(titular_fecha="2026-11-03",
                                 email_fecha="2026")
        self.assertEqual(revisar(r)[1], [])

    def test_el_mismo_nombre_escrito_distinto_no_es_un_relevo(self):
        """Tomarlo por otra persona borraba su correo y su teléfono."""
        def intento(antes, ahora, veredicto):
            return registro(titular=ahora, veredicto=veredicto,
                            v={"titular_cita": ahora}), {"titular": antes}
        largo = "Sergio Armando Chávez Dávalos"
        corto = "Sergio Chávez Dávalos"
        for caso in ((largo, corto, "confirma"), (largo, corto, "cambio"),
                     (corto, largo, "cambio"),
                     ("María Ruiz Soto", "Ma. Ruiz Soto", "confirma")):
            with self.subTest(caso):
                r, nodo = intento(*caso)
                self.assertEqual(self.rechaza(r, "la misma persona", nodo), {})
        r, nodo = intento(largo, "Ana Pérez Ruiz", "cambio")
        self.assertEqual(revisar(r, nodo)[1], [])


class TestFinDelEncargo(unittest.TestCase):
    """La mesa directiva de un congreso rota: hay que saber hasta cuándo."""

    def congreso(self, hasta=None, cita=None, **kw):
        return registro(id="ent-18-congreso", vigente_hasta=hasta,
                        v={"vigente_hasta_cita": cita}, **kw)

    def test_sin_fecha_de_fin_lo_decide_una_persona(self):
        ana = {"titular": "Ana Pérez Ruiz"}
        for nodo in ({}, ana, {**ana, "vigente_hasta": "2026-12-20"},
                     {"titular": "Luis Soto Mora",
                      "vigente_hasta": "2027-08-31"}):
            with self.subTest(nodo):
                ok, motivos = revisar(self.congreso(), nodo)
                self.assertEqual(ok, {})
                self.assertIn("no consta cuándo termina", motivos[0])
        vigente = {**ana, "vigente_hasta": "2027-08-31"}
        self.assertEqual(revisar(self.congreso(), vigente)[1], [])

    def test_la_fecha_entra_solo_si_la_cita_la_muestra_completa(self):
        for cita in ("del 1 de septiembre de 2026 al 31 de agosto de 2027",
                     "hasta el 31 de agosto del año 2027.", "al 31/08/2027",
                     "2026-09-01 a 2027-08-31"):
            with self.subTest(cita):
                ok, motivos = revisar(self.congreso("2027-08-31", cita))
                self.assertEqual(motivos, [])
                self.assertEqual(ok["vigente_hasta"], "2027-08-31")
        for hasta, cita in (("2027-08-31", "Segundo año de la legislatura"),
                            ("2027-08-31", "agosto de 2027"),
                            ("2027-08-31", None), ("agosto", "agosto"),
                            ("2027-08-01", "al 31 de agosto de 2027")):
            with self.subTest(hasta=hasta, cita=cita):
                self.assertEqual(revisar(self.congreso(hasta, cita))[0], {})

    def test_un_encargo_terminado_no_entra(self):
        r = self.congreso("2026-12-20", "al 20 de diciembre de 2026")
        ok, motivos = revisar(r)
        self.assertEqual(ok, {})
        self.assertIn("terminó el 2026-12-20", motivos[0])

    def test_en_otros_cargos_solo_se_descarta_la_fecha_sin_respaldo(self):
        ok, motivos = revisar(registro(vigente_hasta="2027-09-16"))
        self.assertEqual(ok["titular"], "Ana Pérez Ruiz")
        self.assertNotIn("vigente_hasta", ok)
        self.assertIn("fin del encargo", motivos[0])


class TestFusionar(unittest.TestCase):
    """Correr el workflow varias veces no debe mezclar evidencias."""

    def fusionar(self, previo, r, nodo=None, fecha=FECHA):
        return av.fusionar(previo, revisar(r)[0], nodo or {}, fecha)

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

    def test_la_fecha_de_fin_quita_la_nota_de_que_no_consta(self):
        r = registro(vigente_hasta="2027-08-31", v={
            "vigente_hasta_cita": "al 31 de agosto de 2027"})
        for nota, se_borra in (("No consta cuándo termina el encargo.", True),
                               ("Atiende de 9 a 15 horas.", False)):
            nuevo = self.fusionar({}, r, {"titular": r["titular"],
                                          "nota": nota})
            self.assertEqual(nuevo["vigente_hasta"], "2027-08-31")
            self.assertEqual("nota" in nuevo, se_borra)
            self.assertIsNone(nuevo.get("nota"))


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


# Corre el workflow con agentes simulados: el primero devuelve entrada.propone
# y el segundo entrada.verifica, igual que los registros con esquema.
SIMULADOR = """
const fs = require('fs')
const [ruta, entrada] = process.argv.slice(1)
const codigo = fs.readFileSync(ruta, 'utf8')
  .replace('export const meta', 'const meta')
const { args, propone, verifica } = JSON.parse(entrada)
const AsyncFunction = (async () => {}).constructor
const exige = (esquema, registros) => {
  const campos = esquema.properties.registros.items
  for (const r of registros) {
    for (const k of campos.required) if (!(k in r)) throw Error('falta ' + k)
    for (const k in r) if (!campos.properties[k]) throw Error('sobra ' + k)
  }
  return { registros }
}
const agent = async (_, o) =>
  exige(o.schema, o.phase === 'Descubrir' ? propone : verifica)
const pipeline = (xs, ...pasos) => Promise.all(xs.map(async x => {
  let r = x
  for (const paso of pasos) r = await paso(r, x)
  return r
}))
new AsyncFunction('args', 'agent', 'pipeline', 'log', codigo)(
  args, agent, pipeline, () => {})
  .then(r => console.log(JSON.stringify(r)))
"""
WORKFLOW = os.path.join(RAIZ, ".claude", "workflows",
                        "funcionarios-por-estado.js")


class TestWorkflow(unittest.TestCase):
    def test_los_agentes_dicen_para_que_sirve_cada_correo(self):
        with open(WORKFLOW, encoding="utf-8") as f:
            codigo = f.read()
        usos = re.search(r"const USOS = \[(.*?)\]", codigo)[1]
        self.assertEqual(re.findall(r"'(\w+)'", usos),
                         list(fuentes.USOS_EMAIL))
        exigidos = re.findall(r"required: \['id'.*?\]", codigo)
        self.assertEqual(len(exigidos), 2)
        for lista in exigidos:
            self.assertIn("'email_uso'", lista)
            self.assertIn("'vigente_hasta'", lista)
        for campo in ("titular_fecha", "email_fecha", "vigente_hasta_cita"):
            self.assertIn(f"'{campo}'", exigidos[1])

    def simular(self, propone, verifica):
        """Lo que entrega el workflow para un registro de un congreso."""
        id_ = "ent-18-congreso"
        propuesta = {
            "id": id_, "veredicto": "nuevo", "titular": "Ana Pérez Ruiz",
            "rol": "Presidenta de la Mesa Directiva", "cita": None,
            "fuente_url": "https://x.gob.mx/boletin", "fecha_fuente": None,
            "vigente_hasta": None, "fuentes_alternas": [], "relevo": "",
            "email": "atencion@x.gob.mx", "email_cita": None,
            "email_fuente_url": "https://x.gob.mx/contacto",
            "email_uso": "atencion_ciudadana", "nota": None, **propone}
        revision = {
            "id": id_, "titular_verificado": True, "titular_fecha": None,
            "titular_fuente": "https://x.gob.mx/mesa",
            "titular_cita": "Ana Pérez Ruiz, Presidenta",
            "vigencia": "vigente", "vigencia_motivo": "",
            "vigente_hasta": "2027-08-31",
            "vigente_hasta_cita": "al 31 de agosto de 2027",
            "email_verificado": True, "email_fecha": None,
            "email_fuente": "https://x.gob.mx/contacto",
            "email_cita": "atencion@x.gob.mx",
            "email_uso": "atencion_ciudadana", "motivo": "", **verifica}
        lote = {"lote": "18-estatal", "estado": "Nayarit", "clave": "18",
                "ruta": "x", "registros": 1, "ids": [id_]}
        entrada = {"args": {"hoy": FECHA, "abrir": True, "lotes": [lote]},
                   "propone": [propuesta], "verifica": [revision]}
        r = subprocess.run(
            ["node", "-e", SIMULADOR, WORKFLOW, json.dumps(entrada)],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return json.loads(r.stdout)[0]["registros"][0]

    @unittest.skipUnless(shutil.which("node"), "necesita Node")
    def test_del_workflow_entra_lo_actual_y_lo_viejo_va_a_revision(self):
        ok, motivos = revisar(self.simular({"fecha_fuente": "2023"}, {}))
        self.assertEqual(motivos, [])
        self.assertEqual((ok["fuente_url"], ok["email"], ok["vigente_hasta"]),
                         ("https://x.gob.mx/mesa", "atencion@x.gob.mx",
                          "2027-08-31"))
        ok, motivos = revisar(self.simular({"vigente_hasta": "2027-08-31"}, {
            "titular_fecha": "2024-10-01", "email_fecha": "2023"}))
        self.assertEqual(ok, {})
        self.assertEqual(motivos, [
            "titular: la fuente es de un año anterior (2024)",
            "correo: la fuente es de un año anterior (2023)"])
        # La fecha que propuso el primer agente no basta sin confirmar.
        ok, motivos = revisar(self.simular({"vigente_hasta": "2027-08-31"}, {
            "vigente_hasta": None, "vigente_hasta_cita": None}))
        self.assertNotIn("titular", ok)
        self.assertIn("no consta cuándo termina", motivos[0])


if __name__ == "__main__":
    unittest.main()
