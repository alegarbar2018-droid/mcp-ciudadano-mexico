#!/usr/bin/env python3
"""Pasa al catálogo solo lo que los agentes confirmaron en fuente oficial.

Lee el resultado del workflow funcionarios-por-estado (con abrir: true) y
actualiza data/fragmento_verificacion_estados.json. Todo lo dudoso (cargos en
conflicto, fuentes no oficiales, citas que no nombran a la persona) va a un
reporte para revisión humana y NO entra al catálogo. No usa la red.

Uso: python3 scripts/aplicar_verificacion.py RESULTADO.json --fecha AAAA-MM-DD
Después: python3 scripts/pipeline.py --sin-red
"""
import argparse
import json
import os
import re
from datetime import date

from fuentes import CORREO, CORREO_GRATUITO, DATA, es_oficial, host, norm
from lista_trabajo_funcionarios import CATALOGO, DEPENDENCIAS

FRAGMENTO = os.path.join(DATA, "fragmento_verificacion_estados.json")
TEMAS = {"salud": "salud", "educacion": "escuela", "movilidad": "transporte",
         "seguridad": "seguridad_local", "contraloria": "corrupcion",
         "agua": "agua_municipal", "fiscalia": "justicia",
         "cedh": "derechos_humanos"}


def motivo_titular(r, v):
    """Por qué no se acepta el titular propuesto, o None si se acepta."""
    cita = norm(v.get("titular_cita")).split()
    if r["veredicto"] == "contradictorio":
        return "titular: fuentes en conflicto"
    if v.get("titular_verificado") is not True:
        return "titular: no confirmado al abrir la fuente"
    if not es_oficial(r.get("fuente_url")):
        return "titular: la fuente no es un sitio oficial"
    if any(len(p) > 2 and p not in cita for p in norm(r["titular"]).split()):
        return "titular: la cita no contiene el nombre completo"
    return None


def motivo_correo(r, v, correo):
    if v.get("email_verificado") is not True:
        return "correo: no confirmado al abrir la fuente"
    if not CORREO.fullmatch(correo) or CORREO_GRATUITO.search(correo):
        return "correo: no es institucional"
    if not es_oficial(r.get("email_fuente_url")):
        return "correo: la fuente no es un sitio oficial"
    if correo not in (v.get("email_cita") or "").lower():
        return "correo: la cita no lo muestra literal"
    return None


def revisar(r):
    """Devuelve (campos aprobados, motivos de rechazo)."""
    v, ok, motivos = r.get("verificacion") or {}, {}, []
    if r.get("titular"):
        motivo = motivo_titular(r, v)
        if motivo:
            motivos.append(motivo)
        else:
            ok.update(titular=r["titular"], rol=r.get("rol"),
                      fuente_url=r["fuente_url"],
                      fuente=f"Sitio oficial ({host(r['fuente_url'])})")
    if r.get("email"):
        correo = r["email"].strip().lower()
        motivo = motivo_correo(r, v, correo)
        if motivo:
            motivos.append(motivo)
        else:
            ok.update(email=correo, email_fuente_url=r["email_fuente_url"])
    return ok, motivos


def fusionar(previo, ok, nodo, fecha):
    """Registro del fragmento con lo recién aprobado.

    El titular y el correo llevan cada uno su fecha: confirmar solo el correo
    no vuelve a fechar al titular. Si cambia la persona, el registro empieza
    de cero para no heredarle el correo de su antecesor.
    """
    nuevo = dict(previo)
    if ok.get("titular"):
        anterior = previo.get("titular") or nodo.get("titular")
        if norm(anterior) != norm(ok["titular"]):
            nuevo = {k: previo[k] for k in ("nombre", "estado", "temas") if k in previo}
        elif (nodo.get("vigente_hasta") or fecha) < fecha:
            nuevo["vigente_hasta"] = None  # se reconfirmó después de vencer
        nuevo.update({k: ok[k] for k in ("titular", "rol", "fuente", "fuente_url")},
                     verificado_en=fecha)
    if ok.get("email"):
        actual = nodo.get("contacto", {})
        nuevo["contacto"] = {
            "email": ok["email"], "email_fuente_url": ok["email_fuente_url"],
            "email_verificado_en": fecha,
            # El uso del correo solo se conserva si es el mismo correo.
            "email_uso": (actual.get("email_uso")
                          if actual.get("email") == ok["email"] else None)}
    return nuevo


def leer_lotes(ruta):
    """El workflow puede entregar la lista, {'result': lista} o texto JSON."""
    with open(ruta, encoding="utf-8") as f:
        lotes = json.load(f)
    if isinstance(lotes, dict):
        lotes = lotes["result"]
    return json.loads(lotes) if isinstance(lotes, str) else lotes


def dependencia_nueva(id_, entidades):
    """Datos de una dependencia estatal que aún no es nodo, o None."""
    m = re.fullmatch(r"ent-(\d\d)-(\w+)", id_)
    if not (m and m[1] in entidades and m[2] in DEPENDENCIAS):
        return None
    estado = entidades[m[1]]
    return {"nombre": f"{DEPENDENCIAS[m[2]]} ({estado})", "estado": estado,
            "temas": [TEMAS[m[2]]]}


def procesar(lotes, catalogo, previos, fecha):
    """(registros del fragmento, pendientes, cambios de titular, conteos)."""
    nodos = {n["id"]: n for n in
             catalogo["nodos_federales_estatales"] + catalogo["municipios"]}
    registros, pendientes, cambios = dict(previos), [], []
    conteos = {"titulares": 0, "correos": 0}
    for r in (r for lote in lotes for r in lote.get("registros") or []):
        id_ = r["id"]
        nodo = nodos.get(id_, {})
        nueva = {} if nodo else dependencia_nueva(id_, catalogo["entidades"])
        if nueva is None:
            pendientes.append({"id": id_, "motivos": ["id desconocido"]})
            continue
        ok, motivos = revisar(r)
        if nueva and ok.get("email") and not ok.get("titular"):
            motivos.append("correo confirmado, sin cargar: la dependencia es nueva "
                           "y falta su titular")
        if motivos:
            pendientes.append({
                **{k: r.get(k) for k in ("id", "titular", "email", "fuente_url", "nota")},
                "motivos": motivos})
        if not ok or (nueva and not ok.get("titular")):
            continue
        anterior = nodo.get("titular")
        if ok.get("titular") and anterior and norm(anterior) != norm(ok["titular"]):
            cambios.append(f"{id_}: {anterior} -> {ok['titular']}")
        conteos["titulares"] += bool(ok.get("titular"))
        conteos["correos"] += bool(ok.get("email"))
        registros[id_] = {**fusionar(registros.get(id_, {}), ok, nodo, fecha), **nueva}
    return registros, pendientes, cambios, conteos


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("resultado")
    p.add_argument("--fecha", required=True, type=date.fromisoformat)
    p.add_argument("--salida", default=FRAGMENTO)
    p.add_argument("--reporte", help="JSON con lo que requiere revisión humana")
    a = p.parse_args(argv)
    with open(CATALOGO, encoding="utf-8") as f:
        catalogo = json.load(f)
    doc = {"registros": {}}
    if os.path.exists(a.salida):
        with open(a.salida, encoding="utf-8") as f:
            doc = json.load(f)
    doc["registros"], pendientes, cambios, conteos = procesar(
        leer_lotes(a.resultado), catalogo, doc["registros"], a.fecha.isoformat())
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    if a.reporte:
        with open(a.reporte, "w", encoding="utf-8") as f:
            json.dump(pendientes, f, ensure_ascii=False, indent=1)
    print(f"{conteos['titulares']} titulares y {conteos['correos']} correos aprobados; "
          f"{len(pendientes)} registros a revisión humana")
    for c in cambios:
        print("cambio de titular:", c)


if __name__ == "__main__":
    main()
