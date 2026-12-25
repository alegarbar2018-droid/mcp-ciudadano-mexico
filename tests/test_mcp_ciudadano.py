import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from mcp_ciudadano_mexico.server import ServidorMCP, TOOLS
from mcp_ciudadano_mexico.store import Almacen, ErrorDominio


class TestDominio(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.almacen = Almacen(os.path.join(self.tmp.name, "casos.sqlite3"))

    def tearDown(self):
        self.almacen.conn.close()
        self.tmp.cleanup()

    def test_buscar_e_identificar(self):
        r = self.almacen.buscar_responsable(consulta="agua", nivel="federal")
        self.assertGreaterEqual(r["total"], 1)
        c = self.almacen.identificar_competencia(
            "Hay una fuga de agua y el drenaje está tapado en mi calle",
            estado="Estado de México", municipio="Nezahualcóyotl")
        self.assertEqual(c["nivel"], "municipal")
        self.assertEqual(c["responsable"]["titular"], "Ricardo Armando Ordiano Pérez")

    def test_flujo_completo_y_acuse_no_cuenta(self):
        caso = self.almacen.crear_caso(
            "arreglar", "Alumbrado apagado", "Tres luminarias apagadas",
            tema="alumbrado", responsable_id="mun-ayuntamiento-generico",
            estado="Estado de México", municipio="Nezahualcóyotl",
            idempotency_key="k-1")
        repetido = self.almacen.crear_caso(
            "arreglar", "Alumbrado apagado", "Tres luminarias apagadas",
            tema="alumbrado", responsable_id="mun-ayuntamiento-generico",
            estado="Estado de México", municipio="Nezahualcóyotl",
            idempotency_key="k-1")
        self.assertEqual(caso["id"], repetido["id"])

        with self.assertRaises(ErrorDominio):
            self.almacen.registrar_envio(caso["id"], "oficialía de partes",
                                         confirmacion_humana=False)
        enviado = self.almacen.registrar_envio(
            caso["id"], "oficialía de partes", folio="F-123",
            confirmacion_humana=True, idempotency_key="env-1")
        self.assertEqual(enviado["estado_caso"], "enviado")

        acuse = self.almacen.registrar_respuesta(
            caso["id"], "acuse_automatico", "Recibido")
        self.assertFalse(acuse["cuenta_como_respuesta_valida"])
        stats = self.almacen.estadisticas_publicas()
        self.assertEqual(stats["totales"]["enviados"], 1)
        self.assertEqual(stats["totales"]["respondidos_validos"], 0)
        self.assertEqual(stats["totales"]["tasa_respuesta"], 0.0)

        respuesta = self.almacen.registrar_respuesta(
            caso["id"], "respuesta_sustantiva",
            "Se programó la reparación para el viernes")
        self.assertTrue(respuesta["cuenta_como_respuesta_valida"])
        stats = self.almacen.estadisticas_publicas()
        self.assertEqual(stats["totales"]["respondidos_validos"], 1)
        self.assertEqual(stats["totales"]["tasa_respuesta"], 1.0)
        self.assertNotIn("nombre", json.dumps(stats).lower()
                         .replace("sin datos personales", ""))

    def test_borrador_requiere_revision(self):
        b = self.almacen.crear_borrador(
            "proponer", "Crear un parque de bolsillo",
            responsable_id="mun-ayuntamiento-generico")
        self.assertTrue(b["requiere_confirmacion_humana"])
        self.assertIn("artículo 8o.", b["texto"])


class TestProtocoloMCP(unittest.TestCase):
    def test_initialize_y_tools_list(self):
        servidor = ServidorMCP(Almacen(":memory:"))
        init = servidor.procesar({"jsonrpc": "2.0", "id": 1,
                                  "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"],
                         "mcp-ciudadano-mexico")
        lista = servidor.procesar({"jsonrpc": "2.0", "id": 2,
                                   "method": "tools/list"})
        nombres = [t["name"] for t in lista["result"]["tools"]]
        self.assertEqual(nombres, [t["name"] for t in TOOLS])

    def test_stdio_real(self):
        raiz = os.path.join(os.path.dirname(__file__), "..")
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ,
                   "PYTHONPATH": os.path.join(raiz, "src"),
                   "MCP_CIUDADANO_DB": os.path.join(tmp, "casos.sqlite3")}
            entrada = "\n".join(json.dumps(m) for m in [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2024-11-05"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "estadisticas_publicas",
                            "arguments": {}}},
            ]) + "\n"
            proc = subprocess.run(
                [sys.executable, "-m", "mcp_ciudadano_mexico.server"],
                input=entrada, capture_output=True, text=True, env=env,
                timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            respuestas = [json.loads(l) for l in proc.stdout.splitlines()]
            self.assertEqual(len(respuestas), 3)
            self.assertEqual(len(respuestas[1]["result"]["tools"]), len(TOOLS))
            self.assertFalse(respuestas[2]["result"]["isError"])


if __name__ == "__main__":
    unittest.main()


class TestCompetenciaYPersonas(unittest.TestCase):
    def setUp(self):
        self.a = Almacen(":memory:")

    def test_catalogo_personas(self):
        self.assertGreaterEqual(len(self.a.personas), 240)
        r = self.a.buscar_responsable(consulta="Claudia Sheinbaum")
        self.assertEqual(r["responsables"][0]["titular"], "Claudia Sheinbaum Pardo")
        # Su foto no tiene crédito y licencia comprobados: no se ofrece.
        self.assertNotIn("foto", r["responsables"][0])

    def test_casos_ciudadanos(self):
        casos = [
            ("Hay una fuga de agua", "Estado de México", "Nezahualcóyotl", None, "agua_municipal", "Ricardo Armando Ordiano Pérez"),
            ("Luminaria apagada en Prados de Aragón", "Estado de México", "Nezahualcóyotl", "Prados de Aragón", "alumbrado", "Bulfrano Martínez Soto"),
            ("Hay un bache enorme", "Estado de México", "Nezahualcóyotl", None, "baches", "Valentín Díaz Robles"),
            ("No pasó la basura en Iztapalapa", "Ciudad de México", "Iztapalapa", None, "basura", "Aleida Alavez Ruiz"),
            ("Inseguridad y robos", "Estado de México", "Nezahualcóyotl", None, "seguridad_local", "Vicente Ramírez García"),
            ("Falta de maestros en la escuela", "Estado de México", None, None, "escuela", "Miguel Ángel Hernández Espejel"),
            ("No hay medicamento en el hospital", "Estado de México", None, None, "salud", "Celina Castañeda de la Lanza"),
            ("Transporte público, el camión no pasa", "Estado de México", None, None, "transporte", None),
            ("Un inspector del ayuntamiento me pidió mordida", "Estado de México", "Nezahualcóyotl", None, "corrupcion", "Alejandro Barrios Padilla"),
            ("Permiso de negocio y licencia de funcionamiento", "Estado de México", "Nezahualcóyotl", None, "licencias_locales", "María Guadalupe Pérez Hernández"),
            ("Ruido y música fuerte", "Estado de México", "Nezahualcóyotl", None, "ruido", "Omar Said Abad González"),
            ("Poda de árbol peligroso", "Estado de México", "Nezahualcóyotl", None, "poda", "Omar Said Abad González"),
            ("Drenaje tapado", "Estado de México", "Nezahualcóyotl", None, "drenaje", "Ricardo Armando Ordiano Pérez"),
            ("Cobro de predial", "Estado de México", "Nezahualcóyotl", None, "predial", "Sonia López Herrera"),
            ("Acta de nacimiento", "Estado de México", None, None, "registro_civil", None),
            ("Bache en carretera federal", None, None, None, "carreteras_federales", "Jesús Antonio Esteva Medina"),
            ("Apagón CFE sin luz en mi casa", None, None, None, "electricidad", "Emilia Esther Calleja Alor"),
            ("Sin internet, proveedor de internet", None, None, None, "telecom", None),
        ]
        for desc, est, mun, col, tema, titular in casos:
            with self.subTest(desc=desc):
                r = self.a.identificar_competencia(desc, estado=est, municipio=mun, colonia=col, detalle="completo")
                self.assertEqual(r["tema"], tema)
                self.assertIn(r["confianza"], ("alta", "media"))
                self.assertTrue(r["palabras_clave_detectadas"])
                self.assertTrue(r["coadyuvante"])
                self.assertTrue(r["organo_control_escalamiento"])
                self.assertTrue(r["datos_faltan"])
                self.assertTrue(r["siguiente_paso"])
                if titular:
                    self.assertEqual(r["responsable_directo_optimo"]["titular"], titular)


class TestCatalogoNacional(unittest.TestCase):
    def setUp(self):
        self.a = Almacen(":memory:")

    def test_cobertura_nacional_honesta(self):
        c = self.a.cobertura_catalogo()
        self.assertEqual(c["por_nivel"]["municipal"]["nodos"], 2478)
        self.assertEqual(c["por_nivel"]["estatal"]["nodos"], 102)
        self.assertEqual(c["por_nivel"]["federal"]["nodos"], 90)
        self.assertEqual(c["por_nivel"]["colonia"]["nodos"], 97)
        self.assertEqual(sum(v["nodos"] for v in c["municipios_por_estado"].values()), 2478)
        self.assertEqual(len(c["municipios_por_estado"]), 32)
        self.assertEqual(c["por_nivel"]["municipal"]["titular_pendiente"], 2404)
        self.assertEqual(c["por_nivel"]["municipal"]["con_cuenta_publica_verificada"], 0)
        jal = self.a.cobertura_catalogo(estado="Jalisco")
        self.assertEqual(jal["estado_consultado"]["Jalisco"]["nodos"], 125)

    def test_ejemplos_capitales_y_ruta_presion(self):
        casos = [
            ("Hay un bache", "Jalisco", "Guadalajara", "Verónica Delgadillo García"),
            ("Hay un bache", "Nuevo León", "Monterrey", "Adrián Emilio de la Garza Santos"),
            ("Basura acumulada", "Yucatán", "Mérida", "Cecilia Anunciación Patrón Laviada"),
            ("Alumbrado apagado", "Baja California", "Tijuana", "Ismael Burgueño Ruiz"),
        ]
        for desc, est, mun, titular in casos:
            with self.subTest(mun=mun):
                r = self.a.identificar_competencia(desc, estado=est, municipio=mun, detalle="completo")
                self.assertEqual(r["responsable_directo_optimo"]["titular"], titular)
                ruta = r["ruta_presion_institucional"]
                self.assertTrue(ruta["directo"])
                self.assertTrue(ruta["coadyuvante"])
                self.assertTrue(ruta["control_escalamiento"])
                self.assertEqual(ruta["etiquetas_institucionales_verificadas"], [])
                self.assertIn("pendiente_verificacion", ruta["etiquetas_estado"])
        merida = self.a.identificar_competencia("Basura acumulada", estado="Yucatán", municipio="Mérida", detalle="completo")
        self.assertEqual(merida["canal_contacto"]["email"], "cecilia.patron@merida.gob.mx")
        parque = self.a.identificar_competencia(
            "Parque descuidado, cancha destruida y vidrios rotos",
            estado="Estado de México", municipio="Nezahualcóyotl",
            colonia="Prados de Aragón", detalle="completo")
        ruta = parque["ruta_presion_institucional"]
        self.assertEqual(ruta["para"]["correo"],
                         "serviciospublicos@neza.gob.mx")
        self.assertEqual(ruta["encabezado_correo"]["para"],
                         "serviciospublicos@neza.gob.mx")
        self.assertEqual(ruta["escalamiento"]["correo"],
                         "contraloriainterna@nezahualcoyotl.gob.mx")
        self.assertIn("copias_cc", ruta)
        b = self.a.crear_borrador(
            "proponer", "Parque descuidado", tema="parques_mercados",
            estado="Estado de México", municipio="Nezahualcóyotl",
            ubicacion="Parque P. de Fresno y Tule, Prados de Aragón",
            delicado=False)
        self.assertEqual(b["destinatarios"]["copias_cc"],
                         b["destinatarios"]["con_copia"])
        self.assertEqual(b["destinatarios"]["encabezado_correo"]["cc"],
                         b["destinatarios"]["linea_cc"])
        self.assertIn("adolfopresidente@neza.gob.mx",
                      b["destinatarios"]["linea_cc"])
        # Un asunto delicado no habla de copias ni de escalar.
        b = self.a.crear_borrador(
            "reportar", "Un policía municipal me golpeó", delicado=True,
            quiere_denunciar=True, tema="derechos_humanos",
            estado="Estado de México", municipio="Nezahualcóyotl")
        self.assertEqual(b["destinatarios"]["copias_cc"], [])
        self.assertIn("sin copias",
                      b["destinatarios"]["encabezado_correo"]["nota"])

    def test_instancias_tres_poderes_ubicacion_y_tono(self):
        casos=[("Cargo no reconocido en mi tarjeta","servicios_financieros","asesoria@condusef.gob.mx"),
               ("La tienda no respetó la garantía","consumo","asesoria@profeco.gob.mx"),
               ("Perdí mi credencial para votar","elecciones","inetelmx@ine.mx"),
               ("Quiero información pública y documentos","transparencia",None)]
        for desc,tema,email in casos:
            r=self.a.identificar_competencia(desc,estado="Estado de México",municipio="Nezahualcóyotl",colonia="Prados de Aragón",codigo_postal="57179",latitud=19.5,longitud=-99.0,permiso_ubicacion=True,precision_ubicacion="exacta_pin",detalle="completo")
            self.assertEqual(r["tema"],tema); self.assertEqual(r["canal_contacto"]["email"],email)
            self.assertTrue(r["tres_poderes"]["legislativo"]["congreso_estatal"]["titular"])
            self.assertTrue(r["tres_poderes"]["judicial"]["estatal"]["titular"])
            self.assertEqual(r["ubicacion_confirmada"]["publico_agregado"]["colonia"],"Prados de Aragón")
            self.assertIn("recurso de revisión", " ".join(r["tres_poderes"]["transparencia"]["ruta"]))
        b=self.a.crear_borrador("reportar","Luminaria apagada")
        self.assertEqual(b["tono"],"cordial")
        self.assertNotIn("inconformidad",b["texto"]); self.assertIn("folio",b["texto"])

    def test_municipio_sin_titular_no_inventa(self):
        r = self.a.identificar_competencia("Hay un bache", estado="Oaxaca", municipio="San Juan Bautista Tuxtepec", detalle="completo")
        self.assertIsNone(r["responsable_directo_optimo"]["titular"])
        self.assertEqual(r["responsable_directo_optimo"]["titular_estado"], "pendiente_verificacion")
        b = self.a.buscar_responsable(consulta="Guadalajara")
        self.assertTrue(any(x.get("titular") == "Verónica Delgadillo García" for x in b["responsables"]))
