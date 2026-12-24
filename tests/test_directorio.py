"""Pedir por transparencia quién atiende y su correo, si no consta."""

import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from mcp_ciudadano_mexico import escritos, senales
from mcp_ciudadano_mexico.catalogo import estado_correo, leer_json
from mcp_ciudadano_mexico.directorio import PERIODICOS
from mcp_ciudadano_mexico.server import HERRAMIENTAS_REMOTAS, ServidorMCP
from mcp_ciudadano_mexico.store import Almacen, ErrorDominio
from mcp_ciudadano_mexico.territorio import ESTADOS

TIZAYUCA = {"estado": "Hidalgo", "municipio": "Tizayuca"}


class ConAlmacen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Almacen(":memory:")
        cls.addClassCleanup(cls.a.cerrar)

    def solicitar(self, **datos):
        """La solicitud, cuando ya se investigó sin resultado."""
        return self.a.solicitar_directorio(
            busqueda_previa="Abrí su sitio y no trae directorio.", **datos)


class InvestigarPrimeroTest(ConAlmacen):
    def investigar(self, **datos):
        r = self.a.solicitar_directorio(**datos)
        self.assertIsNone(r["texto"])
        self.assertIn("No detengas tu carta", r["tu_carta"])
        return r["investigar_primero"]

    def test_antes_de_la_solicitud_dice_como_investigar(self):
        r = self.investigar(cargo="Dirección de Obras Públicas", **TIZAYUCA)
        self.assertEqual(r["falta"], ["nombre", "correo"])
        self.assertIn("qué área", r["pasos"][0])
        for busqueda in r["busquedas"]:
            self.assertIn("Tizayuca Hidalgo", busqueda)
        self.assertIn("Obras Públicas", r["busquedas"][0])
        self.assertIn("busqueda_previa", r["si_no_es_concluyente"])
        self.assertIn("deducido", " ".join(r["no_basta"]))
        self.assertIn(PERIODICOS["13"]["url"],
                      [p["url"] for p in r["donde_buscar"]])

    def test_a_quien_se_elige_no_se_le_busca_nombramiento(self):
        r = self.investigar(responsable_id="loc-13-16")
        self.assertIn("legislatura actual", r["pasos"][0])
        self.assertNotIn("nombramiento", " ".join(
            r["pasos"] + r["busquedas"]))

    def test_tambien_sirve_para_comprobar_un_correo_dudoso(self):
        contacto = self.a.resolver_responsable("dip-13-7")["contacto"]
        self.assertEqual(estado_correo(contacto), "por_reverificar")
        dudoso = self.investigar(
            responsable_id="dip-13-7")["correo_por_comprobar"]
        self.assertIn("@", dudoso["correo"])
        self.assertTrue(dudoso["fuente_url"].startswith("https://"))
        firme = self.investigar(responsable_id="ent-02-congreso")
        self.assertNotIn("correo_por_comprobar", firme)

    def test_lo_que_se_busco_no_sale_en_la_solicitud(self):
        r = self.solicitar(**TIZAYUCA)
        self.assertNotIn("no trae directorio", r["texto"])
        self.assertIn("no trae directorio", r["busqueda_previa"])
        self.assertNotIn(escritos.AVISO_BUSCA_ANTES, r["avisos"])
        self.assertIsNone(self.a.solicitar_directorio(
            busqueda_previa="  ", **TIZAYUCA)["texto"])

    def test_pedirlo_con_sus_palabras_recuerda_buscar_antes(self):
        r = self.a.crear_borrador(
            "informacion", "quién es el director de obras y su correo",
            delicado=False, **TIZAYUCA)
        self.assertIn(escritos.AVISO_BUSCA_ANTES, r["avisos"])


class SolicitudTest(ConAlmacen):
    def test_pide_los_datos_del_cargo_con_su_ley(self):
        r = self.solicitar(
            cargo="Dirección de Obras Públicas", **TIZAYUCA)
        texto = r["texto"]
        self.assertTrue(texto.startswith(
            "Unidad de Transparencia\nAyuntamiento de Tizayuca\n"))
        for dato in ("Dirección de Obras Públicas", "Nombre completo",
                     "correo electrónico", "domicilio para recibir "
                     "correspondencia", "todos oficiales", "folio",
                     "artículo 65, fracción VI", "No pido datos personales"):
            self.assertIn(dato, texto)
        self.assertEqual(r["destinatarios"]["con_copia"], [])
        self.assertEqual(r["preguntas"], [])
        self.assertNotIn("para_el_asistente", r)
        normas = " ".join(x["norma"] for x in r["por_que_estas_leyes"])
        self.assertIn("Artículo 6o.", normas)
        self.assertIn("Artículo 65", normas)

    def test_solo_queda_por_llenar_a_donde_contestan(self):
        # El nombre no es requisito, y nadie debe creer que sí.
        texto = self.solicitar(**TIZAYUCA)["texto"]
        self.assertEqual(re.findall(r"\[[^\]]+\]", texto),
                         ["[correo o teléfono para recibir la respuesta]"])
        firmado = self.solicitar(
            nombre_solicitante="Ana Ruiz", **TIZAYUCA)["texto"]
        self.assertTrue(firmado.endswith("Ana Ruiz"))

    def test_la_contesta_quien_tiene_unidad_de_transparencia(self):
        for id_, institucion in (
                ("loc-13-16", "Congreso del Estado de Hidalgo"),
                ("mun-15058-area-alumbrado", "Ayuntamiento de Nezahualcóyotl"),
                ("cfe", "Comisión Federal de Electricidad (CFE)")):
            r = self.solicitar(responsable_id=id_)
            self.assertEqual(r["institucion"], institucion)
        local = self.solicitar(responsable_id="loc-13-16")
        self.assertIn("Diputación local del distrito 16", local["texto"])

    def test_sin_institucion_dice_que_falta(self):
        for datos in ({}, {"estado": "Hidalgo"}, {"cargo": "alumbrado"},
                      {"responsable_id": "transparencia-pueblo"},
                      {"responsable_id": "mun-ayuntamiento-generico"},
                      {"responsable_id": "estado-mexicano"}):
            with self.subTest(datos=datos), self.assertRaisesRegex(
                    ErrorDominio, "a qué institución"):
                self.solicitar(**datos)

    def test_un_cargo_no_parte_la_lista(self):
        r = self.solicitar(cargo="Obras;\nAlumbrado", **TIZAYUCA)
        self.assertIn("Obras Alumbrado", r["texto"])
        self.assertIn("\n4. ", r["texto"])
        self.assertNotIn("\n5. ", r["texto"])

    def test_dice_donde_buscar_y_que_la_carta_no_espera(self):
        r = self.solicitar(responsable_id="loc-13-16")
        espera = r["mientras_contestan"]
        self.assertIn("No detengas tu carta", espera["tu_carta"])
        self.assertIn(PERIODICOS["13"]["url"],
                      [p["url"] for p in espera["donde_buscar"]])
        federal = self.solicitar(responsable_id="cfe")
        self.assertEqual(
            len(federal["mientras_contestan"]["donde_buscar"]), 2)

    def test_avisa_si_ya_consta(self):
        r = self.solicitar(responsable_id="mun-15058")
        consta = self.a._datos_por_pedir("mun-15058") is None
        self.assertEqual(consta, any("ya tiene nombre" in a
                                     for a in r["avisos"]))

    def test_se_puede_guardar_igual_como_caso(self):
        r = self.solicitar(responsable_id="ent-13")
        caso = self.a.crear_caso(
            tipo="informacion", titulo="Directorio", delicado=False,
            descripcion="Directorio", responsable_id="ent-13",
            que_pide=r["que_pide"])
        self.assertIn("artículo 65, fracción VI", json.dumps(
            caso, ensure_ascii=False))


class OfrecerloTest(ConAlmacen):
    def test_la_orientacion_dice_que_datos_faltan(self):
        r = self.a.identificar_competencia("hay un bache", **TIZAYUCA)
        self.assertEqual(r["datos_por_pedir"]["no_consta"], {
            "mun-13069": "nombre y correo", "loc-13-16": "nombre y correo"})
        self.assertIn("solicitar_directorio", r["datos_por_pedir"]["como"])
        b = self.a.crear_borrador("arreglar", "hay un bache", delicado=False,
                                  **TIZAYUCA)
        self.assertIn("mun-13069", b["datos_por_pedir"]["no_consta"])
        self.assertIn("solicitar_directorio", self.a.buscar_responsable(
            **TIZAYUCA)["datos_por_pedir"])

    def test_no_distrae_en_un_peligro_ni_en_algo_delicado(self):
        for texto, tema in (("mi vecino golpea a su esposa", None),
                            ("me piden mordida", "corrupcion")):
            r = self.a.identificar_competencia(texto, tema=tema, **TIZAYUCA)
            self.assertNotIn("datos_por_pedir", r)
        b = self.a.crear_borrador(
            "reportar", "El inspector me pidió dinero", delicado=True,
            quiere_denunciar=True, **TIZAYUCA)
        self.assertNotIn("datos_por_pedir", b)

    def test_no_se_ofrece_si_el_dato_consta(self):
        for id_ in self.a._personas_por_id:
            ficha = self.a.resolver_responsable(id_)
            faltan = self.a._datos_por_pedir(id_)
            if ficha["titular"] and faltan:
                self.assertEqual(faltan["no_consta"][id_], "correo")

    def test_el_servidor_publico_la_tiene_y_no_pide_el_problema(self):
        self.assertIn("solicitar_directorio", HERRAMIENTAS_REMOTAS)
        tools = ServidorMCP(remoto=True).procesar(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        tool = next(t for t in tools["result"]["tools"]
                    if t["name"] == "solicitar_directorio")
        self.assertEqual(set(tool["inputSchema"]["properties"]), {
            "responsable_id", "cargo", "estado", "municipio",
            "busqueda_previa", "nombre_solicitante"})


class PedidoConSusPalabrasTest(ConAlmacen):
    def test_reconoce_cuando_solo_quiere_saber_quien(self):
        for texto in ("quién es el director de obras públicas y su correo",
                      "necesito el correo del regidor de parques",
                      "cómo se llama la encargada de alumbrado",
                      "el directorio del ayuntamiento"):
            self.assertTrue(senales.pide_directorio(texto), texto)
        for texto in ("cuánto gana el director de obras",
                      "cuánto costó la obra y quién es el responsable",
                      "quién es el director que firmó el contrato",
                      "copia del permiso de la gasolinera", "", None):
            self.assertFalse(senales.pide_directorio(texto), texto)

    def test_la_ley_del_directorio_no_sale_en_otras_solicitudes(self):
        r = self.a.crear_borrador(
            "informacion", "cuánto costó el puente", delicado=False,
            **TIZAYUCA)
        self.assertNotIn("artículo 65", r["texto"])
        self.assertNotIn("Artículo 65", json.dumps(
            r["por_que_estas_leyes"], ensure_ascii=False))
        self.assertIn("¿De qué fechas quieres la información?",
                      r["preguntas"])


class PeriodicosTest(unittest.TestCase):
    def test_estan_las_32_entidades_en_sitios_de_gobierno(self):
        self.assertEqual(set(PERIODICOS), set(ESTADOS))
        for clave, datos in PERIODICOS.items():
            for url in filter(None, (datos["url"], datos.get("otra"))):
                self.assertRegex(url, r"^https?://[\w.-]+\.gob\.mx(?:/|$)",
                                 clave)
            self.assertLessEqual(set(datos), {"url", "otra"})
        archivo = leer_json("periodicos_oficiales.json")
        self.assertIn("diputados.gob.mx", archivo["fuente_url"])
        self.assertIn("legismex", archivo["cotejo"])


if __name__ == "__main__":
    unittest.main()
