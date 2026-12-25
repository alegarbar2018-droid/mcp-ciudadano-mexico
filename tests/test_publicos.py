"""Lo que la autoridad ya publicó y la vigilancia entre vecinos."""

import json
import os
import re
import sys
import unittest
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(__file__))
from test_directorio import ConAlmacen as Base  # antes: también abre src

from mcp_ciudadano_mexico import publicos, senales
from mcp_ciudadano_mexico.territorio import norm

NEZA = {"estado": "Edomex", "municipio": "Neza", "delicado": False}
CLAVES = ("compromiso_publico", "contraloria_social", "debe_estar_publicado")
OBRA = "Dejaron a medias la obra de pavimentación de mi calle"


class TestDocumentos(unittest.TestCase):
    def test_cada_uno_trae_cita_enlace_oficial_y_fechas(self):
        ids = [d["id"] for d in publicos.DOCUMENTOS]
        self.assertEqual(len(ids), len(set(ids)))
        for d in publicos.DOCUMENTOS:
            with self.subTest(d["id"]):
                self.assertIn(d["tipo"], publicos.TIPOS_DE_DOCUMENTO)
                self.assertTrue(d["nombre"] and d["cita"])
                url = urlsplit(d["fuente_url"])
                self.assertEqual(url.scheme, "https")
                self.assertTrue(url.hostname.endswith(".gob.mx"))
                self.assertRegex(d["consultado_en"], r"^\d{4}-\d\d-\d\d$")
                if not d["fecha_documento"]:
                    # Si el documento no trae fecha, se avisa.
                    self.assertIn("No trae fecha", d["cuidado"])
                    continue
                self.assertRegex(d["fecha_documento"],
                                 r"^\d{4}-\d\d-\d\d$")
                self.assertLessEqual(d["fecha_documento"], d["consultado_en"])


class TestObras(unittest.TestCase):
    def test_cada_obra_dice_donde_y_que_se_hizo(self):
        for informe in publicos.OBRAS:
            url = urlsplit(informe["fuente_url"])
            self.assertTrue(url.hostname.endswith(".gob.mx"))
            lugares = [o["donde"] for o in informe["obras"]]
            self.assertEqual(len(lugares), len(set(lugares)))
            for o in informe["obras"]:
                self.assertTrue(o["se_hizo"], o["donde"])
                for nombre in o["calles"] + o["colonias"]:
                    self.assertEqual(nombre, norm(nombre))
                # Una calle con solo número se repite en otras colonias.
                if any(c.isdigit() for c in o["calles"]):
                    self.assertTrue(o["exige_colonia"], o["donde"])


class TestCarta(Base):
    def carta(self, texto, tipo="arreglar", **mas):
        return self.a.crear_borrador(tipo, texto, **{**NEZA, **mas})

    def test_el_compromiso_se_ofrece_sin_cambiar_la_carta(self):
        b = self.carta("Hay un bache enorme")
        self.assertIn("tiempo y forma",
                      b["compromiso_publico"]["para_agregar_a_la_carta"])
        self.assertNotIn("Decálogo", b["texto"])
        self.assertNotIn("nota_interna", json.dumps(b))
        self.assertNotIn("contraloria_social", b)

    def test_no_se_ofrece_donde_no_toca(self):
        for caso in (
                self.carta("Hay un bache enorme", municipio="Toluca"),
                self.carta("Hay un bache enorme", intensidad="formal"),
                self.carta("Me cobran de más en el recibo",
                           responsable_id="mun-15058-area-odapas")):
            self.assertNotIn("compromiso_publico", caso)

    def test_un_servicio_cita_el_bando_y_no_el_decalogo(self):
        for texto in ("No hay agua en mi colonia", "La luminaria no prende"):
            c = self.carta(texto)["compromiso_publico"]
            self.assertIn("artículo 215", c["nombre"])
            self.assertNotIn("temas", c)

    def test_en_un_delito_no_sale_nada(self):
        for texto in ("Un policía me pidió dinero por la obra de mi calle",
                      "Me amenazaron por quejarme de la obra pública"):
            b = self.carta(texto, "reportar", delicado=True,
                           quiere_denunciar=True)
            for clave in CLAVES:
                self.assertNotIn(clave, b, texto)

    def test_al_denunciar_corrupcion_dice_que_sigue(self):
        texto = "El director de obras del ayuntamiento me pide mordida"
        for municipio, con_guia in (("Neza", True), ("Toluca", False)):
            b = self.carta(texto, "reportar", delicado=True,
                           quiere_denunciar=True, municipio=municipio)
            sigue = b["como_sigue_tu_denuncia"]
            self.assertIn("5 días hábiles", " ".join(sigue["que_saber"]))
            self.assertEqual("guia" in sigue, con_guia)
            self.assertFalse(b["destinatarios"]["con_copia"])
        self.assertNotIn("como_sigue_tu_denuncia",
                         self.carta("Hay un bache enorme"))

    def test_una_obra_se_puede_vigilar_entre_vecinos(self):
        b = self.carta(OBRA, "reportar")
        c = b["contraloria_social"]
        self.assertIn("Ley de Coordinación Fiscal", c["leyes"][0]["norma"])
        self.assertIn("depende de cada estado", c["leyes"][0]["cuidado"])
        self.assertIn("sin validez oficial", c["formato"]["cuidado"])
        self.assertIn("tres personas", c["reglas"]["que_incluye"][0])
        self.assertIn("evaluaciones", b["debe_estar_publicado"]["cita"])
        fuera = self.carta(OBRA, "reportar", municipio="Toluca")
        self.assertNotIn("formato", fuera["contraloria_social"])
        self.assertNotIn("reglas", fuera["contraloria_social"])
        self.assertNotIn("debe_estar_publicado", fuera)

    def test_el_formato_de_reporte_solo_sale_en_su_municipio(self):
        r = self.carta(OBRA, "reportar")["contraloria_social"]["reporte"]
        self.assertIn("sin validez oficial", r["cuidado"])
        fuera = self.carta(OBRA, "reportar", municipio="Toluca")
        self.assertNotIn("reporte", fuera["contraloria_social"])

    def test_avisa_si_en_esa_calle_ya_hubo_obra(self):
        for texto, tema, donde in (
                ("Hay un bache en la calle Gavilanes", None, "Gavilanes"),
                ("Hay un bache en calle 9 de la colonia Porvenir", None,
                 "calle 9"),
                ("Se tapó el drenaje en calle Oriente 2, col. Reforma",
                 "drenaje", "Oriente 2")):
            b = self.carta(texto, tema=tema)
            o = b["obra_reciente"]
            self.assertIn(donde, o["que_es"])
            self.assertIn("Confirma", o["confirma"])
            self.assertIn("garantía", o["para_agregar_a_la_carta"])
            self.assertNotIn("garantía", b["texto"])
            self.assertNotIn("nota_interna", o)

    def test_no_confunde_una_calle_con_otra(self):
        for texto in ("Hay un bache en la calle 9",
                      "Hay un bache en calle 9 de mayo, colonia Porvenir",
                      "Hay un bache en calle 9, colonia Esperanza",
                      "Hay un bache en calle Oriente 20, colonia Reforma",
                      "Hay un bache en calle Azahar, colonia La Perla",
                      "Un caminante cayó en un bache en la colonia Aurora"):
            self.assertNotIn("obra_reciente", self.carta(texto), texto)
        self.assertNotIn("obra_reciente", self.carta(
            "Hay un bache en la calle Gavilanes", municipio="Toluca"))

    def test_un_programa_social_cita_su_ley_y_no_la_de_obras(self):
        b = self.carta("No me llegó el apoyo", "reportar",
                       tema="programas_sociales")
        ley = b["contraloria_social"]["leyes"][0]["norma"]
        self.assertIn("Artículo 69", ley)
        # El programa es federal: lo que publica Neza no lo obliga.
        self.assertNotIn("debe_estar_publicado", b)

    def test_esas_leyes_no_se_cuelan_en_la_carta(self):
        for tema in ("programas_sociales", "baches"):
            b = self.carta(OBRA, tema=tema, intensidad="formal")
            normas = " ".join(n["norma"] for n in b["por_que_estas_leyes"])
            self.assertNotRegex(normas, "Coordinación Fiscal|Artículo 69")

    def test_al_pedir_informacion_dice_que_ya_debe_estar_publicado(self):
        b = self.carta("Quiero saber las metas de los programas",
                       "informacion", responsable_id="mun-15058")
        self.assertIn("debe_estar_publicado", b)
        b = self.carta("Quiero saber cuánto costó el parque", "informacion",
                       responsable_id="mun-15058")
        self.assertNotIn("debe_estar_publicado", b)


class TestPalabras(unittest.TestCase):
    def test_solo_obras_del_gobierno(self):
        for texto in ("la obra quedó mal", "Repavimentaron y ya se hundió",
                      "abandonaron las obras del parque"):
            self.assertTrue(senales.habla_de_obra(texto), texto)
        for texto in ("fui a Obras Públicas", "la obra de mi vecino",
                      "una obra de teatro", "falta mano de obra", "", None):
            self.assertFalse(senales.habla_de_obra(texto), texto)


class TestInvestigar(Base):
    def test_pide_abrir_los_pdf(self):
        b = self.a.solicitar_directorio(responsable_id="mun-15058-area-"
                                        "obras-publicas")["investigar_primero"]
        for parte in ("PDF", "gaceta", "página", "no abriste"):
            self.assertIn(parte, b["en_los_pdf"])
        self.assertTrue(any(re.search("filetype:pdf", q)
                            for q in b["busquedas"]))


if __name__ == "__main__":
    unittest.main()
