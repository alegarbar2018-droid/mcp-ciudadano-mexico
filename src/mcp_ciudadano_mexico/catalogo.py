"""Catálogo nacional por fases: federal, 32 estados, 2,478 municipios/
alcaldías INEGI y colonias piloto. Sin titulares/correos/fotos/cuentas
inventadas: pendiente_verificacion cuando no consta en fuente oficial."""
import gzip, json, os, unicodedata

def norm(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c)).strip()

class CatalogoNacional:
    def __init__(self, ruta=None):
        if ruta is None:
            base = os.path.join(os.path.dirname(__file__), "catalogo_nacional.json")
            ruta = base + ".gz" if os.path.exists(base + ".gz") else base
        try:
            opener = gzip.open if ruta.endswith(".gz") else open
            with opener(ruta, "rt", encoding="utf-8") as f:
                self.doc = json.load(f)
        except Exception:
            self.doc = {"cobertura": {"total_nodos": 0, "por_nivel": {},
                                      "municipios_por_estado": {},
                                      "faltantes_por_fase": {}},
                        "entidades": {}, "nodos_federales_estatales": [],
                        "municipios": [], "colonias": []}
        def normalizar(r):
            for _k in ("titular","poder","rol","territorio","estado","clave_entidad","cvegeo","cabecera","poblacion","fuente","fuente_url","verificado_en","fase","prioridad","nota"):
                r.setdefault(_k, None)
            r.setdefault("titular_estado", "pendiente_verificacion")
            r.setdefault("temas", ["agua_municipal","drenaje","alumbrado","baches","basura","seguridad_local","licencias_locales","ruido","poda","predial","parques_mercados","corrupcion","transparencia"] if r.get("nivel") in ("municipal","colonia") else [])
            r.setdefault("foto", {"verificada": False, "estado": "pendiente_verificacion"})
            c=r.setdefault("contacto", {})
            for k in ("email","telefono","sitio","formulario","cuenta_publica_institucional"):
                c.setdefault(k, None)
            c.setdefault("email_estado", "verificado" if c["email"] else "pendiente_verificacion")
            c.setdefault("cuenta_estado", "pendiente_verificacion")
            if r.get("nivel")=="municipal" and not r["titular"]:
                r.setdefault("fuente", "INEGI — Catálogo Único de Claves Geoestadísticas (API gaia); población Censo 2020")
                r.setdefault("fuente_url", "https://inegi.org.mx/servicios/catalogounico.html")
                r.setdefault("nota", "Nodo territorial INEGI. Titular, correo, foto y cuenta pública se verifican por fases en sitio oficial; mientras tanto ruta: oficialía de partes del ayuntamiento/alcaldía y gobierno estatal como coadyuvante.")
            return r
        self.municipios = [normalizar(r) for r in self.doc.get("municipios", [])]
        self.colonias = [normalizar(r) for r in self.doc.get("colonias", [])]
        self.nodos = [normalizar(r) for r in self.doc.get("nodos_federales_estatales", [])]
        self.entidades = self.doc.get("entidades", {})

    def cobertura(self, estado=None, nivel=None):
        cob = dict(self.doc.get("cobertura", {}))
        if estado:
            clave = norm(estado)
            cob["estado_consultado"] = {
                nombre: datos for nombre, datos in
                cob.get("municipios_por_estado", {}).items()
                if norm(nombre) == clave or datos.get("clave") == estado}
        if nivel:
            cob["nivel_consultado"] = {nivel: cob.get("por_nivel", {}).get(nivel)}
        cob["nota"] = ("Conteos reales cargados vs pendientes. Titular/correo/"
                       "foto/cuenta solo si verificados en fuente oficial; "
                       "el resto es pendiente_verificacion, nunca inventado.")
        return cob

    def buscar_municipio(self, municipio=None, estado=None, colonia=None,
                         codigo_postal=None):
        if colonia or codigo_postal:
            for c in self.colonias:
                if (colonia and norm(colonia) == norm(c["nombre"])) or \
                   (codigo_postal and str(codigo_postal) == str(c.get("codigo_postal"))):
                    mun = next((m for m in self.municipios
                                if m["id"] == c.get("municipio_id")), None)
                    return mun, c
        if not municipio:
            return None, None
        q = norm(municipio)
        candidatos = [m for m in self.municipios if norm(m["nombre"]) == q]
        if estado:
            e = norm(estado)
            filtrados = [m for m in candidatos
                         if norm(m["estado"]) == e or m["clave_entidad"] == estado
                         or (e in ("cdmx", "ciudad de mexico") and m["clave_entidad"] == "09")
                         or (e in ("edomex", "estado de mexico", "mexico") and m["clave_entidad"] == "15")]
            if filtrados:
                candidatos = filtrados
        if len(candidatos) == 1:
            return candidatos[0], None
        if candidatos:  # homónimos: el de mayor población, declarado
            return sorted(candidatos, key=lambda m: -(m.get("poblacion") or 0))[0], None
        parciales = [m for m in self.municipios if q in norm(m["nombre"])]
        if estado:
            parciales = [m for m in parciales if norm(m["estado"]) == norm(estado)]
        return (parciales[0], None) if len(parciales) == 1 else (None, None)

    def gobierno_estatal(self, clave_entidad):
        return next((n for n in self.nodos
                     if n["id"] == f"ent-{clave_entidad}"), None)

    def congreso_estatal(self, clave_entidad):
        return next((n for n in self.nodos
                     if n["id"] == f"ent-{clave_entidad}-congreso"), None)

    def judicial_estatal(self, clave_entidad):
        return next((n for n in self.nodos
                     if n["id"] == f"ent-{clave_entidad}-judicial"), None)

    def nodo(self, nodo_id):
        return next((n for n in self.nodos if n["id"] == nodo_id), None)

    def buscar(self, consulta="", estado=None, limite=10):
        q = norm(consulta)
        if not q:
            return []
        out = []
        for m in self.municipios:
            if estado and norm(m["estado"]) != norm(estado) and m["clave_entidad"] != estado:
                continue
            texto = norm(" ".join(str(m.get(k) or "") for k in
                                  ("nombre", "titular", "rol", "territorio", "cvegeo")))
            if q in texto:
                out.append({**m, "score": 12 if norm(m["nombre"]) == q else 8})
        out.sort(key=lambda x: (-x["score"], -(x.get("poblacion") or 0)))
        return out[:max(1, min(limite, 50))]

def etiquetas_institucionales(*nodos):
    """Solo cuentas públicas institucionales verificadas. Nunca personales.
    Hoy el catálogo no trae cuentas verificadas: lista vacía honesta."""
    etiquetas = []
    for n in nodos:
        if not n:
            continue
        cuenta = (n.get("contacto") or {}).get("cuenta_publica_institucional")
        if cuenta:
            etiquetas.append({"institucion": n.get("nombre"),
                              "cuenta_publica_institucional": cuenta,
                              "verificada_en": n.get("verificado_en")})
    return etiquetas

def ruta_presion(directo, coadyuvante, control, tema=None):
    """Presión segura: directo -> coadyuvante -> control, un mensaje con
    folio, solo etiquetas institucionales verificadas, sin spam ni acoso."""
    return {
        "directo": directo,
        "coadyuvante": coadyuvante,
        "control_escalamiento": control,
        "etiquetas_institucionales_verificadas": etiquetas_institucionales(
            directo if isinstance(directo, dict) else None,
            coadyuvante if isinstance(coadyuvante, dict) else None,
            control if isinstance(control, dict) else None),
        "etiquetas_estado": "verificadas" if etiquetas_institucionales(
            directo if isinstance(directo, dict) else None) else
            "pendiente_verificacion: no etiquetar cuentas personales ni adivinar handles",
        "reglas": ["Tono firme y respetuoso: inconformidad con hechos, sin insultos ni amenazas; esperar respuesta o solución",
                   "Un solo mensaje claro con folio, hecho, ubicación general, petición concreta y plazo esperado",
                   "Solo cuentas institucionales verificadas en sitio oficial",
                   "Sin spam masivo, insultos, amenazas ni datos personales del ciudadano",
                   "Si no responden en el plazo de medición, escalar a control citando el mismo folio",
                   "Acuse automático no cuenta como respuesta"],
        "tema": tema}
