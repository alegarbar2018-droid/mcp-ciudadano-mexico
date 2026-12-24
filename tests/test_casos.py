"""Casos: fechas, plazos, folios, resultados, privacidad y cuenta."""

import json
import os
import sqlite3
import stat
import sys
import tempfile
import threading
import unittest
from datetime import date
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from mcp_ciudadano_mexico import casos
from mcp_ciudadano_mexico.store import Almacen, ErrorDominio

HOY = date(2026, 12, 24)
GUADALAJARA = {"responsable_id": "mun-ayuntamiento-generico",
               "estado": "Jalisco", "municipio": "Guadalajara"}

# Esquema de la versión 0.5.0, tal como quedó en las bases ya creadas.
ESQUEMA_ORIGINAL = """
CREATE TABLE casos (id TEXT PRIMARY KEY, tipo TEXT NOT NULL,
    titulo TEXT NOT NULL, descripcion TEXT NOT NULL, tema TEXT, nivel TEXT,
    responsable_id TEXT, institucion TEXT, estado TEXT, municipio TEXT,
    seccion TEXT, estado_caso TEXT NOT NULL DEFAULT 'borrador',
    creado_en TEXT NOT NULL, enviado_en TEXT, folio TEXT, canal_envio TEXT,
    primera_respuesta_valida_en TEXT, resuelto_en TEXT);
CREATE TABLE eventos (id INTEGER PRIMARY KEY AUTOINCREMENT,
    caso_id TEXT NOT NULL REFERENCES casos(id), tipo TEXT NOT NULL,
    detalle TEXT NOT NULL, creado_en TEXT NOT NULL);
CREATE TABLE respuestas (id TEXT PRIMARY KEY,
    caso_id TEXT NOT NULL REFERENCES casos(id), tipo_respuesta TEXT NOT NULL,
    valida INTEGER NOT NULL, resumen TEXT, recibida_en TEXT NOT NULL);
CREATE TABLE idempotencia (clave TEXT PRIMARY KEY, operacion TEXT NOT NULL,
    huella TEXT NOT NULL, resultado TEXT NOT NULL, creado_en TEXT NOT NULL);
"""


class CasoBase(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = os.path.join(carpeta.name, "casos.sqlite3")
        self.a = self.abrir()
        reloj = mock.patch.object(casos, "_hoy", lambda: HOY)
        reloj.start()
        self.addCleanup(reloj.stop)

    def abrir(self):
        almacen = Almacen(self.ruta)
        self.addCleanup(almacen.conn.close)
        return almacen

    def caso(self, tipo="arreglar", **datos):
        datos = {**GUADALAJARA, **datos}
        return self.a.crear_caso(tipo, "Luminaria", "No enciende.",
                                 **datos)["id"]

    def enviado(self, fecha="2026-12-01", tipo="arreglar", **datos):
        folio = datos.pop("folio", None)
        caso_id = self.caso(tipo, **datos)
        self.a.registrar_envio(caso_id, "ventanilla", folio=folio,
                               confirmacion_humana=True, fecha_envio=fecha)
        return caso_id

    def totales(self, **filtros):
        return self.a.estadisticas_publicas(**filtros)["totales"]

    def contar(self, tabla):
        return self.a.conn.execute(
            f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]


class TestFechasYPlazos(CasoBase):
    def test_la_cuenta_usa_las_fechas_reales_y_no_las_de_captura(self):
        caso_id = self.enviado("2026-11-01")
        r = self.a.registrar_respuesta(caso_id, "respuesta_sustantiva",
                                       "Irán el lunes.",
                                       fecha_respuesta="2026-11-11")
        self.assertFalse(r["caso"]["fecha_envio_supuesta"])
        self.assertEqual(self.totales()["dias_medianos_respuesta"], 10)

    def test_sin_fecha_se_usa_hoy_y_se_avisa_que_es_supuesta(self):
        caso_id = self.enviado(None)
        caso = self.a.consultar_caso(caso_id)
        self.assertTrue(caso["fecha_envio_supuesta"])
        self.assertEqual(caso["seguimiento"]["dias_transcurridos"], 0)

        corregido = self.a.registrar_envio(
            caso_id, "otro canal", folio="OTRO", confirmacion_humana=True,
            fecha_envio="2026-11-20")
        self.assertFalse(corregido["fecha_envio_supuesta"])
        self.assertEqual(corregido["seguimiento"]["dias_transcurridos"], 34)
        self.assertEqual(corregido["canal_envio"], "ventanilla")
        self.assertIsNone(corregido["folio"])

    def test_rechaza_fechas_imposibles(self):
        for fecha in ("2099-01-01", "01/11/2026", "2026-02-30", "20261101"):
            with self.subTest(fecha), self.assertRaises(ErrorDominio):
                self.enviado(fecha)
        caso_id = self.enviado("2026-11-10")
        with self.assertRaisesRegex(ErrorDominio, "anterior al envío"):
            self.a.registrar_respuesta(caso_id, "resolucion", "Sí",
                                       fecha_respuesta="2026-11-09")

    def test_la_primera_respuesta_es_la_mas_antigua_no_la_primera_escrita(
            self):
        caso_id = self.enviado("2026-11-01")
        for fecha in ("2026-11-20", "2026-11-05"):
            self.a.registrar_respuesta(caso_id, "respuesta_sustantiva",
                                       f"Carta {fecha}",
                                       fecha_respuesta=fecha)
        caso = self.a.consultar_caso(caso_id)
        self.assertTrue(caso["primera_respuesta_valida_en"]
                        .startswith("2026-11-05"))

    def test_dias_habiles_descuenta_fines_de_semana_y_feriado(self):
        self.assertEqual(casos.sumar_habiles(date(2026, 11, 2), 20),
                         date(2026, 12, 1))

    def test_informacion_federal_tiene_plazo_legal_y_recurso(self):
        caso_id = self.enviado("2026-11-02", "informacion",
                               responsable_id="fed-sep", municipio=None)
        s = self.a.consultar_caso(caso_id)["seguimiento"]
        self.assertEqual((s["tipo_plazo"], s["fecha_limite_estimada"]),
                         ("legal", "2026-12-01"))
        self.assertTrue(s["supera_plazo"])
        self.assertEqual(s["limite_recurso"]["fecha_estimada"], "2026-12-22")
        # Hoy es 24: no se debe prometer un recurso que ya venció.
        self.assertIn("también terminó", s["siguiente_paso"])
        self.assertEqual(
            self.totales()["vencidos_por_tipo_de_plazo"]["legal"], 1)

    def test_informacion_local_no_se_acusa_de_vencida(self):
        for datos in ({}, {"responsable_id": "transparencia-pueblo"}):
            caso_id = self.enviado("2026-01-05", "informacion", **datos)
            s = self.a.consultar_caso(caso_id)["seguimiento"]
            self.assertEqual(s["tipo_plazo"], "pendiente_verificacion")
            self.assertIsNone(s["supera_plazo"])
            self.assertNotIn("limite_recurso", s)
        self.assertEqual(self.totales()["vencidos_sin_respuesta"], 0)
        self.assertEqual(self.totales()["con_plazo_por_verificar"], 2)

    def test_una_peticion_solo_tiene_referencia_nunca_plazo_legal(self):
        caso_id = self.enviado("2026-12-04")
        s = self.a.consultar_caso(caso_id)["seguimiento"]
        self.assertEqual(s["tipo_plazo"], "referencia")
        self.assertIn("no es un plazo legal", s["fuente_plazo"])
        self.assertFalse(s["supera_plazo"])  # el día 20 todavía cuenta
        self.enviado("2026-12-03")
        self.assertEqual(self.totales()["vencidos_por_tipo_de_plazo"],
                         {"legal": 0, "informado": 0, "referencia": 1})

    def test_el_plazo_que_informa_la_autoridad_tiene_prioridad(self):
        caso_id = self.enviado("2026-11-01")
        r = self.a.registrar_respuesta(
            caso_id, "acuse_con_folio", fecha_respuesta="2026-11-10",
            plazo_informado_dias=60)
        s = r["caso"]["seguimiento"]
        self.assertEqual((s["tipo_plazo"], s["fecha_limite_estimada"]),
                         ("informado", "2027-01-09"))
        self.assertEqual(self.totales()["vencidos_sin_respuesta"], 0)

    def test_un_plazo_informado_no_alarga_el_maximo_legal_federal(self):
        caso_id = self.enviado("2026-11-02", "informacion",
                               responsable_id="sep")
        r = self.a.registrar_respuesta(
            caso_id, "acuse_con_folio", fecha_respuesta="2026-11-03",
            plazo_informado_dias=300)
        s = r["caso"]["seguimiento"]
        self.assertEqual((s["tipo_plazo"], s["fecha_limite_estimada"]),
                         ("legal", "2026-12-15"))

    def test_respuesta_tardia_no_cuenta_como_a_tiempo(self):
        tarde, atiempo = self.enviado("2026-11-01"), self.enviado("2026-11-01")
        self.enviado("2026-12-20")  # su plazo sigue abierto
        for caso_id, fecha in ((tarde, "2026-12-10"),
                               (atiempo, "2026-11-05")):
            self.a.registrar_respuesta(caso_id, "respuesta_sustantiva",
                                       "Contestaron", fecha_respuesta=fecha)
        t = self.totales()
        self.assertEqual((t["respondidos_en_plazo"],
                          t["respondidos_fuera_de_plazo"]), (1, 1))
        self.assertEqual(t["tasa_respuesta_en_plazo"], 0.5)


class TestRegistroSeguro(CasoBase):
    def test_un_fallo_a_medias_no_deja_caso_duplicado(self):
        with mock.patch.object(self.a, "_evento", side_effect=OSError):
            with self.assertRaises(OSError):
                self.caso(idempotency_key="k")
        self.assertEqual(self.contar("casos"), 0)
        self.caso(idempotency_key="k")
        self.caso(idempotency_key="k")
        self.assertEqual(self.contar("casos"), 1)

    def _en_paralelo(self, accion):
        """Corre accion en dos hilos con conexiones propias a la vez."""
        listos, resultados = threading.Barrier(2), []

        def correr(numero):
            almacen = Almacen(self.ruta)
            try:
                listos.wait()
                resultados.append(accion(almacen, numero))
            except ErrorDominio as exc:
                resultados.append(exc)
            finally:
                almacen.conn.close()
        hilos = [threading.Thread(target=correr, args=(n,)) for n in (1, 2)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join()
        return resultados

    def test_dos_clientes_con_la_misma_clave_crean_un_caso(self):
        r = self._en_paralelo(lambda a, n: a.crear_caso(
            "reportar", "T", "D", idempotency_key="misma")["id"])
        self.assertEqual(len(r), 2)
        self.assertEqual(len(set(r)), 1)

    def test_dos_envios_a_la_vez_conservan_el_folio_del_primero(self):
        caso_id = self.caso()
        r = self._en_paralelo(lambda a, n: a.registrar_envio(
            caso_id, "ventanilla", folio=f"F-{n}",
            confirmacion_humana=True)["folio"])
        folio, error = sorted(r, key=lambda x: isinstance(x, ErrorDominio))
        self.assertIsInstance(error, ErrorDominio)
        self.assertEqual(self.a.consultar_caso(caso_id)["folio"], folio)

    def test_repetir_una_clave_devuelve_el_estado_actual(self):
        caso_id = self.caso(idempotency_key="crear")
        self.a.registrar_envio(caso_id, "correo", confirmacion_humana=True,
                               idempotency_key="envio")
        repetido = self.a.crear_caso("arreglar", "Luminaria", "No enciende.",
                                     **GUADALAJARA, idempotency_key="crear")
        self.assertTrue(repetido["idempotente_repetido"])
        self.assertEqual(repetido["estado_caso"], "enviado")
        with self.assertRaisesRegex(ErrorDominio, "confirmación"):
            self.a.registrar_envio(caso_id, "correo", idempotency_key="envio")
        with self.assertRaisesRegex(ErrorDominio, "otros datos"):
            self.caso(idempotency_key="crear", tema="baches")

    def test_entradas_de_otro_tipo_dan_un_error_claro(self):
        caso_id = self.enviado()
        llamadas = [
            lambda: self.a.crear_caso("reportar", None, "x"),
            lambda: self.a.crear_caso("reportar", "x", "x", tema=["a"]),
            lambda: self.a.crear_caso("reportar", "x", "x",
                                      responsable_id=["a"]),
            lambda: self.a.crear_borrador("reportar", "   "),
            lambda: self.a.crear_borrador(["reportar"], "x"),
            lambda: self.a.registrar_envio(["x"], "c",
                                           confirmacion_humana=True),
            lambda: self.a.registrar_envio(caso_id, None,
                                           confirmacion_humana=True),
            lambda: self.a.registrar_respuesta(
                caso_id, "acuse_automatico", plazo_informado_dias="5"),
            lambda: self.a.consultar_caso(None),
            lambda: self.a.listar_casos(limite=True),
            lambda: self.a.estadisticas_publicas(nivel="galáctico"),
        ]
        for i, llamada in enumerate(llamadas):
            with self.subTest(i), self.assertRaises(ErrorDominio):
                llamada()

    def test_ninguna_accion_registra_sin_confirmacion(self):
        caso_id = self.enviado()
        r = self.a.registrar_respuesta(caso_id, "acuse_automatico")
        antes = self.a.consultar_caso(caso_id)
        for no_es_si in (False, None, "true", 1):
            c = {"confirmacion_humana": no_es_si}
            for llamada in (
                    lambda: self.a.registrar_folio(caso_id, "F", **c),
                    lambda: self.a.anular_respuesta(
                        caso_id, r["respuesta_id"], "m", **c),
                    lambda: self.a.confirmar_resultado(
                        caso_id, "resuelto", **c),
                    lambda: self.a.eliminar_caso(caso_id, **c)):
                with self.assertRaises(ErrorDominio):
                    llamada()
            vista = self.a.calificar_caso(caso_id, "atencion", 3, **c)
            self.assertFalse(vista["guardada"])
        self.assertEqual(self.a.consultar_caso(caso_id), antes)


class TestFolioYRespuestas(CasoBase):
    def test_el_folio_llega_despues_del_envio(self):
        caso_id = self.enviado(folio="   ")
        self.assertEqual(self.totales()["con_folio"], 0)
        r = self.a.registrar_respuesta(caso_id, "acuse_con_folio")
        self.assertIn("registrar_folio", r["avisos"][0])
        self.a.registrar_folio(caso_id, " ABC-9 ", confirmacion_humana=True)
        self.assertEqual(self.totales()["con_folio"], 1)

        otro = self.a.registrar_folio(caso_id, "XYZ",
                                      confirmacion_humana=True)
        self.assertEqual(otro["folio"], "ABC-9")
        self.assertEqual(otro["eventos"][-1]["detalle"], {"folio": "XYZ"})
        with self.assertRaisesRegex(ErrorDominio, "borrador"):
            self.a.registrar_folio(self.caso(), "F",
                                   confirmacion_humana=True)

    def test_una_respuesta_sin_contenido_no_cuenta(self):
        caso_id = self.enviado()
        with self.assertRaisesRegex(ErrorDominio, "resumen"):
            self.a.registrar_respuesta(caso_id, "respuesta_sustantiva", "  ")
        r = self.a.registrar_respuesta(caso_id, "canalizacion",
                                       "Vaya a otra oficina")
        self.assertFalse(r["cuenta_como_respuesta_valida"])
        self.assertIn("institución", r["avisos"][0])
        r = self.a.registrar_respuesta(caso_id, "canalizacion",
                                       "Le toca al estado",
                                       institucion_destino="SIAPA")
        self.assertTrue(r["cuenta_como_respuesta_valida"])
        self.assertIn("SIAPA", r["caso"]["seguimiento"]["siguiente_paso"])

    def test_negativa_sin_fundamento_se_registra_y_se_senala(self):
        for resumen, fundada in (("No se puede.", False),
                                 ("Según el artículo 115.", True)):
            r = self.a.registrar_respuesta(self.enviado(), "negativa_fundada",
                                           resumen)
            self.assertIs(r["fundamento_informado"], fundada)

    def test_anular_una_respuesta_mal_clasificada(self):
        caso_id = self.enviado()
        r = self.a.registrar_respuesta(caso_id, "respuesta_sustantiva",
                                       "Era un acuse")
        caso = self.a.anular_respuesta(caso_id, r["respuesta_id"],
                                       "Solo era acuse",
                                       confirmacion_humana=True)
        self.assertEqual(caso["estado_caso"], "enviado")
        self.assertIsNone(caso["primera_respuesta_valida_en"])
        self.assertTrue(caso["respuestas"][0]["anulada"])
        self.assertEqual(self.totales()["tasa_respuesta"], 0.0)
        for otro_caso, respuesta in ((caso_id, r["respuesta_id"]),
                                     (self.enviado(), r["respuesta_id"])):
            with self.assertRaises(ErrorDominio):
                self.a.anular_respuesta(otro_caso, respuesta, "m",
                                        confirmacion_humana=True)

    def test_avisa_de_una_respuesta_repetida(self):
        caso_id = self.enviado()
        for avisos in (0, 1):
            r = self.a.registrar_respuesta(caso_id, "respuesta_sustantiva",
                                           "Lo mismo")
            self.assertEqual(len(r["avisos"]), avisos)

    def test_solo_la_persona_da_por_resuelto_y_puede_reabrir(self):
        caso_id = self.enviado()
        r = self.a.registrar_respuesta(caso_id, "resolucion",
                                       "Se niega la reparación")
        self.assertEqual(r["caso"]["estado_caso"], "respondido")
        t = self.totales()
        self.assertEqual((t["resoluciones_emitidas"], t["resueltos"]), (1, 0))

        for resultado, estado, resueltos in (
                ("resuelto", "resuelto", 1),
                ("resuelto_parcial", "respondido", 0),
                ("no_resuelto", "respondido", 0)):
            caso = self.a.confirmar_resultado(
                caso_id, resultado, confirmacion_humana=True,
                fecha="2026-12-20")
            self.assertEqual(caso["estado_caso"], estado)
            self.assertEqual(bool(caso["resuelto_en"]), bool(resueltos))
            self.assertEqual(self.totales()["resueltos"], resueltos)

    def test_se_puede_resolver_sin_respuesta_escrita(self):
        caso_id = self.enviado()
        self.a.confirmar_resultado(caso_id, "resuelto",
                                   confirmacion_humana=True)
        t = self.totales()
        self.assertEqual((t["resueltos"], t["respondidos_validos"]), (1, 0))


class TestBorradores(CasoBase):
    def texto(self, tipo, **datos):
        return self.a.crear_borrador(tipo, "Hechos.", **datos)["texto"]

    def test_informacion_va_a_la_unidad_de_transparencia(self):
        federal = self.texto("informacion", responsable_id="fed-sep")
        self.assertTrue(federal.startswith(
            "Unidad de Transparencia\nSecretaría de Educación Pública"))
        self.assertIn("artículo 6o.", federal)
        self.assertIn("Ley General de Transparencia", federal)
        self.assertNotIn("inconformidad", federal)
        self.assertNotIn("8o.", federal)
        local = self.texto("informacion", responsable_id="mun-14039")
        self.assertIn("ley de transparencia aplicable", local)

    def test_el_garante_no_es_quien_tiene_la_informacion(self):
        for rid in ("fed-transparencia", "transparencia-pueblo"):
            b = self.a.crear_borrador("informacion", "Contratos",
                                      responsable_id=rid)
            self.assertIn("[institución que tiene la información]",
                          b["texto"])
            self.assertTrue(b["avisos"])

    def test_cada_tipo_pide_algo_distinto(self):
        textos = {t: self.texto(t) for t in casos.TIPOS_CASO}
        self.assertEqual(len(set(textos.values())), len(casos.TIPOS_CASO))
        con_inconformidad = {t for t, x in textos.items()
                             if "inconformidad" in x}
        self.assertEqual(con_inconformidad, {"arreglar", "reportar"})
        for tipo, texto in textos.items():
            self.assertIn("folio", texto, tipo)
            self.assertNotIn("calle, colonia", texto)

    def test_se_dirige_al_cargo_y_no_a_la_persona(self):
        ficha = self.a.resolver_responsable("mun-14039")
        texto = self.texto("reportar", responsable_id="mun-14039")
        self.assertIn("Ayuntamiento de Guadalajara", texto)
        self.assertNotIn(ficha["titular"], texto)

    def test_municipio_generico_deja_un_espacio_por_llenar(self):
        texto = self.texto("arreglar",
                           responsable_id="mun-ayuntamiento-generico")
        self.assertIn("[municipio, estado]", texto)
        self.assertNotIn("genérico", texto)

    def test_avisa_si_el_correo_no_sirve_para_ese_escrito(self):
        ficha = {"id": "x", "nombre": "X", "nivel": "estatal",
                 "clave_entidad": "14", "territorio": "Jalisco",
                 "titular": None, "rol": None,
                 "contacto": {"email": "ut@x.gob.mx",
                              "email_uso": "transparencia"}}
        with mock.patch.object(self.a, "resolver_responsable",
                               lambda _id: ficha):
            for tipo, avisos in (("arreglar", 1), ("informacion", 0)):
                b = self.a.crear_borrador(tipo, "x", responsable_id="x")
                self.assertEqual(len(b["avisos"]), avisos, tipo)

    def test_avisa_de_datos_personales_sin_repetirlos(self):
        privados = {
            "CURP": "GOMC900514HJCRRS09", "RFC": "GOMC900514AB1",
            "clave de elector": "GMMRCR90051414H700",
            "correo": "Ana.P@correo.com", "teléfono": "mi cel 33 1234 5678",
            "tarjeta": "4111 1111 1111 1111"}
        for tipo, dato in privados.items():
            avisos = self.a.crear_borrador("reportar", f"Soy {dato}")["avisos"]
            self.assertEqual(len(avisos), 1, tipo)
            self.assertIn(tipo, avisos[0])
            self.assertNotIn(dato, avisos[0])
        publicos = ("Folio 1234567890 y servicio 5512345678; escribí a "
                    "quejas@guadalajara.gob.mx el 2026-11-01")
        self.assertEqual(
            self.a.crear_borrador("reportar", publicos)["avisos"], [])

    def test_seguimiento_cita_folio_fecha_y_canal(self):
        caso_id = self.enviado("2026-11-02", folio="F-77")
        s = self.a.preparar_seguimiento(caso_id)
        for dato in ("F-77", "2 de noviembre de 2026", "ventanilla",
                     "Ayuntamiento de Guadalajara"):
            self.assertIn(dato, s["texto"])
        # La referencia de 20 días no se le presenta como plazo vencido.
        self.assertNotIn("plazo", s["texto"])
        self.assertTrue(s["requiere_confirmacion_humana"])
        self.assertEqual(self.a.consultar_caso(caso_id)["estado_caso"],
                         "enviado")
        with self.assertRaises(ErrorDominio):
            self.a.preparar_seguimiento(self.caso())


class TestListarCalificarYBorrar(CasoBase):
    def test_se_recupera_un_caso_sin_recordar_su_id(self):
        caso_id = self.enviado(folio="F-1")
        self.caso()
        lista = self.a.listar_casos(estado_caso="enviado")
        self.assertEqual([c["id"] for c in lista["casos"]], [caso_id])
        self.assertEqual(lista["casos"][0]["folio"], "F-1")
        self.assertNotIn("descripcion", lista["casos"][0])
        recortada = self.a.listar_casos(limite=1)
        self.assertEqual((recortada["total"], recortada["mostrados"]), (2, 1))
        copia = self.a.listar_casos(limite=1, exportar=True)
        self.assertEqual(len(copia["casos"]), 2)
        self.assertEqual(copia["casos"][1], self.a.consultar_caso(caso_id))

    def test_calificar_es_local_y_se_puede_corregir(self):
        caso_id = self.enviado()
        for puntaje in (1, 4):
            r = self.a.calificar_caso(caso_id, "atencion", puntaje,
                                      "Me trataron bien",
                                      confirmacion_humana=True)
            self.assertTrue(r["guardada"])
        notas = self.a.consultar_caso(caso_id)["calificaciones"]
        self.assertEqual([n["puntaje"] for n in notas], [4])
        self.assertNotIn("trataron", json.dumps(
            self.a.estadisticas_publicas(), ensure_ascii=False))
        for aspecto, puntaje in (("simpatia", 3), ("claridad", 6)):
            with self.assertRaises(ErrorDominio):
                self.a.calificar_caso(caso_id, aspecto, puntaje)
        with self.assertRaises(ErrorDominio):
            self.a.calificar_caso(self.caso(), "atencion", 3)

    def test_eliminar_no_deja_el_texto_en_ninguna_parte(self):
        secreto = "SECRETO-5533"
        otro = self.enviado(idempotency_key="otro")
        caso_id = self.a.crear_caso("reportar", secreto, secreto,
                                    tema=secreto, idempotency_key="a")["id"]
        self.a.registrar_envio(caso_id, secreto, folio=secreto,
                               texto_enviado=secreto,
                               confirmacion_humana=True, idempotency_key="b")
        r = self.a.registrar_respuesta(caso_id, "resolucion", secreto,
                                       idempotency_key="c")
        self.a.anular_respuesta(caso_id, r["respuesta_id"], secreto,
                                confirmacion_humana=True)
        self.a.calificar_caso(caso_id, "claridad", 2, secreto,
                              confirmacion_humana=True)

        self.a.eliminar_caso(caso_id, confirmacion_humana=True)
        for tabla in ("respuestas", "calificaciones"):
            self.assertEqual(self.contar(tabla), 0)
        self.assertEqual(self.contar("idempotencia"), 1)
        with open(self.ruta, "rb") as f:
            self.assertNotIn(secreto.encode(), f.read())
        with self.assertRaises(ErrorDominio):
            self.a.consultar_caso(caso_id)
        self.assertEqual(self.a.consultar_caso(otro)["id"], otro)

    def test_el_texto_enviado_queda_con_huella_y_una_sola_copia(self):
        caso_id = self.caso()
        caso = self.a.registrar_envio(
            caso_id, "correo", confirmacion_humana=True,
            texto_enviado="Texto final")
        self.assertEqual(caso["texto_enviado"], "Texto final")
        detalle = caso["eventos"][-1]["detalle"]
        self.assertEqual(len(detalle["sha256_texto_enviado"]), 64)
        self.assertNotIn("Texto final", json.dumps(detalle))

    @unittest.skipIf(os.name == "nt", "Windows no usa estos permisos")
    def test_solo_la_persona_duena_lee_el_archivo(self):
        os.chmod(self.ruta, 0o644)  # como quedaban las bases anteriores
        self.abrir()
        self.assertEqual(stat.S_IMODE(os.stat(self.ruta).st_mode), 0o600)


class TestCuenta(CasoBase):
    def test_acentos_y_alias_no_parten_la_cuenta(self):
        for estado, tema in (("México", "alumbrado"),
                             ("edomex", "Alumbrado"),
                             ("ESTADO DE MEXICO", " alumbrado ")):
            self.enviado(estado=estado, municipio="neza", tema=tema)
        cuenta = self.a.estadisticas_publicas(estado="Edo. Méx.",
                                              municipio="Nezahualcoyotl")
        self.assertEqual(cuenta["totales"]["enviados"], 3)
        self.assertEqual(list(cuenta["por_estado"]), ["Estado de México"])
        self.assertEqual(list(cuenta["por_tema"]), ["alumbrado"])
        self.assertEqual(list(cuenta["por_institucion"]), ["mun-15058"])
        self.assertEqual(list(cuenta["por_municipio"]),
                         ["Nezahualcóyotl, Estado de México"])

    def test_un_filtro_mal_escrito_es_error_y_no_cero(self):
        self.enviado()
        for filtro, sugerencia in (
                ({"estado": "Oaxaka"}, "Oaxaca"),
                ({"tema": "alumbrados"}, "alumbrado"),
                ({"municipio": "Guadalajarra"}, "Guadalajara"),
                ({"municipio": "Benito Juárez"}, "Quintana Roo"),
                ({"institucion": "Atlantis"}, "Ayuntamiento de Guadalajara")):
            with self.subTest(filtro):
                with self.assertRaisesRegex(ErrorDominio, sugerencia):
                    self.a.estadisticas_publicas(**filtro)
        self.assertEqual(self.totales(estado="Oaxaca")["enviados"], 0)

    def test_municipios_distintos_no_se_mezclan(self):
        self.enviado()
        self.enviado(estado="Oaxaca", municipio="San Juan Bautista Tuxtepec")
        self.enviado(estado="Jalisco", municipio="Benito Juárez")
        self.enviado(municipio=None)
        cuenta = self.a.estadisticas_publicas()
        por_id = {k: v["enviados"]
                  for k, v in cuenta["por_institucion"].items()}
        self.assertEqual(por_id, {"mun-14039": 1, "mun-20184": 1,
                                  "municipio_sin_identificar": 2})
        self.assertEqual(
            cuenta["por_institucion"]["mun-14039"]["institucion"],
            "Ayuntamiento de Guadalajara")

    def test_ids_equivalentes_son_una_sola_institucion(self):
        for rid, municipio in (("mun-15058", None),
                               ("mun-15058-area-servicios-publicos", None),
                               ("fed-sep", None), ("sep", None),
                               ("est-jalisco-ejecutivo", None),
                               ("ent-14", None)):
            self.enviado(responsable_id=rid, municipio=municipio)
        cuenta = self.a.estadisticas_publicas()
        self.assertEqual({k: v["enviados"] for k, v
                          in cuenta["por_institucion"].items()},
                         {"mun-15058": 2, "sep": 2, "ent-14": 2})
        for nombre in ("SEP", "sep", "fed-sep"):
            self.assertEqual(
                self.totales(institucion=nombre)["enviados"], 2)

    def test_el_estado_es_el_de_la_institucion_y_se_avisa_si_difiere(self):
        caso = self.a.crear_caso("reportar", "T", "D", estado="Oaxaca",
                                 responsable_id="est-jalisco-ejecutivo")
        self.assertIn("Jalisco", caso["avisos"][0])
        self.assertEqual(caso["estado"], "Oaxaca")
        federal = self.a.crear_caso("reportar", "T", "D", estado="Oaxaca",
                                    responsable_id="sep")
        self.assertEqual(federal["avisos"], [])
        for c in (caso, federal):
            self.a.registrar_envio(c["id"], "x", confirmacion_humana=True)
        self.assertEqual(set(self.a.estadisticas_publicas()["por_estado"]),
                         {"Jalisco", "Oaxaca"})

    def test_el_texto_libre_nunca_sale_en_la_cuenta(self):
        self.enviado(tema="queja de Juana Pérez",
                     municipio="casa de Juana Pérez")
        cuenta = self.a.estadisticas_publicas()
        self.assertNotIn("Juana", json.dumps(cuenta, ensure_ascii=False))
        self.assertEqual(list(cuenta["por_tema"]), ["otro"])

    def test_para_publicar_no_deja_grupos_chicos(self):
        for _ in range(4):
            self.enviado(tema="baches")
        poca = self.a.estadisticas_publicas(para_publicar=True)
        self.assertIsNone(poca["totales"])
        self.assertNotIn("por_tema", poca)

        self.enviado(tema="baches")
        self.enviado(tema="ruido")
        cuenta = self.a.estadisticas_publicas(para_publicar=True)
        self.assertNotIn("borradores", cuenta["totales"])
        # Mostrar baches=5 con total 6 delataría el único caso de ruido.
        self.assertEqual({k: v["enviados"] for k, v
                          in cuenta["por_tema"].items()},
                         {"otros_agrupados": 6})

    def test_base_vacia_en_memoria_no_finge_ceros(self):
        almacen = Almacen(":memory:")
        self.addCleanup(almacen.conn.close)
        cuenta = almacen.estadisticas_publicas()
        self.assertFalse(cuenta["datos_disponibles"])
        self.assertIsNone(cuenta["totales"])


class TestMigracion(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = os.path.join(carpeta.name, "casos.sqlite3")
        conn = sqlite3.connect(self.ruta)
        conn.executescript(ESQUEMA_ORIGINAL)
        fila = ("caso-1", "arreglar", "TITULO-VIEJO", "D", "Alumbrado",
                "municipal", "mun-ayuntamiento-generico",
                "Ayuntamiento / alcaldía del municipio (genérico)", "jalisco",
                "guadalajara", None, "resuelto",
                "2026-10-01T10:00:00+00:00", "2026-10-02T03:00:00+00:00",
                "F-1", "web", "2026-10-12T18:00:00+00:00",
                "2026-10-12T18:00:00+00:00")
        conn.execute(f"INSERT INTO casos VALUES ({','.join('?' * 18)})", fila)
        conn.execute("INSERT INTO eventos (caso_id,tipo,detalle,creado_en) "
                     "VALUES ('caso-1','caso_creado','{}','2026-10-01')")
        conn.execute("INSERT INTO respuestas VALUES ('resp-1','caso-1',"
                     "'resolucion',1,'Se niega','2026-10-12T18:00:00+00:00')")
        datos = dict(tipo="arreglar", titulo="TITULO-VIEJO", descripcion="D ",
                     tema="Alumbrado",
                     responsable_id="mun-ayuntamiento-generico",
                     estado="jalisco", municipio="guadalajara", seccion=None)
        self.datos = datos
        huella = casos.hashlib.sha256(json.dumps(
            datos, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        conn.execute(
            "INSERT INTO idempotencia VALUES (?,?,?,?,?)",
            ("k", "crear_caso", huella,
             json.dumps({"id": "caso-1", "titulo": "TITULO-VIEJO",
                         "estado_caso": "borrador"}), "2026-10-01"))
        conn.commit()
        conn.close()

    def abrir(self):
        almacen = Almacen(self.ruta)
        self.addCleanup(almacen.conn.close)
        return almacen

    def test_conserva_los_datos_y_corrige_lo_que_se_afirmaba_de_mas(self):
        self.abrir()
        a = self.abrir()  # abrir de nuevo no vuelve a migrar
        caso = a.consultar_caso("caso-1")
        self.assertEqual((caso["titulo"], caso["folio"]),
                         ("TITULO-VIEJO", "F-1"))
        self.assertEqual(caso["respuestas"][0]["resumen"], "Se niega")
        self.assertEqual(caso["estado_caso"], "respondido")
        self.assertTrue(caso["fecha_envio_supuesta"])
        self.assertEqual([e["tipo"] for e in caso["eventos"]],
                         ["caso_creado", "resultado_por_confirmar"])
        cuenta = a.estadisticas_publicas()
        self.assertEqual(cuenta["totales"]["resueltos"], 0)
        # 03:00 UTC del día 2 todavía era el día 1 en el centro.
        self.assertEqual(cuenta["totales"]["dias_medianos_respuesta"], 11)
        self.assertEqual(list(cuenta["por_institucion"]), ["mun-14039"])

    def test_las_claves_anteriores_siguen_evitando_duplicados(self):
        a = self.abrir()
        repetido = a.crear_caso(**self.datos, idempotency_key="k")
        self.assertEqual(repetido["id"], "caso-1")
        self.assertTrue(repetido["idempotente_repetido"])

    def test_el_responsable_generico_se_muestra_con_su_municipio(self):
        a = self.abrir()
        self.assertEqual(a.listar_casos()["casos"][0]["institucion"],
                         "Ayuntamiento de Guadalajara")
        self.assertIn("Ayuntamiento de Guadalajara",
                      a.preparar_seguimiento("caso-1")["texto"])

    def test_eliminar_borra_tambien_las_copias_anteriores(self):
        a = self.abrir()
        a.eliminar_caso("caso-1", confirmacion_humana=True)
        with open(self.ruta, "rb") as f:
            self.assertNotIn(b"TITULO-VIEJO", f.read())

    def test_si_la_migracion_falla_la_base_queda_como_estaba(self):
        with mock.patch.object(Almacen, "_migrar_idempotencia",
                               side_effect=OSError):
            with self.assertRaises(OSError):
                Almacen(self.ruta)
        self.assertEqual(self.abrir().consultar_caso("caso-1")["folio"],
                         "F-1")


if __name__ == "__main__":
    unittest.main()
