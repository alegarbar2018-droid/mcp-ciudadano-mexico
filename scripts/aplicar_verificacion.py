#!/usr/bin/env python3
"""Pasa al catálogo solo lo que los agentes confirmaron en fuente oficial.

Lee el resultado del workflow funcionarios-por-estado (con abrir: true) y
actualiza data/fragmento_verificacion_estados.json. Todo lo dudoso (cargos en
conflicto, fuentes no oficiales, citas que no nombran a la persona) va a un
reporte para revisión humana y NO entra al catálogo. No usa la red.

Uso: python3 scripts/aplicar_verificacion.py RESULTADO.json --fecha AAAA-MM-DD
Después: build_catalogo_nacional.py --sin-red, sync_personas.py,
         build_catalogo_jev.py y validate_catalogo_jev.py
"""
import argparse, json, os, re, sys, unicodedata
from datetime import date
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lista_trabajo_funcionarios import CATALOGO, DEPENDENCIAS, RAIZ

FRAGMENTO = os.path.join(RAIZ, "data", "fragmento_verificacion_estados.json")
TEMAS = {"salud": "salud", "educacion": "escuela", "movilidad": "transporte",
         "seguridad": "seguridad_local", "contraloria": "corrupcion",
         "agua": "agua_municipal", "fiscalia": "justicia", "cedh": "derechos_humanos"}
CORREO = re.compile(r"[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)+", re.I)
CORREO_GRATUITO = re.compile(r"@(gmail|hotmail|outlook|live|yahoo|icloud|prodigy|proton(mail)?)\.", re.I)


def norm(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    return " ".join("".join(c if c.isalnum() else " " for c in t
                            if not unicodedata.combining(c)).split())


def host(url):
    try:
        u = urlsplit(url or "")
    except ValueError:
        return ""
    return (u.hostname or "").removeprefix("www.") if u.scheme in ("http", "https") else ""


def revisar(r, conocidos):
    """Devuelve (campos aprobados, motivos de rechazo)."""
    def oficial(url):
        h = host(url)
        return h == "gob.mx" or h.endswith(".gob.mx") or h in conocidos
    v, ok, no = r.get("verificacion") or {}, {}, []
    if r.get("titular"):
        cita = norm(v.get("titular_cita")).split()
        faltan = [p for p in norm(r["titular"]).split() if len(p) > 2 and p not in cita]
        if r["veredicto"] == "contradictorio":
            no.append("titular: fuentes en conflicto")
        elif v.get("titular_verificado") is not True:
            no.append("titular: no confirmado al abrir la fuente")
        elif not oficial(r.get("fuente_url")):
            no.append("titular: la fuente no es un sitio oficial")
        elif faltan:
            no.append("titular: la cita no contiene el nombre completo")
        else:
            ok.update(titular=r["titular"], rol=r.get("rol"), fuente_url=r["fuente_url"],
                      fuente=f"Sitio oficial ({host(r['fuente_url'])})")
    if r.get("email"):
        correo = r["email"].strip().lower()
        if v.get("email_verificado") is not True:
            no.append("correo: no confirmado al abrir la fuente")
        elif not CORREO.fullmatch(correo) or CORREO_GRATUITO.search(correo):
            no.append("correo: no es institucional")
        elif not oficial(r.get("email_fuente_url")):
            no.append("correo: la fuente no es un sitio oficial")
        elif correo not in (v.get("email_cita") or "").lower():
            no.append("correo: la cita no lo muestra literal")
        else:
            ok.update(email=correo, email_fuente_url=r["email_fuente_url"])
    return ok, no


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("resultado")
    p.add_argument("--fecha", required=True, type=date.fromisoformat)
    p.add_argument("--salida", default=FRAGMENTO)
    p.add_argument("--reporte", help="JSON con lo que requiere revisión humana")
    a = p.parse_args(argv)
    with open(CATALOGO, encoding="utf-8") as f:
        cat = json.load(f)
    nodos = {n["id"]: n for n in cat["nodos_federales_estatales"] + cat["municipios"]}
    conocidos = {host((n.get("contacto") or {}).get("sitio")) for n in nodos.values()} - {""}
    with open(a.resultado, encoding="utf-8") as f:
        lotes = json.load(f)
    if isinstance(lotes, dict):
        lotes = lotes["result"]
    if isinstance(lotes, str):
        lotes = json.loads(lotes)
    doc = {"registros": {}}
    if os.path.exists(a.salida):
        with open(a.salida, encoding="utf-8") as f:
            doc = json.load(f)
    pendientes, cambios, titulares, correos = [], [], 0, 0
    for lote in lotes:
        for r in lote.get("registros") or []:
            m = re.fullmatch(r"ent-(\d\d)-(\w+)", r["id"])
            nuevo = r["id"] not in nodos
            if nuevo and not (m and m[1] in cat["entidades"] and m[2] in DEPENDENCIAS):
                pendientes.append({"id": r["id"], "motivos": ["id desconocido"]})
                continue
            ok, no = revisar(r, conocidos)
            if no:
                pendientes.append({"id": r["id"], "titular": r.get("titular"),
                                   "email": r.get("email"), "fuente_url": r.get("fuente_url"),
                                   "motivos": no, "nota": r.get("nota")})
            if not ok or (nuevo and not ok.get("titular")):
                continue
            if nuevo:
                estado = cat["entidades"][m[1]]
                ok.update(nombre=f"{DEPENDENCIAS[m[2]]} ({estado})", estado=estado, temas=[TEMAS[m[2]]])
            anterior = nodos.get(r["id"], {}).get("titular")
            if ok.get("titular") and anterior and norm(anterior) != norm(ok["titular"]):
                cambios.append(f"{r['id']}: {anterior} -> {ok['titular']}")
            titulares += bool(ok.get("titular"))
            correos += bool(ok.get("email"))
            doc["registros"][r["id"]] = {**doc["registros"].get(r["id"], {}), **ok,
                                         "verificado_en": a.fecha.isoformat()}
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    if a.reporte:
        with open(a.reporte, "w", encoding="utf-8") as f:
            json.dump(pendientes, f, ensure_ascii=False, indent=1)
    print(f"{titulares} titulares y {correos} correos aprobados; {len(pendientes)} registros a revisión humana")
    for c in cambios:
        print("cambio de titular:", c)


if __name__ == "__main__":
    main()
