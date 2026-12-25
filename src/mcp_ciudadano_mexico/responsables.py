"""Quién es responsable: búsqueda, competencia y ruta institucional."""

import re
from functools import cached_property

from .catalogo import (USOS_RESTRINGIDOS, contacto_visible, ficha,
                       ficha_breve, nombre_institucion, ruta_presion,
                       sin_vacios, titularidad)
from .competencia import (TEMAS, canon_tema, confianza_tema,
                          detectar_emergencia, palabras, peor_confianza,
                          puntuar)
from .emergencias import TEMA_DEL_PELIGRO
from .jev import (ENDPOINT, ENDPOINT_ALT, MODELO, candidatos_etapa2,
                  clasificar_con_jev, construir_request,
                  resumen_catalogo_jev)
from .representacion import (cabildo_de, registro_representante,
                             representantes)
from .ruteo import EXCEPCIONES, Ruteador, organo_por_rol
from .territorio import canon_estado, norm

NOTA = ("Orientación general, no asesoría legal. Confirma el canal en el "
        "sitio oficial. Este servidor no envía nada a las autoridades.")
# A qué otras instituciones acudir, según el tema.
INSTANCIAS = {
    "consumo": ["profeco"], "servicios_financieros": ["condusef"],
    "elecciones": ["ine"], "agua_federal": ["conagua"],
    "derechos_humanos": ["cndh"], "electricidad": ["cfe", "profeco"],
    "telecom": ["profeco", "crt"], "gas": ["profeco"],
    "hidrocarburos": ["pemex", "asea", "fgr"],
    "salud": ["conamed", "cofepris"], "salubridad": ["cofepris"],
    "seguridad_social": ["imss", "issste", "profedet"],
    "justicia": ["fgr", "ifdp"], "laboral": ["profedet"],
    "corrupcion": ["anticorrupcion", "asf"],
    "transparencia": ["transparencia-pueblo"],
    "impuestos_federales": ["sat", "prodecon"],
    "medio_ambiente": ["profepa", "conagua"],
    "programas_sociales": ["bienestar", "anticorrupcion"],
    "violencia_familiar": ["mujeres"], "ninez": ["dif"],
}
RUTA_TRANSPARENCIA = [
    "1. Pide la información a la institución que la tiene, en su unidad de "
    "transparencia o en la Plataforma Nacional de Transparencia, y guarda el "
    "folio.",
    "2. Si no contestan, la niegan o llega incompleta: recurso de revisión. "
    "Si debía publicarse y no está: denuncia.",
]
_PIDE_REPRESENTANTE = {"diputado", "diputada", "diputacion", "senador",
                       "senadora", "senaduria", "regidor", "regidora",
                       "sindico", "sindica", "representante", "legislador",
                       "legisladora", "cabildo", "concejal",
                       "concejala", "concejalia", "concejo", "regiduria",
                       "sindicatura"}
# Temas en los que el control no es la contraloría del municipio o el estado.
_CONTROL_PROPIO = {"corrupcion", "transparencia"}


# En una emergencia, lo que la acción inmediata ya dice no se repite.
_SIN_REPETIR = ("911", "72 horas", "Línea de la Vida", "071", "089")
_ENLACE = re.compile(r"^(?:Después|También|Si no,) ")

_CARGO_MUNICIPAL = re.compile(
    r"(?:el |la )?(?:alcaldes?a?|president[ea] municipal|ayuntamiento|"
    r"alcaldia|municipio)(?: de(?: la)?)?(?: |$)")


def _pide_representante(consulta):
    texto = norm(consulta)
    sueltas = {p.removesuffix(fin) for p in texto.split()
               for fin in ("", "s", "es")}
    return bool(sueltas & _PIDE_REPRESENTANTE
                or re.search(r"\b(?:me|nos) representan?\b", texto))


_ENCABEZA = re.compile(
    r"\b(?:president[ea] municipal|alcaldes?a?|gobernador\w*)\b")
_PREGUNTA_QUIEN = re.compile(
    r"\bquien(?:es)?\b|\bcomo se llaman?\b|\b(?:nombres?|correos?|telefonos?|"
    r"contactos?) (?:de|del)\b|\b(?:hablar|comunicar\w*|contactar|escribirle)\b")


def _pregunta_quien_es(consulta):
    """«¿Quién es mi regidor?» no es un problema: es una pregunta."""
    texto = norm(consulta)
    return bool(_PREGUNTA_QUIEN.search(texto) and (
        _pide_representante(consulta) or _ENCABEZA.search(texto)))


def _despues_del_peligro(emergencia, paso):
    """El consejo del peligro y luego el trámite, sin repetir ni contradecir.

    Del trámite se quita lo que habla del 911: manda la acción inmediata.
    """
    accion = emergencia["accion_inmediata"]
    dicho = [frase for frase in _SIN_REPETIR if frase in accion]
    resto = " ".join(trozo for trozo in re.split(r"(?<=[.;]) ", paso)
                     if not any(frase in trozo for frase in dicho))
    if not resto:
        return accion
    resto = re.sub(r"; (?=[A-Z])", ". ", resto)
    return f"{accion} Después: {_ENLACE.sub('', resto).rstrip('.;')}."


def _pregunta_un_problema(resultados):
    return confianza_tema(resultados) in ("alta", "media")


class ResponsablesMixin:
    # ---------- fichas ----------
    @cached_property
    def _personas_por_id(self):
        return {p["id"]: p for p in self.personas}

    @cached_property
    def _ruteador(self):
        areas = {id_ for id_ in self._personas_por_id if "-area-" in id_}
        return Ruteador(self.catalogo_nacional, areas)

    def _registro(self, id_):
        """Registro de cualquier id que este servidor haya devuelto."""
        if not id_ or id_.startswith("col-"):
            return None
        nodo = self.catalogo_nacional.nodo(id_)
        if nodo:
            return nodo
        area = self._personas_por_id.get(id_)
        if area:
            return {**area, "nombre": area["institucion"],
                    "titular": area["nombre"],
                    "nota": area["contacto"].get("nota")}
        representante = registro_representante(id_)
        if representante:
            return representante
        organo = organo_por_rol(id_, self.catalogo_nacional)
        if organo:
            return organo
        # Versiones anteriores daban ids por tema: mun-15058-area-baches.
        anterior = re.fullmatch(r"(mun-\d{5})-area-(\w+)", id_)
        if anterior and anterior[2] in TEMAS:
            actual = self._ruteador.municipal(
                self.catalogo_nacional.nodo(anterior[1]), anterior[2])
            return self._registro(actual)
        semilla = self.nodos.get(id_)
        return semilla and {
            **semilla, "rol": None, "clave_entidad": None,
            "territorio": semilla["estado"] or "México",
            "contacto": {"sitio": semilla["canal_oficial"]}}

    def _ficha(self, id_):
        registro = self._registro(id_)
        return registro and ficha(registro)

    def resolver_responsable(self, responsable_id):
        """Ficha mínima de cualquier id que el MCP haya devuelto, o None.

        {id, nombre, nivel, clave_entidad, territorio, titular, rol, contacto}
        """
        registro = self._registro(responsable_id)
        if not registro:
            return None
        clave = registro.get("clave_entidad")
        if not clave and registro["nivel"] == "municipal":
            municipio = self.catalogo_nacional.nodo(registro["id"][:9])
            clave = municipio and municipio["clave_entidad"]
        return {"id": registro["id"], "nombre": nombre_institucion(registro),
                "nivel": registro["nivel"], "clave_entidad": clave,
                "territorio": registro.get("territorio"),
                "titular": titularidad(registro)["titular"],
                "rol": registro.get("rol"),
                "contacto": registro.get("contacto") or {}}

    # ---------- búsqueda ----------
    def _indice(self):
        """[(registro, palabras del nombre y titular, palabras del resto)]."""
        catalogo = self.catalogo_nacional
        if catalogo.indice_busqueda is None:
            catalogo.indice_busqueda = self._crear_indice()
        return catalogo.indice_busqueda

    def _crear_indice(self):
        areas = [self._registro(i) for i in self._personas_por_id
                 if "-area-" in i]
        registros = [*self.catalogo_nacional.nodos,
                     *self.catalogo_nacional.municipios, *areas,
                     self._registro("fed-transparencia")]
        return [(r, set(palabras(f"{r['nombre']} {r.get('titular') or ''} "
                                 f"{r['id'].replace('-', ' ')}")),
                 set(palabras(" ".join([
                     r.get("rol") or "", r.get("territorio") or "",
                     *(t.replace("_", " ") for t in r.get("temas") or [])]))))
                for r in registros]

    @staticmethod
    def _parecido(buscadas, nombre, resto):
        """Puntos por palabra completa; pide al menos la mitad."""
        en_nombre = buscadas & nombre
        en_resto = (buscadas & resto) - en_nombre
        if 2 * len(en_nombre | en_resto) < len(buscadas):
            return 0
        completo = 40 if buscadas <= nombre else 0
        return completo + 10 * len(en_nombre) + 4 * len(en_resto)

    def _coincidencias(self, consulta, nivel, lugar):
        cargo = _CARGO_MUNICIPAL.match(norm(consulta))
        if cargo and nivel in (None, "municipal"):
            consulta, nivel = norm(consulta)[cargo.end():], "municipal"
        buscadas = set(palabras(consulta))
        clave = lugar["clave"]
        municipio = lugar["municipio"]
        hallados = []
        for registro, nombre, resto in self._indice():
            es_municipal = registro["nivel"] == "municipal"
            if nivel and registro["nivel"] != nivel:
                continue
            if municipio and es_municipal and (
                    registro["id"][:9] != municipio["id"]):
                continue
            de = (registro.get("cvegeo") or registro["id"][4:6] if es_municipal
                  else registro.get("clave_entidad"))
            if clave and registro["nivel"] != "federal" and (
                    str(de)[:2] != clave):
                continue
            puntos = self._parecido(buscadas, nombre, resto) if buscadas else 1
            if puntos:
                hallados.append((puntos, registro))
        orden = {"federal": 3 if clave else 0, "estatal": 1, "municipal": 2}
        # A igual puntaje, el lugar más poblado: es el que más se busca.
        hallados.sort(key=lambda x: (
            -x[0], orden[x[1]["nivel"]], -(x[1].get("poblacion") or 0)))
        return hallados

    def _ids_del_tema(self, tema, texto, lugar):
        """La institución que atiende el tema y a dónde más acudir."""
        destino = self._ruteador.rutear(
            tema, texto, lugar["clave"], lugar["municipio"])
        return [i for i in dict.fromkeys([
            destino["id"], *destino.get("opciones", {}).values(),
            *INSTANCIAS.get(tema, [])]) if i]

    def buscar_responsable(self, consulta="", tema=None, nivel=None,
                           estado=None, municipio=None, colonia=None,
                           limite=10):
        consulta = consulta or ""
        limite = max(1, min(int(limite or 10), 50))
        lugar = self.catalogo_nacional.ubicar(
            estado, municipio, colonia, texto=consulta)
        avisos = list(lugar["avisos"])
        resultados = puntuar(consulta)
        tema_consulta = canon_tema(consulta)
        tema_detectado = canon_tema(tema) or tema_consulta or (
            resultados[0]["tema"] if _pregunta_un_problema(resultados)
            else None)
        if tema and not canon_tema(tema):
            avisos.append(f"No reconozco el tema «{tema}».")

        registros = {}
        coincidencias = self._coincidencias(consulta, nivel, lugar)
        # Un nombre completo gana; si no, primero quien atiende el problema.
        if norm(consulta) and not tema_consulta:
            registros.update((registro["id"], registro) for puntos, registro
                             in coincidencias if puntos >= 50)
        if tema_detectado:
            for id_ in self._ids_del_tema(tema_detectado, consulta, lugar):
                registro = self._registro(id_)
                if nivel in (None, registro["nivel"]):
                    registros.setdefault(id_, registro)
            if TEMAS[tema_detectado]["nivel"] == "municipal" and (
                    not lugar["municipio"]):
                avisos.append("Este tema lo atiende el gobierno local: dime "
                              "municipio o alcaldía y estado.")
        # En un problema bien reconocido, el resto solo haría ruido.
        if not registros or tema_consulta:
            for _, registro in coincidencias:
                registros.setdefault(registro["id"], registro)
        elegidos = list(registros.values())[:limite]
        representa = {}
        if _pide_representante(consulta):
            representa["representantes"] = self._representantes(lugar)
        return {
            "emergencia": detectar_emergencia(consulta),
            "total": len(registros), "mostrados": len(elegidos),
            "tema_detectado": tema_detectado,
            "responsables": [self._ficha_corta(r) for r in elegidos],
            "avisos": avisos,
            "municipios_posibles": lugar["municipios_posibles"],
            **representa,
            **self._aviso_si_falta([r["id"] for r in elegidos]),
            "nota": NOTA}

    @staticmethod
    def _representantes(lugar, ubicacion=None):
        ubicacion = ubicacion or {}
        if lugar["contradice"]:
            return {**representantes(), "como_precisar":
                    "Los datos del lugar no coinciden: confirma municipio o "
                    "alcaldía y estado."}
        municipio = lugar["municipio"]
        return representantes(
            lugar["clave"], municipio and municipio["cvegeo"],
            ubicacion.get("seccion_electoral"),
            ubicacion.get("distrito_federal"),
            ubicacion.get("distrito_local"))

    @staticmethod
    def _distrito_unico(representan):
        """La diputación local, solo si ya se sabe cuál es."""
        opciones = representan.get("diputacion_local", {}).get("opciones", [])
        return opciones[0]["id"] if len(opciones) == 1 else None

    @staticmethod
    def _ficha_corta(registro):
        """Ficha sin campos vacíos; la foto, solo si está verificada."""
        datos = ficha(registro)
        contacto = datos.pop("contacto")
        corta = {"titular": None, **sin_vacios(datos)}
        corta["contacto"] = sin_vacios({k: contacto.get(k) for k in (
            "email", "email_uso", "email_estado", "aviso_correo", "telefono",
            "sitio", "formulario")})
        corta.pop("nota", None)
        foto = registro.get("foto") or {}
        if foto.get("verificada"):
            corta["foto"] = foto
        return corta

    # ---------- competencia ----------
    def identificar_competencia(
            self, descripcion, estado=None, municipio=None, colonia=None,
            codigo_postal=None, latitud=None, longitud=None,
            seccion_electoral=None, distrito_federal=None,
            distrito_local=None, permiso_ubicacion=False,
            precision_ubicacion=None, detalle="resumen", tema=None,
            peligro=None):
        """Quién debe atender el problema.

        `tema` y `peligro` (un tipo o varios) los indica quien entendió la
        conversación, para lo que las listas de frases no reconocen.
        """
        lugar = self.catalogo_nacional.ubicar(
            estado, municipio, colonia, codigo_postal, descripcion)
        indicado = canon_tema(tema)
        if tema and not indicado:
            lugar["avisos"].append(f"No reconozco el tema «{tema}».")
        coordenadas = None
        if latitud is not None and longitud is not None:
            if permiso_ubicacion:
                coordenadas = {"latitud": latitud, "longitud": longitud}
            if not lugar["municipio"]:
                lugar["avisos"].append(
                    "Este servidor no convierte coordenadas en municipio: "
                    "dime municipio o alcaldía y estado.")
        ubicacion = {
            "estado": estado, "municipio": municipio, "colonia": colonia,
            "codigo_postal": codigo_postal,
            "seccion_electoral": seccion_electoral,
            "distrito_federal": distrito_federal,
            "distrito_local": distrito_local,
            "precision_ubicacion": precision_ubicacion,
            "coordenadas": coordenadas,
            "municipio_id": lugar["municipio"] and lugar["municipio"]["id"]}
        emergencia = detectar_emergencia(descripcion, peligro)
        resultados, seguro = self._temas(descripcion, indicado, emergencia)
        respuesta = {"emergencia": emergencia}
        if resultados:
            respuesta.update(self._competencia(
                resultados, descripcion, lugar, emergencia, seguro))
        else:
            pregunta = not emergencia and _pregunta_quien_es(descripcion)
            respuesta.update(self._sin_tema(emergencia, lugar, pregunta))
        if indicado:
            respuesta["tema_indicado"] = True
            if not emergencia:
                respuesta["avisos"] += self._otro_tema(descripcion, indicado)
        tema = respuesta["tema"]
        directo = respuesta["responsable"]
        respuesta["tres_poderes"] = self._tres_poderes(
            lugar, tema, ficha_breve)
        respuesta["representantes"] = self._representantes(lugar, ubicacion)
        if not resultados and pregunta:
            self._con_nombres(respuesta["representantes"], lugar)
        por_pedir = not emergencia and self._datos_por_pedir(
            directo and directo["id"],
            self._distrito_unico(respuesta["representantes"]), tema=tema)
        if por_pedir:
            respuesta["datos_por_pedir"] = por_pedir
        respuesta["ubicacion"] = sin_vacios(ubicacion)
        respuesta["nota"] = NOTA
        if detalle != "completo":
            return respuesta
        return {
            **respuesta,
            "responsable_directo_optimo": directo,
            "canal_contacto": directo and directo["contacto"],
            "fundamento": respuesta["por_que"],
            "scoring": {
                "metodo": "suma del peso de las frases reconocidas, sin "
                          "contar dos veces las mismas palabras",
                "score": resultados[0]["score"] if resultados else 0,
                "palabras_clave_detectadas":
                    respuesta["palabras_clave_detectadas"],
                "segundo_tema_score": (
                    resultados[1]["score"] if len(resultados) > 1 else 0)},
            "tres_poderes": self._tres_poderes(
                lugar, tema, lambda n: n and ficha(n)),
            "ruta_presion_institucional": self._ruta(
                directo, respuesta, lugar, tema),
            "ubicacion_confirmada": {
                **ubicacion, "permiso_ubicacion": bool(permiso_ubicacion),
                "publico_agregado": {
                    "colonia": colonia, "municipio": municipio,
                    "estado": estado, "codigo_postal": codigo_postal},
                "privacidad": "Las coordenadas solo se usan con tu permiso. "
                              "En público se agrupa por colonia o municipio, "
                              "nunca por domicilio."}}

    @staticmethod
    def _temas(descripcion, indicado, emergencia):
        """Los temas, del más probable al menos, y qué tan seguro es."""
        resultados = puntuar(descripcion, tema_indicado=indicado)
        seguro = "alta" if indicado else confianza_tema(resultados)
        if not emergencia or seguro == "alta":
            return resultados, seguro
        # Un tema dudoso no manda sobre el peligro: gana el trámite de este.
        propio = TEMA_DEL_PELIGRO.get(emergencia["tipo"])
        if propio and (not resultados or resultados[0]["tema"] != propio):
            return puntuar(descripcion, tema_indicado=propio), "media"
        if not propio and seguro == "baja":
            return [], seguro
        return resultados, seguro

    @staticmethod
    def _otro_tema(descripcion, indicado):
        """Aviso si el texto apunta con fuerza a un tema distinto."""
        del_texto = puntuar(descripcion)
        if (confianza_tema(del_texto) != "alta"
                or del_texto[0]["tema"] == indicado):
            return []
        return [f"Se indicó el tema «{indicado}», pero el texto parece "
                f"tratar de «{del_texto[0]['tema']}». Confírmalo con la "
                "persona."]

    @staticmethod
    def _con_nombres(representan, lugar):
        """Agrega quién integra el cabildo, si consta."""
        conocido = lugar["municipio"] and cabildo_de(lugar["municipio"]["id"])
        if conocido and "cabildo" in representan:
            representan["cabildo"].update(
                integrantes=[{c: p[c] for c in ("cargo", "nombre", "email")
                              if p.get(c)} for p in conocido["integrantes"]],
                verificado_en=conocido["verificado_en"])

    def _sin_tema(self, emergencia, lugar, pregunta=False):
        lugar_falta = ([] if lugar["municipio"]
                       else ["municipio o alcaldía y estado"])
        if emergencia:
            # Primero la vida: no se pide elegir un tema ni repetir nada.
            segun_el_caso = {
                "por_que": "Primero atiende la emergencia; el trámite puede "
                           "esperar.",
                "siguiente_paso": emergencia["accion_inmediata"],
                "datos_faltan": lugar_falta}
        elif pregunta:
            segun_el_caso = {
                "pregunta_quien_es": True,
                "por_que": "Pregunta quién gobierna o representa a ese lugar, "
                           "no por un problema.",
                "siguiente_paso":
                    "Contesta con «representantes» (cabildo, diputaciones y "
                    "senadurías) y, si pregunta por quien encabeza el "
                    "gobierno, con «tres_poderes». El cabildo suele "
                    "representar a todo el municipio, no a una colonia: puede "
                    "acudir a cualquiera de sus integrantes. Si quiere "
                    "pedirles algo, pregúntale qué.",
                "datos_faltan": lugar_falta}
        else:
            segun_el_caso = {
                "por_que": "Todavía no reconozco el servicio o problema.",
                "siguiente_paso":
                    "Si alguien corre peligro, llama al 911. Si no, cuéntame "
                    "qué falla y dónde, con otras palabras.",
                "datos_faltan": ["qué servicio o problema es", *lugar_falta,
                                 "desde cuándo ocurre"],
                "temas_disponibles": sorted(TEMAS),
                "como_indicar_tema":
                    "Repite la consulta con el parámetro «tema» y uno de "
                    "temas_disponibles. Si ninguno es, usa "
                    "buscar_responsable con el nombre de la institución."}
        return {
            "tema": None, "nivel": None, "confianza": "sin_coincidencia",
            "confianza_tema": "sin_coincidencia", "confianza_responsable":
            "sin_coincidencia", "responsable": None,
            "avisos": lugar["avisos"],
            "municipios_posibles": lugar["municipios_posibles"],
            "coadyuvante": "Oficialía de partes o atención ciudadana de tu "
                           "ayuntamiento o alcaldía",
            "organo_control_escalamiento": "Contraloría de la institución",
            "alternativas": [], "palabras_clave_detectadas": [],
            **segun_el_caso}

    def _competencia(self, resultados, descripcion, lugar, emergencia,
                     seguro):
        principal = resultados[0]
        tema = principal["tema"]
        datos = TEMAS[tema]
        destino = self._ruteador.rutear(
            tema, descripcion, lugar["clave"], lugar["municipio"])
        directo = self._responsable(destino, datos, lugar)
        faltan = self._datos_faltan(destino, datos, lugar)
        lugar_seguro = self._confianza_responsable(directo, destino, lugar)
        canal = self._canal_sugerido(directo, tema, faltan)
        siguiente = destino.get("siguiente_paso") or datos["siguiente_paso"]
        if emergencia:
            siguiente = self._siguiente_al_peligro(
                emergencia, tema, seguro, siguiente)
            # Solo lo que ubica a la autoridad; lo demás, ya sin peligro.
            faltan = [f for f in faltan if f == destino.get("falta")
                      or f not in datos["datos_faltan"]]
        elif "911" not in siguiente:
            # Ninguna lista de frases reconoce todos los peligros: el 911 se
            # menciona siempre. Igual en _sin_tema.
            siguiente = f"{siguiente} Si alguien corre peligro, llama al 911."
        respuesta = {
            "tema": tema, "nivel": destino["nivel"],
            "confianza": "baja" if lugar["dudoso"] else peor_confianza(
                seguro, lugar_seguro),
            "confianza_tema": seguro, "confianza_responsable": lugar_seguro,
            "responsable": directo,
            "canal_sugerido": canal,
            "por_que": destino.get("fundamento") or datos["fundamento"],
            "siguiente_paso": siguiente,
            "datos_faltan": faltan,
            "avisos": self._avisos(directo, lugar),
            "municipios_posibles": lugar["municipios_posibles"],
            "coadyuvante": (destino.get("coadyuvante")
                            or self._coadyuvante(tema, lugar)),
            "organo_control_escalamiento": self._control(
                directo, datos, tema)["nombre"],
            "rol_directo": (destino.get("rol") or destino.get("atiende")
                            or datos["rol"]),
            "alternativas": [
                {"tema": r["tema"], "rol": TEMAS[r["tema"]]["rol"],
                 "score": r["score"]} for r in resultados[1:4]],
            "palabras_clave_detectadas":
                principal["palabras_clave_detectadas"]}
        if seguro != "alta" and not emergencia:
            # Quien entendió la conversación puede elegir otro y repetir.
            respuesta["temas_disponibles"] = sorted(TEMAS)
        opciones = sin_vacios(destino.get("opciones", {}))
        if opciones:
            respuesta["opciones_segun_institucion"] = {
                caso: {"id": id_, "nombre": nombre_institucion(
                    self._registro(id_))} for caso, id_ in opciones.items()}
        return respuesta

    @staticmethod
    def _siguiente_al_peligro(emergencia, tema, seguro, tramite):
        """La acción y, si se sabe bien cuál es, el trámite que sigue."""
        tipo = emergencia["tipo"]
        if tipo == "secuestro" or (
                seguro != "alta" and TEMA_DEL_PELIGRO.get(tipo) != tema):
            return emergencia["accion_inmediata"]
        return _despues_del_peligro(emergencia, tramite)

    def _responsable(self, destino, datos, lugar):
        """Ficha del destino. Sin id seguro no se nombra a nadie."""
        directo = self._ficha(destino["id"])
        if directo and destino.get("rol"):
            # La solicitud va a una oficina, no a la persona titular.
            return {"id": directo["id"], "nombre": directo["nombre"],
                    "rol": destino["rol"], "titular": None,
                    "titular_estado": "pendiente_verificacion",
                    **sin_vacios({k: directo.get(k) for k in (
                        "nivel", "territorio", "contacto", "fuente",
                        "fuente_url", "verificado_en")})}
        if directo:
            return directo
        municipio = lugar["municipio"]
        return {"id": None,
                "nombre": destino.get("institucion") or datos["institucion"],
                "titular": None, "titular_estado": "pendiente_verificacion",
                "rol": destino.get("rol") or datos["rol"],
                "nivel": destino["nivel"],
                "territorio": municipio and municipio["territorio"],
                "contacto": contacto_visible(None),
                "nota": "Falta un dato para saber a qué oficina exacta "
                        "dirigirte; no se nombra a nadie por suposición."}

    @staticmethod
    def _confianza_responsable(directo, destino, lugar):
        # Si falta un dato para saber a quién le toca, o el lugar se
        # contradice, no hay certeza.
        if (not directo["id"] or destino.get("falta")
                or lugar["contradice"] or lugar["dudoso"]):
            return "baja"
        # Un órgano por rol no tiene fuente: falta confirmar su nombre.
        return "alta" if directo.get("fuente") else "media"

    @staticmethod
    def _datos_faltan(destino, datos, lugar):
        faltan = []
        if destino.get("falta"):
            faltan.append(destino["falta"])
        if destino["nivel"] != "federal":
            if not lugar["municipio"]:
                faltan.append("municipio o alcaldía")
            if not lugar["clave"]:
                faltan.append("estado")
        # El lugar ya se pidió arriba, o ya se sabe.
        lugares = {"estado", "entidad", "municipio", "y"}
        return faltan + [
            d for d in datos["datos_faltan"]
            if d != destino.get("falta")
            and not set(norm(d).split()) <= lugares]

    @staticmethod
    def _avisos(directo, lugar):
        return [*lugar["avisos"], *directo.pop("avisos", [])]

    @staticmethod
    def _canal_sugerido(directo, tema, faltan):
        """Por dónde empezar, sin ofrecer un correo hecho para otra cosa."""
        if not directo["id"]:
            return f"Para darte un canal necesito saber: {faltan[0]}."
        contacto = directo["contacto"] if directo.get("contacto") else {}
        uso = contacto.get("email_uso")
        sirve = uso not in USOS_RESTRINGIDOS or (
            uso == "transparencia" and tema == "transparencia")
        firme = contacto.get("email_estado") == "verificado"
        # Un correo por confirmar no va antes que un teléfono.
        if contacto.get("email") and uso and sirve and (
                firme or not contacto.get("telefono")):
            confirmar = "" if firme else " (confírmalo antes de escribir)"
            return f"Correo: {contacto['email']}{confirmar}"
        for campo, texto in (("telefono", "Teléfono"),
                             ("formulario", "Formulario"),
                             ("sitio", "Sitio oficial")):
            if contacto.get(campo):
                return f"{texto}: {contacto[campo]}"
        return ("Oficialía de partes o atención ciudadana. No tengo un canal "
                "confirmado: búscalo en el sitio oficial.")

    @staticmethod
    def _coadyuvante(tema, lugar):
        if (lugar["clave"], tema) in EXCEPCIONES:
            municipio = lugar["municipio"]
            if municipio:
                return nombre_institucion(municipio)
            return "Alcaldía" if lugar["clave"] == "09" else "Ayuntamiento"
        return TEMAS[tema]["coadyuvante"]

    def _control(self, directo, datos, tema):
        """A quién acudir si no responden: {id, nombre}."""
        id_ = directo["id"] or ""
        control = None
        if tema not in _CONTROL_PROPIO:
            if id_.startswith("mun-"):
                control = f"{id_[:9]}-area-contraloria"
            elif re.match(r"ent-\d\d(?:-(?!fiscalia|cedh|congreso|judicial)"
                          r"|$)", id_):
                control = self._ruteador.estatal(id_[4:6], "contraloria")
        if not control:
            return {"id": None, "nombre": datos["control"]}
        return {"id": control,
                "nombre": nombre_institucion(self._registro(control))}

    def _ruta(self, directo, respuesta, lugar, tema):
        if not tema:
            return ruta_presion(None, respuesta["coadyuvante"],
                                respuesta["organo_control_escalamiento"])
        coadyuvante = respuesta["coadyuvante"]
        if respuesta["nivel"] == "municipal" and lugar["clave"]:
            coadyuvante = self._ficha(f"ent-{lugar['clave']}")
        control = self._control(directo, TEMAS[tema], tema)
        return ruta_presion(
            directo, coadyuvante,
            self._ficha(control["id"]) or control["nombre"], tema)

    def _tres_poderes(self, lugar, tema, mostrar):
        """Quién ocupa cada poder en el lugar. No todos resuelven el caso."""
        cat, clave = self.catalogo_nacional, lugar["clave"]
        congreso = mostrar(cat.congreso_estatal(clave))
        return {
            "ejecutivo": {
                "municipal": mostrar(lugar["municipio"]),
                "estatal": mostrar(cat.gobierno_estatal(clave)),
                "federal": mostrar(cat.nodo("presidencia"))},
            "legislativo": {
                "cabildo_concejo": "Concejo de la alcaldía" if clave == "09"
                                   else "Cabildo del ayuntamiento",
                "congreso_estatal": congreso,
                "camara_diputados": mostrar(cat.nodo("diputados")),
                "senado": mostrar(cat.nodo("senado"))},
            "judicial": {
                "estatal": mostrar(cat.judicial_estatal(clave)),
                "federal_scjn": mostrar(cat.nodo("scjn"))},
            "instancias_segun_problema": [
                mostrar(cat.nodo(i)) for i in INSTANCIAS.get(tema, [])],
            "transparencia": {
                "federal": mostrar(cat.nodo("transparencia-pueblo")),
                "ruta": RUTA_TRANSPARENCIA}}

    # ---------- catálogo ----------
    def cobertura_catalogo(self, estado=None, nivel=None):
        return self.catalogo_nacional.cobertura(estado=estado, nivel=nivel)

    def catalogo_jev(self, descripcion=None, estado=None, municipio=None,
                     colonia=None, codigo_postal=None, tema=None,
                     incluir_request=False):
        """Ontología de temas y clasificación de un texto.

        Solo sale a la red si hay OPENROUTER_API_KEY y MCP_JEV_ENABLED=1.
        """
        salida = {"emergencia": detectar_emergencia(descripcion),
                  "resumen": resumen_catalogo_jev(),
                  "endpoint_principal": ENDPOINT,
                  "endpoint_alternativo_systemone": ENDPOINT_ALT,
                  "modelo": MODELO,
                  "nota_llave": "La llave vive solo en el entorno del "
                                "servidor; nunca en el repositorio ni en el "
                                "chat."}
        indicado = canon_tema(tema)
        if tema and not indicado:
            salida["avisos"] = [f"No reconozco el tema «{tema}»."]
        if descripcion:
            lugar_texto = (estado, municipio, colonia, codigo_postal)
            if incluir_request:
                salida["request_etapa1_sin_llave"] = construir_request(
                    descripcion, *lugar_texto)
            decision = clasificar_con_jev(descripcion, *lugar_texto)
            salida["clasificacion"] = decision
            indicado = indicado or decision.get("tema") or (
                decision.get("principal") or {}).get("tema")
        if indicado:
            lugar = self.catalogo_nacional.ubicar(
                estado, municipio, colonia, codigo_postal)
            salida["etapa2_candidatos"] = candidatos_etapa2(
                indicado, lugar["clave"],
                lugar["municipio"] and lugar["municipio"]["id"])
        return salida
