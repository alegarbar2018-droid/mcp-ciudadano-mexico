"""Quién es responsable: búsqueda, competencia y ruta institucional."""

import unicodedata

from .competencia import PILOTOS, ALCALDIAS_CDMX, puntuar, confianza, norm as _norm_comp
from .catalogo import ruta_presion
from .jev import resumen_catalogo_jev, construir_request, candidatos_etapa2, clasificar_con_jev


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


class ResponsablesMixin:
    def resolver_responsable(self, responsable_id):
        """Ficha mínima de cualquier id que el MCP haya devuelto, o None.

        {id, nombre, nivel, clave_entidad, territorio, titular, rol, contacto}
        """
        if not responsable_id:
            return None
        nodo = next((n for n in self.catalogo_nacional.municipios
                     if n["id"] == responsable_id), None) \
            or self.catalogo_nacional.nodo(responsable_id)
        if nodo:
            nombre = nodo["nombre"]
            if nodo["nivel"] == "municipal":
                nombre = ("Alcaldía " if nodo["clave_entidad"] == "09"
                          else "Ayuntamiento de ") + nombre
            return {"id": nodo["id"], "nombre": nombre, "nivel": nodo["nivel"],
                    "clave_entidad": nodo["clave_entidad"],
                    "territorio": nodo["territorio"], "titular": nodo["titular"],
                    "rol": nodo["rol"], "contacto": nodo["contacto"]}
        per = next((p for p in self.personas if p["id"] == responsable_id), None)
        if per:
            return {"id": per["id"], "nombre": per["institucion"],
                    "nivel": per.get("nivel"), "clave_entidad": per.get("clave_entidad"),
                    "territorio": per.get("territorio"), "titular": per["nombre"],
                    "rol": per.get("rol"), "contacto": per.get("contacto") or {}}
        semilla = self.nodos.get(responsable_id)
        if semilla:
            return {"id": semilla["id"], "nombre": semilla["nombre"],
                    "nivel": semilla["nivel"], "clave_entidad": None,
                    "territorio": semilla.get("estado"), "titular": None, "rol": None,
                    "contacto": {"email": None, "sitio": semilla.get("canal_oficial")}}
        return None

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
        if principal["nivel"]=="municipal" and ("nezahualcoyotl" in terr or "prados de aragon" in terr or "57179" in terr):
            area=PILOTOS["nezahualcoyotl"]["areas"].get(tema)
            if area:
                inst,tit,rol,email,tel,fuente=area
                return {"id":"mun-15058-area-"+tema,"nombre":inst,"titular":tit,"rol":rol,"nivel":"municipal","territorio":"Nezahualcóyotl, Estado de México"+(f", {colonia}" if colonia else ""),"contacto":{"email":email,"email_verificado_en":"2026-12-23" if email else None,"telefono":tel,"sitio":fuente,"formulario":None,"estado":"verificado" if email else "pendiente_verificacion","nota":"Correo institucional verificado." if email else "Correo pendiente; usar teléfono/oficialía, no inventar."},"fuente":"Directorio oficial Nezahualcóyotl vía mapa-completo-de-mexico","verificado_en":"2026-12-23"}
            inst,tit,rol,email,tel,fuente=PILOTOS["nezahualcoyotl"]["presidente"]
            return {"id":"mun-15058","nombre":inst,"titular":tit,"rol":rol,"nivel":"municipal","territorio":"Nezahualcóyotl, Estado de México","contacto":{"email":None,"telefono":tel,"sitio":fuente,"estado":"pendiente_verificacion"},"fuente":"Mapa completo de México","verificado_en":"2026-12-23"}
        # Alcaldías CDMX
        for key,(tit,web) in (ALCALDIAS_CDMX.items() if principal["nivel"]=="municipal" else []):
            if key in terr:
                return {"id":"mun-cdmx-"+key.replace(" ","-"),"nombre":"Alcaldía "+key.title(),"titular":tit,"rol":"Alcalde/alcaldesa (2024–2027)","nivel":"municipal","territorio":key.title()+", Ciudad de México","contacto":{"email":None,"telefono":"*0311 · 55 5658 1111 (Locatel / SUAC)","sitio":web,"formulario":"https://atencionciudadana.cdmx.gob.mx","estado":"formulario_verificado_correo_pendiente","nota":"Reportar por SUAC/Locatel con folio; correo alcaldía pendiente."},"fuente":"Mapa completo de México, alcaldías CDMX","verificado_en":"2026-12-23"}
        # Municipio/alcaldía nacional INEGI: nodo territorial aunque titular pendiente
        if principal["nivel"]=="municipal" and (municipio or colonia):
            mun,col=self.catalogo_nacional.buscar_municipio(municipio,estado,colonia)
            if mun:
                return {"id":mun["id"],"nombre":("Alcaldía " if mun["clave_entidad"]=="09" else "Ayuntamiento de ")+mun["nombre"],"titular":mun["titular"],"titular_estado":mun["titular_estado"],"rol":principal["rol_directo"]+" · "+mun["rol"],"nivel":"municipal","territorio":mun["territorio"]+(f", {col['nombre']} {col.get('codigo_postal') or ''}" if col else ""),"estado":mun["estado"],"cvegeo":mun["cvegeo"],"cabecera":mun["cabecera"],"poblacion":mun["poblacion"],"prioridad":mun["prioridad"],"contacto":mun["contacto"],"foto":mun["foto"],"fuente":mun["fuente"],"fuente_url":mun["fuente_url"],"verificado_en":mun["verificado_en"],"nota":mun["nota"]}
        # Persona del catálogo que mejor encaja por tema/nivel/territorio
        preferidas={"consumo":["profeco","consumidor"],"servicios_financieros":["condusef","financieros"],"elecciones":["ine","electoral"],"justicia":["fiscalia","poder judicial","defensoria"],"derechos_humanos":["cndh","derechos humanos"],"transparencia":["transparencia para el pueblo","anticorrupcion"],"corrupcion":["anticorrupcion","contraloria"],"carreteras_federales":["infraestructura","sict"],"electricidad":["energia"],"telecom":["transformacion digital","infraestructura"],"escuela":["educacion"],"salud":["salud"],"transporte":["movilidad","transporte","infraestructura"],"registro_civil":["gobierno estatal"],"corrupcion":["anticorrupcion"],"transparencia":["anticorrupcion"],"derechos_humanos":["derechos humanos"]}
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
            if tema=="transparencia" and per.get("id")=="transparencia-pueblo": score+=30
            if tema=="consumo" and per.get("id")=="profeco": score+=30
            if tema=="servicios_financieros" and per.get("id")=="condusef": score+=30
            if tema=="elecciones" and per.get("id")=="ine": score+=30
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

    def identificar_competencia(self, descripcion, estado=None, municipio=None, colonia=None, codigo_postal=None, latitud=None, longitud=None, seccion_electoral=None, distrito_federal=None, distrito_local=None, permiso_ubicacion=False, precision_ubicacion=None):
        ranked,_=puntuar(descripcion, estado, municipio, colonia or codigo_postal)
        ubicacion={"estado":estado,"municipio":municipio,"colonia":colonia,"codigo_postal":codigo_postal,
                   "seccion_electoral":seccion_electoral,"distrito_federal":distrito_federal,"distrito_local":distrito_local,
                   "permiso_ubicacion":bool(permiso_ubicacion),"precision_ubicacion":precision_ubicacion,
                   "coordenadas":{"latitud":latitud,"longitud":longitud} if permiso_ubicacion and latitud is not None and longitud is not None else None,
                   "publico_agregado":{"colonia":colonia,"municipio":municipio,"estado":estado,"codigo_postal":codigo_postal},
                   "privacidad":"Coordenadas/pin solo con permiso de la persona para enrutar; lo público se agrega por colonia/municipio, nunca domicilio exacto sin consentimiento."}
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
        _cat=self.catalogo_nacional
        _instancias=[]
        for _id in ("profeco","condusef","cndh","ine","transparencia-pueblo","anticorrupcion","asf","fgr","conagua","cfe","crt","profepa","cofepris","imss","issste","prodecon","ifdp","profedet","conamed"):
            _n=_cat.nodo(_id)
            _mapa={"consumo":["profeco"],"servicios_financieros":["condusef"],"elecciones":["ine"],"derechos_humanos":["cndh"],"transparencia":["transparencia-pueblo"],"corrupcion":["anticorrupcion","asf","fgr"],"agua_federal":["conagua"],"electricidad":["cfe","profeco"],"telecom":["crt","profeco"],"salud":["imss","issste","cofepris","conamed"],"justicia":["fgr","ifdp"],"seguridad_local":["fgr"]}
            if _n and (_id in _mapa.get(principal["tema"],[]) or _id in ("anticorrupcion","asf","transparencia-pueblo")):
                _instancias.append(_n)
        tres_poderes={
            "territorio":ubicacion["publico_agregado"],
            "ejecutivo":{"municipal":_mun,"estatal":_cat.gobierno_estatal(_clave) if _clave else None,"federal":_cat.nodo("presidencia")},
            "legislativo":{"cabildo_concejo":"Cabildo/concejo del ayuntamiento o alcaldía del municipio","congreso_estatal":_cat.congreso_estatal(_clave) if _clave else None,
                           "camara_diputados":_cat.nodo("diputados"),"senado":_cat.nodo("senado"),
                           "representacion":{"distrito_federal":distrito_federal,"distrito_local":distrito_local,"seccion_electoral":seccion_electoral,
                                             "estado":"verificado" if (distrito_federal or distrito_local) else "pendiente_verificacion",
                                             "regla":"Diputado federal: sección INE→distrito federal. Senadores: entidad. Diputado local: distrito local. Nunca inferir representante solo por colonia/municipio.",
                                             "dataset_oficial":"Cámara de Diputados listado/perfiles LXVI; Senado directorio/datos abiertos; cartografía INE SIGE8."}},
            "judicial":{"estatal":_cat.judicial_estatal(_clave) if _clave else None,"federal_scjn":_cat.nodo("scjn")},
            "instancias_segun_problema":_instancias,
            "transparencia":{"federal":_cat.nodo("transparencia-pueblo"),
                             "estatal":{"estado":"pendiente_verificacion","nota":"Órgano garante estatal según entidad; cargar solo con fuente oficial. Solicitud primero al sujeto obligado que tiene la información; recurso de revisión ante garante competente si no responden o niegan.",
                                        "congreso_estatal":_cat.congreso_estatal(_clave) if _clave else None},
                             "ruta":["1. Solicitud de información pública al sujeto obligado (unidad de transparencia) con folio.",
                                     "2. Si no responden, niegan o entregan incompleto: recurso de revisión ante autoridad garante competente (federal: Transparencia para el Pueblo; estatal: garante local verificado o pendiente).",
                                     "3. INAI extinto en 2025; no inventar sucesor único: datos personales y garantes por poder/sector según fuente oficial."]}}
        return {"nivel":principal["nivel"],"tema":principal["tema"],"responsable":responsable,"tres_poderes":tres_poderes,"ubicacion_confirmada":ubicacion,"ruta_presion_institucional":ruta_presion(responsable,_coad,_control,principal["tema"]),"cobertura_catalogo":self.catalogo_nacional.cobertura(estado=estado,nivel=principal["nivel"]),"responsable_directo_optimo":responsable,"rol_directo":principal["rol_directo"],"coadyuvante":principal["coadyuvante"],"organo_control_escalamiento":principal["organo_control_escalamiento"],"fundamento":principal["fundamento"],"por_que":principal["fundamento"],"confianza":confianza(principal["score"],segundo),"score":principal["score"],"scoring":{"metodo":"suma transparente de pesos por palabra clave/sinónimo + contexto territorial","palabras_clave_detectadas":principal["palabras_clave_detectadas"],"segundo_tema_score":segundo},"palabras_clave_detectadas":principal["palabras_clave_detectadas"],"datos_faltan":faltan,"siguiente_paso":principal["siguiente_paso"],"canal_contacto":responsable.get("contacto"),"alternativas":ranked[1:4],"ubicacion":ubicacion,"catalogo_personas":self.catalogo_personas,"nota":"Orientación general, no asesoría legal. Verifica canal oficial antes de enviar; el MCP no envía mensajes a autoridades."}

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
