"""Persistencia SQLite y reglas del dominio.

Principios aplicados en código:
- Justo e imparcial: las mismas definiciones y métricas para todas las
  instituciones, niveles y partidos. No hay campos de partido en métricas.
- Transparente: cada caso guarda su historial de eventos; las estadísticas
  públicas son agregados reproducibles desde los casos.
- Privacidad: las estadísticas públicas nunca incluyen datos personales.
- Un acuse automático NO cuenta como respuesta válida.
- Registrar un envío exige confirmación humana explícita.
"""

import hashlib
import json
import os
import sqlite3
import statistics
import unicodedata
import uuid
from datetime import datetime, timezone

from .seed import REGLAS, nodos_semilla
from .competencia import TEMAS, PILOTOS, ALCALDIAS_CDMX, puntuar, confianza, norm as _norm_comp
from .catalogo import CatalogoNacional, ruta_presion
from .jev import resumen_catalogo_jev, construir_request, candidatos_etapa2, clasificar_con_jev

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


class ErrorDominio(ValueError):
    pass


def _ahora():
    return datetime.now(timezone.utc).isoformat()


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def ruta_db_por_defecto():
    env = os.environ.get("MCP_CIUDADANO_DB")
    if env:
        return env
    base = os.path.join(os.path.dirname(__file__), "..", "..", "data")
    return os.path.normpath(os.path.join(base, "casos.sqlite3"))


class Almacen:
    def __init__(self, ruta=None):
        self.ruta = ruta or ruta_db_por_defecto()
        if self.ruta != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.ruta)),
                        exist_ok=True)
        self.conn = sqlite3.connect(self.ruta)
        self.conn.row_factory = sqlite3.Row
        self._crear_esquema()
        self.nodos = {n["id"]: n for n in nodos_semilla()}
        try:
            import json as _json
            _ruta = os.path.join(os.path.dirname(__file__), "personas.json")
            with open(_ruta, encoding="utf-8") as _f:
                _datos = _json.load(_f)
            self.personas = _datos.get("personas", [])
            self.catalogo_personas = {k: v for k, v in _datos.items() if k != "personas"}
        except Exception:
            self.personas = []
            self.catalogo_personas = {"conteo_personas_cargadas": 0}
        self.catalogo_nacional = CatalogoNacional()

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

    # ---------- responsables y competencia ----------
    def _persona_a_responsable(self, per, score=0, hits=None):
        c=per.get("contacto") or {}
        return {"id":per["id"],"nombre":per["institucion"],"titular":per["nombre"],"rol":per.get("rol"),"nivel":per.get("nivel"),"poder":per.get("poder"),"territorio":per.get("territorio"),"temas":[per.get("tema")] if per.get("tema") else [],"competencia":per.get("descripcion"),"canal_oficial":c.get("sitio") or c.get("formulario"),"contacto":{"email":c.get("email"),"email_verificado_en":c.get("email_verificado_en"),"telefono":c.get("telefono"),"sitio":c.get("sitio"),"formulario":c.get("formulario"),"nota":c.get("nota"),"estado":c.get("estado") or ("verificado" if c.get("email") else "pendiente_verificacion")},"contacto_directo":c.get("email") or "pendiente_verificacion","foto":per.get("foto"),"desde":per.get("desde"),"fuente":per.get("fuente"),"fuente_url":per.get("fuente_url"),"verificado_en":per.get("verificado_en"),"score":score,"palabras_clave_detectadas":hits or []}

    def buscar_responsable(self, consulta="", tema=None, nivel=None, estado=None, limite=10, municipio=None, colonia=None):
        # Si la consulta describe un problema, puntuar por ontología.
        ranked,_=puntuar(consulta or tema or "", estado, municipio, colonia)
        tema_detectado=ranked[0]["tema"] if ranked and ranked[0]["score"]>=6 else tema
        q=_normalizar(consulta)
        resultados=[]
        for per in self.personas:
            if nivel and per.get("nivel")!=nivel: continue
            if estado and per.get("territorio") and _normalizar(estado) not in _normalizar(per.get("territorio")) and per.get("nivel")!="federal": continue
            texto=_normalizar(" ".join(str(per.get(k) or "") for k in ["nombre","rol","institucion","territorio","tema","descripcion"]))
            score=0; hits=[]
            if q and q in texto: score+=10; hits.append({"palabra_clave":consulta,"puntos":10})
            for tok in q.split():
                if len(tok)>3 and tok in texto: score+=2
            if tema_detectado and _normalizar(tema_detectado.replace("_"," ")) in texto: score+=6
            if tema and _normalizar(tema.replace("_"," ")) in texto: score+=6
            if municipio and _normalizar(municipio) in texto: score+=8
            if colonia and _normalizar(colonia) in texto: score+=4
            if score or not q:
                resultados.append(self._persona_a_responsable(per,score,hits))
        # nodos semilla como respaldo honesto
        for nodo in self.nodos.values():
            if nivel and nodo["nivel"]!=nivel: continue
            if estado and nodo["estado"] and _normalizar(nodo["estado"])!=_normalizar(estado): continue
            texto=_normalizar(nodo["nombre"]+" "+" ".join(nodo["temas"])+" "+nodo["competencia"])
            if q and q not in texto and not (tema_detectado and tema_detectado in nodo["temas"]): continue
            if any(r["id"]==nodo["id"] for r in resultados): continue
            resultados.append({**nodo,"rol":None,"territorio":nodo.get("estado") or "México","contacto":{"email":None,"telefono":None,"sitio":nodo.get("canal_oficial"),"formulario":None,"estado":"pendiente_verificacion" if not nodo.get("canal_oficial") else "sitio_oficial"},"score":3 if tema_detectado in nodo["temas"] else 1,"palabras_clave_detectadas":[]})
        if consulta and (not nivel or nivel=="municipal"):
            for m in self.catalogo_nacional.buscar(consulta, estado=estado, limite=limite):
                if any(r["id"]==m["id"] for r in resultados): continue
                resultados.append({"id":m["id"],"nombre":m["nombre"],"titular":m["titular"],"titular_estado":m["titular_estado"],"rol":m["rol"],"nivel":"municipal","territorio":m["territorio"],"estado":m["estado"],"cvegeo":m["cvegeo"],"cabecera":m["cabecera"],"poblacion":m["poblacion"],"prioridad":m["prioridad"],"temas":m["temas"],"contacto":m["contacto"],"foto":m["foto"],"fuente":m["fuente"],"fuente_url":m["fuente_url"],"verificado_en":m["verificado_en"],"nota":m["nota"],"score":m["score"],"palabras_clave_detectadas":[]})
        resultados.sort(key=lambda x:(-x.get("score",0), x.get("nombre") or ""))
        return {"total":len(resultados),"tema_detectado":tema_detectado,"catalogo_personas":self.catalogo_personas,"cobertura_catalogo":self.catalogo_nacional.cobertura(estado=estado,nivel=nivel),"responsables":resultados[:max(1,min(limite,50))]}

    def _responsable_optimo(self, principal, estado, municipio, colonia, descripcion):
        tema=principal["tema"]; terr=_norm_comp(" ".join(x for x in [estado,municipio,colonia,descripcion] if x))
        # Piloto Neza con área y persona verificadas
        if "nezahualcoyotl" in terr or "prados de aragon" in terr or "57179" in terr:
            area=PILOTOS["nezahualcoyotl"]["areas"].get(tema)
            if area:
                inst,tit,rol,email,tel,fuente=area
                return {"id":"mun-15058-area-"+tema,"nombre":inst,"titular":tit,"rol":rol,"nivel":"municipal","territorio":"Nezahualcóyotl, Estado de México"+(f", {colonia}" if colonia else ""),"contacto":{"email":email,"email_verificado_en":"2026-12-23" if email else None,"telefono":tel,"sitio":fuente,"formulario":None,"estado":"verificado" if email else "pendiente_verificacion","nota":"Correo institucional verificado." if email else "Correo pendiente; usar teléfono/oficialía, no inventar."},"fuente":"Directorio oficial Nezahualcóyotl vía mapa-completo-de-mexico","verificado_en":"2026-12-23"}
            inst,tit,rol,email,tel,fuente=PILOTOS["nezahualcoyotl"]["presidente"]
            return {"id":"mun-15058","nombre":inst,"titular":tit,"rol":rol,"nivel":"municipal","territorio":"Nezahualcóyotl, Estado de México","contacto":{"email":None,"telefono":tel,"sitio":fuente,"estado":"pendiente_verificacion"},"fuente":"Mapa completo de México","verificado_en":"2026-12-23"}
        # Alcaldías CDMX
        for key,(tit,web) in ALCALDIAS_CDMX.items():
            if key in terr:
                return {"id":"mun-cdmx-"+key.replace(" ","-"),"nombre":"Alcaldía "+key.title(),"titular":tit,"rol":"Alcalde/alcaldesa (2024–2027)","nivel":"municipal","territorio":key.title()+", Ciudad de México","contacto":{"email":None,"telefono":"*0311 · 55 5658 1111 (Locatel / SUAC)","sitio":web,"formulario":"https://atencionciudadana.cdmx.gob.mx","estado":"formulario_verificado_correo_pendiente","nota":"Reportar por SUAC/Locatel con folio; correo alcaldía pendiente."},"fuente":"Mapa completo de México, alcaldías CDMX","verificado_en":"2026-12-23"}
        # Municipio/alcaldía nacional INEGI: nodo territorial aunque titular pendiente
        if principal["nivel"]=="municipal" and (municipio or colonia):
            mun,col=self.catalogo_nacional.buscar_municipio(municipio,estado,colonia)
            if mun:
                return {"id":mun["id"],"nombre":("Alcaldía " if mun["clave_entidad"]=="09" else "Ayuntamiento de ")+mun["nombre"],"titular":mun["titular"],"titular_estado":mun["titular_estado"],"rol":principal["rol_directo"]+" · "+mun["rol"],"nivel":"municipal","territorio":mun["territorio"]+(f", {col['nombre']} {col.get('codigo_postal') or ''}" if col else ""),"estado":mun["estado"],"cvegeo":mun["cvegeo"],"cabecera":mun["cabecera"],"poblacion":mun["poblacion"],"prioridad":mun["prioridad"],"contacto":mun["contacto"],"foto":mun["foto"],"fuente":mun["fuente"],"fuente_url":mun["fuente_url"],"verificado_en":mun["verificado_en"],"nota":mun["nota"]}
        # Persona del catálogo que mejor encaja por tema/nivel/territorio
        preferidas={"carreteras_federales":["infraestructura","sict"],"electricidad":["energia"],"telecom":["transformacion digital","infraestructura"],"escuela":["educacion"],"salud":["salud"],"transporte":["movilidad","transporte","infraestructura"],"registro_civil":["gobierno estatal"],"corrupcion":["anticorrupcion"],"transparencia":["anticorrupcion"],"derechos_humanos":["derechos humanos"]}
        candidatos=[]
        for per in self.personas:
            if per.get("nivel")!=principal["nivel"]: continue
            texto=_normalizar(" ".join(str(per.get(k) or "") for k in ["institucion","tema","descripcion","territorio","rol"]))
            score=0
            if _normalizar(tema.replace("_"," ")) in texto: score+=8
            for tok in _normalizar(principal["rol_directo"]).split():
                if len(tok)>4 and tok in texto: score+=1
            for pref in preferidas.get(tema,[]):
                if pref in texto: score+=12
            _terr=_normalizar(per.get("territorio") or "")
            _alias={"estado de mexico":["mexico","estado de mexico"],"ciudad de mexico":["ciudad de mexico","cdmx"]}
            if estado and (_normalizar(estado) in _terr or _terr in _alias.get(_normalizar(estado),[])): score+=20
            elif estado and principal["nivel"]=="estatal": score-=15
            if municipio and _normalizar(municipio) in texto: score+=10
            if per.get("institucion") in ("Presidencia de la República",) and tema not in ("gobierno",): score-=20
            if score>0: candidatos.append((score,per))
        if candidatos:
            candidatos.sort(key=lambda x:-x[0])
            return self._persona_a_responsable(candidatos[0][1],candidatos[0][0])
        # Respaldo por rol, sin persona inventada
        return {"id":None,"nombre":principal["institucion_tipo"],"titular":None,"rol":principal["rol_directo"],"nivel":principal["nivel"],"territorio":", ".join(x for x in [colonia,municipio,estado] if x) or "México","contacto":{"email":None,"telefono":None,"sitio":None,"formulario":None,"estado":"pendiente_verificacion","nota":"Identifica el ayuntamiento/alcaldía/dependencia concreta y verifica canal oficial antes de enviar."},"fuente":"Ontología de competencia; titular pendiente en catálogo","verificado_en":None}

    def identificar_competencia(self, descripcion, estado=None, municipio=None, colonia=None, codigo_postal=None):
        ranked,_=puntuar(descripcion, estado, municipio, colonia or codigo_postal)
        ubicacion={"estado":estado,"municipio":municipio,"colonia":colonia,"codigo_postal":codigo_postal}
        if not ranked:
            return {"nivel":None,"tema":None,"responsable":None,"responsable_directo_optimo":None,"coadyuvante":"Oficialía de partes del ayuntamiento/alcaldía o dependencia más cercana","organo_control_escalamiento":"Contraloría de la institución; derechos humanos si hay abuso","fundamento":"No se identificó competencia con palabras clave suficientes.","por_que":"Falta describir el servicio o problema concreto.","confianza":"sin_coincidencia","score":0,"palabras_clave_detectadas":[],"datos_faltan":["qué servicio o problema es","calle/colonia/municipio/estado","desde cuándo y si hay riesgo"],"siguiente_paso":"Describe el problema con el servicio afectado y ubicación; si hay peligro, 911.","alternativas":[],"ubicacion":ubicacion,"catalogo_personas":self.catalogo_personas,"nota":"Orientación general, no asesoría legal. No se envía nada a autoridades."}
        principal=ranked[0]; segundo=ranked[1]["score"] if len(ranked)>1 else 0
        responsable=self._responsable_optimo(principal,estado,municipio,colonia,descripcion+" "+(codigo_postal or ""))
        faltan=list(principal["datos_faltan"])
        if not (municipio or colonia or codigo_postal): faltan.append("municipio/alcaldía o colonia/código postal")
        if not estado and principal["nivel"]!="federal": faltan.append("estado")
        _mun,_col=self.catalogo_nacional.buscar_municipio(municipio,estado,colonia,codigo_postal)
        _clave=_mun["clave_entidad"] if _mun else None
        _coad=self.catalogo_nacional.gobierno_estatal(_clave) if _clave and principal["nivel"]=="municipal" else principal["coadyuvante"]
        _control=self.catalogo_nacional.congreso_estatal(_clave) if _clave and principal["nivel"]=="municipal" else principal["organo_control_escalamiento"]
        return {"nivel":principal["nivel"],"tema":principal["tema"],"responsable":responsable,"ruta_presion_institucional":ruta_presion(responsable,_coad,_control,principal["tema"]),"cobertura_catalogo":self.catalogo_nacional.cobertura(estado=estado,nivel=principal["nivel"]),"responsable_directo_optimo":responsable,"rol_directo":principal["rol_directo"],"coadyuvante":principal["coadyuvante"],"organo_control_escalamiento":principal["organo_control_escalamiento"],"fundamento":principal["fundamento"],"por_que":principal["fundamento"],"confianza":confianza(principal["score"],segundo),"score":principal["score"],"scoring":{"metodo":"suma transparente de pesos por palabra clave/sinónimo + contexto territorial","palabras_clave_detectadas":principal["palabras_clave_detectadas"],"segundo_tema_score":segundo},"palabras_clave_detectadas":principal["palabras_clave_detectadas"],"datos_faltan":faltan,"siguiente_paso":principal["siguiente_paso"],"canal_contacto":responsable.get("contacto"),"alternativas":ranked[1:4],"ubicacion":ubicacion,"catalogo_personas":self.catalogo_personas,"nota":"Orientación general, no asesoría legal. Verifica canal oficial antes de enviar; el MCP no envía mensajes a autoridades."}

    def cobertura_catalogo(self, estado=None, nivel=None):
        return self.catalogo_nacional.cobertura(estado=estado, nivel=nivel)

    def catalogo_jev(self, descripcion=None, estado=None, municipio=None,
                     colonia=None, codigo_postal=None, tema=None):
        """Resumen Jev + request OpenRouter listo (sin llave, sin llamada).

        La clasificación en vivo solo ocurre si OPENROUTER_API_KEY está en
        entorno y MCP_JEV_ENABLED=1; si no, fallback palabras clave.
        """
        salida = {"resumen": resumen_catalogo_jev(),
                  "endpoint_principal": "https://openrouter.ai/api/v1/decisions",
                  "endpoint_alternativo_systemone": "https://openrouter.ai/api/v1/systemone",
                  "modelo": "typesafe/jev-1.16",
                  "nota_llave": "OPENROUTER_API_KEY solo en entorno/Vercel; nunca en repo/chat."}
        if descripcion:
            salida["request_etapa1_sin_llave"] = construir_request(
                descripcion, estado, municipio, colonia, codigo_postal)
            salida["clasificacion"] = clasificar_con_jev(
                descripcion, estado, municipio, colonia, codigo_postal)
            tema = tema or (salida["clasificacion"].get("tema") or
                            (salida["clasificacion"].get("principal") or {}).get("tema"))
        if tema:
            salida["etapa2_candidatos"] = candidatos_etapa2(tema, estado, municipio)
        return salida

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

Solicito respetuosamente:
1. Acuse de recibo con folio.
2. Respuesta por escrito sobre el fondo de esta petición, indicando el
   área responsable, las acciones a realizar y los plazos estimados.
3. En caso de no ser competencia de esta institución, la canalización al
   área competente con los datos de contacto institucionales.

Atentamente,
{nombre}
[correo o medio para recibir notificaciones]
[fecha]"""
        return {
            "tipo": tipo, "institucion": institucion, "texto": cuerpo,
            "requiere_confirmacion_humana": True,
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
            "cobertura_catalogo": self.catalogo_nacional.cobertura(estado=estado, nivel=nivel),
        }
