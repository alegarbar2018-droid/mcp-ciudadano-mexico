#!/usr/bin/env python3
"""Pasa al catálogo solo lo que los agentes confirmaron en fuente oficial.

Lee el resultado del workflow funcionarios-por-estado (con abrir: true) y
actualiza data/fragmento_verificacion_estados.json. Todo lo dudoso (cargos en
conflicto, fuentes no oficiales o de un año anterior, citas que no nombran a
la persona, correos que reemplazarían a otro) va a un reporte para revisión
humana y NO entra al catálogo. No usa la red. --fecha es el día en que se
abrieron las fuentes.

Uso: python3 scripts/aplicar_verificacion.py RESULTADO.json --fecha AAAA-MM-DD
Después: python3 scripts/pipeline.py --sin-red
"""
import argparse
import json
import os
import re
from datetime import date

from build_catalogo_nacional import aplicar, contacto_vacio, nodo_base
from fuentes import (CONGRESO, CORREO, CORREO_GRATUITO, DATA, USOS_EMAIL,
                     dominio_oficial, es_oficial, fuente_vieja, host, norm)
from lista_trabajo_funcionarios import CATALOGO, DEPENDENCIAS
from mcp_ciudadano_mexico.catalogo import USOS_RESTRINGIDOS

FRAGMENTO = os.path.join(DATA, "fragmento_verificacion_estados.json")
TEMAS = {"salud": "salud", "educacion": "escuela", "movilidad": "transporte",
         "seguridad": "seguridad_local", "contraloria": "corrupcion",
         "agua": "agua_municipal", "fiscalia": "justicia",
         "cedh": "derechos_humanos"}
# Palabras de cargos y vacantes que a veces llegan en lugar del nombre.
# «Alcalde» también es apellido: esos casos los confirma una persona.
NO_ES_NOMBRE = set(
    "vacante vacancia acefalia designar definir nombrar asignar confirmar "
    "pendiente disponible titular municipal estatal despacho interino "
    "interina presidente presidenta secretario secretaria encargado "
    "encargada director directora alcalde alcaldesa gobernador gobernadora "
    "suplente".split())
# Correos que sirven sin importar quién sea titular.
USOS_SIN_TITULAR = ("general", "atencion_ciudadana")
MESES = ("enero febrero marzo abril mayo junio julio agosto septiembre "
         "octubre noviembre diciembre").split()


def parece_nombre(titular):
    """Al menos dos palabras de más de dos letras y ninguna de un cargo."""
    palabras = {p for p in norm(titular).split() if len(p) > 2}
    return len(palabras) > 1 and not palabras & NO_ES_NOMBRE


def otra_persona(r, nodo):
    return norm(r.get("titular")) != norm(nodo.get("titular"))


def nombre_dudoso(r, nodo):
    """El nombre cambió, pero parece la misma persona escrita distinto.

    Tomarla por otra borraría su correo y su teléfono.
    """
    if not nodo.get("titular") or not otra_persona(r, nodo):
        return False
    hoy, nuevo = (set(norm(x["titular"]).split()) for x in (nodo, r))
    return r["veredicto"] == "confirma" or hoy <= nuevo or nuevo <= hoy


def anio_viejo(r, fecha_documento, url, fecha):
    """Año del documento citado si es anterior al de la revisión, o None.

    fecha_fuente es del documento que propuso el primer agente. Solo cuenta
    si es el mismo que se cita o si no propuso titular, porque entonces
    habla del correo.
    """
    propuesta = r.get("fuente_propuesta") or r.get("fuente_url")
    if not fecha_documento and (url == propuesta or not r.get("titular")):
        fecha_documento = r.get("fecha_fuente")
    return fuente_vieja(url, fecha) or fuente_vieja(fecha_documento, fecha)


def fin_encargo(r, v):
    """vigente_hasta, solo si la cita muestra esa fecha completa."""
    try:
        fin = date.fromisoformat(r.get("vigente_hasta"))
    except (TypeError, ValueError):
        return None
    dia, mes, anio = fin.day, fin.month, fin.year
    formas = (rf"0?{dia} de {MESES[mes - 1]} del? (ano )?{anio}",
              rf"0?{dia} 0?{mes} {anio}", rf"{anio} 0?{mes} 0?{dia}")
    cita = norm(v.get("vigente_hasta_cita"))
    consta = re.search(rf"\b({'|'.join(formas)})\b", cita)
    return fin.isoformat() if consta else None


def motivo_encargo(r, hasta, nodo, fecha):
    """Por qué no se acepta al titular según el fin de su encargo, o None."""
    if hasta and hasta < fecha:
        return f"titular: su encargo terminó el {hasta}"
    if not hasta and CONGRESO.fullmatch(r["id"]):
        conocido = None if otra_persona(r, nodo) else nodo.get("vigente_hasta")
        if not conocido or conocido < fecha:
            return "titular: no consta cuándo termina su encargo"
    return None


def motivo_titular(r, v, nodo, fecha):
    """Por qué no se acepta el titular propuesto, o None si se acepta."""
    if r["veredicto"] == "contradictorio":
        return "titular: fuentes en conflicto"
    if r["veredicto"] not in ("confirma", "cambio", "nuevo"):
        return "titular: el veredicto no propone a nadie"
    if not parece_nombre(r["titular"]):
        return "titular: no parece un nombre completo"
    if v.get("titular_verificado") is not True:
        return "titular: no confirmado al abrir la fuente"
    if not es_oficial(r.get("fuente_url")):
        return "titular: la fuente no es un sitio oficial"
    anio = anio_viejo(r, v.get("titular_fecha"), r["fuente_url"], fecha)
    if anio:
        return f"titular: la fuente es de un año anterior ({anio})"
    if f" {norm(r['titular'])} " not in f" {norm(v.get('titular_cita'))} ":
        return "titular: la cita no contiene el nombre completo y seguido"
    if nodo.get("en_funciones"):
        return "titular: hay una suplencia registrada; confirma si terminó"
    if nombre_dudoso(r, nodo):
        return (f"titular: puede ser la misma persona que {nodo['titular']}, "
                "con el nombre escrito distinto")
    if otra_persona(r, nodo) and not r.get("rol"):
        return "titular: cambia la persona y falta su rol"
    return None


def motivo_correo(r, v, correo, uso, actual, fecha):
    """Por qué no se acepta el correo. actual: el contacto de hoy."""
    if v.get("email_verificado") is not True:
        return "correo: no confirmado al abrir la fuente"
    if (not CORREO.fullmatch(correo) or CORREO_GRATUITO.search(correo)
            or not dominio_oficial(correo.rpartition("@")[2])):
        return "correo: no es de un dominio oficial"
    if not es_oficial(r.get("email_fuente_url")):
        return "correo: la fuente no es un sitio oficial"
    anio = anio_viejo(r, v.get("email_fecha"), r["email_fuente_url"], fecha)
    if anio:
        return f"correo: la fuente es de un año anterior ({anio})"
    # Correos completos: «a@x.gob.mx» no consta en «ma@x.gob.mx».
    cita = re.split(r"[^\w.%+@-]+", (v.get("email_cita") or "").lower())
    if correo not in {palabra.strip(".") for palabra in cita}:
        return "correo: la cita no lo muestra literal"
    if (actual.get("email") or correo).lower() != correo and (
            not uso or uso in USOS_RESTRINGIDOS
            and actual.get("email_uso") not in USOS_RESTRINGIDOS):
        return (f"correo: reemplazaría a {actual['email']} y no consta que "
                "sirva para lo mismo")
    return None


def uso_correo(r, correo, actual):
    """El uso que dice la página o, si es el mismo correo, el ya cargado."""
    if r.get("email_uso") in USOS_EMAIL:
        return r["email_uso"]
    mismo = (actual.get("email") or "").lower() == correo
    return actual.get("email_uso") if mismo else None


def revisar(r, nodo, fecha):
    """Devuelve (campos aprobados, motivos de rechazo).

    nodo es lo que hoy dice el catálogo; fecha, el día de la revisión.
    """
    v, ok, motivos = r.get("verificacion") or {}, {}, []
    if r.get("titular"):
        hasta = fin_encargo(r, v)
        motivo = (motivo_titular(r, v, nodo, fecha)
                  or motivo_encargo(r, hasta, nodo, fecha))
        if motivo:
            motivos.append(motivo)
        else:
            ok.update(titular=r["titular"],
                      rol=r.get("rol") or nodo.get("rol"),
                      fuente_url=r["fuente_url"],
                      fuente=f"Sitio oficial ({host(r['fuente_url'])})")
            if hasta:
                ok["vigente_hasta"] = hasta
            elif r.get("vigente_hasta"):
                motivos.append("fin del encargo, sin cargar: la cita no "
                               "muestra esa fecha completa")
    if r.get("email"):
        correo, actual = r["email"].strip().lower(), nodo.get("contacto") or {}
        uso = uso_correo(r, correo, actual)
        motivo = motivo_correo(r, v, correo, uso, actual, fecha)
        if (not motivo and r.get("titular") and not ok.get("titular")
                and otra_persona(r, nodo) and uso not in USOS_SIN_TITULAR):
            motivo = "correo: depende de un titular no confirmado"
        if motivo:
            motivos.append(motivo)
        else:
            ok.update(email=correo, email_uso=uso,
                      email_fuente_url=r["email_fuente_url"])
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
            nuevo = {k: previo[k] for k in ("nombre", "estado", "temas")
                     if k in previo}
        elif (nodo.get("vigente_hasta") or fecha) < fecha:
            nuevo["vigente_hasta"] = None  # se reconfirmó después de vencer
        nuevo.update({k: ok[k] for k in (
            "titular", "rol", "fuente", "fuente_url")}, verificado_en=fecha)
    if ok.get("vigente_hasta"):
        nuevo["vigente_hasta"] = ok["vigente_hasta"]
        if "no consta cuando termina" in norm(nodo.get("nota")):
            nuevo["nota"] = None  # ya consta
    if ok.get("email"):
        nuevo["contacto"] = {
            "email": ok["email"], "email_fuente_url": ok["email_fuente_url"],
            "email_verificado_en": fecha, "email_uso": ok["email_uso"]}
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


def nodo_actual(nodo, previo):
    """El nodo como quedará con lo ya aprobado, aunque falte reconstruir."""
    contacto = contacto_vacio(**nodo.get("contacto") or {})
    n = nodo_base(**{**nodo, "contacto": contacto})
    aplicar(n, previo)
    return n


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
        previo = registros.get(id_, {})
        actual = nodo_actual(nodo, previo)
        ok, motivos = revisar(r, actual, fecha)
        if nueva and ok.get("email") and not ok.get("titular"):
            motivos.append("correo confirmado, sin cargar: la dependencia es "
                           "nueva y falta su titular")
        if motivos:
            pendientes.append({
                **{k: r.get(k) for k in (
                    "id", "titular", "rol", "fuente_url", "vigente_hasta",
                    "email", "email_uso", "email_fuente_url", "nota")},
                "motivos": motivos})
        if not ok or (nueva and not ok.get("titular")):
            continue
        anterior = actual["titular"]
        if ok.get("titular") and anterior and otra_persona(r, actual):
            cambios.append(f"{id_}: {anterior} -> {ok['titular']}")
        conteos["titulares"] += bool(ok.get("titular"))
        conteos["correos"] += bool(ok.get("email"))
        registros[id_] = {**fusionar(previo, ok, actual, fecha), **nueva}
    return registros, pendientes, cambios, conteos


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("resultado")
    p.add_argument("--fecha", required=True, type=date.fromisoformat)
    p.add_argument("--salida", default=FRAGMENTO)
    p.add_argument("--reporte",
                   help="JSON con lo que requiere revisión humana")
    a = p.parse_args(argv)
    with open(CATALOGO, encoding="utf-8") as f:
        catalogo = json.load(f)
    doc = {"registros": {}}
    if os.path.exists(a.salida):
        with open(a.salida, encoding="utf-8") as f:
            doc = json.load(f)
    doc["registros"], pendientes, cambios, conteos = procesar(
        leer_lotes(a.resultado), catalogo, doc["registros"],
        a.fecha.isoformat())
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    if a.reporte:
        with open(a.reporte, "w", encoding="utf-8") as f:
            json.dump(pendientes, f, ensure_ascii=False, indent=1)
    else:  # sin reporte, que nada quede sin verse
        for x in pendientes:
            print(f"a revisión: {x['id']}: {'; '.join(x['motivos'])}")
    print(f"{conteos['titulares']} titulares y {conteos['correos']} correos "
          f"aprobados; {len(pendientes)} registros a revisión humana")
    for c in cambios:
        print("cambio de titular:", c)


if __name__ == "__main__":
    main()
