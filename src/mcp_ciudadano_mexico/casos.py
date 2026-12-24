"""Casos ciudadanos: borradores, envíos, respuestas y cuenta pública."""

import hashlib
import json
import statistics
import uuid
from datetime import datetime, timezone

from .errores import ErrorDominio

TIPOS_CASO = {"arreglar", "proponer", "reportar", "sugerir",
              "informacion", "audiencia"}
TIPOS_RESPUESTA = {
    "acuse_automatico": False,      # no cuenta como respuesta válida
    "acuse_con_folio": False,       # confirma recepción, no responde el fondo
    "respuesta_sustantiva": True,   # responde el fondo de la petición
    "resolucion": True,             # decide/resuelve el asunto
    "negativa_fundada": True,       # niega con fundamento; sí es respuesta
    "canalizacion": True,           # remite al área competente con datos
}
PLAZO_RESPUESTA_DIAS = 20  # referencia operativa; no es asesoría legal


def _ahora():
    return datetime.now(timezone.utc).isoformat()


class CasosMixin:
    def _crear_esquema(self):
        with self.conn:
            self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS casos (
                id TEXT PRIMARY KEY,
                tipo TEXT NOT NULL,
                titulo TEXT NOT NULL,
                descripcion TEXT NOT NULL,
                tema TEXT,
                nivel TEXT,
                responsable_id TEXT,
                institucion TEXT,
                estado TEXT,
                municipio TEXT,
                seccion TEXT,
                estado_caso TEXT NOT NULL DEFAULT 'borrador',
                creado_en TEXT NOT NULL,
                enviado_en TEXT,
                folio TEXT,
                canal_envio TEXT,
                primera_respuesta_valida_en TEXT,
                resuelto_en TEXT
            );
            CREATE TABLE IF NOT EXISTS eventos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                caso_id TEXT NOT NULL REFERENCES casos(id),
                tipo TEXT NOT NULL,
                detalle TEXT NOT NULL,
                creado_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS respuestas (
                id TEXT PRIMARY KEY,
                caso_id TEXT NOT NULL REFERENCES casos(id),
                tipo_respuesta TEXT NOT NULL,
                valida INTEGER NOT NULL,
                resumen TEXT,
                recibida_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS idempotencia (
                clave TEXT PRIMARY KEY,
                operacion TEXT NOT NULL,
                huella TEXT NOT NULL,
                resultado TEXT NOT NULL,
                creado_en TEXT NOT NULL
            );
            """)

    # ---------- idempotencia ----------
    def _con_idempotencia(self, operacion, clave, payload, funcion):
        if not clave:
            return funcion()
        huella = hashlib.sha256(json.dumps(
            payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        fila = self.conn.execute(
            "SELECT * FROM idempotencia WHERE clave=?", (clave,)).fetchone()
        if fila:
            if fila["operacion"] != operacion or fila["huella"] != huella:
                raise ErrorDominio(
                    "La clave de idempotencia ya se usó con otros datos.")
            return json.loads(fila["resultado"])
        resultado = funcion()
        with self.conn:
            self.conn.execute(
                "INSERT INTO idempotencia VALUES (?,?,?,?,?)",
                (clave, operacion, huella,
                 json.dumps(resultado, ensure_ascii=False), _ahora()))
        return resultado

    # ---------- borradores ----------
    def crear_borrador(self, tipo, descripcion, responsable_id=None,
                       nombre_solicitante=None, ubicacion=None):
        if tipo not in TIPOS_CASO:
            raise ErrorDominio(
                f"tipo inválido: {tipo}. Válidos: {sorted(TIPOS_CASO)}")
        responsable = self.nodos.get(responsable_id) if responsable_id else None
        if responsable_id and not responsable:
            raise ErrorDominio(f"responsable_id no encontrado: {responsable_id}")
        institucion = responsable["nombre"] if responsable else \
            "[institución competente]"
        nombre = nombre_solicitante or "[nombre completo de la persona solicitante]"
        lugar = ubicacion or "[lugar: calle, colonia, municipio, estado]"
        encabezados = {
            "arreglar": "Petición ciudadana para atención y reparación",
            "proponer": "Propuesta ciudadana de proyecto",
            "reportar": "Reporte ciudadano",
            "sugerir": "Sugerencia ciudadana",
            "informacion": "Solicitud de acceso a información pública",
            "audiencia": "Solicitud de audiencia",
        }
        cuerpo = f"""{institucion}
Asunto: {encabezados[tipo]}

Por medio de la presente, en ejercicio del derecho de petición reconocido
en el artículo 8o. de la Constitución Política de los Estados Unidos
Mexicanos, de manera pacífica y respetuosa, expongo:

{descripcion}

Lugar relacionado: {lugar}

Manifiesto mi inconformidad por la situación descrita y solicito
respetuosamente una respuesta o solución:
1. Acuse de recibo con folio.
2. Respuesta por escrito sobre el fondo, indicando área responsable,
   acciones a realizar y plazo estimado de solución.
3. Si no es competencia de esta institución, canalización al área
   competente con datos de contacto institucionales.
4. Si no hay respuesta en el plazo informado, daré seguimiento por el
   canal institucional correspondiente citando el mismo folio.

Atentamente,
{nombre}
[correo o medio para recibir notificaciones]
[fecha]"""
        return {
            "tipo": tipo, "institucion": institucion, "texto": cuerpo,
            "requiere_confirmacion_humana": True,
            "tono": "firme_y_respetuoso",
            "instrucciones": [
                "Hechos verificables, sin insultos, amenazas ni descalificaciones.",
                "Ubicación general (colonia/municipio); domicilio exacto solo si el trámite lo exige y con consentimiento.",
                "Petición concreta: qué respuesta o solución se espera.",
                "Pedir folio, área responsable y plazo; guardar comprobantes.",
                "Escalar por contraloría/instancia competente citando el folio, sin spam ni presión personal."],
            "nota": "Borrador para revisión de la persona ciudadana. El MVP "
                    "no envía mensajes reales a autoridades.",
        }

    # ---------- casos ----------
    def crear_caso(self, tipo, titulo, descripcion, tema=None,
                   responsable_id=None, estado=None, municipio=None,
                   seccion=None, idempotency_key=None):
        payload = dict(tipo=tipo, titulo=titulo, descripcion=descripcion,
                       tema=tema, responsable_id=responsable_id,
                       estado=estado, municipio=municipio, seccion=seccion)

        def _crear():
            if tipo not in TIPOS_CASO:
                raise ErrorDominio(
                    f"tipo inválido: {tipo}. Válidos: {sorted(TIPOS_CASO)}")
            if not titulo.strip() or not descripcion.strip():
                raise ErrorDominio("titulo y descripcion son obligatorios.")
            responsable = None
            if responsable_id:
                responsable = self.nodos.get(responsable_id)
                if not responsable:
                    raise ErrorDominio(
                        f"responsable_id no encontrado: {responsable_id}")
            caso_id = "caso-" + uuid.uuid4().hex[:12]
            with self.conn:
                self.conn.execute(
                    "INSERT INTO casos (id,tipo,titulo,descripcion,tema,"
                    "nivel,responsable_id,institucion,estado,municipio,"
                    "seccion,estado_caso,creado_en) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,'borrador',?)",
                    (caso_id, tipo, titulo, descripcion, tema,
                     responsable["nivel"] if responsable else None,
                     responsable_id,
                     responsable["nombre"] if responsable else None,
                     estado, municipio, seccion, _ahora()))
                self._evento(caso_id, "caso_creado", {"tipo": tipo})
            return self.consultar_caso(caso_id)

        return self._con_idempotencia("crear_caso", idempotency_key,
                                      payload, _crear)

    def _evento(self, caso_id, tipo, detalle):
        self.conn.execute(
            "INSERT INTO eventos (caso_id,tipo,detalle,creado_en) "
            "VALUES (?,?,?,?)",
            (caso_id, tipo, json.dumps(detalle, ensure_ascii=False), _ahora()))

    def _fila_caso(self, caso_id):
        fila = self.conn.execute(
            "SELECT * FROM casos WHERE id=?", (caso_id,)).fetchone()
        if not fila:
            raise ErrorDominio(f"caso no encontrado: {caso_id}")
        return fila

    def registrar_envio(self, caso_id, canal, folio=None,
                        confirmacion_humana=False, idempotency_key=None):
        payload = dict(caso_id=caso_id, canal=canal, folio=folio)

        def _registrar():
            if confirmacion_humana is not True:
                raise ErrorDominio(
                    "Se requiere confirmación humana explícita "
                    "(confirmacion_humana=true) antes de registrar un "
                    "envío como enviado. El MVP no envía mensajes reales; "
                    "registra el envío que la persona hizo por el canal "
                    "oficial.")
            fila = self._fila_caso(caso_id)
            if fila["estado_caso"] not in ("borrador",):
                raise ErrorDominio(
                    f"El caso ya está en estado '{fila['estado_caso']}'; "
                    "no se puede registrar otro envío.")
            if not canal.strip():
                raise ErrorDominio("canal es obligatorio.")
            with self.conn:
                self.conn.execute(
                    "UPDATE casos SET estado_caso='enviado', enviado_en=?, "
                    "folio=?, canal_envio=? WHERE id=?",
                    (_ahora(), folio, canal, caso_id))
                self._evento(caso_id, "envio_registrado",
                             {"canal": canal, "folio": folio,
                              "confirmacion_humana": True})
            return self.consultar_caso(caso_id)

        return self._con_idempotencia("registrar_envio", idempotency_key,
                                      payload, _registrar)

    def registrar_respuesta(self, caso_id, tipo_respuesta, resumen=None,
                            idempotency_key=None):
        payload = dict(caso_id=caso_id, tipo_respuesta=tipo_respuesta,
                       resumen=resumen)

        def _registrar():
            if tipo_respuesta not in TIPOS_RESPUESTA:
                raise ErrorDominio(
                    f"tipo_respuesta inválido: {tipo_respuesta}. "
                    f"Válidos: {sorted(TIPOS_RESPUESTA)}")
            fila = self._fila_caso(caso_id)
            if fila["estado_caso"] == "borrador":
                raise ErrorDominio(
                    "No se puede registrar respuesta de un caso en borrador; "
                    "primero registra el envío con confirmación humana.")
            valida = TIPOS_RESPUESTA[tipo_respuesta]
            respuesta_id = "resp-" + uuid.uuid4().hex[:12]
            ahora = _ahora()
            with self.conn:
                self.conn.execute(
                    "INSERT INTO respuestas VALUES (?,?,?,?,?,?)",
                    (respuesta_id, caso_id, tipo_respuesta,
                     1 if valida else 0, resumen, ahora))
                if valida and not fila["primera_respuesta_valida_en"]:
                    self.conn.execute(
                        "UPDATE casos SET primera_respuesta_valida_en=? "
                        "WHERE id=?", (ahora, caso_id))
                if tipo_respuesta == "resolucion":
                    self.conn.execute(
                        "UPDATE casos SET estado_caso='resuelto', "
                        "resuelto_en=? WHERE id=?", (ahora, caso_id))
                elif valida and fila["estado_caso"] == "enviado":
                    self.conn.execute(
                        "UPDATE casos SET estado_caso='respondido' "
                        "WHERE id=?", (caso_id,))
                self._evento(caso_id, "respuesta_registrada",
                             {"tipo_respuesta": tipo_respuesta,
                              "cuenta_como_respuesta_valida": valida})
            return {"respuesta_id": respuesta_id, "caso_id": caso_id,
                    "tipo_respuesta": tipo_respuesta,
                    "cuenta_como_respuesta_valida": valida,
                    "caso": self.consultar_caso(caso_id)}

        return self._con_idempotencia("registrar_respuesta",
                                      idempotency_key, payload, _registrar)

    def consultar_caso(self, caso_id):
        fila = self._fila_caso(caso_id)
        eventos = [dict(e) for e in self.conn.execute(
            "SELECT tipo, detalle, creado_en FROM eventos "
            "WHERE caso_id=? ORDER BY id", (caso_id,))]
        for e in eventos:
            e["detalle"] = json.loads(e["detalle"])
        respuestas = [dict(r) for r in self.conn.execute(
            "SELECT id, tipo_respuesta, valida, resumen, recibida_en "
            "FROM respuestas WHERE caso_id=? ORDER BY recibida_en",
            (caso_id,))]
        for r in respuestas:
            r["cuenta_como_respuesta_valida"] = bool(r.pop("valida"))
        return {**dict(fila), "eventos": eventos, "respuestas": respuestas}

    # ---------- estadísticas públicas ----------
    def estadisticas_publicas(self, nivel=None, institucion=None, tema=None,
                              estado=None, municipio=None):
        condiciones, params = [], []
        for columna, valor in [("nivel", nivel), ("institucion", institucion),
                               ("tema", tema), ("estado", estado),
                               ("municipio", municipio)]:
            if valor:
                condiciones.append(f"{columna}=?")
                params.append(valor)
        where = (" WHERE " + " AND ".join(condiciones)) if condiciones else ""
        filas = [dict(f) for f in self.conn.execute(
            f"SELECT * FROM casos{where}", params)]
        enviados = [f for f in filas if f["enviado_en"]]
        respondidos = [f for f in enviados
                       if f["primera_respuesta_valida_en"]]
        resueltos = [f for f in filas if f["estado_caso"] == "resuelto"]
        ahora = datetime.now(timezone.utc)
        vencidos = []
        dias_respuesta = []
        for f in enviados:
            enviado = datetime.fromisoformat(f["enviado_en"])
            if f["primera_respuesta_valida_en"]:
                respondido = datetime.fromisoformat(
                    f["primera_respuesta_valida_en"])
                dias_respuesta.append(
                    (respondido - enviado).total_seconds() / 86400)
            elif (ahora - enviado).days > PLAZO_RESPUESTA_DIAS:
                vencidos.append(f)

        def agrupar(clave):
            grupos = {}
            for f in enviados:
                nombre = f[clave] or "sin_clasificar"
                g = grupos.setdefault(nombre, {"enviados": 0,
                                               "respondidos": 0})
                g["enviados"] += 1
                if f["primera_respuesta_valida_en"]:
                    g["respondidos"] += 1
            for g in grupos.values():
                g["tasa_respuesta"] = (round(g["respondidos"] / g["enviados"], 4)
                                       if g["enviados"] else None)
            return grupos

        return {
            "definiciones": {
                "respuesta_valida": "Respuesta sustantiva, resolución, "
                    "negativa fundada o canalización con datos. Un acuse "
                    "automático o acuse con folio NO cuenta.",
                "vencido_sin_respuesta": f"Enviado hace más de "
                    f"{PLAZO_RESPUESTA_DIAS} días sin respuesta válida "
                    "(referencia operativa, no plazo legal universal).",
                "imparcialidad": "Las mismas definiciones y métricas para "
                    "todas las instituciones, niveles y partidos.",
                "privacidad": "Agregados sin datos personales.",
            },
            "filtros": {"nivel": nivel, "institucion": institucion,
                        "tema": tema, "estado": estado,
                        "municipio": municipio},
            "totales": {
                "casos": len(filas),
                "borradores": len([f for f in filas
                                   if f["estado_caso"] == "borrador"]),
                "enviados": len(enviados),
                "con_folio": len([f for f in enviados if f["folio"]]),
                "respondidos_validos": len(respondidos),
                "resueltos": len(resueltos),
                "vencidos_sin_respuesta": len(vencidos),
                "tasa_respuesta": (round(len(respondidos) / len(enviados), 4)
                                   if enviados else None),
                "dias_medianos_respuesta": (
                    round(statistics.median(dias_respuesta), 2)
                    if dias_respuesta else None),
            },
            "por_institucion": agrupar("institucion"),
            "por_nivel": agrupar("nivel"),
            "por_tema": agrupar("tema"),
            "por_estado": agrupar("estado"),
            "cobertura_catalogo": {k: v for k, v in self.catalogo_nacional.cobertura(estado=estado, nivel=nivel).items() if k != "legislativo"},
        }
