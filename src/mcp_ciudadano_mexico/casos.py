"""Casos ciudadanos: borradores, envíos, respuestas y cuenta pública.

Reglas que este módulo hace cumplir:
- Las fechas son las que dice la persona; si no las da, se marcan supuestas.
- Un caso solo queda "resuelto" cuando la persona lo confirma.
- Un plazo legal solo se afirma si está verificado para esa autoridad.
- La cuenta usa las mismas métricas para todas las instituciones.
"""

import difflib
import hashlib
import json
import os
import re
import statistics
import uuid
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

from . import aprendizaje, escritos, publicos, senales
from .competencia import (PUNTOS_ORIENTA, TEMAS, canon_tema, confianza_tema,
                          detectar_emergencia, puntuar)
from .destinatarios import aviso_correo
from .errores import ErrorDominio
from .escritos import (ABUSOS, IDEAS, INTENSIDADES, PRIVADOS, SOBRIOS,
                       TIPOS_CASO)
from .privacidad import (avisos_privacidad, identifica_a_un_menor,
                         sin_nombre_de_menor)
from .representacion import es_representante, organo_de_representante
from .territorio import ALIAS_MUNICIPIO, ESTADOS, canon_estado, norm

ESTADOS_CASO = ("borrador", "enviado", "respondido", "resuelto")
NIVELES = ("federal", "estatal", "municipal")
TIPOS_RESPUESTA = {
    "acuse_automatico": False,      # no cuenta como respuesta válida
    "acuse_con_folio": False,       # confirma recepción, no responde el fondo
    "respuesta_sustantiva": True,   # responde el fondo de la petición
    "resolucion": True,             # decide el asunto, a favor o en contra
    "negativa_fundada": True,       # niega con fundamento; sí es respuesta
    "canalizacion": True,           # remite al área competente con datos
}
RESULTADOS = ("resuelto", "resuelto_parcial", "no_resuelto")
ASPECTOS = ("atencion", "claridad", "solucion")

VERSION_ESQUEMA = 5
CELDA_MINIMA = 5  # casos por grupo para poder publicar la cuenta

PLAZO_REFERENCIA_DIAS = 20  # naturales; operativo, no es un plazo legal
# Solicitudes de información a autoridades federales, en días hábiles.
PLAZO_INFORMACION_FEDERAL = 20
PRORROGA_INFORMACION_FEDERAL = 10  # lo más que permite el art. 134
PLAZO_RECURSO_FEDERAL = 15
FUENTE_PLAZO_FEDERAL = (
    "Ley General de Transparencia y Acceso a la Información Pública "
    "(DOF 20-03-2025), arts. 128 y 134: 20 días hábiles.")

# Hora del centro sin depender de tzdata, que no viene en Windows.
_CENTRO = timezone(timedelta(hours=-6))
_QUINTANA_ROO = timezone(timedelta(hours=-5))

_GENERICOS = {"mun-ayuntamiento-generico", "mun-cabildo-generico"}
# Reciben o vigilan solicitudes, pero normalmente no tienen la información.
_DE_OTRO_GOBIERNO = re.compile(
    r"\b(?:estatal\w*|federal\w*|gobierno del? (?:estado|mexico)|"
    r"gobernador\w*|secretari\w+ de|presidencia de la republica|diputad\w+|"
    r"senador\w*|congreso|universidad|imss|issste|sep|cfe|pemex|sat|sedena|"
    r"semar|ine)\b")
_CANALES_TRANSPARENCIA = {"fed-transparencia", "transparencia-pueblo"}
# Peligros que retratan a alguien; un cable caído, en cambio, sí se copia.
_PELIGROS_PERSONALES = {
    "violencia_familiar", "violencia_en_curso", "secuestro", "medica",
    "crisis_emocional", "ninez", "desaparicion", "extorsion"}
# Lo que la persona contó, por partes. Todo es opcional.
_PARTES = ("hechos", "desde_cuando", "a_quien_afecta", "intentos_previos",
           "que_pide", "ubicacion", "asunto", "beneficio")
_DECIDE = ("ofrece_reconocer", "ofrece_fotos", "copias", "delicado")
_ANTES_DE_CONTARLO = (
    "Todavía no hay escrito, a propósito: contarlo puede exponerla, porque "
    "quien lo hizo podría deducir quién habló. Pregúntale y repite la misma "
    "llamada con «quiere_denunciar».")
_AUN_DELICADO = (
    "Todavía no hay escrito: si solo quiere el trámite, lo delicado no va en "
    "la carta. Da en «hechos», «asunto» y «que_pide» solo la falla o el "
    "trámite, sin quién lo hizo, amenazas ni sospechas.")
_OPCIONES_DELICADO = (
    "Solo el trámite o la reparación: quiere_denunciar=false, y nada "
    "delicado en los campos que se copian.",
    "Contarlo a la autoridad que puede investigarlo: quiere_denunciar=true, "
    "sin datos que delaten a nadie.",
    "Avisar sin dar su nombre: el 089 recibe denuncias anónimas. Si hay "
    "peligro ahora, 911.")
_SOLO_TRAMITE = (
    "El escrito pide solo el trámite, como decidió la persona. Lo delicado no "
    "aparece ni se guarda. Si después quiere denunciarlo, va en otro escrito.")


def _hoy():
    return datetime.now(_CENTRO).date()


def _ahora():
    return datetime.now(timezone.utc).isoformat()


def _a_fecha(guardada):
    """Fecha del centro de México de un valor guardado con zona horaria."""
    if not guardada:
        return None
    return datetime.fromisoformat(guardada).astimezone(_CENTRO).date()


def _a_guardada(fecha):
    return f"{fecha.isoformat()}T12:00:00-06:00"


def _fecha_larga(fecha):
    meses = ("enero febrero marzo abril mayo junio julio agosto septiembre "
             "octubre noviembre diciembre").split()
    return f"{fecha.day} de {meses[fecha.month - 1]} de {fecha.year}"


def _lunes(anio, mes, numero):
    primero = date(anio, mes, 1)
    return primero + timedelta(days=-primero.weekday() % 7 + 7 * (numero - 1))


def _festivos(anio):
    """Descansos obligatorios. Cada institución puede tener más inhábiles."""
    dias = {date(anio, 1, 1), _lunes(anio, 2, 1), _lunes(anio, 3, 3),
            date(anio, 5, 1), date(anio, 9, 16), _lunes(anio, 11, 3),
            date(anio, 12, 25)}
    if anio >= 2024 and (anio - 2024) % 6 == 0:
        dias.add(date(anio, 10, 1))  # cambio de Presidencia de la República
    return dias


def sumar_habiles(fecha, dias):
    while dias:
        fecha += timedelta(days=1)
        if fecha.weekday() < 5 and fecha not in _festivos(fecha.year):
            dias -= 1
    return fecha


def _sumar_dias(fecha, dias, habiles):
    return (sumar_habiles(fecha, dias) if habiles
            else fecha + timedelta(days=dias))


# ---------- validación de entradas ----------
def _texto(valor, campo, obligatorio=False):
    if valor is not None and not isinstance(valor, str):
        raise ErrorDominio(f"{campo} debe ser texto.")
    limpio = (valor or "").strip()
    if obligatorio and not limpio:
        raise ErrorDominio(f"{campo} es obligatorio.")
    return limpio or None


def _opcion(valor, campo, validas):
    if not isinstance(valor, str) or valor not in validas:
        raise ErrorDominio(
            f"{campo} inválido: {valor}. "
            f"Válidos: {', '.join(sorted(validas))}")
    return valor


def _entero(valor, campo, minimo, maximo):
    valido = isinstance(valor, int) and not isinstance(valor, bool)
    if not valido or not minimo <= valor <= maximo:
        raise ErrorDominio(
            f"{campo} debe ser un número entero de {minimo} a {maximo}.")
    return valor


def _fecha(valor, campo):
    texto = _texto(valor, campo)
    if not texto:
        return None
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", texto):
            raise ValueError
        fecha = date.fromisoformat(texto)
    except ValueError:
        raise ErrorDominio(
            f"{campo} debe tener el formato AAAA-MM-DD, "
            "por ejemplo 2026-11-03.") from None
    # Quintana Roo va una hora adelante: allá "hoy" empieza antes.
    if fecha > datetime.now(_QUINTANA_ROO).date():
        raise ErrorDominio(f"{campo} no puede ser una fecha futura.")
    return fecha


def _huella(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


def _exigir_confirmacion(confirmacion_humana, accion):
    if confirmacion_humana is not True:
        raise ErrorDominio(
            f"Falta la confirmación de la persona para {accion}. Pregúntale y "
            "usa confirmacion_humana=true solo si respondió que sí. Este "
            "servidor no envía mensajes a autoridades.")


def _no_reconocido(campo, valor, opciones):
    originales = {norm(o): o for o in opciones}
    parecidas = [originales[p] for p in difflib.get_close_matches(
        norm(valor), originales, n=3, cutoff=0.6)]
    mensaje = f"No reconozco {campo} «{valor}»."
    if parecidas:
        mensaje += f" ¿Quisiste decir {' o '.join(parecidas)}?"
    return ErrorDominio(mensaje)


# ---------- avisos ----------
def _aviso_sujeto_obligado(tipo, responsable_id):
    if tipo != "informacion" or responsable_id not in _CANALES_TRANSPARENCIA:
        return []
    return ["La solicitud se dirige a la institución que tiene la "
            "información. La Plataforma Nacional de Transparencia es un canal "
            "para presentarla y la autoridad garante revisa inconformidades. "
            "Indica qué institución tiene los datos."]


def _aviso_sin_institucion(falta):
    falta = falta or "qué pasó y en qué municipio y estado"
    return ("Falta la institución a la que va: no se envía hasta saber "
            f"{falta}.")


def _pide_gestion(tipo, responsable_id):
    """Si el escrito va a quien legisla y, por eso, no repara nada.

    Un reporte a un órgano legislativo puede ser una queja sobre él mismo.
    """
    organo = re.fullmatch(r"diputados|senado|congreso-union|"
                          r"ent-\d\d-congreso", responsable_id or "")
    return es_representante(responsable_id) or (
        tipo == "arreglar" and bool(organo))


def _habla_de_carretera(responsable, texto):
    """Si se pide a un municipio algo que puede no tocarle."""
    if not (responsable and responsable["id"].startswith("mun-")
            and _CARRETERA.search(norm(texto))):
        return []
    return ["El texto habla de una carretera, una autopista o una caseta. Si "
            "es federal, le toca a la SICT; si es estatal, al gobierno del "
            "estado. Confírmalo antes de enviarlo al municipio."]


_CARRETERA = re.compile(
    r"\b(?:en|sobre|de) (?:la |el |una |un )?(?:carretera (?!a mi)|autopista|"
    r"libramiento|caseta)|\bcarretera (?:federal|estatal)")


def _con_anio(periodo):
    """«este año» no dice cuál: se agrega el número."""
    for dicho, anio in (("este año", _hoy().year),
                        ("el año pasado", _hoy().year - 1)):
        if periodo and norm(periodo) == norm(dicho):
            return f"{anio} ({dicho})"
    return periodo


def _leer_contado(datos):
    """Los campos opcionales, ya revisados; None si no se dieron."""
    ajenos = set(datos) - {*_PARTES, *_DECIDE}
    if ajenos:
        raise TypeError(f"Campos desconocidos: {', '.join(sorted(ajenos))}")
    return {**{c: _texto(datos.get(c), c) for c in _PARTES},
            **{c: _si_o_no(datos.get(c), c) for c in _DECIDE}}


def _relato(caso):
    """Todo lo que la persona contó, para buscar señales."""
    return ". ".join(caso[c] for c in ("titulo", "descripcion", "hechos")
                     if caso[c])


def _solo_lo_que_se_copia(contado, titulo, partes, menor):
    """(relato, título, partes) sin lo que no debe salir en el escrito.

    Fuera insultos y amenazas; si hay una niña o un niño, también lo que lo
    identifica. Lo que no se puede limpiar con certeza no se copia.
    """
    def deja(texto):
        if senales.ofende_o_amenaza(texto):
            return None
        if not menor:
            return texto
        limpio = sin_nombre_de_menor(texto)
        return None if identifica_a_un_menor(limpio) else limpio
    falta = (escritos.FALTA_RELATO_MENOR if menor
             and not senales.ofende_o_amenaza(contado)
             else escritos.FALTA_RELATO)
    salida = {campo: deja(texto) for campo, texto in partes.items()}
    if menor:
        # El arreglo del alumbrado se pide en otro escrito.
        for campo in ("que_pide", "asunto", "beneficio"):
            if _habla_de_un_servicio(salida.get(campo)):
                salida[campo] = None
    return deja(contado) or falta, deja(titulo), salida


def _habla_de_un_servicio(texto):
    hallados = puntuar(texto) if texto else []
    return bool(hallados and hallados[0]["tema"] in _SERVICIOS)


def _peligros(emergencia):
    """Los que retratan a alguien, sean el principal o no."""
    return _PELIGROS_PERSONALES & {
        (emergencia or {}).get("tipo"),
        *(emergencia or {}).get("tambien", ())}


def _lista_de_peligros(*valores):
    """Uno, varios o el JSON guardado, sin repetir."""
    salida = []
    for valor in valores:
        if isinstance(valor, str):
            valor = json.loads(valor) if valor.startswith("[") else [valor]
        salida += valor or []
    return list(dict.fromkeys(salida))


def _si_o_no(valor, campo):
    if valor is not None and not isinstance(valor, bool):
        raise ErrorDominio(f"{campo} debe ser true o false.")
    return valor


# Ya son la oficina a la que se acude contra una autoridad.
_RECIBEN_QUEJAS = ("contraloria", "anticorrupcion", "fiscalia", "fgr", "asf",
                   "cedh", "cndh", "ine")
# Temas personales, salvo que la falla sea para cualquiera que llegue.
_ATENCION = {"salud", "salud_mental", "seguridad_social"}
# Servicios de la calle, para notar cuando alguien cuenta dos problemas.
_SERVICIOS = {
    "agua_municipal", "drenaje", "alumbrado", "baches", "basura",
    "parques_mercados", "poda", "fauna", "ruido", "vialidad"}
_VAN_JUNTOS = ({"baches", "vialidad"}, {"parques_mercados", "poda"})


# ---------- plazos y seguimiento ----------
_AVISO_FECHA_SUPUESTA = (
    "No consta qué día se envió: se anotó el día en que se registró. Si fue "
    "otro, corrígelo con registrar_envio y fecha_envio.")
_RECURSO_SIN_PLAZO = (
    "Puedes presentar un recurso de revisión ante la autoridad garante o en "
    "la misma Unidad de Transparencia, que se lo manda (artículo 144 de la "
    "Ley General de Transparencia). Aquí no está "
    "verificado cuál es ni qué plazo da: pregúntalo hoy, porque ese plazo "
    "vence. reclamar_transparencia redacta el recurso.")


def _calcular_plazo(fila, vigentes, vence_ley):
    """Plazo para la primera respuesta, con dos fechas.

    "limite" es la más temprana, para no perder un derecho; "tope", la más
    tardía, para no acusar de un retraso que no consta. Solo difieren si hay
    una "duda". Son None si el plazo no está verificado. vence_ley: día en
    que vence el plazo legal, si lo conocemos.
    """
    # Un aviso que llega con el plazo legal ya vencido no lo reabre.
    avisos = [r for r in vigentes if not r["valida"]
              and r["plazo_informado_dias"]
              and (not vence_ley or _a_fecha(r["recibida_en"]) <= vence_ley)]
    if avisos:
        return _plazo_informado(avisos[-1], vence_ley)
    if vence_ley:
        return _plazo("legal", vence_ley, FUENTE_PLAZO_FEDERAL)
    if fila["tipo"] == "informacion":
        return _plazo("pendiente_verificacion", None,
                      "El plazo depende de la ley de cada entidad y aquí aún "
                      "no está verificado. Pregúntalo a la Unidad de "
                      "Transparencia.")
    return _plazo("referencia",
                  _a_fecha(fila["enviado_en"])
                  + timedelta(days=PLAZO_REFERENCIA_DIAS),
                  f"Referencia de seguimiento de {PLAZO_REFERENCIA_DIAS} días "
                  "naturales; no es un plazo legal. El artículo 8o. pide "
                  "respuesta en breve término, sin número fijo de días.")


def _plazo(tipo, limite, fuente, tope=None, duda=None):
    return {"tipo_plazo": tipo, "limite": limite, "tope": tope or limite,
            "fuente": fuente, "duda": duda}


def _plazo_informado(aviso, vence_ley):
    recibido = _a_fecha(aviso["recibida_en"])
    dias = aviso["plazo_informado_dias"]
    habiles = aviso["plazo_en_dias_habiles"]
    limite = _sumar_dias(recibido, dias, habiles)
    # habiles None: no se dijo. Contado en días hábiles, termina después.
    tope = _sumar_dias(recibido, dias, habiles in (None, 1))
    if vence_ley and limite > vence_ley:
        maximo = sumar_habiles(vence_ley, PRORROGA_INFORMACION_FEDERAL)
        duda = (f"La autoridad avisó otra fecha, el {_fecha_larga(tope)}. La "
                "ley le permite tardar hasta 10 días hábiles más si lo "
                "justifica y te avisa antes de que venza el plazo (art. 134): "
                f"a más tardar, el {_fecha_larga(maximo)} (fecha estimada). ")
        if tope > maximo:
            duda += "La fecha que te dieron se pasa de ese máximo. "
        return _plazo(
            "legal", vence_ley, FUENTE_PLAZO_FEDERAL, min(tope, maximo),
            duda + "Confírmalo con la Unidad de Transparencia, porque de esa "
            "fecha depende el recurso de revisión.")
    return _plazo(
        "informado", limite, "Plazo que informó la autoridad, en días "
        f"{'hábiles' if habiles else 'naturales'} desde la fecha de su aviso.",
        tope,
        None if tope == limite else
        "No consta si te dieron días hábiles o naturales; si son hábiles, el "
        f"plazo termina el {_fecha_larga(tope)}. Pregúntalo a la institución.")


def _recursos(vigentes, vence_ley, hoy):
    """[(desde cuándo se cuenta, último día)], del más antiguo al más nuevo.

    Cada respuesta tiene su plazo: una posterior no reabre el de otra.
    """
    if not vence_ley:
        return []
    inicios = {
        _a_fecha(r["recibida_en"]):
            f"la respuesta del {_fecha_larga(_a_fecha(r['recibida_en']))}"
            + (" (fecha supuesta)" if r["fecha_supuesta"] else "")
        for r in vigentes if r["valida"]}
    if not inicios and hoy > vence_ley:
        inicios = {vence_ley: "que venció el plazo para responder, el "
                              f"{_fecha_larga(vence_ley)}"}
    return [(desde, sumar_habiles(dia, PLAZO_RECURSO_FEDERAL))
            for dia, desde in inicios.items()]


def _recurso_vigente(recursos, hoy):
    """El que vence primero entre los abiertos; si no hay, el último."""
    return next((r for r in recursos if hoy <= r[1]), recursos[-1])


def _recurso_con_prorroga(vigentes, vence_ley, plazo, hoy):
    """Último día del recurso si vale la prórroga avisada; None si no la hay.

    Va aparte de _recursos: no consta que sea válida, así que no debe
    reemplazar a la fecha más temprana ni callarse cuando esta ya pasó.
    """
    if (not vence_ley or hoy <= vence_ley or plazo["tope"] <= vence_ley
            or any(r["valida"] for r in vigentes)):
        return None
    return sumar_habiles(plazo["tope"], PLAZO_RECURSO_FEDERAL)


def _paso_recurso(recursos, con_prorroga, hoy):
    desde, limite = _recurso_vigente(recursos, hoy)
    if con_prorroga and limite < hoy <= con_prorroga:
        return (f"Contando desde {desde}, el plazo para el recurso de "
                f"revisión terminó el {_fecha_larga(limite)}. Si la prórroga "
                "que te avisaron es válida, terminaría el "
                f"{_fecha_larga(con_prorroga)} (fecha estimada): confírmalo "
                "hoy con la Unidad de Transparencia y, si aún procede, "
                "preséntalo cuanto antes.")
    if hoy > limite:
        return ("El plazo estimado para el recurso de revisión también "
                "terminó: pregunta a la Unidad de Transparencia si aún "
                "procede o presenta de nuevo la solicitud.")
    paso = ("Puedes presentar un recurso de revisión ante la autoridad "
            "garante o la misma Unidad de Transparencia, a más tardar el "
            f"{_fecha_larga(limite)} (fecha estimada), contando desde "
            f"{desde}.")
    vencidos = [r[0] for r in recursos if hoy > r[1]]
    if vencidos:
        paso += f" Contando desde {' o '.join(vencidos)}, ya terminó."
    if len(recursos) > 1:
        paso += (" Cada respuesta tiene su propio plazo: una nueva no reabre "
                 "el de una anterior.")
    return paso


def _siguiente_paso(fila, vigentes, plazo, supera, recurso, por_revisar):
    """recurso: texto listo o None. por_revisar: falta ver si la última
    respuesta cambia el resultado que dio la persona."""
    estado = fila["estado_caso"]
    if estado == "resuelto":
        return ("La persona confirmó que se resolvió. Si el problema vuelve, "
                "registra no_resuelto con confirmar_resultado.")
    if estado == "respondido":
        ultima = [r for r in vigentes if r["valida"]][-1]
        if ultima["tipo_respuesta"] == "canalizacion":
            destino = ultima["institucion_destino"] or "la que te indicaron"
            paso = (f"Presenta el escrito ante esta institución: {destino}. "
                    "Menciona el folio anterior.")
        elif ultima["tipo_respuesta"] == "negativa_fundada" and not recurso:
            return (f"{escritos.AVISO_RECURSO} preparar_seguimiento redacta "
                    "el escrito para pedir que la revisen.")
        elif por_revisar:
            paso = ("Revisa si la respuesta atiende lo que pediste y registra "
                    "el resultado con confirmar_resultado.")
        else:
            return " ".join(filter(None, [
                recurso, "Pide por escrito lo que falta, con el mismo folio. "
                         "preparar_seguimiento puede redactarlo."]))
        if recurso:
            paso += f" Si la negaron o está incompleta: {recurso}"
        return paso
    if not supera:
        return _paso_en_espera(fila, plazo, recurso)
    if recurso:
        pasada = ("Ya pasó la fecha estimada, incluso la más tardía. Confirma "
                  "que no te pidieron una aclaración." if plazo["duda"] else
                  "Ya pasó la fecha estimada. Confirma que no hubo prórroga "
                  "ni te pidieron una aclaración.")
        return " ".join(filter(None, [pasada, recurso, plazo["duda"]]))
    return ("Pregunta por escrito cómo va tu asunto, con el mismo folio "
            "(preparar_seguimiento lo redacta). Si siguen sin responder, "
            "acude a la contraloría u órgano interno de control de la "
            "institución.")


def _paso_en_espera(fila, plazo, recurso):
    limite = plazo["limite"]
    if not limite:
        espera = ("Confirma con la Unidad de Transparencia cuál es la fecha "
                  "límite de respuesta.")
        recurso = recurso and f"Si la niegan o no contestan: {recurso}"
    elif _hoy() <= limite:
        espera = (f"Espera respuesta hasta el {_fecha_larga(limite)} (fecha "
                  "estimada).")
        recurso = None  # todavía no procede
    else:
        espera = f"El plazo pudo terminar el {_fecha_larga(limite)}."
        recurso = recurso and (
            f"En la duda, cuenta la fecha más temprana: {recurso}")
    return " ".join(filter(None, [
        espera, plazo["duda"], recurso,
        "Guarda tu comprobante." if fila["folio"]
        else "Pide tu folio y guárdalo con registrar_folio."]))


# ---------- métricas de la cuenta ----------
def _tasa(parte, total):
    return round(parte / total, 4) if total else None


def _metricas(casos, hoy):
    """Mismo cálculo para el total y para cada grupo. Solo casos enviados."""
    respondidos = [c for c in casos if c["primera"]]
    # Con una fecha supuesta no se puede medir ningún tiempo.
    medibles = [c for c in casos if not c["fecha_supuesta"]]
    con_fechas = [c for c in medibles if c["primera"]]
    en_plazo = [c for c in con_fechas
                if c["limite"] and c["primera"] <= c["limite"]]
    fuera = [c for c in con_fechas
             if c["limite"] and c["primera"] > c["limite"]]
    pasados = [c for c in casos if c["limite"] and hoy > c["limite"]
               and not c["resuelto_a_tiempo"]]
    terminados = [c for c in pasados if not c["fecha_supuesta"]]
    # Una fecha supuesta es la de captura, nunca anterior al envío real: si ya
    # venció desde ella, venció. En lo resuelto sin fecha no consta cuándo.
    vencidos = [c for c in pasados if not c["primera"] and not (
        c["fecha_supuesta"] and c["resultado"] == "resuelto")]
    dias = [(c["primera"] - c["enviado"]).days for c in con_fechas]
    return {
        "enviados": len(casos),
        "con_folio": sum(1 for c in casos if c["folio"]),
        "respondidos_validos": len(respondidos),
        "respondidos_en_plazo": len(en_plazo),
        "respondidos_fuera_de_plazo": len(fuera),
        "resoluciones_emitidas": sum(1 for c in casos if c["resolucion"]),
        "resueltos": sum(1 for c in casos if c["resultado"] == "resuelto"),
        "resueltos_parcialmente": sum(
            1 for c in casos if c["resultado"] == "resuelto_parcial"),
        "resueltos_sin_respuesta_escrita": sum(
            1 for c in casos
            if c["resultado"] == "resuelto" and not c["primera"]),
        "vencidos_sin_respuesta": len(vencidos),
        "vencidos_por_tipo_de_plazo": {
            tipo: sum(1 for c in vencidos if c["tipo_plazo"] == tipo)
            for tipo in ("legal", "informado", "referencia")},
        "con_plazo_por_verificar": sum(1 for c in casos if not c["limite"]),
        "con_fecha_supuesta": sum(1 for c in casos if c["fecha_supuesta"]),
        "tasa_respuesta": _tasa(len(respondidos), len(casos)),
        "tasa_respuesta_en_plazo": _tasa(
            sum(1 for c in en_plazo if hoy > c["limite"]), len(terminados)),
        "dias_medianos_respuesta": (round(statistics.median(dias), 2)
                                    if dias else None),
    }


def _agrupar(casos, clave):
    grupos = {}
    for caso in casos:
        grupos.setdefault(caso[clave], []).append(caso)
    return grupos


def _grupos_publicables(casos, clave, previas):
    """Junta los grupos más chicos hasta que ninguno señale a una persona.

    Comparar dos desgloses permite restar uno del otro. Por eso se cuentan
    los casos de cada cruce con los desgloses anteriores: `previas` guarda en
    qué grupos quedó cada caso y se actualiza aquí.
    """
    ordenados = sorted(_agrupar(casos, clave).items(),
                       key=lambda g: len(g[1]))
    for unidos in range(len(ordenados) + 1):
        grupos = dict(ordenados[unidos:])
        if unidos:
            grupos["otros_agrupados"] = [
                c for _, grupo in ordenados[:unidos] for c in grupo]
        cruces = {id(c): (*previas.get(id(c), ()), nombre)
                  for nombre, grupo in grupos.items() for c in grupo}
        if min(Counter(cruces.values()).values()) >= CELDA_MINIMA:
            break  # con todo junto siempre se cumple
    previas.update(cruces)
    return grupos


_DEFINICIONES = {
    "respuesta_valida": "Respuesta sustantiva, resolución, negativa fundada o "
        "canalización que dice a qué institución acudir. Un acuse automático "
        "o acuse con folio NO cuenta.",
    "resueltos": "Casos que la persona confirmó como resueltos. Una "
        "resolución de la autoridad se cuenta aparte, en "
        "resoluciones_emitidas, porque también puede negar lo pedido.",
    "vencidos_sin_respuesta": "Casos sin respuesta válida después de la fecha "
        "estimada. 'legal': solicitudes de información federales. "
        "'informado': plazo que dio la autoridad; si no consta cómo se "
        "cuenta, se toma la fecha más tardía. 'referencia': "
        f"{PLAZO_REFERENCIA_DIAS} días naturales de seguimiento, que no son "
        "un plazo legal ni prueban un incumplimiento. No incluye los que se "
        "resolvieron a tiempo.",
    "resueltos_sin_respuesta_escrita": "Casos que la persona confirmó como "
        "resueltos sin registrar una respuesta escrita.",
    "con_fecha_supuesta": "Casos en los que no se dijo la fecha de envío, de "
        "respuesta o de solución. Cuentan en los totales, pero no en los "
        "tiempos ni en las tasas de plazo. Sin respuesta, solo son vencidos "
        "si el plazo ya pasó aun contando desde el día en que se "
        "registraron.",
    "con_plazo_por_verificar": "Solicitudes de información cuyo plazo local "
        "no está verificado; no se cuentan como vencidas.",
    "tasa_respuesta": "Respondidos entre enviados, incluidos los recientes.",
    "tasa_respuesta_en_plazo": "Respondidos a tiempo entre los casos cuyo "
        "plazo ya terminó.",
    "territorio": "El estado y el municipio son los de la institución; si es "
        "federal o no se conoce, los del problema.",
    "imparcialidad": "Las mismas definiciones y métricas para todas las "
        "instituciones, niveles y partidos. No es una muestra representativa "
        "ni una clasificación de instituciones.",
}


class CasosMixin:
    # ---------- esquema ----------
    def _crear_esquema(self):
        self._proteger_archivo()
        self.conn.isolation_level = None  # las transacciones son explícitas
        self.conn.execute("PRAGMA busy_timeout=10000")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA secure_delete=ON")
        if self._version_esquema() < VERSION_ESQUEMA:
            with self._transaccion():
                # Otro proceso pudo migrar mientras se esperaba el turno.
                if self._version_esquema() < 1:
                    self._crear_tablas_iniciales()
                    self._migrar_a_1()
                if self._version_esquema() < 2:
                    self._migrar_a_2()
                if self._version_esquema() == 2:
                    self._migrar_a_3()
                if self._version_esquema() == 3:
                    self._migrar_a_4()
                if self._version_esquema() == 4:
                    self._migrar_a_5()

    def _proteger_archivo(self):
        """Solo la persona dueña del equipo puede leer sus casos."""
        if self.ruta == ":memory:":
            return
        try:
            os.chmod(self.ruta, 0o600)
        except OSError:
            pass  # sistema de archivos sin permisos o archivo de otra cuenta

    def _version_esquema(self):
        return self.conn.execute("PRAGMA user_version").fetchone()[0]

    def _crear_tablas_iniciales(self):
        """Esquema de la versión 0.5.0, que no registraba su versión."""
        for tabla in (
            """casos (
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
                resuelto_en TEXT)""",
            """eventos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                caso_id TEXT NOT NULL REFERENCES casos(id),
                tipo TEXT NOT NULL,
                detalle TEXT NOT NULL,
                creado_en TEXT NOT NULL)""",
            """respuestas (
                id TEXT PRIMARY KEY,
                caso_id TEXT NOT NULL REFERENCES casos(id),
                tipo_respuesta TEXT NOT NULL,
                valida INTEGER NOT NULL,
                resumen TEXT,
                recibida_en TEXT NOT NULL)""",
            """idempotencia (
                clave TEXT PRIMARY KEY,
                operacion TEXT NOT NULL,
                huella TEXT NOT NULL,
                resultado TEXT NOT NULL,
                creado_en TEXT NOT NULL)""",
        ):
            self.conn.execute(f"CREATE TABLE IF NOT EXISTS {tabla}")

    def _migrar_a_1(self):
        for tabla, columna in (
                ("casos", "fecha_envio_supuesta INTEGER NOT NULL DEFAULT 0"),
                ("casos", "texto_enviado TEXT"),
                ("casos", "resultado TEXT"),
                ("respuestas", "fecha_supuesta INTEGER NOT NULL DEFAULT 0"),
                ("respuestas", "institucion_destino TEXT"),
                ("respuestas", "contacto_destino TEXT"),
                ("respuestas", "plazo_informado_dias INTEGER"),
                ("respuestas", "anulada INTEGER NOT NULL DEFAULT 0"),
                ("respuestas", "motivo_anulacion TEXT"),
                ("idempotencia", "caso_id TEXT")):
            self.conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna}")
        self.conn.execute("""
            CREATE TABLE calificaciones (
                caso_id TEXT NOT NULL REFERENCES casos(id),
                aspecto TEXT NOT NULL,
                puntaje INTEGER NOT NULL,
                comentario TEXT,
                creado_en TEXT NOT NULL,
                PRIMARY KEY (caso_id, aspecto))""")
        # Antes se guardaba el día de captura como si fuera el del envío.
        self.conn.execute("UPDATE casos SET fecha_envio_supuesta=1 "
                          "WHERE enviado_en IS NOT NULL")
        self.conn.execute("UPDATE respuestas SET fecha_supuesta=1")
        self._migrar_resueltos_sin_confirmar()
        self._migrar_idempotencia()
        self.conn.execute("PRAGMA user_version=1")

    def _migrar_a_2(self):
        """NULL: no consta si el plazo era en días hábiles."""
        self.conn.execute("ALTER TABLE respuestas "
                          "ADD COLUMN plazo_en_dias_habiles INTEGER")
        self.conn.execute("PRAGMA user_version=2")

    def _migrar_a_3(self):
        """Lo contado por partes y a quién se copió. NULL: no consta."""
        for columna in ("hechos TEXT", "desde_cuando TEXT",
                        "a_quien_afecta TEXT", "intentos_previos TEXT",
                        "que_pide TEXT", "ubicacion TEXT",
                        "ofrece_reconocer INTEGER", "copias INTEGER",
                        "con_copia TEXT"):
            self.conn.execute(f"ALTER TABLE casos ADD COLUMN {columna}")
        self.conn.execute("PRAGMA user_version=3")

    def _migrar_a_4(self):
        for columna in ("asunto TEXT", "ofrece_fotos INTEGER"):
            self.conn.execute(f"ALTER TABLE casos ADD COLUMN {columna}")
        self.conn.execute("PRAGMA user_version=4")

    def _migrar_a_5(self):
        """El peligro y lo delicado se guardan: el seguimiento los respeta."""
        for columna in ("beneficio TEXT", "delicado INTEGER",
                        "peligro TEXT"):
            self.conn.execute(f"ALTER TABLE casos ADD COLUMN {columna}")
        self.conn.execute("PRAGMA user_version=5")

    def _migrar_resueltos_sin_confirmar(self):
        """Antes toda resolución contaba como resuelta, aunque negara."""
        for fila in self.conn.execute(
                "SELECT id, resuelto_en FROM casos "
                "WHERE estado_caso='resuelto'").fetchall():
            self.conn.execute(
                "UPDATE casos SET estado_caso='respondido', resuelto_en=NULL "
                "WHERE id=?", (fila["id"],))
            self._evento(fila["id"], "resultado_por_confirmar",
                         {"motivo": "La autoridad emitió una resolución, pero "
                                    "la persona no ha confirmado el "
                                    "resultado.",
                          "resuelto_en_anterior": fila["resuelto_en"]})

    def _migrar_idempotencia(self):
        """Quita la copia completa del caso; basta con sus identificadores."""
        for fila in self.conn.execute(
                "SELECT clave, resultado FROM idempotencia").fetchall():
            anterior = json.loads(fila["resultado"])
            refs = {"caso_id": anterior.get("caso_id") or anterior["id"]}
            if "respuesta_id" in anterior:
                refs["respuesta_id"] = anterior["respuesta_id"]
            self.conn.execute(
                "UPDATE idempotencia SET resultado=?, caso_id=? WHERE clave=?",
                (json.dumps(refs), refs["caso_id"], fila["clave"]))

    # ---------- transacciones e idempotencia ----------
    @contextmanager
    def _transaccion(self):
        """Todo o nada. Bloquea la escritura desde antes de leer."""
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.conn.execute("COMMIT")
        except BaseException:
            if self.conn.in_transaction:
                self.conn.execute("ROLLBACK")
            raise

    def _escribir_una_vez(self, operacion, clave, payload, funcion):
        """Ejecuta funcion en una transacción; con clave, una sola vez.

        funcion devuelve {"caso_id", ...}. Regresa (referencias, repetido).
        """
        clave = _texto(clave, "idempotency_key")
        huella = hashlib.sha256(json.dumps(
            payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        with self._transaccion():
            fila = self.conn.execute(
                "SELECT * FROM idempotencia WHERE clave=?",
                (clave,)).fetchone()
            if fila:
                if fila["operacion"] != operacion or fila["huella"] != huella:
                    raise ErrorDominio("La clave de idempotencia ya se usó "
                                       "con otros datos. Usa una nueva.")
                return json.loads(fila["resultado"]), True
            refs = funcion()
            if clave:
                self.conn.execute(
                    "INSERT INTO idempotencia (clave, operacion, huella, "
                    "resultado, creado_en, caso_id) VALUES (?,?,?,?,?,?)",
                    (clave, operacion, huella, json.dumps(refs), _ahora(),
                     refs["caso_id"]))
        return refs, False

    # ---------- instituciones y territorio ----------
    def _municipios_llamados(self, nombre):
        """Municipios con ese nombre exacto (o alias), en cualquier estado."""
        if not hasattr(self, "_municipios_por_nombre"):
            self._municipios_por_nombre = {}
            for m in self.catalogo_nacional.municipios:
                self._municipios_por_nombre.setdefault(
                    norm(m["nombre"]), []).append(m)
        hallados = list(self._municipios_por_nombre.get(norm(nombre), []))
        clave, oficial = ALIAS_MUNICIPIO.get(norm(nombre), (None, None))
        return hallados + [
            m for m in self._municipios_por_nombre.get(norm(oficial), [])
            if m["clave_entidad"] == clave and m not in hallados]

    def _municipio_exacto(self, municipio, estado):
        """Nodo del municipio solo si nombre y estado bastan para saberlo."""
        clave = canon_estado(estado)
        opciones = [m for m in self._municipios_llamados(municipio)
                    if m["clave_entidad"] == clave]
        return opciones[0] if len(opciones) == 1 else None

    def _id_concreto(self, responsable_id, estado=None, municipio=None):
        """Lleva ids genéricos o de la semilla al id del catálogo nacional."""
        rid = responsable_id
        semilla = re.fullmatch(
            r"est-(.+)-(ejecutivo|congreso|judicial)", rid or "")
        if rid in _GENERICOS:
            nodo = self._municipio_exacto(municipio, estado)
            return nodo["id"] if nodo else rid
        if semilla:
            entidad, poder = semilla.groups()
            candidato = f"ent-{canon_estado(entidad)}"
            if poder != "ejecutivo":
                candidato += f"-{poder}"
        elif rid and rid.startswith("fed-"):
            candidato = rid.removeprefix("fed-")
        elif rid and rid.startswith("mun-cdmx-"):
            nodo = self._municipio_exacto(rid.removeprefix("mun-cdmx-"), "09")
            candidato = nodo and nodo["id"]
        else:
            return rid
        return candidato if self.resolver_responsable(candidato) else rid

    def _resolver_o_error(self, responsable_id, estado=None, municipio=None):
        rid = self._id_concreto(_texto(responsable_id, "responsable_id"),
                                estado, municipio)
        responsable = self.resolver_responsable(rid)
        if rid and not responsable:
            raise ErrorDominio(
                f"responsable_id no encontrado: {responsable_id}. Usa el id "
                "que devuelve identificar_competencia o buscar_responsable.")
        return responsable

    def _ficha_de(self, fila):
        """Ficha del responsable; si ya no está en el catálogo, lo guardado."""
        rid = self._id_concreto(fila["responsable_id"], fila["estado"],
                                fila["municipio"])
        if not rid:
            return None
        return self.resolver_responsable(rid) or {
            "id": rid, "nombre": fila["institucion"], "nivel": fila["nivel"],
            "territorio": None, "clave_entidad": None}

    def _ayuntamiento_de(self, responsable):
        """Ficha del ayuntamiento si el responsable es una de sus áreas.

        ODAPAS queda fuera: es un organismo con nombre propio y no consta si
        tiene su propia Unidad de Transparencia.
        """
        area = responsable and re.fullmatch(
            r"(mun-\d{5})-area-(?!odapas$).+", responsable["id"])
        return self.resolver_responsable(area[1]) if area else None

    def _destinatario(self, tipo, responsable):
        """Nombre de la institución para el escrito, o qué falta llenar."""
        rid = responsable and responsable["id"]
        if rid in _GENERICOS:
            return "Ayuntamiento o alcaldía de [municipio, estado]"
        if tipo == "informacion" and (
                not rid or rid in _CANALES_TRANSPARENCIA):
            return "[institución que tiene la información]"
        if not responsable:
            return "[institución competente]"
        ayuntamiento = self._ayuntamiento_de(responsable)
        if not ayuntamiento:
            return responsable["nombre"]
        if tipo == "informacion":
            return ayuntamiento["nombre"]
        return (f"{self._con_ayuntamiento(responsable)}, "
                f"{ESTADOS[ayuntamiento['clave_entidad']]}")

    def _con_ayuntamiento(self, registro):
        """El nombre de un área con su ayuntamiento, dicho una sola vez."""
        nombre = registro["nombre"]
        ayuntamiento = (self._ayuntamiento_de(registro) or {}).get("nombre")
        if not ayuntamiento or norm(ayuntamiento) in norm(nombre):
            return nombre
        # «Secretaría del H. Ayuntamiento», «Contraloría de la Alcaldía»
        cual = re.match(r"(Ayuntamiento|Alcaldía)\b", ayuntamiento)
        if cual and nombre.endswith(cual[0]):
            return nombre + ayuntamiento.removeprefix(cual[0])
        return f"{nombre}, {ayuntamiento}"

    def _institucion_de(self, fila):
        """Institución a la que se atribuye el caso en la cuenta."""
        ficha = self._ficha_de(fila)
        if not ficha:
            return {"id": "sin_institucion", "nivel": None, "clave": None,
                    "institucion": "Sin institución registrada",
                    "territorio": None}
        if ficha["id"] in _GENERICOS:
            return {"id": "municipio_sin_identificar", "nivel": "municipal",
                    "institucion": "Municipio sin identificar",
                    "territorio": None, "clave": None}
        # Las áreas de un ayuntamiento se cuentan con su ayuntamiento.
        area = re.match(r"(mun-\d{5})-area-", ficha["id"])
        if area:
            ficha = self.resolver_responsable(area[1]) or ficha
        clave = ficha["clave_entidad"]
        # En lo federal, territorio "México" es el país, no la entidad.
        if not clave and ficha["nivel"] != "federal":
            clave = canon_estado(ficha["territorio"])
        return {"id": ficha["id"], "institucion": ficha["nombre"],
                "nivel": ficha["nivel"], "territorio": ficha["territorio"],
                "clave": clave}

    def _vence_ley(self, fila):
        """Día en que vence el plazo legal; None si no está verificado.

        Solo consta para solicitudes de información a una autoridad federal.
        """
        if fila["tipo"] != "informacion" or not fila["enviado_en"]:
            return None
        institucion = self._institucion_de(fila)
        if (institucion["nivel"] != "federal"
                or institucion["id"] in _CANALES_TRANSPARENCIA):
            return None
        return sumar_habiles(_a_fecha(fila["enviado_en"]),
                             PLAZO_INFORMACION_FEDERAL)

    def _quien_responde(self, tipo, responsable):
        """(responsable, avisos) de quien debe responder ese escrito.

        Una diputación o senaduría no tiene Unidad de Transparencia propia:
        la solicitud de información va a su cámara o congreso. La de un área
        municipal va a su ayuntamiento.
        """
        if tipo != "informacion" or not responsable:
            return responsable, []
        rid = responsable["id"]
        destino = self._ayuntamiento_de(responsable)
        if destino:
            if rid.endswith("-area-transparencia"):
                return destino, []  # es quien recibe, no de quien se pide
            mencion = f"esta área ({responsable['nombre']})"
        else:
            organo = organo_de_representante(rid)
            destino = organo and self.resolver_responsable(organo)
            mencion = "la diputación o senaduría"
        if not destino:
            return responsable, []
        return destino, [
            f"La solicitud se dirige a esta institución: {destino['nombre']}. "
            f"Es la que debe responderla; menciona {mencion} en lo que pides."]

    def _quien_recibe(self, tipo, responsable):
        """Ficha con el contacto para ese escrito.

        Una solicitud de información va a la Unidad de Transparencia del
        ayuntamiento, si está en el catálogo.
        """
        unidad = tipo == "informacion" and responsable and (
            self.resolver_responsable(
                f"{responsable['id']}-area-transparencia"))
        return unidad or responsable

    # ---------- borradores ----------
    def _temas_del_escrito(self, tema, texto):
        """(tema, si se dedujo, si el asunto es delicado)."""
        indicado = canon_tema(tema)
        hallados = puntuar(texto, indicado)
        seguro = indicado or (hallados[0]["tema"] if
                              confianza_tema(hallados) == "alta" else None)
        abusos = {h["tema"] for h in hallados if h["tema"] in ABUSOS
                  and h["peso_mayor"] >= PUNTOS_ORIENTA}
        return seguro, bool(seguro and not indicado), abusos

    @staticmethod
    def _otro_problema(tema, texto):
        """El segundo servicio del que se queja, si contó dos.

        Solo entre servicios de la calle: fuera de ahí, una segunda palabra
        suele ser contexto («frente a la escuela»).
        """
        if tema not in _SERVICIOS:
            return None
        otros = _SERVICIOS - {tema}
        if tema == "drenaje" and re.search(
                r"\bagua\w* (?:\w+ )?(?:sucia|puerca|negra|de lluvia)",
                norm(texto)):
            otros -= {"agua_municipal"}  # es la que sale de la coladera
        return next((h["tema"] for h in puntuar(texto)
                     if h["tema"] in otros
                     and h["peso_mayor"] >= PUNTOS_ORIENTA
                     and {tema, h["tema"]} not in _VAN_JUNTOS), None)

    def _proponer_responsable(self, tipo, tema, texto, estado, municipio):
        """(ficha, qué falta, opciones) si no dijo a qué institución va."""
        lugar = self.catalogo_nacional.ubicar(estado, municipio)
        nodo = None if lugar["contradice"] else lugar["municipio"]
        if tipo == "informacion":
            # La tiene quien gastó o decidió: aquí, su ayuntamiento.
            suya = nodo and not _DE_OTRO_GOBIERNO.search(norm(texto))
            return (self.resolver_responsable(nodo["id"]) if suya else None,
                    None, None)
        if not tema or lugar["contradice"]:
            return None, None, None
        destino = self._ruteador.rutear(tema, texto, lugar["clave"], nodo)
        if destino["id"]:
            return (self.resolver_responsable(destino["id"]),
                    destino.get("falta"), None)
        falta = destino.get("falta")
        duda = destino.get("opciones") or {}
        if falta and nodo and len(duda) == 1:
            # No se sabe qué organismo da el agua: va al ayuntamiento, como
            # en el resto del país, y es lo primero que se pregunta.
            ficha = self.resolver_responsable(next(iter(duda.values())))
            if ficha:
                return ficha, falta, None
        if not falta and destino["nivel"] != "municipal":
            falta = TEMAS[tema]["datos_faltan"][0]
        opciones = {}
        for caso, id_ in (destino.get("opciones") or {}).items():
            ficha = self.resolver_responsable(id_)
            if ficha:
                opciones[caso] = {
                    "responsable_id": id_,
                    "institucion": self._destinatario("reportar", ficha)}
        return None, falta, opciones or None

    def _a_quien(self, tipo, tema, texto, estado, municipio, indicado=None):
        """(ficha, qué falta, opciones, avisos): la indicada o la que toca.

        El borrador, el caso y su seguimiento preguntan aquí, para que los
        tres vayan a la misma institución.
        """
        # La Plataforma recibe la solicitud; no es quien la contesta.
        if indicado and not (tipo == "informacion" and
                             indicado["id"] in _CANALES_TRANSPARENCIA):
            return indicado, None, None, []
        propuesta, falta, opciones = self._proponer_responsable(
            tipo, self._temas_del_escrito(tema, texto)[0], texto, estado,
            municipio)
        if not propuesta:
            return indicado, falta, opciones, []
        revisa = tipo in ("arreglar", "reportar") and self._quien_la_revisa(
            propuesta, texto, estado, municipio)
        if revisa:
            return revisa, None, opciones, [
                "Señalas a personal de esa autoridad, así que no va a su "
                "misma oficina. El escrito va a: "
                f"{self._destinatario(tipo, revisa)}. Confírmalo con la "
                "persona."]
        return propuesta, falta, opciones, [
            "Por el tema y el lugar, el escrito va a: "
            f"{self._destinatario(tipo, propuesta)}. Confírmalo con la "
            "persona" + (f"; falta saber {falta}." if falta else ".")]

    def _quien_la_revisa(self, propuesta, texto, estado, municipio):
        """La oficina que recibe quejas contra esa autoridad, o None."""
        rid = propuesta["id"]
        if (rid.endswith(_RECIBEN_QUEJAS) or not (
                senales.acusa_autoridad(texto)
                or propuesta["nivel"] in ("municipal", "estatal")
                and (senales.piden_dinero(texto) or "corrupcion" in
                     self._temas_del_escrito(None, texto)[2]))):
            return None
        clave = self.catalogo_nacional.ubicar(estado, municipio)["clave"]
        fiscalia = clave and self._ruteador.estatal(clave, "fiscalia")
        revisa = self._control(propuesta, {"control": None}, None)["id"] or (
            "anticorrupcion" if propuesta["nivel"] == "federal" else None)
        if senales.autoridad_violenta(texto):
            revisa = fiscalia or revisa
        return (revisa or fiscalia) and self.resolver_responsable(
            revisa or fiscalia)

    @staticmethod
    def _apartar_del_servicio(tipo, tema, indicado, emergencia):
        """(tema, institución indicada, avisos) si hay abuso a un menor.

        «Hay cables caídos y mi vecino toca a mi hija»: eso no se le cuenta
        al área de alumbrado.
        """
        tema_leido = canon_tema(tema)
        if (tipo == "informacion" or "ninez" not in _peligros(emergencia)
                or tema_leido not in {None, "transporte",
                                      *escritos.CON_PUNTO}):
            return tema, indicado, []
        de_servicio = indicado and "-area-" in indicado["id"] and not (
            indicado["id"].endswith(_RECIBEN_QUEJAS))
        return "ninez", None if de_servicio else indicado, [
            "Lo que pasa con la niña, niño o adolescente va aparte y solo a "
            "quien puede protegerle. Si también quieres reportar "
            f"{escritos.NOMBRE_TEMA.get(tema_leido, 'el otro problema')}, haz "
            "otro escrito que no lo mencione."]

    def _lugar_del_escrito(self, responsable, estado, municipio):
        """Lugar del problema; si no se dio, el de la institución."""
        propio = self.catalogo_nacional.ubicar(estado, municipio)
        rid = responsable["id"] if responsable else ""
        nodo = rid.startswith("mun-") and self.catalogo_nacional.nodo(rid[:9])
        if propio["clave"] or propio["contradice"]:
            otro = nodo and propio["municipio"] not in (None, nodo)
            return {**propio, "contradice": bool(
                propio["contradice"] or otro)}
        clave = nodo["clave_entidad"] if nodo else (
            responsable or {}).get("clave_entidad")
        return {**propio, "clave": clave, "municipio": nodo or None}

    def _componer(self, tipo, descripcion, responsable, *, titulo=None,
                  tema=None, estado=None, municipio=None, seccion=None,
                  nombre=None, ofrece_reconocer=None, ofrece_fotos=None,
                  intensidad="cordial", copias=None, emergencia=None,
                  falta_institucion=None, delicado=None, canalizado=None,
                  **partes):
        """(escrito, destinatarios, datos que acompañan). No guarda nada.

        delicado: lo que notó el asistente. False quita la duda, pero no
        borra un delito que el texto sí cuenta.
        canalizado: {institucion, contacto, frase} si la mandaron a otra
        oficina; el escrito va a esa.
        """
        rid = responsable and responsable["id"]
        contado = partes.get("hechos") or descripcion
        personales = avisos_privacidad(descripcion, *partes.values())
        relato = f"{titulo or ''}. {descripcion}. {contado}"
        # Lo que se agrega después, como «que_falta», pesa igual.
        todo = ". ".join([relato, *(t for c, t in partes.items()
                                    if t and c != "hechos")])
        tema, deducido, abusos = self._temas_del_escrito(tema, relato)
        abusos |= self._temas_del_escrito(tema, partes.get("que_falta"))[2]
        informacion = tipo == "informacion"
        peligros = _peligros(emergencia)
        sin_revisar = delicado is None
        cuenta_delito = not informacion and senales.hay_delito(todo)
        por_confirmar = (
            not informacion and delicado is None and not cuenta_delito
            and not peligros and tema not in SOBRIOS
            and senales.conviene_confirmar(todo))
        riesgo = not informacion and bool(
            cuenta_delito or por_confirmar or delicado
            or peligros - {"medica", "crisis_emocional"}
            or tema == "seguridad_local" and delicado is None
            and tipo not in IDEAS and not senales.pide_vigilancia(todo))
        corrupcion = not informacion and (
            tema == "corrupcion" or "corrupcion" in abusos
            or senales.piden_dinero(todo))
        delicado = bool(abusos or riesgo or peligros)
        lugar = self._lugar_del_escrito(responsable, estado, municipio)
        nodo = lugar["municipio"]
        concreto = responsable and rid not in _GENERICOS | (
            _CANALES_TRANSPARENCIA if tipo == "informacion" else set())
        gestion = _pide_gestion(tipo, rid)
        una_casa = (tipo in ("arreglar", "reportar") and not gestion
                    and tema in ("electricidad", "telecom", "gas",
                                 "agua_municipal")
                    and senales.es_de_una_casa(contado, tema))
        oficina = ("representante" if es_representante(rid) else "titular"
                   if re.fullmatch(r"(?:mun-\d{5}|ent-\d\d)", rid or "")
                   else "operativa")
        # Si «hechos» ya viene limpio, lo crudo de «descripcion» no estorba.
        copiables = (contado, titulo, *(
            t for c, t in partes.items() if c != "hechos"))
        malo = senales.no_conviene(*copiables)
        por_corregir = any(senales.ofende_o_amenaza(t) for t in copiables)
        otro_tema = self._otro_problema(tema, contado)
        datos_propios = informacion and senales.pide_datos_propios(todo)
        menor = tema == "ninez" or "ninez" in peligros
        redactado = bool(partes.get("hechos"))
        contado, titulo, partes = _solo_lo_que_se_copia(
            contado, titulo, partes, menor)
        donde = partes.get("ubicacion")
        if not donde and nodo and (municipio or tipo != "informacion"):
            donde = nodo["territorio"]
        # Una idea, o algo que falta para todos, no es un expediente propio.
        publico = tema not in ABUSOS and (
            tipo in IDEAS or tema in _ATENCION
            and senales.es_para_todos(contado))
        sobrio = bool(emergencia or delicado
                      or tema in SOBRIOS and not publico)
        e = escritos.Escrito(
            tipo=tipo, institucion=self._destinatario(tipo, responsable),
            hechos=escritos.limpiar(contado),
            redactado=redactado, titulo=titulo, lugar=donde,
            con_detalle=bool(partes.get("ubicacion")), nombre=nombre,
            desde_cuando=_con_anio(partes.get("desde_cuando"))
            if informacion else partes.get("desde_cuando"),
            a_quien_afecta=partes.get("a_quien_afecta"),
            intentos_previos=senales.si_lo_pidio(
                partes.get("intentos_previos")),
            sin_reporte=senales.no_lo_pidio(partes.get("intentos_previos")),
            que_pide=partes.get("que_pide"), asunto=partes.get("asunto"),
            beneficio=partes.get("beneficio"), por_confirmar=por_confirmar,
            sin_revisar=sin_revisar,
            mordedura=(tema in (None, "fauna", "salubridad", "salud")
                       and senales.hay_mordedura(todo)),
            escuela_propia=(tema == "escuela" and tipo not in IDEAS
                            and senales.senala_a_su_escuela(todo)),
            datos_de_menor=contado == escritos.FALTA_RELATO_MENOR,
            que_falta=partes.get("que_falta"), resumen=partes.get("resumen"),
            ofrece_fotos=ofrece_fotos, por_corregir=por_corregir,
            menor=menor, falta_institucion=falta_institucion, tema=tema,
            nivel=responsable["nivel"] if concreto else None,
            municipio_id=nodo["id"] if nodo else None,
            clave=(responsable or {}).get("clave_entidad"),
            oficina=oficina, gestion=gestion,
            intensidad=intensidad, sobrio=sobrio,
            ofrece_reconocer=bool(ofrece_reconocer), responsable_id=rid,
            riesgo=riesgo, corrupcion=corrupcion, una_casa=una_casa,
            datos_propios=datos_propios, otro_tema=otro_tema,
            directorio=informacion and not datos_propios
            and senales.pide_directorio(partes.get("que_pide") or contado),
            recurso=(tipo in ("arreglar", "reportar")
                     and tema == "transparencia"
                     and rid in _CANALES_TRANSPARENCIA))
        if e.recurso:
            e.institucion = escritos.AUTORIDAD_GARANTE
        if oficina == "representante":
            e.dirigido = self._linea_del_representante(rid)
        if gestion:
            id_, _ = self._coordina_o_apoya(responsable, tema, lugar)
            autoridad = id_ and self.resolver_responsable(id_)
            e.autoridad = autoridad and self._destinatario(
                "arreglar", autoridad)
        # A quién sí, cuando se señala a la autoridad que lo recibiría.
        control = None
        if not (gestion or informacion or e.recurso) and (
                senales.acusa_autoridad(todo)
                or corrupcion and tema != "corrupcion"):
            control = self._fuera_de_su_oficina(responsable, lugar)
        e.lo_recibe = control
        # Un golpe o una venta de droga no los atiende el área de alumbrado.
        if not (gestion or informacion or control) and tema in {
                "transporte", *escritos.CON_PUNTO} and (
                    peligros - {"medica", "crisis_emocional"}
                    or senales.hay_droga(todo)) and (
                        "fiscalia" not in (rid or "")):
            fiscalia = lugar["clave"] and self.resolver_responsable(
                self._ruteador.estatal(lugar["clave"], "fiscalia"))
            e.va_aparte = (self._destinatario("reportar", fiscalia)
                           if fiscalia else "la fiscalía de tu estado")
        if canalizado:
            e.institucion = canalizado["institucion"]
            e.canalizado = canalizado["frase"]
            e.intentos_previos = None
        destinatarios = self._destinatarios(
            e, self._quien_recibe(tipo, responsable), lugar,
            escritos.asunto(e), copias, seccion,
            privado=(delicado or una_casa
                     or tema in PRIVADOS and not publico),
            dato_personal=bool(personales), canalizado=canalizado)
        e.con_copia = self.nombres_en_carta(destinatarios["con_copia"])
        acompana = self._acompana(
            e, destinatarios, deducido, falta_institucion, malo)
        acompana["avisos_de_cuidado"] = escritos.avisos_de_cuidado(
            e, copias, control)
        if malo:
            acompana["avisos_de_cuidado"].insert(
                0, acompana["antes_de_enviar"])
        if e.recurso:
            acompana["avisos_de_cuidado"].insert(0, _RECURSO_SIN_PLAZO)
            acompana["datos_para_recurso_de_revision"] = list(
                escritos.DATOS_RECURSO)
        return e, destinatarios, acompana

    def _linea_del_representante(self, rid):
        """Senadurías por su nombre; las diputaciones, solo por su cargo.

        La lista de diputaciones trae primero los apellidos y no se voltea.
        """
        registro = self._registro(rid)
        if rid.startswith("sen-") and registro.get("titular") and (
                registro.get("titular_estado") == "verificado"):
            return f"A: {registro['titular']}"
        return "A la persona titular"

    def _fuera_de_su_oficina(self, responsable, lugar):
        """Quién puede recibir una queja contra esa autoridad."""
        rid = responsable["id"] if responsable else ""
        if rid.endswith(_RECIBEN_QUEJAS):
            return None
        revisa = responsable and self._control(
            responsable, {"control": None}, None)["id"]
        clave = lugar["clave"]
        ids = [revisa, clave and self._ruteador.estatal(clave, "fiscalia")]
        fichas = [self.resolver_responsable(i) for i in ids if i]
        nombres = [f["nombre"] for f in fichas if f]
        return " o, si es un delito, ".join(nombres) or (
            "su órgano interno de control o, si es un delito, la fiscalía")

    def _acompana(self, e, destinatarios, deducido=False,
                  falta_institucion=None, malo=()):
        """Lo que ayuda a entender, completar y enviar el texto."""
        falta_seccion = "sección" in destinatarios.get("falta_para_copiar", "")
        leyes = escritos.explicar_leyes(escritos.fundamentos_de(e))
        copias = "" if e.informacion else self.explicar_copias(
            destinatarios, e.intensidad)
        salida = {
            "tono": e.tono, "intensidad": e.intensidad, "tema": e.tema,
            "estrategia": escritos.estrategia(e, copias),
            "preguntas": escritos.preguntas(
                e, falta_seccion, falta_institucion),
            "que_adjuntar": escritos.que_adjuntar(e),
            "deber_ser": aprendizaje.aprendizaje_para(e),
            "por_que_estas_leyes": leyes}
        if malo:
            salida["antes_de_enviar"] = escritos.aviso_no_asi(
                malo, e.por_corregir)
        if leyes:
            salida["aviso_leyes"] = escritos.AVISO_LEYES
        salida.update(publicos.lo_que_ya_publico(e))
        aviso = escritos.aviso_redaccion(e, malo)
        if aviso:
            salida["para_el_asistente"] = aviso
        if deducido:
            salida["tema_deducido"] = True
        return salida

    def crear_borrador(self, tipo, descripcion, responsable_id=None,
                       nombre_solicitante=None, ubicacion=None,
                       peligro=None, tema=None, estado=None, municipio=None,
                       seccion=None, intensidad="cordial",
                       quiere_denunciar=None, **contado):
        _opcion(tipo, "tipo", TIPOS_CASO)
        _opcion(intensidad, "intensidad", INTENSIDADES)
        descripcion = _texto(descripcion, "descripcion", obligatorio=True)
        if contado.get("delicado") is True and quiere_denunciar is not True:
            pausa, limpio, emergencia = self._antes_de_contarlo(
                quiere_denunciar, peligro, descripcion=descripcion,
                ubicacion=ubicacion, **contado)
            if pausa:
                return pausa
            salida = self.crear_borrador(
                tipo, responsable_id=responsable_id,
                nombre_solicitante=nombre_solicitante, tema=tema,
                estado=estado, municipio=municipio, seccion=seccion,
                intensidad=intensidad, **limpio)
            return {**salida, "emergencia": emergencia,
                    "avisos": [_SOLO_TRAMITE, *salida["avisos"]]}
        nombre = _texto(nombre_solicitante, "nombre_solicitante")
        estado, municipio = _texto(estado, "estado"), _texto(
            municipio, "municipio")
        partes = _leer_contado({**contado, "ubicacion": ubicacion})
        relato = f"{descripcion}. {partes['hechos'] or ''}"
        emergencia = detectar_emergencia(relato, peligro)
        tema, indicado, aparte = self._apartar_del_servicio(
            tipo, tema, self._resolver_o_error(
                responsable_id, estado, municipio), emergencia)
        indicado, falta, opciones, propuesta = self._a_quien(
            tipo, tema, relato, estado, municipio, indicado)
        propuesta = aparte + propuesta
        responsable, avisos = self._quien_responde(tipo, indicado)
        avisos = propuesta + avisos
        rid = responsable and responsable["id"]
        recibe = self._quien_recibe(tipo, responsable)
        avisos = (avisos + aviso_correo(tipo, recibe)
                  + self._avisos_informacion(tipo, rid)
                  + avisos_privacidad(
                      descripcion, *(partes[c] for c in _PARTES))
                  + _habla_de_carretera(responsable, relato))
        if tema and not canon_tema(tema):
            avisos.append(f"No reconozco el tema «{tema}».")
        if rid in _GENERICOS:
            avisos.append("Falta decir de qué municipio es el ayuntamiento.")
        if _pide_gestion(tipo, rid):
            avisos.append(escritos.AVISO_GESTIONA + (
                "" if tipo in IDEAS else escritos.AVISO_REPORTA_PRIMERO))
        e, destinatarios, acompana = self._componer(
            tipo, descripcion, responsable, tema=tema, estado=estado,
            municipio=municipio, seccion=_texto(seccion, "seccion"),
            nombre=nombre, intensidad=intensidad, emergencia=emergencia,
            falta_institucion=falta, **partes)
        avisos = acompana.pop("avisos_de_cuidado") + avisos
        if e.directorio:
            avisos.append(escritos.AVISO_BUSCA_ANTES)
        extra = {"opciones_de_institucion": opciones} if opciones else {}
        if not (e.informacion or e.recurso or e.riesgo or emergencia
                or rid is None):
            por_pedir = self._datos_por_pedir(rid, tema=e.tema)
            if por_pedir:
                extra["datos_por_pedir"] = por_pedir
        return {
            "emergencia": emergencia,
            **({"antes_de_enviar": acompana.pop("antes_de_enviar")}
               if "antes_de_enviar" in acompana else {}),
            "tipo": tipo, "institucion": e.institucion,
            "texto": escritos.redactar(e),
            "texto_corto": escritos.texto_corto(e),
            "destinatarios": destinatarios, **acompana, **extra,
            "contacto_institucional": (recibe or {}).get("contacto"),
            "avisos": avisos,
            "requiere_confirmacion_humana": True,
            "instrucciones": [
                "Lee el texto a la persona con palabras sencillas, completa "
                "lo que está entre [corchetes] y pide su visto bueno.",
                "Deja solo hechos que la persona contó, sin insultos ni "
                "amenazas.",
                "Pon colonia y municipio; el domicilio exacto solo si el "
                "trámite lo exige.",
                "Pide folio y guarda el comprobante. En papel, agrega la "
                "fecha."],
            "nota": "Es un borrador para que lo revises. Este servidor no "
                    "envía mensajes a autoridades. No es asesoría legal.",
        }

    @staticmethod
    def _antes_de_contarlo(quiere_denunciar, peligro, **contado):
        """(pausa, campos sin lo delicado, emergencia).

        Lo delicado no se escribe hasta que la persona lo decide. Si solo
        quiere el trámite, lo que contó de más no pasa a la carta ni a la
        base.
        """
        emergencia = detectar_emergencia(
            f"{contado['descripcion']}. {contado.get('hechos') or ''}",
            peligro)
        copiable = ". ".join(
            t for c, t in contado.items()
            if c != "descripcion" and isinstance(t, str))
        if quiere_denunciar is False and contado.get("hechos") and not (
                senales.hay_delito(copiable)
                or senales.conviene_confirmar(copiable)
                or senales.delata_a_quien_conto(copiable)
                or _peligros(detectar_emergencia(copiable))
                & _PELIGROS_PERSONALES):
            return None, {**contado, "descripcion": contado["hechos"],
                          "delicado": False,
                          "copias": contado.get("copias") or False}, emergencia
        return {
            "emergencia": emergencia, "texto": None,
            "antes_de_redactar": _ANTES_DE_CONTARLO
            if quiere_denunciar is None else _AUN_DELICADO,
            "pregunta": "¿Quieres que la carta cuente eso, o solo que pida "
                        "lo que necesitas? Quien lo hizo podría deducir quién "
                        "habló.",
            "opciones": list(_OPCIONES_DELICADO),
            "si_no_es_delicado": "Si te equivocaste y es una falla o un "
                                 "trámite común, repite con delicado=false.",
        }, None, emergencia

    # ---------- casos ----------
    def crear_caso(self, tipo, titulo, descripcion, tema=None,
                   responsable_id=None, estado=None, municipio=None,
                   seccion=None, idempotency_key=None, peligro=None,
                   quiere_denunciar=None, **contado):
        """Guarda el caso y devuelve también su primer escrito."""
        _opcion(tipo, "tipo", TIPOS_CASO)
        if contado.get("delicado") is True and quiere_denunciar is not True:
            pausa, limpio, emergencia = self._antes_de_contarlo(
                quiere_denunciar, peligro, descripcion=_texto(
                    descripcion, "descripcion", obligatorio=True),
                titulo=_texto(titulo, "titulo", obligatorio=True), **contado)
            if pausa:
                return {**pausa, "guardado": False}
            salida = self.crear_caso(
                tipo, tema=tema, responsable_id=responsable_id,
                estado=estado, municipio=municipio, seccion=seccion,
                idempotency_key=idempotency_key, **limpio)
            return {**salida, "emergencia": emergencia,
                    "avisos": [_SOLO_TRAMITE, *salida["avisos"]]}
        datos = {
            "tipo": tipo,
            "titulo": _texto(titulo, "titulo", obligatorio=True),
            "descripcion": _texto(descripcion, "descripcion",
                                  obligatorio=True),
            "tema": _texto(tema, "tema"),
            "responsable_id": _texto(responsable_id, "responsable_id"),
            "estado": _texto(estado, "estado"),
            "municipio": _texto(municipio, "municipio"),
            "seccion": _texto(seccion, "seccion"),
        }
        nuevos = _leer_contado(contado)
        datos.update(nuevos)
        emergencia = detectar_emergencia(_relato(datos), peligro)
        datos["tema"], indicado, aparte = self._apartar_del_servicio(
            tipo, datos["tema"], self._resolver_o_error(
                datos["responsable_id"], datos["estado"],
                datos["municipio"]), emergencia)
        if aparte:
            datos["responsable_id"] = indicado and indicado["id"]

        # La huella usa el texto como llegó, igual que la versión anterior.
        # Lo nuevo entra solo si viene, para que coincidan los reintentos.
        payload = dict(tipo=tipo, titulo=titulo, descripcion=descripcion,
                       tema=tema, responsable_id=responsable_id,
                       estado=estado, municipio=municipio, seccion=seccion,
                       **{k: v for k, v in nuevos.items() if v is not None})
        # Todo escrito posterior del caso debe recordar este peligro.
        peligro = _lista_de_peligros(peligro)
        datos["peligro"] = json.dumps(peligro) if peligro else None
        if peligro:
            payload["peligro"] = peligro

        def _crear():
            responsable, _ = self._quien_responde(
                tipo, self._a_quien_va(datos)[0])
            fila = {**datos, "id": "caso-" + uuid.uuid4().hex[:12],
                    "creado_en": _ahora()}
            if responsable:
                fila.update(responsable_id=responsable["id"],
                            nivel=responsable["nivel"],
                            institucion=responsable["nombre"])
            columnas = ", ".join(fila)
            marcas = ", ".join("?" * len(fila))
            self.conn.execute(
                f"INSERT INTO casos ({columnas}) VALUES ({marcas})",
                tuple(fila.values()))
            self._evento(fila["id"], "caso_creado", {"tipo": tipo})
            return {"caso_id": fila["id"]}

        refs, repetido = self._escribir_una_vez(
            "crear_caso", idempotency_key, payload, _crear)
        caso = self._caso_tras_escribir(refs, repetido)
        responsable, falta, opciones, avisos = self._a_quien_va(datos)
        avisos = avisos + self._quien_responde(tipo, responsable)[1]
        avisos = aparte + avisos
        e, destinatarios, acompana = self._escrito_del_caso(
            caso, emergencia=emergencia)
        caso["avisos"] = (acompana.pop("avisos_de_cuidado") + avisos
                          + self._avisos_caso(caso))
        if not caso["responsable_id"]:
            caso["avisos"].append(_aviso_sin_institucion(falta))
        if opciones:
            caso["opciones_de_institucion"] = opciones
        return {"emergencia": emergencia, **caso,
                "escrito": {"texto": escritos.redactar(e),
                            "texto_corto": escritos.texto_corto(e),
                            **acompana},
                "destinatarios": destinatarios}

    def _a_quien_va(self, caso):
        """Lo mismo que _a_quien, con los datos de un caso."""
        return self._a_quien(
            caso["tipo"], caso["tema"], _relato(caso), caso["estado"],
            caso["municipio"], self._resolver_o_error(
                caso["responsable_id"], caso["estado"], caso["municipio"])
            if caso["responsable_id"] else None)

    def _escrito_del_caso(self, caso, **opciones):
        """El escrito de un caso guardado, con sus propios datos."""
        partes = {campo: caso[campo] for campo in (*_PARTES, *_DECIDE)}
        for campo in _DECIDE:  # sqlite guarda 0 y 1
            if partes[campo] is not None:
                partes[campo] = bool(partes[campo])
        responsable = self._ficha_de(caso)
        if not responsable:
            # Casos guardados antes de que se propusiera la institución.
            propuesta, falta, _, _ = self._a_quien_va(caso)
            responsable, _ = self._quien_responde(caso["tipo"], propuesta)
            partes["falta_institucion"] = falta
        return self._componer(
            caso["tipo"], caso["descripcion"], responsable,
            titulo=caso["titulo"], tema=caso["tema"], estado=caso["estado"],
            municipio=caso["municipio"], seccion=caso["seccion"],
            **{**partes, **opciones})

    def _avisos_informacion(self, tipo, responsable_id):
        """Lo que conviene saber antes de pedir información a esa oficina."""
        cambio = tipo == "informacion" and publicos.aviso_del_estado(
            self.resolver_responsable(responsable_id))
        return (_aviso_sujeto_obligado(tipo, responsable_id)
                + ([cambio] if cambio else []))

    def _avisos_caso(self, caso):
        avisos = avisos_privacidad(caso["titulo"], caso["descripcion"],
                                   *(caso[campo] for campo in _PARTES))
        avisos += self._avisos_informacion(
            caso["tipo"], caso["responsable_id"])
        clave = canon_estado(caso["estado"])
        if caso["estado"] and not clave:
            avisos.append(f"No reconozco el estado «{caso['estado']}».")
        if caso["municipio"] and not self._municipio_exacto(
                caso["municipio"], caso["estado"]):
            avisos.append("No pude identificar el municipio con ese nombre y "
                          "estado; en la cuenta saldrá sin identificar.")
        if caso["responsable_id"] in _GENERICOS and not caso["municipio"]:
            avisos.append("Falta el municipio y el estado para saber de qué "
                          "ayuntamiento se trata.")
        if caso["tema"] and not canon_tema(caso["tema"]):
            avisos.append("El tema no está en el catálogo; en la cuenta "
                          "saldrá como «otro».")
        institucion = self._institucion_de(caso)
        if clave and institucion["clave"] not in (None, clave):
            avisos.append(
                f"La institución es de {ESTADOS[institucion['clave']]} y el "
                f"problema está en {ESTADOS[clave]}. Confirma que sea "
                "correcto.")
        return avisos

    def _caso_tras_escribir(self, refs, repetido):
        caso = self.consultar_caso(refs["caso_id"])
        if refs.get("avisos"):
            caso["avisos"] = refs["avisos"]
        if repetido:
            caso["idempotente_repetido"] = True
        return caso

    def _evento(self, caso_id, tipo, detalle):
        self.conn.execute(
            "INSERT INTO eventos (caso_id,tipo,detalle,creado_en) "
            "VALUES (?,?,?,?)",
            (caso_id, tipo, json.dumps(detalle, ensure_ascii=False), _ahora()))

    def _fila_caso(self, caso_id):
        caso_id = _texto(caso_id, "caso_id", obligatorio=True)
        fila = self.conn.execute(
            "SELECT * FROM casos WHERE id=?", (caso_id,)).fetchone()
        if not fila:
            raise ErrorDominio(f"caso no encontrado: {caso_id}. Usa "
                               "listar_casos para ver los que tienes.")
        return fila

    def _fila_enviada(self, caso_id, accion):
        fila = self._fila_caso(caso_id)
        if not fila["enviado_en"]:
            raise ErrorDominio(
                f"El caso sigue en borrador: antes de {accion}, registra el "
                "envío que hizo la persona.")
        return fila

    def _respuestas(self, caso_id=None, vigentes=False):
        condiciones, params = ["1"], []
        if caso_id:
            condiciones.append("caso_id=?")
            params.append(caso_id)
        if vigentes:
            condiciones.append("anulada=0")
        filas = [dict(r) for r in self.conn.execute(
            "SELECT * FROM respuestas WHERE " + " AND ".join(condiciones)
            + " ORDER BY rowid", params)]
        return sorted(filas, key=lambda r: _a_fecha(r["recibida_en"]))

    def _recalcular_caso(self, caso_id):
        """Deriva el estado del caso de sus respuestas y del resultado."""
        fila = self._fila_caso(caso_id)
        validas = [r for r in self._respuestas(caso_id, vigentes=True)
                   if r["valida"]]
        if fila["resultado"] == "resuelto":
            estado = "resuelto"
        else:
            estado = "respondido" if validas else "enviado"
        self.conn.execute(
            "UPDATE casos SET estado_caso=?, primera_respuesta_valida_en=? "
            "WHERE id=?",
            (estado, validas[0]["recibida_en"] if validas else None, caso_id))

    # ---------- envío y folio ----------
    def registrar_envio(self, caso_id, canal, folio=None,
                        confirmacion_humana=False, fecha_envio=None,
                        texto_enviado=None, corregir=False,
                        idempotency_key=None, con_copia=None):
        """Con corregir=True reemplaza lo que se guardó mal."""
        _exigir_confirmacion(confirmacion_humana,
                             "registrar que ya envió el escrito")
        folio = _texto(folio, "folio")
        fecha = _fecha(fecha_envio, "fecha_envio")
        texto = _texto(texto_enviado, "texto_enviado")
        con_copia = _texto(con_copia, "con_copia")
        payload = dict(caso_id=caso_id, canal=canal, folio=folio)
        canal = _texto(canal, "canal", obligatorio=True)
        # Solo si vienen: así coincide la huella de reintentos anteriores.
        if fecha:
            payload["fecha_envio"] = fecha.isoformat()
        if texto:
            payload["texto_enviado"] = texto
        if con_copia:
            payload["con_copia"] = con_copia
        if corregir is True:
            payload["corregir"] = True

        def _registrar():
            fila = self._fila_caso(caso_id)
            if fila["estado_caso"] != "borrador":
                agrega_copias = con_copia and not fila["con_copia"]
                if corregir is True or agrega_copias or (
                        fecha and fila["fecha_envio_supuesta"]):
                    avisos = self._corregir_envio(
                        fila, fecha, corregir is True,
                        {"folio": folio, "canal_envio": canal,
                         "texto_enviado": texto, "con_copia": con_copia})
                    return {"caso_id": fila["id"], "avisos": avisos}
                raise ErrorDominio(
                    f"El caso ya está en estado '{fila['estado_caso']}'; no "
                    "se puede registrar otro envío. Para añadir el folio usa "
                    "registrar_folio. Si un dato quedó mal, repite con "
                    "corregir=true.")
            self.conn.execute(
                "UPDATE casos SET estado_caso='enviado', enviado_en=?, "
                "fecha_envio_supuesta=?, folio=?, canal_envio=?, "
                "texto_enviado=?, con_copia=? WHERE id=?",
                (_a_guardada(fecha or _hoy()), 0 if fecha else 1, folio,
                 canal, texto, con_copia, fila["id"]))
            detalle = {"canal": canal, "folio": folio,
                       "confirmacion_humana": True}
            if con_copia:
                detalle["con_copia"] = con_copia
            if texto:
                detalle["sha256_texto_enviado"] = _huella(texto)
            self._evento(fila["id"], "envio_registrado", detalle)
            return {"caso_id": fila["id"]}

        refs, repetido = self._escribir_una_vez(
            "registrar_envio", idempotency_key, payload, _registrar)
        caso = self._caso_tras_escribir(refs, repetido)
        if caso["fecha_envio_supuesta"]:
            caso["avisos"] = [*caso.get("avisos", []), _AVISO_FECHA_SUPUESTA]
        return caso

    def _corregir_envio(self, fila, fecha, reemplazar, datos):
        """Llena lo que faltaba y, si se pide, reemplaza lo que estaba mal.

        Lo anterior queda en el historial. Devuelve avisos de lo que no se
        guardó.
        """
        cambios, avisos = {}, []
        if fecha:
            self._validar_fecha_corregida(fila["id"], fecha)
            cambios = {"enviado_en": _a_guardada(fecha),
                       "fecha_envio_supuesta": 0}
        for campo, valor in datos.items():
            if not valor or valor == fila[campo]:
                continue
            if reemplazar or not fila[campo]:
                cambios[campo] = valor
            else:
                nombre = {"con_copia": "registro de copias"}.get(
                    campo, campo.split("_")[0])
                avisos.append(f"El caso ya tenía otro {nombre} y se conserva. "
                              "Si está mal, repite con corregir=true.")
        if cambios:
            columnas = ", ".join(f"{campo}=?" for campo in cambios)
            self.conn.execute(f"UPDATE casos SET {columnas} WHERE id=?",
                              (*cambios.values(), fila["id"]))
            ahora = dict(cambios)
            if "texto_enviado" in ahora:  # su única copia está en el caso
                ahora["texto_enviado"] = "sha256:" + _huella(
                    ahora["texto_enviado"])
            self._evento(fila["id"], "envio_corregido",
                         {"antes": {c: fila[c] for c in cambios},
                          "ahora": ahora})
        return avisos

    def _validar_fecha_corregida(self, caso_id, fecha):
        posteriores = [_a_fecha(r["recibida_en"]) for r in
                       self._respuestas(caso_id, vigentes=True)]
        posteriores += [date.fromisoformat(r["fecha"]) for r in
                        self._resultados_confirmados(caso_id).values()]
        if posteriores and fecha > min(posteriores):
            raise ErrorDominio("La fecha de envío no puede ser posterior a la "
                               "primera respuesta ni al resultado que están "
                               "registrados.")

    def registrar_folio(self, caso_id, folio, confirmacion_humana=False,
                        corregir=False):
        _exigir_confirmacion(confirmacion_humana, "guardar el folio")
        folio = _texto(folio, "folio", obligatorio=True)
        aviso = None
        with self._transaccion():
            fila = self._fila_enviada(caso_id, "guardar el folio")
            anterior = fila["folio"]
            if not anterior or (corregir is True and anterior != folio):
                self.conn.execute("UPDATE casos SET folio=? WHERE id=?",
                                  (folio, fila["id"]))
                self._evento(fila["id"], "folio_registrado", {
                    "folio": folio,
                    **({"folio_anterior": anterior} if anterior else {})})
            elif anterior != folio:
                self._evento(fila["id"], "folio_adicional", {"folio": folio})
                aviso = ("El caso ya tenía otro folio y se conserva; el nuevo "
                         "quedó anotado en el historial. Si el guardado está "
                         "mal, repite con corregir=true.")
        caso = self.consultar_caso(caso_id)
        if aviso:
            caso["avisos"] = [aviso]
        return caso

    # ---------- respuestas ----------
    def registrar_respuesta(self, caso_id, tipo_respuesta, resumen=None,
                            fecha_respuesta=None, institucion_destino=None,
                            contacto_destino=None, plazo_informado_dias=None,
                            plazo_en_dias_habiles=None, idempotency_key=None):
        _opcion(tipo_respuesta, "tipo_respuesta", TIPOS_RESPUESTA)
        cuenta = TIPOS_RESPUESTA[tipo_respuesta]
        fecha = _fecha(fecha_respuesta, "fecha_respuesta")
        opcionales = {
            "fecha_respuesta": fecha and fecha.isoformat(),
            "institucion_destino": _texto(institucion_destino,
                                          "institucion_destino"),
            "contacto_destino": _texto(contacto_destino, "contacto_destino"),
            "plazo_informado_dias": plazo_informado_dias,
            "plazo_en_dias_habiles": plazo_en_dias_habiles,
        }
        if plazo_informado_dias is not None:
            _entero(plazo_informado_dias, "plazo_informado_dias", 1, 3650)
        if not isinstance(plazo_en_dias_habiles, (bool, type(None))):
            raise ErrorDominio("plazo_en_dias_habiles debe ser true o false.")
        if plazo_en_dias_habiles is not None and plazo_informado_dias is None:
            raise ErrorDominio("Falta plazo_informado_dias: cuántos días dijo "
                               "la autoridad.")
        if tipo_respuesta == "canalizacion":
            cuenta = bool(opcionales["institucion_destino"])
        payload = dict(caso_id=caso_id, tipo_respuesta=tipo_respuesta,
                       resumen=resumen)
        payload.update({k: v for k, v in opcionales.items() if v is not None})
        # Lo que cuenta como respuesta debe decir qué contestaron.
        resumen = _texto(resumen, "resumen",
                         obligatorio=TIPOS_RESPUESTA[tipo_respuesta])

        def _registrar():
            fila = self._fila_enviada(caso_id, "registrar una respuesta")
            recibida = fecha or _hoy()
            enviado = _a_fecha(fila["enviado_en"])
            if recibida < enviado:
                raise ErrorDominio(
                    "La respuesta no puede ser anterior al envío "
                    f"({enviado.isoformat()})."
                    + (" Esa fecha de envío es supuesta: corrígela con "
                       "registrar_envio y fecha_envio."
                       if fila["fecha_envio_supuesta"] else ""))
            respuesta_id = "resp-" + uuid.uuid4().hex[:12]
            self.conn.execute(
                "INSERT INTO respuestas (id, caso_id, tipo_respuesta, valida, "
                "resumen, recibida_en, fecha_supuesta, institucion_destino, "
                "contacto_destino, plazo_informado_dias, "
                "plazo_en_dias_habiles) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (respuesta_id, fila["id"], tipo_respuesta, int(cuenta),
                 resumen, _a_guardada(recibida), 0 if fecha else 1,
                 opcionales["institucion_destino"],
                 opcionales["contacto_destino"], plazo_informado_dias,
                 plazo_en_dias_habiles))
            self._recalcular_caso(fila["id"])
            self._evento(fila["id"], "respuesta_registrada",
                         {"respuesta_id": respuesta_id,
                          "tipo_respuesta": tipo_respuesta,
                          "cuenta_como_respuesta_valida": cuenta})
            return {"caso_id": fila["id"], "respuesta_id": respuesta_id}

        refs, repetido = self._escribir_una_vez(
            "registrar_respuesta", idempotency_key, payload, _registrar)
        return self._salida_respuesta(refs, repetido)

    def _salida_respuesta(self, refs, repetido):
        caso = self.consultar_caso(refs["caso_id"])
        respuesta = next(r for r in caso["respuestas"]
                         if r["id"] == refs["respuesta_id"])
        tipo = respuesta["tipo_respuesta"]
        salida = {"respuesta_id": respuesta["id"], "caso_id": caso["id"],
                  "tipo_respuesta": tipo,
                  "cuenta_como_respuesta_valida":
                      respuesta["cuenta_como_respuesta_valida"],
                  "avisos": self._avisos_respuesta(caso, respuesta)}
        if tipo == "negativa_fundada":
            salida["fundamento_informado"] = bool(re.search(
                r"\b(art|articulos?|ley|leyes|reglamento|codigo|norma|"
                r"lineamientos?|acuerdo|fraccion)\b",
                norm(respuesta["resumen"])))
            if not salida["fundamento_informado"]:
                salida["avisos"].append(
                    "El resumen no dice en qué ley o artículo se basó la "
                    "negativa. Puedes pedir ese fundamento por escrito.")
        if repetido:
            salida["idempotente_repetido"] = True
        return {**salida, "caso": caso}

    def _avisos_plazo(self, caso, respuesta):
        dias = respuesta["plazo_informado_dias"]
        if not dias:
            return []
        avisos = []
        if not respuesta["cuenta_como_respuesta_valida"]:
            vence = self._vence_ley(caso)
            if vence and _a_fecha(respuesta["recibida_en"]) > vence:
                return ["El aviso llegó cuando el plazo de ley ya había "
                        "vencido. Queda en el historial, pero no cambia la "
                        "fecha del recurso de revisión."]
            if duda := caso["seguimiento"].get("duda_plazo"):
                avisos.append(duda)
        if respuesta["plazo_en_dias_habiles"] is None:
            avisos.append(
                f"Falta saber si los {dias} días son hábiles o naturales; "
                "mientras, se toma la fecha más temprana. Cuando lo sepas, "
                "anula este registro y captúralo de nuevo con "
                "plazo_en_dias_habiles.")
        return avisos

    def _avisos_respuesta(self, caso, respuesta):
        avisos = self._avisos_plazo(caso, respuesta)
        if (respuesta["tipo_respuesta"] == "canalizacion"
                and not respuesta["cuenta_como_respuesta_valida"]):
            avisos.append(
                "No cuenta como respuesta porque no dice a qué institución "
                "acudir. Pide ese dato; si lo tienes, anula este registro y "
                "captúralo de nuevo con institucion_destino.")
        if respuesta["tipo_respuesta"] == "acuse_con_folio" \
                and not caso["folio"]:
            avisos.append("Guarda el folio del acuse con registrar_folio.")
        iguales = [r for r in caso["respuestas"] if not r["anulada"]
                   and all(r[k] == respuesta[k] for k in
                           ("tipo_respuesta", "resumen", "recibida_en"))]
        if len(iguales) > 1:
            avisos.append("Hay otra respuesta idéntica en este caso. Si es "
                          "un duplicado, anula una con anular_respuesta.")
        return avisos

    def anular_respuesta(self, caso_id, respuesta_id, motivo,
                         confirmacion_humana=False):
        _exigir_confirmacion(confirmacion_humana, "anular la respuesta")
        respuesta_id = _texto(respuesta_id, "respuesta_id", obligatorio=True)
        motivo = _texto(motivo, "motivo", obligatorio=True)
        with self._transaccion():
            fila = self._fila_caso(caso_id)
            cambio = self.conn.execute(
                "UPDATE respuestas SET anulada=1, motivo_anulacion=? "
                "WHERE id=? AND caso_id=? AND anulada=0",
                (motivo, respuesta_id, fila["id"]))
            if not cambio.rowcount:
                raise ErrorDominio("Ese caso no tiene una respuesta vigente "
                                   f"con id {respuesta_id}.")
            self._recalcular_caso(fila["id"])
            self._evento(fila["id"], "respuesta_anulada",
                         {"respuesta_id": respuesta_id, "motivo": motivo})
        return self.consultar_caso(caso_id)

    def confirmar_resultado(self, caso_id, resultado,
                            confirmacion_humana=False, fecha=None):
        """Única vía para dar un caso por resuelto; también para reabrirlo."""
        _opcion(resultado, "resultado", RESULTADOS)
        _exigir_confirmacion(confirmacion_humana, "registrar el resultado")
        dia = _fecha(fecha, "fecha")
        with self._transaccion():
            fila = self._fila_enviada(caso_id, "confirmar el resultado")
            supuesta = dia is None
            dia = dia or _hoy()
            if dia < _a_fecha(fila["enviado_en"]):
                raise ErrorDominio(
                    "La fecha del resultado no puede ser anterior al envío.")
            self.conn.execute(
                "UPDATE casos SET resultado=?, resuelto_en=? WHERE id=?",
                (resultado,
                 _a_guardada(dia) if resultado == "resuelto" else None,
                 fila["id"]))
            self._recalcular_caso(fila["id"])
            self._evento(fila["id"], "resultado_confirmado",
                         {"resultado": resultado, "fecha": dia.isoformat(),
                          "fecha_supuesta": supuesta,
                          "confirmacion_humana": True})
        return self.consultar_caso(caso_id)

    # ---------- consulta ----------
    def consultar_caso(self, caso_id):
        fila = dict(self._fila_caso(caso_id))
        caso_id = fila["id"]
        eventos = [dict(e) for e in self.conn.execute(
            "SELECT tipo, detalle, creado_en FROM eventos "
            "WHERE caso_id=? ORDER BY id", (caso_id,))]
        for e in eventos:
            e["detalle"] = json.loads(e["detalle"])
        respuestas = self._respuestas(caso_id)
        seguimiento = self._seguimiento(fila, respuestas)
        for r in respuestas:
            del r["caso_id"]
            r["cuenta_como_respuesta_valida"] = bool(r.pop("valida"))
            r["fecha_supuesta"] = bool(r["fecha_supuesta"])
            r["anulada"] = bool(r["anulada"])
            if r["plazo_en_dias_habiles"] is not None:
                r["plazo_en_dias_habiles"] = bool(r["plazo_en_dias_habiles"])
        calificaciones = [dict(c) for c in self.conn.execute(
            "SELECT aspecto, puntaje, comentario, creado_en "
            "FROM calificaciones WHERE caso_id=? ORDER BY aspecto",
            (caso_id,))]
        fila["fecha_envio_supuesta"] = bool(fila["fecha_envio_supuesta"])
        for campo in _DECIDE:
            if fila[campo] is not None:
                fila[campo] = bool(fila[campo])
        return {**fila, "seguimiento": seguimiento, "eventos": eventos,
                "respuestas": respuestas, "calificaciones": calificaciones}

    def _seguimiento(self, fila, respuestas):
        if not fila["enviado_en"]:
            return {"siguiente_paso": "Revisa el escrito, envíalo tú por el "
                    "canal oficial y registra el envío con su fecha y folio."}
        hoy = _hoy()
        vigentes = [r for r in respuestas if not r["anulada"]]
        vence_ley = self._vence_ley(fila)
        plazo = _calcular_plazo(fila, vigentes, vence_ley)
        limite = plazo["limite"]
        # Se compara el día en que atendieron; si no lo han hecho, hoy.
        atendido = _a_fecha(fila["primera_respuesta_valida_en"]
                            or fila["resuelto_en"])
        supera = (atendido or hoy) > plazo["tope"] if limite else None
        recursos = _recursos(vigentes, vence_ley, hoy)
        con_prorroga = _recurso_con_prorroga(vigentes, vence_ley, plazo, hoy)
        if recursos:
            paso_recurso = _paso_recurso(recursos, con_prorroga, hoy)
        else:
            paso_recurso = (_RECURSO_SIN_PLAZO if not vence_ley
                            and fila["tipo"] == "informacion" else None)
        salida = {
            "dias_transcurridos": (hoy - _a_fecha(fila["enviado_en"])).days,
            "fecha_limite_estimada": limite.isoformat() if limite else None,
            "tipo_plazo": plazo["tipo_plazo"],
            "fuente_plazo": plazo["fuente"],
            "supera_plazo": supera,
            "siguiente_paso": _siguiente_paso(
                fila, vigentes, plazo, supera, paso_recurso,
                self._respuesta_por_revisar(fila, vigentes)),
        }
        if plazo["duda"]:
            salida["fecha_limite_mas_tardia"] = plazo["tope"].isoformat()
            salida["duda_plazo"] = plazo["duda"]
        compromisos = [
            _sumar_dias(_a_fecha(r["recibida_en"]), r["plazo_informado_dias"],
                        r["plazo_en_dias_habiles"])
            for r in vigentes if r["valida"] and r["plazo_informado_dias"]]
        if compromisos and fila["estado_caso"] != "resuelto":
            salida["fecha_compromiso_autoridad"] = compromisos[-1].isoformat()
        if recursos:
            desde, dia = _recurso_vigente(recursos, hoy)
            salida["limite_recurso"] = {
                "fecha_estimada": dia.isoformat(), "contada_desde": desde,
                "todas_las_fechas": [
                    {"contada_desde": d, "fecha_estimada": f.isoformat()}
                    for d, f in recursos],
                "nota": "Recurso de revisión: 15 días hábiles desde que se "
                        "notificó la respuesta o venció el plazo (art. 144 de "
                        "la Ley General de Transparencia). En la duda se toma "
                        "la fecha más temprana que siga abierta. Confírmala "
                        "con la Unidad de Transparencia; no esperes al último "
                        "día."}
            if con_prorroga:
                salida["limite_recurso"]["si_la_prorroga_es_valida"] = (
                    con_prorroga.isoformat())
        return salida

    def _resultados_confirmados(self, caso_id=None):
        """caso_id -> último resultado que dio la persona, con su evento."""
        return {e["caso_id"]: {**json.loads(e["detalle"]), "evento": e["id"]}
                for e in self.conn.execute(
                    "SELECT id, caso_id, detalle FROM eventos "
                    "WHERE tipo='resultado_confirmado' "
                    "AND (? IS NULL OR caso_id=?) ORDER BY id",
                    (caso_id, caso_id))}

    def _respuesta_por_revisar(self, fila, vigentes):
        """Si la última respuesta es más nueva que el resultado que dio la
        persona, o si todavía no da ninguno."""
        confirmado = self._resultados_confirmados(fila["id"]).get(fila["id"])
        validas = [r for r in vigentes if r["valida"]]
        if not confirmado or not validas:
            return True
        registro = self.conn.execute(
            "SELECT MAX(id) FROM eventos WHERE caso_id=? AND "
            "tipo='respuesta_registrada' AND detalle LIKE ?",
            (fila["id"], f'%"{validas[-1]["id"]}"%')).fetchone()[0] or 0
        # El mismo día decide el orden en que se registraron.
        return (_a_fecha(validas[-1]["recibida_en"]), registro) > (
            date.fromisoformat(confirmado["fecha"]), confirmado["evento"])

    def listar_casos(self, estado_caso=None, limite=20, exportar=False):
        if estado_caso is not None:
            _opcion(estado_caso, "estado_caso", ESTADOS_CASO)
        _entero(limite, "limite", 1, 200)
        filas = self.conn.execute(
            "SELECT * FROM casos WHERE ? IS NULL OR estado_caso=? "
            "ORDER BY creado_en DESC, rowid DESC",
            (estado_caso, estado_caso)).fetchall()
        if exportar is True:
            return {"total": len(filas), "exportado_en": _ahora(),
                    "aviso": "Incluye todos tus casos completos, con lo que "
                             "escribiste. Guárdalo en un lugar privado.",
                    "casos": [self.consultar_caso(f["id"]) for f in filas]}
        casos = []
        for fila in filas[:limite]:
            seguimiento = self._seguimiento(fila, self._respuestas(fila["id"]))
            ficha = self._ficha_de(fila)
            casos.append({
                **{k: fila[k] for k in ("id", "titulo", "tipo", "estado_caso",
                                        "folio", "creado_en", "enviado_en")},
                "institucion":
                    ficha and self._destinatario(fila["tipo"], ficha),
                "fecha_limite_estimada":
                    seguimiento.get("fecha_limite_estimada"),
                "supera_plazo": seguimiento.get("supera_plazo")})
        return {"total": len(filas), "mostrados": len(casos), "casos": casos}

    def preparar_seguimiento(self, caso_id, intensidad=None, copias=None,
                             que_falta=None, nombre_solicitante=None,
                             peligro=None, delicado=None):
        """Redacta el escrito que sigue con los datos del caso. No envía nada.

        Sin intensidad, la eligen los hechos del caso. Si la mandaron a otra
        oficina, es el primer escrito para esa.
        """
        fila = self._fila_enviada(caso_id, "preparar un seguimiento")
        if fila["estado_caso"] == "resuelto":
            raise ErrorDominio(
                "El caso está resuelto. Si el problema sigue, regístralo como "
                "no_resuelto con confirmar_resultado.")
        if intensidad is not None:
            _opcion(intensidad, "intensidad", INTENSIDADES)
        que_falta = _texto(que_falta, "que_falta")
        vigentes = self._respuestas(fila["id"], vigentes=True)
        seguimiento = self._seguimiento(fila, vigentes)
        ultima = next((r for r in reversed(vigentes) if r["valida"]), None)
        tipo_ultima = ultima and ultima["tipo_respuesta"]
        negaron = tipo_ultima == "negativa_fundada"
        canalizado = tipo_ultima == "canalizacion" and self._canalizado(
            fila, ultima)
        elegida, porque = self._elegir_intensidad(
            negaron, ultima, seguimiento, canalizado)
        if intensidad:
            porque = "Es el tono que eligió la persona."
        opciones = {campo: valor for campo, valor in (
            ("copias", _si_o_no(copias, "copias")),
            ("delicado", _si_o_no(delicado, "delicado"))) if valor is not None}
        emergencia = detectar_emergencia(
            f"{_relato(fila)}. {que_falta or ''}",
            _lista_de_peligros(fila["peligro"], peligro))
        e, destinatarios, acompana = self._escrito_del_caso(
            dict(fila), intensidad=intensidad or elegida,
            nombre=_texto(nombre_solicitante, "nombre_solicitante"),
            emergencia=emergencia, canalizado=canalizado or None,
            que_falta=que_falta, resumen=ultima and ultima["resumen"],
            **opciones)
        acompana.pop("para_el_asistente", None)
        acompana["preguntas"] = self._preguntas_del_seguimiento(
            e, fila, ultima, negaron, que_falta)
        if not e.informacion:
            acompana["que_adjuntar"].insert(0, escritos.ADJUNTA_COPIA)
        cuidado = acompana.pop("avisos_de_cuidado") + avisos_privacidad(
            _relato(fila), *(fila[c] for c in _PARTES), que_falta)
        if "id" not in destinatarios["para"] and not (
                e.recurso or canalizado):
            cuidado.append(_aviso_sin_institucion(e.falta_institucion))
        if negaron:
            cuidado.insert(0, escritos.AVISO_RECURSO)
        if canalizado:
            texto = escritos.redactar(e)
        else:
            enviado = _fecha_larga(_a_fecha(fila["enviado_en"]))
            texto = escritos.redactar_seguimiento(
                e, enviado, fila["folio"], fila["canal_envio"],
                self._situacion(e, vigentes, seguimiento, negaron), negaron)
            folio = f", folio {fila['folio']}" if fila["folio"] else ""
            destinatarios["asunto"] = ("Seguimiento a mi escrito del "
                                       f"{enviado}{folio}")
        antes = ({"antes_de_enviar": acompana.pop("antes_de_enviar")}
                 if "antes_de_enviar" in acompana else {})
        salida = {"emergencia": emergencia, **antes,
                  "caso_id": fila["id"], "texto": texto,
                  "destinatarios": destinatarios, **acompana,
                  "por_que_esta_intensidad": porque,
                  "seguimiento": seguimiento, "avisos": cuidado,
                  "requiere_confirmacion_humana": True,
                  "nota": "Es un borrador; este servidor no lo envía."}
        if e.informacion:
            del salida["por_que_esta_intensidad"], salida["intensidad"]
        if fila["con_copia"] and not canalizado:
            salida["copias_anteriores"] = {
                "registradas": fila["con_copia"],
                "nota": "Conserva a los mismos y suma solo a quien haga "
                        "falta."}
        if fila["fecha_envio_supuesta"]:
            salida["avisos"].append(_AVISO_FECHA_SUPUESTA)
        if "duda_plazo" in seguimiento:
            salida["avisos"].append(seguimiento["duda_plazo"])
        if ("limite_recurso" in seguimiento
                or _RECURSO_SIN_PLAZO in seguimiento["siguiente_paso"]):
            salida["datos_para_recurso_de_revision"] = list(
                escritos.DATOS_RECURSO)
        return salida

    @staticmethod
    def _preguntas_del_seguimiento(e, fila, ultima, negaron, que_falta):
        salida = escritos.preguntas_de_cuidado(e)
        if ultima and not que_falta and not e.canalizado:
            salida.append("¿Con qué no estás de acuerdo?" if negaron
                          else "¿Qué te falta que resuelvan?")
        if not fila["folio"]:
            salida.append("¿Te dieron algún folio?")
        return salida[:escritos.MAX_PREGUNTAS]

    def _canalizado(self, fila, respuesta):
        """A qué oficina la mandaron y cómo se cuenta en la carta."""
        ficha = self._ficha_de(fila)
        antes = ficha and self._destinatario(fila["tipo"], ficha)
        folio = f", folio {fila['folio']}" if fila["folio"] else ""
        frase = (f"El {_fecha_larga(_a_fecha(respuesta['recibida_en']))} me "
                 "indicaron que a ustedes les corresponde este asunto.")
        if antes:
            frase += f" Antes lo pedí por escrito ({antes}{folio})."
        return {"institucion": respuesta["institucion_destino"],
                "contacto": respuesta["contacto_destino"], "frase": frase}

    @staticmethod
    def _elegir_intensidad(negaron, ultima, seguimiento, canalizado=None):
        """(escalón, por qué), según lo que consta en el caso."""
        if canalizado:
            return "cordial", ("Es el primer escrito para la oficina a la que "
                               "te mandaron: empieza cordial.")
        if negaron:
            return "formal", ("Lo negaron: conviene pedir por escrito las "
                              "razones y el fundamento.")
        if ultima:
            return "recordatorio", ("Ya contestaron, pero falta algo: basta "
                                    "con recordarlo.")
        if not seguimiento["supera_plazo"]:
            return "cordial", ("Todavía no consta que haya pasado el tiempo "
                               "de respuesta: basta con preguntar cómo va.")
        # Un plazo informado ya venció aunque se cuente en días hábiles.
        if seguimiento["tipo_plazo"] == "informado":
            return "formal", ("Pasó el plazo que la propia autoridad te "
                              "informó.")
        if (seguimiento["tipo_plazo"] == "legal"
                and "duda_plazo" not in seguimiento):
            return "formal", "No han contestado y el plazo ya venció."
        return "recordatorio", (
            f"No han contestado en {seguimiento['dias_transcurridos']} días. "
            "Como no consta un plazo legal vencido, primero va un "
            "recordatorio amable.")

    @staticmethod
    def _situacion(e, vigentes, seguimiento, negaron=False):
        """Qué se ha recibido, con lo que ya se revisó que puede copiarse."""
        ultima = next((r for r in reversed(vigentes) if r["valida"]), None)
        if ultima:
            return escritos.lo_que_respondieron(
                e, _fecha_larga(_a_fecha(ultima["recibida_en"])), negaron)
        situacion = "A la fecha no tengo registro de una respuesta de fondo."
        if not seguimiento["supera_plazo"]:
            return situacion
        aviso = next((r for r in reversed(vigentes)
                      if r["plazo_informado_dias"]), None)
        if seguimiento["tipo_plazo"] == "informado" and aviso:
            dias = aviso["plazo_informado_dias"]
            habiles = " hábiles" if aviso["plazo_en_dias_habiles"] else ""
            unidad = f"día{habiles[:-2]}" if dias == 1 else f"días{habiles}"
            return (f"{situacion} El "
                    f"{_fecha_larga(_a_fecha(aviso['recibida_en']))} me "
                    f"informaron un plazo de {dias} {unidad}, que ya pasó.")
        # Con dudas no se afirma ante la autoridad que el plazo terminó.
        if (seguimiento["tipo_plazo"] == "legal"
                and "duda_plazo" not in seguimiento):
            limite = _fecha_larga(
                date.fromisoformat(seguimiento["fecha_limite_estimada"]))
            situacion += f"\nSegún mi cuenta, el plazo terminó el {limite}."
        return situacion

    # ---------- calificación y borrado ----------
    def calificar_caso(self, caso_id, aspecto, puntaje, comentario=None,
                       confirmacion_humana=False):
        _opcion(aspecto, "aspecto", ASPECTOS)
        _entero(puntaje, "puntaje", 1, 5)
        comentario = _texto(comentario, "comentario")
        fila = self._fila_enviada(caso_id, "calificar")
        calificacion = {"caso_id": fila["id"], "aspecto": aspecto,
                        "puntaje": puntaje, "comentario": comentario}
        alcance = "Se guarda solo en esta base; no se publica ni se promedia."
        if confirmacion_humana is not True:
            return {"guardada": False, "vista_previa": calificacion,
                    "nota": "Muéstrale esto a la persona. Si está de acuerdo, "
                            f"repite con confirmacion_humana=true. {alcance}"}
        with self._transaccion():
            self._fila_caso(fila["id"])  # pudo borrarse mientras tanto
            self.conn.execute(
                "INSERT INTO calificaciones VALUES (?,?,?,?,?) "
                "ON CONFLICT(caso_id, aspecto) DO UPDATE SET "
                "puntaje=excluded.puntaje, comentario=excluded.comentario, "
                "creado_en=excluded.creado_en",
                (*calificacion.values(), _ahora()))
        return {"guardada": True, "calificacion": calificacion,
                "nota": alcance}

    def eliminar_caso(self, caso_id, confirmacion_humana=False):
        _exigir_confirmacion(
            confirmacion_humana,
            "borrar el caso con su historial, sin posibilidad de recuperarlo")
        borrados = {}
        with self._transaccion():
            fila = self._fila_caso(caso_id)
            for tabla in ("respuestas", "eventos", "calificaciones",
                          "idempotencia"):
                borrados[tabla] = self.conn.execute(
                    f"DELETE FROM {tabla} WHERE caso_id=?",
                    (fila["id"],)).rowcount
            self.conn.execute("DELETE FROM casos WHERE id=?", (fila["id"],))
        try:
            # secure_delete no alcanza los restos que dejó la versión 0.5.0.
            self.conn.execute("VACUUM")
        except self.conn.OperationalError:
            pass  # otro proceso usa la base; el caso ya está borrado
        return {"eliminado": True, "caso_id": fila["id"],
                "registros_borrados": borrados,
                "nota": "Se borró de esta base. No se borra lo que enviaste a "
                        "la autoridad, esta conversación, ni las copias o "
                        "exportaciones que hayas guardado."}

    # ---------- cuenta pública ----------
    def estadisticas_publicas(self, nivel=None, institucion=None, tema=None,
                              estado=None, municipio=None,
                              para_publicar=False):
        filas = self.conn.execute("SELECT * FROM casos").fetchall()
        if not filas and self.ruta == ":memory:":
            return {"datos_disponibles": False, "totales": None,
                    "alcance": "Este servidor no guarda casos y no existe una "
                               "cuenta nacional. La falta de datos no "
                               "significa que no haya casos ni que las "
                               "autoridades hayan respondido."}
        respuestas = {}
        for r in self._respuestas(vigentes=True):
            respuestas.setdefault(r["caso_id"], []).append(r)
        confirmados = self._resultados_confirmados()
        casos = [self._caso_para_cuenta(f, respuestas.get(f["id"], []),
                                        confirmados.get(f["id"]))
                 for f in filas]
        filtros = self._filtros(casos, nivel, institucion, tema, estado,
                                municipio)
        casos = [c for c in casos
                 if all(c[campo] in valores
                        for campo, valores in filtros.items())]
        enviados = [c for c in casos if c["enviado"]]
        cuenta = {
            "datos_disponibles": True,
            "alcance": "Base local de esta persona; no es una cuenta "
                       "nacional. No la publiques tal cual: usa "
                       "para_publicar=true.",
            "definiciones": {
                **_DEFINICIONES,
                "privacidad": "No incluye textos ni títulos, pero un grupo "
                              "con pocos casos puede señalar a alguien."},
            "filtros": {"nivel": nivel, "institucion": institucion,
                        "tema": tema, "estado": estado,
                        "municipio": municipio},
        }
        if para_publicar is True:
            cuenta["alcance"] = (
                f"Casos de una sola base, con grupos de {CELDA_MINIMA} o más "
                "enviados, también al comparar un desglose con otro; lo demás "
                "va en otros_agrupados. No publiques versiones con filtros "
                "distintos ni de fechas cercanas: si entre una y otra "
                "cambiaron pocos casos, al compararlas se puede deducir uno.")
            if len(enviados) < CELDA_MINIMA:
                cuenta["totales"] = None
                cuenta["motivo"] = (f"Hay menos de {CELDA_MINIMA} casos "
                                    "enviados: publicarlos podría señalar a "
                                    "una persona.")
                return cuenta
            cuenta["totales"] = _metricas(enviados, _hoy())
        else:
            cuenta["totales"] = {
                "casos": len(casos),
                "borradores": len(casos) - len(enviados),
                **_metricas(enviados, _hoy())}
        cuenta.update(self._desglose(enviados, para_publicar is True))
        return cuenta

    @staticmethod
    def _desglose(enviados, para_publicar):
        desglose, previas = {}, {}
        for nombre, clave in (("por_institucion", "institucion_id"),
                              ("por_nivel", "nivel"), ("por_tema", "tema"),
                              ("por_estado", "estado"),
                              ("por_municipio", "municipio")):
            grupos = (_grupos_publicables(enviados, clave, previas)
                      if para_publicar else _agrupar(enviados, clave))
            desglose[nombre] = {grupo: _metricas(casos, _hoy())
                                for grupo, casos in grupos.items()}
        fichas = {c["institucion_id"]: c for c in enviados}
        for id_, metricas in desglose["por_institucion"].items():
            if id_ in fichas:
                metricas.update(institucion=fichas[id_]["institucion"],
                                territorio=fichas[id_]["territorio"])
        return desglose

    def _caso_para_cuenta(self, fila, vigentes, confirmado):
        """Reduce el caso a categorías del catálogo, sin texto libre."""
        institucion = self._institucion_de(fila)
        clave = institucion["clave"] or canon_estado(fila["estado"])
        nodo = next((m for m in self.catalogo_nacional.municipios
                     if m["id"] == institucion["id"]), None) \
            or self._municipio_exacto(fila["municipio"], fila["estado"])
        if nodo and nodo["clave_entidad"] != clave:
            nodo = None  # el problema está en otra entidad que la institución
        if nodo:
            municipio = f"{nodo['nombre']}, {ESTADOS[clave]}"
        else:
            municipio = ("sin_identificar" if fila["municipio"]
                         else "sin_municipio")
        plazo = (_calcular_plazo(fila, vigentes, self._vence_ley(fila))
                 if fila["enviado_en"] else _plazo(None, None, None))
        # En la duda, la fecha más tardía: no se acusa sin que conste.
        limite = plazo["tope"]
        primera = next((r for r in vigentes if r["valida"]), None)
        resuelto = _a_fecha(fila["resuelto_en"])
        a_tiempo = bool(resuelto and limite and not primera
                        and resuelto <= limite)
        supuesta = fila["fecha_envio_supuesta"] or (
            primera["fecha_supuesta"] if primera else
            resuelto and not a_tiempo and confirmado
            and confirmado["fecha_supuesta"])
        return {
            "institucion_id": institucion["id"],
            "institucion": institucion["institucion"],
            "territorio": institucion["territorio"],
            "nivel": institucion["nivel"] or "sin_clasificar",
            "tema": canon_tema(fila["tema"]) or (
                "otro" if fila["tema"] else "sin_clasificar"),
            "estado": ESTADOS.get(clave, "sin_clasificar"),
            "municipio": municipio,
            "enviado": _a_fecha(fila["enviado_en"]),
            "primera": _a_fecha(fila["primera_respuesta_valida_en"]),
            "folio": bool(fila["folio"]),
            "resultado": fila["resultado"],
            "resolucion": any(r["tipo_respuesta"] == "resolucion"
                              for r in vigentes),
            "resuelto_a_tiempo": a_tiempo,
            "fecha_supuesta": bool(supuesta),
            "tipo_plazo": plazo["tipo_plazo"],
            "limite": limite,
        }

    def _filtros(self, casos, nivel, institucion, tema, estado, municipio):
        """Campo -> valores aceptados. Lo no reconocido es error, no cero."""
        filtros = {}
        if nivel := _texto(nivel, "nivel"):
            filtros["nivel"] = {_opcion(nivel, "nivel", NIVELES)}
        if tema := _texto(tema, "tema"):
            if not canon_tema(tema):
                raise _no_reconocido("el tema", tema, TEMAS)
            filtros["tema"] = {canon_tema(tema)}
        clave = None
        if estado := _texto(estado, "estado"):
            clave = canon_estado(estado)
            if not clave:
                raise _no_reconocido("el estado", estado, ESTADOS.values())
            filtros["estado"] = {ESTADOS[clave]}
        if municipio := _texto(municipio, "municipio"):
            filtros["municipio"] = {self._filtro_municipio(municipio, clave)}
        if institucion := _texto(institucion, "institucion"):
            filtros["institucion_id"] = self._filtro_institucion(
                institucion, casos)
        return filtros

    def _filtro_municipio(self, municipio, clave):
        opciones = [m for m in self._municipios_llamados(municipio)
                    if clave in (None, m["clave_entidad"])]
        if not opciones:
            candidatos = [m["nombre"] for m in
                          self.catalogo_nacional.municipios
                          if clave in (None, m["clave_entidad"])]
            raise _no_reconocido("el municipio", municipio, candidatos)
        if len(opciones) > 1:
            estados = sorted({ESTADOS[m["clave_entidad"]] for m in opciones})
            raise ErrorDominio(f"Hay varios municipios «{municipio}» "
                               f"({', '.join(estados)}). Indica cuál.")
        nodo = opciones[0]
        return f"{nodo['nombre']}, {ESTADOS[nodo['clave_entidad']]}"

    def _filtro_institucion(self, valor, casos):
        """Acepta el id, o el nombre completo o parte de él (p. ej. SEP)."""
        ids = {norm(valor), norm(self._id_concreto(valor))}
        hallados = {c["institucion_id"] for c in casos
                    if norm(c["institucion_id"]) in ids} or {
            c["institucion_id"] for c in casos
            if f" {norm(valor)} " in f" {norm(c['institucion'])} "}
        if not hallados:
            presentes = sorted({c["institucion"] for c in casos})
            raise ErrorDominio(
                f"No hay casos registrados con la institución «{valor}». Las "
                "de esta base son: "
                + ("; ".join(presentes[:20]) or "ninguna") + ".")
        return hallados
