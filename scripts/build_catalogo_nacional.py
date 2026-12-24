#!/usr/bin/env python3
"""Pipeline nacional verificable del MCP Ciudadano de México.

Fuentes:
- INEGI Catálogo Único de Claves Geoestadísticas (API gaia, mgem por entidad):
  32 entidades y municipios/alcaldías con clave, cabecera y población Censo 2020.
- Space mapa-completo-de-mexico (data/mapa-overview-2026-12-24.json):
  nodos federales/estatales con titular/foto/contacto verificados o pendientes.
- personas.json: 98 titulares verificados (federal, gubernaturas, CDMX, Neza).
- data/mapa-colonias-neza-2026-12-24.json: 97 colonias piloto SEPOMEX.
- data/prioritarios_verificados.json: capitales/grandes verificados en sitio
  oficial municipal, con nota de licencia/suplencia cuando consta.

Nunca inventa titulares, correos, fotos ni cuentas públicas: lo que no consta
en fuente queda null + estado pendiente_verificacion. No envía mensajes.
Salida: src/mcp_ciudadano_mexico/catalogo_nacional.json.gz (compacto).
Uso: python3 scripts/build_catalogo_nacional.py [--sin-red usa data/inegi-mgem.json]
"""
import gzip, json, os, sys, unicodedata, urllib.request
from collections import Counter
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SRC = os.path.join(ROOT, "src", "mcp_ciudadano_mexico")
INEGI = "https://gaia.inegi.org.mx/wscatgeo/v2/mgem/{:02d}"
INEGI_DOC = "https://inegi.org.mx/servicios/catalogounico.html"
HOY = "2026-12-24"
VERSION = "0.5.0"

CAPITALES = {  # nombre de municipio capital por clave de entidad (CDMX: alcaldías)
 "01":"Aguascalientes","02":"Mexicali","03":"La Paz","04":"Campeche",
 "05":"Saltillo","06":"Colima","07":"Tuxtla Gutiérrez","08":"Chihuahua",
 "10":"Durango","11":"Guanajuato","12":"Chilpancingo de los Bravo",
 "13":"Pachuca de Soto","14":"Guadalajara","15":"Toluca","16":"Morelia",
 "17":"Cuernavaca","18":"Tepic","19":"Monterrey","20":"Oaxaca de Juárez",
 "21":"Puebla","22":"Querétaro","23":"Othón P. Blanco","24":"San Luis Potosí",
 "25":"Culiacán","26":"Hermosillo","27":"Centro","28":"Victoria",
 "29":"Tlaxcala","30":"Xalapa","31":"Mérida","32":"Zacatecas"}

TEMAS_MUNICIPALES = ["agua_municipal","drenaje","alumbrado","baches","basura",
 "seguridad_local","licencias_locales","ruido","poda","predial",
 "parques_mercados","corrupcion","transparencia"]

def load(p, default=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception:
        return default

def fetch_inegi():
    cache = os.path.join(DATA, "inegi-mgem.json")
    if "--sin-red" in sys.argv and os.path.exists(cache):
        return load(cache)
    out = {}
    for ent in range(1, 33):
        url = INEGI.format(ent)
        req = urllib.request.Request(url, headers={"User-Agent": "mcp-ciudadano-mexico/0.3 (+open source; catalogo transparente)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            datos = json.load(r)
        out[f"{ent:02d}"] = datos.get("datos", [])
        print(f"{ent:02d}: {len(out[f'{ent:02d}'])}")
    os.makedirs(DATA, exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out

def nodo_base(**kw):
    n = {"id":None,"nombre":None,"nivel":None,"poder":None,"rol":None,
         "titular":None,"titular_estado":"pendiente_verificacion",
         "territorio":None,"estado":None,"clave_entidad":None,"cvegeo":None,
         "cabecera":None,"poblacion":None,"temas":[],"palabras_clave":[],
         "foto":{"verificada":False,"estado":"pendiente_verificacion"},
         "contacto":{"email":None,"email_estado":"pendiente_verificacion",
                     "telefono":None,"sitio":None,"formulario":None,
                     "cuenta_publica_institucional":None,
                     "cuenta_estado":"pendiente_verificacion"},
         "fuente":None,"fuente_url":None,"verificado_en":None,"fase":None,
         "secretario_particular":None,"oficialia":None,"secretaria_general":None,
         "email_fuente_url":None,"email_verificado_en":None,"legislativo":None,
         "prioridad":None,"nota":None}
    n.update(kw); return n

def _norm(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))

def aplicar_verificado(n, ov):
    """Aplica un registro verificado. Si cambió el titular, no hereda la foto,
    el equipo ni el correo nominal de la persona anterior."""
    nuevo, anterior = ov.get("titular"), n.get("titular")
    if nuevo:
        if anterior and _norm(anterior) != _norm(nuevo):
            n["foto"] = {"verificada": False, "estado": "pendiente_verificacion"}
            n["secretario_particular"] = n["oficialia"] = None
            local = _norm((n["contacto"].get("email") or "").split("@")[0])
            if any(len(p) > 3 and p in local for p in _norm(anterior).split()):
                n["contacto"].update(email=None, email_estado="pendiente_verificacion")
                n["email_fuente_url"] = n["email_verificado_en"] = None
        n.update(titular=nuevo, titular_estado="verificado",
                 rol=ov.get("rol") or n["rol"], fuente=ov["fuente"],
                 fuente_url=ov["fuente_url"], verificado_en=ov["verificado_en"], nota=None)
    if ov.get("email"):
        n["contacto"].update(email=ov["email"], email_estado="verificado")
        n["email_fuente_url"] = ov["email_fuente_url"]
        n["email_verificado_en"] = ov["verificado_en"]

def main():
    inegi = fetch_inegi()
    overview = load(os.path.join(DATA, "mapa-overview-2026-12-24.json"), {})
    colonias_raw = load(os.path.join(DATA, "mapa-colonias-neza-2026-12-24.json"), {})
    personas_doc = load(os.path.join(SRC, "personas.json"), {})
    personas = personas_doc.get("personas", [])
    prioritarios = load(os.path.join(DATA, "prioritarios_verificados.json"), {})
    frag_mun = load(os.path.join(DATA, "fragmento_capitales_grandes.json"), {})
    frag_est = load(os.path.join(DATA, "fragmento_estatal.json"), {})
    frag_fed = load(os.path.join(DATA, "fragmento_federal_legislativo.json"), {})

    # Entidades desde nodos estatales del mapa (gobierno/congreso/judicial)
    entidades, nodos = {}, []
    for n in overview.get("nodes", []):
        if n.get("level") == "estatal" and n.get("stateCode") and len(n["id"])==6:
            entidades[n["stateCode"]] = n["name"]
    # respaldo: nombres INEGI conocidos por el mapa aunque falte nodo raíz
    for n in overview.get("nodes", []):
        foto = {"verificada": bool(n.get("photoVerifiedAt")),
                "estado": "verificada" if n.get("photoVerifiedAt") else "pendiente_verificacion",
                "credito": n.get("photoCredit"), "fuente_url": n.get("photoSourceUrl"),
                "verificada_en": n.get("photoVerifiedAt")}
        nodos.append(nodo_base(
            id=n["id"], nombre=n["name"], nivel=n["level"], poder=n.get("branch"),
            rol=n.get("titularRole"), titular=n.get("titular"),
            titular_estado="verificado" if n.get("titular") else "pendiente_verificacion",
            territorio=n["name"] if n["level"]=="estatal" else "México",
            estado=n["name"] if n["level"]=="estatal" else None,
            clave_entidad=n.get("stateCode"), temas=[n["topic"]] if n.get("topic") else [],
            foto=foto,
            contacto={"email":n.get("email"),
                      "email_estado":"verificado" if n.get("email") else "pendiente_verificacion",
                      "telefono":n.get("phone"),"sitio":n.get("website"),
                      "formulario":n.get("formUrl"),
                      "cuenta_publica_institucional":None,
                      "cuenta_estado":"pendiente_verificacion"},
            fuente=n.get("sourceLabel"), fuente_url=n.get("sourceUrl"),
            verificado_en=n.get("verifiedAt"), fase=n.get("phase"),
            nota=n.get("contactNote")))


    # --- Ampliación verificada 2026-12-24: congresos/judiciarios, secretarías
    # estatales e instancias federales. Solo fuente oficial; correo solo
    # publicado con URL exacta; sin patrones inferidos ni correos personales.
    def contacto_norm(c):
        c = c or {}
        email = c.get("email") or c.get("correo")
        cuentas = c.get("cuentas_publicas") or []
        cuenta = c.get("cuenta_publica_institucional") or (cuentas[0] if cuentas else None)
        return {"email": email,
                "email_estado": "verificado" if email else "pendiente_verificacion",
                "telefono": c.get("telefono"), "sitio": c.get("sitio"),
                "formulario": c.get("formulario"),
                "cuenta_publica_institucional": cuenta,
                "cuenta_estado": "verificado" if cuenta else "pendiente_verificacion"}
    def foto_norm(f):
        if isinstance(f, dict):
            return {"verificada": bool(f.get("verificada") or f.get("url")),
                    "estado": "verificada" if (f.get("verificada") or f.get("url")) else "pendiente_verificacion",
                    "url": f.get("url"), "credito": f.get("credito"),
                    "fuente_url": f.get("fuente_url") or f.get("url"),
                    "verificada_en": f.get("verificada_en") or f.get("fecha")}
        if isinstance(f, str) and f.startswith("http"):
            return {"verificada": True, "estado": "verificada", "url": f,
                    "fuente_url": f, "verificada_en": HOY}
        return {"verificada": False, "estado": "pendiente_verificacion"}
    def aplicar(n, ov):
        if not ov: return
        c = ov.get("contacto") or {}
        if ov.get("titular"):
            n["titular"] = ov["titular"]; n["titular_estado"] = "verificado"
        if ov.get("rol"): n["rol"] = ov["rol"]
        if ov.get("nombre"): n["nombre"] = ov["nombre"]
        if ov.get("temas"): n["temas"] = ov["temas"]
        n["contacto"].update({k: v for k, v in contacto_norm(c).items() if v is not None})
        if not n["contacto"].get("email"):
            n["contacto"]["email_estado"] = "pendiente_verificacion"
        _foto = foto_norm(ov.get("foto"))
        if _foto.get("verificada"): n["foto"] = _foto
        for k in ("secretario_particular", "oficialia", "secretaria_general"):
            if ov.get(k): n[k] = ov[k]
        n["email_fuente_url"] = c.get("email_fuente_url") or c.get("correo_fuente_url") or ov.get("email_fuente_url")
        n["email_verificado_en"] = c.get("email_verificado_en") or (HOY if n["contacto"].get("email") else None)
        n["fuente"] = ov.get("fuente") or n.get("fuente")
        n["fuente_url"] = ov.get("fuente_url") or n.get("fuente_url")
        n["verificado_en"] = ov.get("verificado_en") or HOY
        if ov.get("nota"): n["nota"] = ov["nota"]
    por_nodo = {n["id"]: n for n in nodos}
    for clave, datos in (frag_est.get("congresos_judiciarios") or {}).items():
        if not isinstance(datos, dict): continue
        aplicar(por_nodo.get(f"ent-{clave}-congreso"), datos.get("congreso"))
        aplicar(por_nodo.get(f"ent-{clave}-judicial"), datos.get("judicial"))
    for ov in frag_est.get("nodos_nuevos") or []:
        if ov["id"] in por_nodo:
            aplicar(por_nodo[ov["id"]], ov); continue
        n = nodo_base(id=ov["id"], nombre=ov.get("nombre"), nivel=ov.get("nivel", "estatal"),
            poder=(ov.get("poder") or "ejecutivo").lower(), rol=ov.get("rol"),
            territorio=ov.get("territorio"), estado=ov.get("estado"),
            clave_entidad=ov.get("clave_entidad"), temas=ov.get("temas") or [], fase=2)
        aplicar(n, ov); nodos.append(n); por_nodo[n["id"]] = n
    MAPA_FED = {"fed-sabg": "anticorrupcion", "fed-camara-diputados": "diputados",
                "fed-senado": "senado"}
    for ov in frag_fed.get("nodos_nuevos") or []:
        destino = MAPA_FED.get(ov["id"], ov["id"].removeprefix("fed-"))
        if destino in por_nodo:
            aplicar(por_nodo[destino], ov); continue
        n = nodo_base(id=destino, nombre=ov.get("nombre"), nivel="federal",
            poder=(ov.get("poder") or "ejecutivo").lower(), rol=ov.get("rol"),
            territorio=ov.get("territorio") or "México", temas=ov.get("temas") or [], fase=1)
        aplicar(n, ov); nodos.append(n); por_nodo[destino] = n
    legislativo = frag_fed.get("legislativo")

    # Municipios/alcaldías INEGI: nodo territorial aunque titular pendiente
    municipios = []
    for clave, filas in sorted(inegi.items()):
        estado = entidades.get(clave, clave)
        for r in filas:
            pob = int(r["pob_total"]) if str(r.get("pob_total") or "").isdigit() else None
            es_capital = CAPITALES.get(clave) == r["nomgeo"]
            prioridad = "capital" if es_capital else ("grande_500k" if (pob or 0) >= 500000 else None)
            municipios.append(nodo_base(
                id=f"mun-{r['cvegeo']}", nombre=r["nomgeo"], nivel="municipal",
                poder="ejecutivo",
                rol="Alcalde/alcaldesa" if clave=="09" else "Presidente o presidenta municipal",
                territorio=f"{r['nomgeo']}, {estado}", estado=estado,
                clave_entidad=clave, cvegeo=r["cvegeo"],
                cabecera=r.get("nom_cab"), poblacion=pob,
                temas=TEMAS_MUNICIPALES, prioridad=prioridad, fase=3,
                fuente="INEGI — Catálogo Único de Claves Geoestadísticas (API gaia); población Censo 2020",
                fuente_url=INEGI_DOC, verificado_en=HOY,
                nota="Nodo territorial INEGI. Titular, correo, foto y cuenta pública se verifican por fases en sitio oficial; mientras tanto ruta: oficialía de partes del ayuntamiento/alcaldía y gobierno estatal como coadyuvante."))
    por_id = {m["id"]: m for m in municipios}
    por_cvegeo = {m["cvegeo"]: m for m in municipios}

    # Personas verificadas municipales (CDMX + Neza) enriquecen su municipio
    # y áreas Neza quedan como personas en personas.json; aquí solo cabecera.
    for per in personas:
        if per.get("nivel") != "municipal": continue
        for m in municipios:
            if m["id"] == per.get("id"):
                c = per.get("contacto") or {}
                m.update(titular=per["nombre"], titular_estado="verificado",
                         rol=per.get("rol") or m["rol"],
                         foto=per.get("foto") or m["foto"],
                         fuente=per.get("fuente") or m["fuente"],
                         fuente_url=per.get("fuente_url") or m["fuente_url"],
                         verificado_en=per.get("verificado_en") or HOY)
                m["contacto"].update(email=c.get("email"),
                    email_estado="verificado" if c.get("email") else "pendiente_verificacion",
                    telefono=c.get("telefono"), sitio=c.get("sitio"),
                    formulario=c.get("formulario"))
                m["nota"] = c.get("nota") or m["nota"]
                break

    # Prioritarios verificados en sitio oficial (capitales/grandes)
    for cvegeo, ov in prioritarios.items():
        m = por_cvegeo.get(cvegeo)
        if not m: continue
        m.update(titular=ov.get("titular"), titular_estado="verificado",
                 rol=ov.get("rol") or m["rol"], fuente=ov.get("fuente"),
                 fuente_url=ov.get("fuente_url"), verificado_en=ov.get("verificado_en", HOY),
                 nota=ov.get("nota") or m["nota"])
        if ov.get("foto"): m["foto"] = ov["foto"]
        m["contacto"].update(ov.get("contacto") or {})

    for cvegeo, ov in (frag_mun.get("municipios") or {}).items():
        m = por_cvegeo.get(cvegeo)
        if m: aplicar(m, ov)

    # Verificación por estado (scripts/aplicar_verificacion.py): lo más reciente.
    verif = load(os.path.join(DATA, "fragmento_verificacion_estados.json"), {})
    for id_, ov in sorted((verif.get("registros") or {}).items()):
        n = por_id.get(id_) or por_nodo.get(id_)
        if n is None:
            if not ov.get("titular") or not id_.startswith("ent-"): continue
            n = nodo_base(id=id_, nombre=ov["nombre"], nivel="estatal",
                poder="ejecutivo", territorio=ov["estado"], estado=ov["estado"],
                clave_entidad=id_[4:6], temas=ov.get("temas") or [], fase=2)
            nodos.append(n); por_nodo[id_] = n
        aplicar_verificado(n, ov)

    # Colonias piloto Neza (SEPOMEX vía mapa)
    colonias = []
    for n in colonias_raw.get("results", []):
        colonias.append(nodo_base(
            id=n["id"], nombre=n["name"], nivel="colonia", poder="municipal",
            rol="Responsable: Ayuntamiento de Nezahualcóyotl (área por tema)",
            territorio=f"{n['name']}, Nezahualcóyotl, Estado de México",
            estado="Estado de México", clave_entidad="15", cvegeo=n.get("cvegeo"),
            temas=TEMAS_MUNICIPALES, fase=4, fuente=n.get("sourceLabel"),
            fuente_url=n.get("sourceUrl"), verificado_en=n.get("verifiedAt"),
            nota=n.get("contactNote")))
        colonias[-1]["codigo_postal"] = n.get("postalCode")
        colonias[-1]["municipio_id"] = n.get("parentId")
        colonias[-1]["contacto"]["sitio"] = n.get("website")
        colonias[-1]["contacto"]["telefono"] = n.get("phone")

    todos = nodos + municipios + colonias
    def cuenta(rows):
        return {"nodos":len(rows),
                "con_titular":sum(1 for r in rows if r["titular"]),
                "titular_pendiente":sum(1 for r in rows if not r["titular"]),
                "con_correo_institucional":sum(1 for r in rows if r["contacto"]["email"]),
                "correo_pendiente":sum(1 for r in rows if not r["contacto"]["email"]),
                "con_foto_verificada":sum(1 for r in rows if r["foto"].get("verificada")),
                "foto_pendiente":sum(1 for r in rows if not r["foto"].get("verificada")),
                "con_sitio":sum(1 for r in rows if r["contacto"]["sitio"]),
                "con_cuenta_publica_verificada":sum(1 for r in rows if r["contacto"]["cuenta_publica_institucional"]),
                "cuenta_pendiente":sum(1 for r in rows if not r["contacto"]["cuenta_publica_institucional"])}
    por_nivel = {niv: cuenta([r for r in todos if r["nivel"]==niv])
                 for niv in ("federal","estatal","municipal","colonia")}
    por_estado = {}
    for clave in sorted(inegi):
        rows = [m for m in municipios if m["clave_entidad"]==clave]
        por_estado[entidades.get(clave, clave)] = {"clave":clave, **cuenta(rows)}
    cobertura = {
        "generado_en": HOY, "version_catalogo": VERSION,
        "total_nodos": len(todos), "por_nivel": por_nivel,
        "municipios_por_estado": por_estado,
        "personas_verificadas_personas_json": len(personas),
        "personas_con_correo_institucional": sum(1 for x in personas if (x.get("contacto") or {}).get("email")),
        "personas_con_foto_verificada": sum(1 for x in personas if (x.get("foto") or {}).get("verificada")),
        "nota_correos": "por_nivel cuenta nodos territoriales; personas.json trae además áreas Neza con correo institucional verificado (14 personas con correo en total).",
        "legislativo": legislativo,
        "correos_verificados_nuevos_2026_12_24": {
            "municipal_capitales_grandes": sum(1 for v in (frag_mun.get("municipios") or {}).values() if (v.get("contacto") or {}).get("email")),
            "estatal_congresos_judiciarios_secretarias": sum(1 for d in (frag_est.get("congresos_judiciarios") or {}).values() if isinstance(d, dict) for x in (d.get("congreso"), d.get("judicial")) if x and ((x.get("contacto") or {}).get("correo") or (x.get("contacto") or {}).get("email"))) + sum(1 for x in frag_est.get("nodos_nuevos") or [] if (x.get("contacto") or {}).get("correo")),
            "federal_instancias": sum(1 for x in frag_fed.get("nodos_nuevos") or [] if (x.get("contacto") or {}).get("email"))},
        "capitales_marcadas": sum(1 for m in municipios if m["prioridad"]=="capital"),
        "grandes_500k": sum(1 for m in municipios if m["prioridad"]=="grande_500k"),
        "faltantes_por_fase": {
            "fase_1_federal": "Titulares de órganos/dependencias sin titular en mapa y correos/cuentas institucionales no publicados en directorio oficial.",
            "fase_2_estatal": "Secretarías estatales por tema del resto de entidades, correos/cuentas/fotos pendientes y representantes legislativos locales por distrito cuando dataset oficial lo permita.",
            "fase_3_municipal": f"Titular/correo/foto/cuenta de {por_nivel['municipal']['titular_pendiente']} municipios/alcaldías; prioridad capitales y >=500 mil habitantes, luego resto por población.",
            "fase_4_colonias": "Colonias solo piloto Nezahualcóyotl (97 SEPOMEX); resto del país por entidad con SEPOMEX/INEGI localidades.",
            "cuentas_publicas": "Ninguna cuenta pública institucional cargada sin verificación en sitio oficial; etiquetas de presión quedan vacías hasta verificar.",
            "legislativo_territorio": "Diputado federal por sección INE→distrito; senadores por entidad; diputados locales por distrito local. Padrón completo 500+128 y distritos locales: datasets oficiales identificados, extracción completa pendiente; nunca inferir por municipio/colonia."},
        "fuentes": ["INEGI Catálogo Único de Claves Geoestadísticas (API gaia)",
                    "Space mapa-completo-de-mexico (nodos federales/estatales, colonias Neza SEPOMEX)",
                    "personas.json (98 titulares verificados)",
                    "Sitios oficiales municipales de prioritarios verificados"],
        "reglas": ["Sin titulares, correos personales, fotos ni cuentas inventadas",
                   "Correo solo institucional verificado en fuente oficial",
                   "Cuenta pública solo institucional verificada; nunca personal",
                   "Acuse automático no cuenta como respuesta",
                   "No se envían mensajes a autoridades"]}
    def compacto(r):
        r=dict(r)
        if r["nivel"] in ("municipal","colonia"):
            r.pop("temas",None); r.pop("palabras_clave",None)
            if not r["titular"]:
                r.pop("nota",None); r.pop("fuente",None); r.pop("fuente_url",None)
        for k in list(r):
            if r[k] is None: r.pop(k)
        r["foto"]={k:v for k,v in r["foto"].items() if v is not None}
        r["contacto"]={k:v for k,v in r["contacto"].items() if v is not None}
        return r
    doc = {"cobertura": cobertura, "entidades": entidades,
           "nodos_federales_estatales": [compacto(r) for r in nodos],
           "municipios": [compacto(r) for r in municipios],
           "colonias": [compacto(r) for r in colonias]}
    out = os.path.join(SRC, "catalogo_nacional.json.gz")
    with gzip.open(out, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(SRC, "catalogo_nacional.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps(cobertura, ensure_ascii=False, indent=2))
    print("bytes", os.path.getsize(out))

if __name__ == "__main__":
    main()
