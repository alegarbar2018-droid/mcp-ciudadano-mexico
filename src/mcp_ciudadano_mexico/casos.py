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

from .catalogo import AVISO_CORREO_SIN_USO
from .competencia import TEMAS, canon_tema, detectar_emergencia
from .errores import ErrorDominio
from .representacion import es_representante, organo_de_representante
from .territorio import ALIAS_MUNICIPIO, ESTADOS, canon_estado, norm

TIPOS_CASO = {"arreglar", "proponer", "reportar", "sugerir",
              "informacion", "audiencia"}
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

VERSION_ESQUEMA = 2
CELDA_MINIMA = 5  # casos por grupo para poder publicar la cuenta

PLAZO_REFERENCIA_DIAS = 20  # naturales; operativo, no es un plazo legal
# Solicitudes de información a autoridades federales, en días hábiles.
PLAZO_INFORMACION_FEDERAL = 20
PLAZO_RECURSO_FEDERAL = 15
FUENTE_PLAZO_FEDERAL = (
    "Ley General de Transparencia y Acceso a la Información Pública "
    "(DOF 20-03-2025), arts. 128 y 134: 20 días hábiles.")

# Hora del centro sin depender de tzdata, que no viene en Windows.
_CENTRO = timezone(timedelta(hours=-6))
_QUINTANA_ROO = timezone(timedelta(hours=-5))

_GENERICOS = {"mun-ayuntamiento-generico", "mun-cabildo-generico"}
# Reciben o vigilan solicitudes, pero normalmente no tienen la información.
_CANALES_TRANSPARENCIA = {"fed-transparencia", "transparencia-pueblo"}


# ---------- fechas ----------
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


# ---------- avisos de privacidad ----------
_PATRONES_PRIVADOS = {
    "CURP": r"\b[A-Z]{4}\d{6}[HMX][A-Z]{5}[A-Z0-9]\d\b",
    "clave de elector": r"\b[A-Z]{6}\d{8}[HM]\d{3}\b",
    "RFC": r"\b[A-ZÑ&]{4}\d{6}[A-Z0-9]{3}\b",
    "correo electrónico": r"[\w.+-]+@(?![\w.-]*\bGOB\.MX\b)[\w-]+\.[\w.-]+",
    # Exige contexto para no confundirlo con folios o números de servicio.
    "teléfono": r"\b(?:TEL|CEL|WHATS)\w*\D{0,15}(?:\d[\s.-]?){10}(?!\d)",
}


def _pasa_luhn(digitos):
    suma = 0
    for i, digito in enumerate(reversed(digitos)):
        valor = int(digito) * (1 + i % 2)
        suma += valor - 9 if valor > 9 else valor
    return suma % 10 == 0


def avisos_privacidad(*textos):
    """Tipos de dato personal detectados; nunca repite el dato."""
    texto = " ".join(t for t in textos if t).upper()
    hallados = [tipo for tipo, patron in _PATRONES_PRIVADOS.items()
                if re.search(patron, texto)]
    numeros = re.findall(r"\b(?:\d[ -]?){15,16}\b", texto)
    if any(_pasa_luhn(re.sub(r"\D", "", n)) for n in numeros):
        hallados.append("número de tarjeta")
    return [f"El texto parece incluir un dato personal ({tipo}). Quítalo si "
            "el trámite no lo exige." for tipo in hallados]


# ---------- plantillas de borrador ----------
_ENCABEZADOS = {
    "arreglar": "Petición ciudadana para atención y reparación",
    "proponer": "Propuesta ciudadana de proyecto",
    "reportar": "Reporte ciudadano",
    "sugerir": "Sugerencia ciudadana",
    "informacion": "Solicitud de acceso a información pública",
    "audiencia": "Solicitud de audiencia",
}
_INCONFORMIDAD = ("Manifiesto mi inconformidad por la situación descrita y "
                  "solicito respetuosamente una respuesta o solución:")
_CIERRE_FIRME = ("Si no recibo respuesta en el plazo que me informen, daré "
                 "seguimiento por el canal institucional que corresponda, "
                 "con el mismo folio.\n\n")
# tipo -> (verbo, frase que abre las peticiones, peticiones, cierre)
_PETICIONES = {
    "arreglar": ("expongo", _INCONFORMIDAD, [
        "La reparación o atención de lo descrito y la fecha estimada para "
        "realizarla.",
        "El nombre del área responsable y una respuesta por escrito."],
        _CIERRE_FIRME),
    "reportar": ("reporto", _INCONFORMIDAD, [
        "La verificación de los hechos y el resultado por escrito.",
        "El nombre del área responsable y las medidas que tomará."],
        _CIERRE_FIRME),
    "proponer": ("propongo", "Para esta propuesta solicito "
                 "respetuosamente:", [
        "Una revisión de si es viable y qué haría falta para realizarla.",
        "El nombre del área que la revisará y cómo puedo participar.",
        "Una respuesta por escrito con las razones de la decisión."], ""),
    "sugerir": ("sugiero", "Sobre esta sugerencia solicito "
                "respetuosamente:", [
        "Que se turne al área que puede tomarla en cuenta.",
        "Una respuesta por escrito que diga si se adoptará y por qué."], ""),
    "audiencia": ("solicito una audiencia para tratar este asunto",
                  "Para la audiencia solicito respetuosamente:", [
        "Fecha, hora y lugar, o la liga si es a distancia. Puedo asistir: "
        "[días y horarios].",
        "El nombre o cargo de quien me atenderá.",
        "Si no es posible, una respuesta por escrito con el motivo y otra "
        "forma de atención."], ""),
}
_LUGAR = ("[colonia, municipio, estado; calle o referencia solo si hace "
          "falta para ubicar la falla]")

# uso del correo -> (tipos de escrito para los que sirve, descripción)
_PETICION_GENERAL = TIPOS_CASO - {"informacion"}
_USOS_CORREO = {
    "atencion_ciudadana": (_PETICION_GENERAL, "atención ciudadana"),
    "buzon_web": (_PETICION_GENERAL, "un buzón web"),
    "general": (_PETICION_GENERAL, "atención general"),
    "titular": (_PETICION_GENERAL, "la oficina de la persona titular"),
    "secretaria_particular": (_PETICION_GENERAL, "la secretaría particular"),
    "oficialia": (TIPOS_CASO, "la oficialía de partes"),
    "transparencia": ({"informacion"}, "la unidad de transparencia"),
    "quejas_oic": ({"reportar"}, "quejas contra personas servidoras públicas"),
    "denuncia": ({"reportar"}, "denuncias"),
    "tema_especifico": (set(), "un tema específico"),
}


def _aviso_correo(tipo, responsable):
    contacto = (responsable or {}).get("contacto") or {}
    uso = contacto.get("email_uso")
    if not contacto.get("email"):
        return []
    if uso not in _USOS_CORREO:
        return [AVISO_CORREO_SIN_USO]
    tipos, descripcion = _USOS_CORREO[uso]
    if tipo in tipos:
        return []
    return [f"El correo publicado ({contacto['email']}) es de {descripcion}. "
            "Puede no servir para este escrito: pregunta en la institución "
            "cuál es el canal correcto."]


def _aviso_sujeto_obligado(tipo, responsable_id):
    if tipo != "informacion" or responsable_id not in _CANALES_TRANSPARENCIA:
        return []
    return ["La solicitud se dirige a la institución que tiene la "
            "información. La Plataforma Nacional de Transparencia es un canal "
            "para presentarla y la autoridad garante revisa inconformidades. "
            "Indica qué institución tiene los datos."]


def _redactar_informacion(institucion, federal, descripcion, lugar, nombre):
    ley = ("la Ley General de Transparencia y Acceso a la Información Pública"
           if federal else "la ley de transparencia aplicable")
    return f"""\
Unidad de Transparencia
{institucion}
Asunto: {_ENCABEZADOS["informacion"]}

Con fundamento en el artículo 6o. de la Constitución Política de los Estados \
Unidos Mexicanos y en {ley}, solicito la siguiente información:

{descripcion}

Documentos o datos que pido: [contratos, facturas, informes, listas u otros]
Periodo: [del día/mes/año al día/mes/año]
Lugar relacionado: {lugar}
Formato: [electrónico; datos abiertos si existen]
Medio de entrega y para notificaciones: [Plataforma Nacional de \
Transparencia, correo u otro]

Solicito acuse con folio y la fecha límite de respuesta. Si la institución \
no tiene la información, pido que me orienten sobre cuál puede tenerla. Si \
algo no es claro, pido que me lo pregunten por el medio señalado.

{nombre or "[nombre: solo si el formulario lo pide]"}
[fecha]"""


# A quien representa se le pide gestionar, no ejecutar.
_GESTIONES = [
    "Que gestione este asunto ante la autoridad que debe resolverlo.",
    "Que valore proponer un exhorto, o impulsar los recursos o los cambios a "
    "la ley que hagan falta.",
    "Que me informe por escrito qué gestiones hizo y con qué folios."]
_VALORAR_PROPUESTA = ("Que valore presentarla como iniciativa, exhorto o "
                      "propuesta de presupuesto.")
_LINEA_FOLIO = ("Folio de mi reporte a la autoridad responsable: [folio y "
                "fecha, o «todavía no lo tengo»]\n\n")
_AVISO_GESTIONA = ("Quien te representa puede gestionar, pero no ordenar ni "
                   "ejecutar.")
_AVISO_REPORTA_PRIMERO = (" Reporta primero a la autoridad responsable y "
                          "agrega aquí ese folio.")
_IDEAS = ("proponer", "sugerir")  # no hay un reporte previo que citar


def _es_organo_legislativo(responsable_id):
    return bool(re.fullmatch(r"diputados|senado|congreso-union|"
                             r"ent-\d\d-congreso", responsable_id or ""))


def _pide_gestion(tipo, responsable_id):
    """Si el escrito va a quien legisla y, por eso, no repara nada.

    Un reporte a un órgano legislativo puede ser una queja sobre él mismo.
    """
    return es_representante(responsable_id) or (
        tipo == "arreglar" and _es_organo_legislativo(responsable_id))


def _redactar_peticion(tipo, institucion, descripcion, lugar, nombre,
                       gestion=False):
    verbo, apertura, propias, cierre = _PETICIONES[tipo]
    folio = ""
    if gestion and tipo in _IDEAS:
        propias = [*propias, _VALORAR_PROPUESTA]
    elif gestion:
        apertura, folio, cierre = "Por lo anterior, le pido:", _LINEA_FOLIO, ""
        propias = [*(propias if tipo == "audiencia" else []), *_GESTIONES]
    peticiones = ["Acuse de recibo con folio.", *propias,
                  "Si el asunto no corresponde a esta institución, que lo "
                  "canalicen al área competente y me den sus datos de "
                  "contacto institucionales."]
    lista = "\n".join(f"{i}. {p}" for i, p in enumerate(peticiones, 1))
    return f"""\
{institucion}
A la persona titular o al área competente
Asunto: {_ENCABEZADOS[tipo]}

En ejercicio del derecho de petición reconocido en el artículo 8o. de la \
Constitución Política de los Estados Unidos Mexicanos, por escrito y de \
manera pacífica y respetuosa, {verbo}:

{descripcion}

Lugar relacionado: {lugar}

{folio}{apertura}
{lista}

{cierre}Atentamente,
{nombre or "[nombre completo de la persona solicitante]"}
[correo o medio para recibir notificaciones]
[fecha]"""


# ---------- plazos y seguimiento ----------
_AVISO_FECHA_SUPUESTA = (
    "No consta qué día se envió: se anotó el día en que se registró. Si fue "
    "otro, corrígelo con registrar_envio y fecha_envio.")
_RECURSO_SIN_PLAZO = (
    "Puedes presentar un recurso de revisión ante la autoridad garante que "
    "corresponda. Aquí no está verificado cuál es ni qué plazo da: pregúntalo "
    "hoy a la Unidad de Transparencia, porque ese plazo vence.")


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
        return _plazo(
            "legal", vence_ley, FUENTE_PLAZO_FEDERAL, tope,
            f"La autoridad avisó otra fecha, el {_fecha_larga(tope)}. Aquí no "
            "está verificado cuánto puede durar una prórroga ni cómo se "
            "cuenta: confírmalo con la Unidad de Transparencia, porque de esa "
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
        return (f"{responsable['nombre']}, {ayuntamiento['nombre']}, "
                f"{ESTADOS[ayuntamiento['clave_entidad']]}")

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
    def crear_borrador(self, tipo, descripcion, responsable_id=None,
                       nombre_solicitante=None, ubicacion=None,
                       peligro=None):
        _opcion(tipo, "tipo", TIPOS_CASO)
        descripcion = _texto(descripcion, "descripcion", obligatorio=True)
        nombre = _texto(nombre_solicitante, "nombre_solicitante")
        ubicacion = _texto(ubicacion, "ubicacion")
        responsable, avisos = self._quien_responde(
            tipo, self._resolver_o_error(responsable_id))
        rid = responsable and responsable["id"]
        recibe = self._quien_recibe(tipo, responsable)
        avisos = (avisos + _aviso_correo(tipo, recibe)
                  + _aviso_sujeto_obligado(tipo, rid)
                  + avisos_privacidad(descripcion, ubicacion))

        if rid in _GENERICOS:
            avisos.append("Falta decir de qué municipio es el ayuntamiento.")

        institucion = self._destinatario(tipo, responsable)
        lugar = ubicacion or _LUGAR
        if tipo == "informacion":
            federal = (responsable and responsable["nivel"] == "federal"
                       and rid not in _CANALES_TRANSPARENCIA)
            texto = _redactar_informacion(
                institucion, federal, descripcion, lugar, nombre)
        else:
            gestion = _pide_gestion(tipo, rid)
            if gestion:
                avisos.append(_AVISO_GESTIONA + (
                    "" if tipo in _IDEAS else _AVISO_REPORTA_PRIMERO))
            texto = _redactar_peticion(
                tipo, institucion, descripcion, lugar, nombre, gestion)
        return {
            "emergencia": detectar_emergencia(descripcion, peligro),
            "tipo": tipo, "institucion": institucion, "texto": texto,
            "contacto_institucional": (recibe or {}).get("contacto"),
            "avisos": avisos,
            "requiere_confirmacion_humana": True,
            "tono": "firme_y_respetuoso",
            "instrucciones": [
                "Completa lo que está entre [corchetes] y revisa cada dato.",
                "Escribe hechos que puedas comprobar, sin insultos ni "
                "amenazas.",
                "Pon colonia y municipio; el domicilio exacto solo si el "
                "trámite lo exige.",
                "Pide folio y guarda el comprobante."],
            "nota": "Es un borrador para que lo revises. Este servidor no "
                    "envía mensajes a autoridades. No es asesoría legal.",
        }

    # ---------- casos ----------
    def crear_caso(self, tipo, titulo, descripcion, tema=None,
                   responsable_id=None, estado=None, municipio=None,
                   seccion=None, idempotency_key=None, peligro=None):
        _opcion(tipo, "tipo", TIPOS_CASO)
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

        # La huella usa el texto como llegó, igual que la versión anterior.
        payload = dict(tipo=tipo, titulo=titulo, descripcion=descripcion,
                       tema=tema, responsable_id=responsable_id,
                       estado=estado, municipio=municipio, seccion=seccion)

        def _crear():
            responsable = self._resolver_o_error(
                datos["responsable_id"], datos["estado"], datos["municipio"])
            responsable, _ = self._quien_responde(tipo, responsable)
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
        _, avisos = self._quien_responde(
            tipo, self.resolver_responsable(datos["responsable_id"]))
        caso["avisos"] = avisos + self._avisos_caso(caso)
        # El peligro solo cambia el aviso: no se guarda en el caso.
        return {"emergencia": detectar_emergencia(
                    f"{titulo}. {descripcion}", peligro), **caso}

    def _avisos_caso(self, caso):
        avisos = avisos_privacidad(caso["titulo"], caso["descripcion"])
        avisos += _aviso_sujeto_obligado(caso["tipo"], caso["responsable_id"])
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
                        idempotency_key=None):
        """Con corregir=True reemplaza lo que se guardó mal."""
        _exigir_confirmacion(confirmacion_humana,
                             "registrar que ya envió el escrito")
        folio = _texto(folio, "folio")
        fecha = _fecha(fecha_envio, "fecha_envio")
        texto = _texto(texto_enviado, "texto_enviado")
        payload = dict(caso_id=caso_id, canal=canal, folio=folio)
        canal = _texto(canal, "canal", obligatorio=True)
        # Solo si vienen: así coincide la huella de reintentos anteriores.
        if fecha:
            payload["fecha_envio"] = fecha.isoformat()
        if texto:
            payload["texto_enviado"] = texto
        if corregir is True:
            payload["corregir"] = True

        def _registrar():
            fila = self._fila_caso(caso_id)
            if fila["estado_caso"] != "borrador":
                if corregir is True or (
                        fecha and fila["fecha_envio_supuesta"]):
                    avisos = self._corregir_envio(
                        fila, fecha, corregir is True,
                        {"folio": folio, "canal_envio": canal,
                         "texto_enviado": texto})
                    return {"caso_id": fila["id"], "avisos": avisos}
                raise ErrorDominio(
                    f"El caso ya está en estado '{fila['estado_caso']}'; no "
                    "se puede registrar otro envío. Para añadir el folio usa "
                    "registrar_folio. Si un dato quedó mal, repite con "
                    "corregir=true.")
            self.conn.execute(
                "UPDATE casos SET estado_caso='enviado', enviado_en=?, "
                "fecha_envio_supuesta=?, folio=?, canal_envio=?, "
                "texto_enviado=? WHERE id=?",
                (_a_guardada(fecha or _hoy()), 0 if fecha else 1, folio,
                 canal, texto, fila["id"]))
            detalle = {"canal": canal, "folio": folio,
                       "confirmacion_humana": True}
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
                nombre = campo.split("_")[0]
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

    def preparar_seguimiento(self, caso_id):
        """Redacta un recordatorio con los datos del caso. No envía nada."""
        fila = self._fila_enviada(caso_id, "preparar un seguimiento")
        if fila["estado_caso"] == "resuelto":
            raise ErrorDominio(
                "El caso está resuelto. Si el problema sigue, regístralo como "
                "no_resuelto con confirmar_resultado.")
        vigentes = self._respuestas(fila["id"], vigentes=True)
        seguimiento = self._seguimiento(fila, vigentes)
        informacion = fila["tipo"] == "informacion"
        articulo = "6o." if informacion else "8o."
        enviado = _fecha_larga(_a_fecha(fila["enviado_en"]))
        referencia = (f"folio {fila['folio']}" if fila["folio"]
                      else "[folio, si te lo dieron]")
        institucion = self._destinatario(fila["tipo"], self._ficha_de(fila))
        area = ("Unidad de Transparencia" if informacion
                else "A la persona titular o al área competente")
        texto = f"""\
{institucion}
{area}
Asunto: Seguimiento a escrito del {enviado}, {referencia}

Con fundamento en el artículo {articulo} de la Constitución Política de los \
Estados Unidos Mexicanos, doy seguimiento a este asunto:

{fila["titulo"]}

Lo presenté el {enviado} por este medio: {fila["canal_envio"]}.
{self._situacion(vigentes, seguimiento)}

Solicito respetuosamente:
1. El estado actual de mi asunto y el área que lo atiende.
2. Una respuesta por escrito sobre el fondo de lo que pedí.
3. La fecha estimada para recibirla.

Atentamente,
[nombre de la persona solicitante]
[correo o medio para recibir notificaciones]
[fecha]"""
        salida = {"caso_id": fila["id"], "texto": texto,
                  "seguimiento": seguimiento, "avisos": [],
                  "requiere_confirmacion_humana": True,
                  "nota": "Es un borrador; este servidor no lo envía."}
        if fila["fecha_envio_supuesta"]:
            salida["avisos"].append(_AVISO_FECHA_SUPUESTA)
        if "duda_plazo" in seguimiento:
            salida["avisos"].append(seguimiento["duda_plazo"])
        if ("limite_recurso" in seguimiento
                or _RECURSO_SIN_PLAZO in seguimiento["siguiente_paso"]):
            salida["datos_para_recurso_de_revision"] = [
                "Folio de la solicitud e institución a la que se pidió.",
                "Fecha de la solicitud y de la respuesta, si la hubo.",
                "Qué se impugna y por qué.",
                "Medio para recibir notificaciones.",
                "Copia de la respuesta, si la hubo."]
        return salida

    @staticmethod
    def _situacion(vigentes, seguimiento):
        validas = [r for r in vigentes if r["valida"]]
        if validas:
            dia = _fecha_larga(_a_fecha(validas[-1]["recibida_en"]))
            return (f"Recibí una respuesta el {dia}, pero falta atender lo "
                    "siguiente:\n[explica qué falta].")
        situacion = "A la fecha no tengo registro de una respuesta de fondo."
        # Con dudas no se afirma ante la autoridad que el plazo terminó.
        if seguimiento["supera_plazo"] and "duda_plazo" not in seguimiento:
            limite = _fecha_larga(
                date.fromisoformat(seguimiento["fecha_limite_estimada"]))
            frase = {
                "informado": "El plazo que me informaron terminó el",
                "legal": "Según mi cuenta, el plazo terminó el",
            }.get(seguimiento["tipo_plazo"])
            if frase:
                situacion += f"\n{frase} {limite}."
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
