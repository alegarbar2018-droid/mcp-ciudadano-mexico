"""A quién se dirige un escrito y a quién se copia.

Solo se copian correos del catálogo con fuente, verificados y hechos para ese
uso. Nunca se deduce un correo. Los asuntos delicados salen sin copias, salvo
que la persona decida otra cosa.
"""

import re

from .catalogo import (AVISO_CORREO_SIN_USO, de_estado, estado_correo,
                       sin_vacios)
from .escritos import TIPOS_CASO
from .representacion import (cabildo_de, es_representante,
                             organo_de_representante)
from .responsables import INSTANCIAS
from .temas import TEMAS

# Ninguna lista reconoce todos los rodeos: lo decide quien sí entiende.
AVISO_ANTES_DE_COPIAR = (
    "Para el asistente: si algo de lo que contó sugiere que alguien daña, "
    "amenaza o cobra a otra persona, o que teme represalias, no des estas "
    "copias; repite con delicado=true.")
MAX_CON_CORREO = 6  # contando a quien se dirige; más ya parece envío masivo

# uso del correo -> (tipos de escrito para los que sirve, descripción)
_PETICION_GENERAL = TIPOS_CASO - {"informacion"}
USOS_CORREO = {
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
# Dependencia estatal del ramo. Los demás temas van al gobierno del estado.
_RAMO = {
    "agua_municipal": "agua", "drenaje": "agua", "baches": "obras",
    "carreteras_estatales": "obras", "vialidad": "movilidad",
    "transporte": "movilidad", "escuela": "educacion",
    "salubridad": "salud", "seguridad_local": "seguridad",
}
AVISO_PRIVACIDAD = ("Quienes reciban copia verán el nombre, el correo y todo "
                    "el texto. Quita lo que no quieras que vean.")
_SIN_CORREO = "No consta un correo que sirva: usa este canal."
_SIN_CANAL = "Oficialía de partes: pregunta ahí dónde recibir una copia."
_EN_PAPEL = ("Entrégalo impreso en la oficialía de partes y pide que sellen "
             "tu copia con fecha")


def aviso_correo(tipo, responsable):
    contacto = (responsable or {}).get("contacto") or {}
    uso = contacto.get("email_uso")
    if not contacto.get("email"):
        return []
    if uso not in USOS_CORREO:
        return [AVISO_CORREO_SIN_USO]
    tipos, descripcion = USOS_CORREO[uso]
    if tipo in tipos:
        return []
    return [f"El correo publicado ({contacto['email']}) es de {descripcion}. "
            "Puede no servir para este escrito: pregunta en la institución "
            "cuál es el canal correcto."]


def _sin_correo_para(para):
    """Cómo entregarlo si la autoridad no tiene un correo confirmado."""
    canal = para["canal"]
    texto = ("Hoy no tengo un correo confirmado de esta institución. "
             f"{_EN_PAPEL} y te den un folio.")
    if para.get("correo"):
        if (para["estado_correo"] == "por_reverificar"
                and para.get("fuente_url")):
            return (f"Hay un correo sin confirmar, {para['correo']}. Abre su "
                    f"página oficial, {para['fuente_url']}: si ahí dice lo "
                    "mismo, mándalo a ese correo y pide un folio. ¿No "
                    f"coincide? {_EN_PAPEL} y te den un folio.")
        return (f"{texto} Hay un correo sin confirmar, {para['correo']}: "
                "llama y pregunta si es el correcto antes de usarlo.")
    if canal.startswith("Teléfono"):
        return (f"{texto} Si no puedes ir, llama ({canal}), lee el texto "
                "corto, y pide el folio y quién te atendió.")
    if canal.startswith(("Sitio", "Formulario")):
        return (f"{texto} La dirección o el formulario pueden estar aquí: "
                f"{canal.split(': ', 1)[1].rstrip('.')}.")
    return f"{texto} Busca la dirección en su sitio oficial."


def _sirve(uso, tipo, control=False):
    """Si ese correo se hizo para este escrito."""
    if control and uso in ("quejas_oic", "denuncia"):
        return True
    return tipo in USOS_CORREO.get(uso, ((), ""))[0]


class DestinatariosMixin:
    def _entrada(self, registro, por_que, tipo, control=False):
        """(entrada para mostrar, en qué lista va)."""
        contacto = registro.get("contacto") or {}
        uso, correo = contacto.get("email_uso"), contacto.get("email")
        entrada = {
            "id": registro["id"], "cargo": self._con_ayuntamiento(registro),
            "por_que": por_que}
        entrada["institucion"] = entrada["cargo"]
        if es_representante(registro["id"]):
            entrada["nombre"] = registro.get("titular")
            organo = self.resolver_responsable(
                organo_de_representante(registro["id"]))
            if organo:
                entrada["institucion"] = organo["nombre"]
        if correo and _sirve(uso, tipo, control):
            fuente = (contacto.get("email_fuente_url")
                      or registro.get("fuente_url"))
            entrada.update(
                correo=correo, uso=USOS_CORREO[uso][1],
                estado_correo=estado_correo(contacto), fuente_url=fuente,
                canal=f"Correo: {correo}")
            if entrada["estado_correo"] == "verificado" and fuente:
                return sin_vacios(entrada), "con_correo"
            entrada["aviso"] = (
                "Correo sin confirmar: abre «fuente_url» y úsalo solo si ahí "
                "dice lo mismo." if fuente and entrada["estado_correo"]
                == "por_reverificar" else
                "Correo sin confirmar: verifícalo con la institución antes "
                "de usarlo.")
            return sin_vacios(entrada), "por_confirmar"
        entrada.update(canal=self._otro_canal(registro), aviso=_SIN_CORREO)
        return sin_vacios(entrada), "sin_correo"

    def _otro_canal(self, registro):
        contacto = dict(registro.get("contacto") or {})
        organo = organo_de_representante(registro["id"])
        if organo and not contacto.get("telefono"):
            registro = self.resolver_responsable(organo) or registro
            contacto = dict(registro["contacto"])
        contacto["email"] = None
        return self._canal_sugerido(
            {"id": registro["id"], "contacto": contacto}, None, [])

    # ---------- a quién copiar ----------
    def _coordina_o_apoya(self, responsable, tema, lugar):
        """Quien coordina al área responsable, o atiende el tema con ella."""
        rid, municipio = responsable["id"], lugar["municipio"]
        area = re.fullmatch(r"(mun-\d{5})-area-.+", rid)
        if area:
            return area[1], "Coordina a las áreas del ayuntamiento."
        if es_representante(rid) or self._es_congreso(rid):
            if tema and lugar["clave"]:
                destino = self._ruteador.rutear(
                    tema, "", lugar["clave"], municipio)["id"]
                return destino, "Es la autoridad que puede resolverlo."
            return None, ""
        if municipio and rid == municipio["id"] and tema:
            return (self._ruteador.municipal(municipio, tema),
                    "Es el área que atiende este tema.")
        if rid.startswith("ent-") and municipio:
            return municipio["id"], "Conoce el lugar y puede apoyar."
        return None, ""

    @staticmethod
    def _es_congreso(rid):
        return bool(re.fullmatch(r"diputados|senado|congreso-union|"
                                 r"ent-\d\d-congreso", rid or ""))

    def _dependencia_del_ramo(self, responsable, tema, lugar):
        rid, clave = responsable["id"], lugar["clave"]
        if rid.startswith("mun-") and clave:
            organo = _RAMO.get(tema)
            id_ = (organo and self._ruteador.estatal(clave, organo)
                   or f"ent-{clave}")
            return id_, ("Es la dependencia estatal del ramo. Puede apoyar, "
                         "aunque no manda sobre el municipio."
                         if organo else "Es el gobierno del estado y puede "
                         "apoyar, aunque no manda sobre el municipio.")
        if rid.startswith("ent-") and len(rid) > 6:
            return rid[:6], "Coordina a las dependencias del estado."
        return None, ""

    def _quien_revisa(self, responsable, tema):
        """[(id, por qué)]: el control interno y la instancia del ramo."""
        rid = responsable["id"]
        control = self._control(responsable, TEMAS.get(
            tema, {"control": None}), tema)["id"]
        if not control and responsable["nivel"] == "federal":
            control = "anticorrupcion"
        salida = [(control, "Revisa si las áreas cumplen con su trabajo.")]
        for id_ in INSTANCIAS.get(tema, [])[:1]:
            if responsable["nivel"] == "federal":
                salida.append((id_, "También puede revisar este tema."))
        return [(i, porque) for i, porque in salida if i and i != rid]

    def _representan(self, lugar, seccion):
        """([[(id, por qué)]], qué falta para elegir la diputación).

        Las senadurías del estado van juntas o no van: aquí no se elige por
        partido ni por principio de elección.
        """
        datos = self._representantes(lugar, {"seccion_electoral": seccion})
        if "senadurias" not in datos:
            return [], None
        porque = "Representa al lugar: puede gestionar y proponer un exhorto."
        grupos, falta = [], None
        grupos.append([(o["id"], porque)
                       for o in datos["senadurias"]["opciones"]])
        for ambito in ("diputacion_federal", "diputacion_local"):
            bloque = datos[ambito]
            if len(bloque["opciones"]) == 1:
                grupos.append([(bloque["opciones"][0]["id"], porque)])
            elif bloque["estado"] == "varias_posibles" and not seccion:
                falta = ("Hay varias diputaciones posibles: con la sección "
                         "electoral del lugar se sabe a cuál copiar.")
        return grupos, falta

    def _grupos_de_copia(self, responsable, tema, lugar, intensidad, seccion,
                         senalado=False):
        """Primero los de siempre y luego los que suma cada escalón.

        senalado: acusa a esa autoridad, así que no se avisa a su jefatura.
        """
        grupos = [] if senalado else [
            [self._coordina_o_apoya(responsable, tema, lugar)]]
        falta = None
        if not (es_representante(responsable["id"])
                or self._es_congreso(responsable["id"])):
            representan, falta = self._representan(lugar, seccion)
            grupos += representan
            revisan = ([[r] for r in self._quien_revisa(responsable, tema)]
                       if intensidad == "formal" else [])
            ramo = ([[self._dependencia_del_ramo(responsable, tema, lugar)]]
                    if intensidad != "cordial" else [])
            # Con lugar para uno más, el control interno importa primero.
            grupos += revisan[:1] + ramo + revisan[1:]
        elif not responsable["id"].startswith(("sen-", "senado")):
            # Una diputación o un congreso suelen no tener correo publicado.
            senadurias, _ = self._representan(lugar, seccion)
            grupos += senadurias[:1]
        return grupos, falta

    def _destinatarios(self, e, responsable, lugar, asunto, copias=None,
                       seccion=None, privado=False, dato_personal=False,
                       canalizado=None):
        """Las listas del correo. Va igual para todas las instituciones.

        copias: lo que decidió la persona; None deja la regla del tema.
        """
        listas = {"con_correo": [], "por_confirmar": [], "sin_correo": []}
        por_que = ("Es quien debe responder la solicitud." if e.informacion
                   else "Representa al lugar y puede gestionar." if e.gestion
                   else "Es a quien le toca atenderlo.")
        para = {"cargo": e.institucion, "institucion": e.institucion,
                "por_que": por_que,
                "canal": "Falta saber a qué institución se dirige."}
        linea_para = ""
        if responsable:
            para, donde = self._entrada(responsable, por_que, e.tipo)
            if not e.gestion:
                para["institucion"] = e.institucion
            para["cargo"] = e.institucion
            if donde == "con_correo" and not (
                    e.por_corregir or e.datos_de_menor or e.lo_recibe
                    or e.va_aparte):
                linea_para = para["correo"]
        if canalizado:
            para, linea_para = self._para_la_canalizacion(canalizado)
            if e.por_corregir or e.datos_de_menor:
                linea_para = ""
        motivo = self._sin_copias(e, responsable, copias, privado,
                                  dato_personal)
        falta = cabildo = None
        if not motivo:
            grupos, falta = self._grupos_de_copia(
                responsable, e.tema, lugar, e.intensidad, seccion,
                e.corrupcion)
            self._repartir(grupos, responsable, e, bool(linea_para), listas)
            if responsable["id"].startswith("mun-") and not e.corrupcion:
                cabildo = cabildo_de(responsable["id"][:9])
                if not cabildo:
                    listas["sin_correo"].append(self._cabildo(responsable))
            if not lugar["clave"] or (
                    not lugar["municipio"] and not listas["con_correo"]):
                falta = ("Con el municipio y el estado se puede copiar a más "
                         "oficinas del lugar.")
        otras = self._otras_senadurias(e, responsable, lugar)
        copiados = listas["con_correo"]
        salida = {
            "para": para, "con_copia": copiados,
            "por_confirmar": listas["por_confirmar"],
            "sin_correo": listas["sin_correo"],
            "linea_para": linea_para,
            "antes_de_copiar": (AVISO_ANTES_DE_COPIAR if copiados
                                and e.sin_revisar else None),
            "linea_cc": ", ".join(c["correo"] for c in copiados),
            "copias_cc": copiados,
            "encabezado_correo": {
                "para": linea_para or "pendiente_verificacion",
                "cc": ", ".join(c["correo"] for c in copiados),
                "asunto": asunto,
                # Un asunto delicado o una solicitud van sin copias.
                "nota": ("Pega «para» en Para y «cc» en CC, a la vista "
                         "de todos. Si no hay respuesta sustantiva, "
                         "escala citando el mismo folio a la ruta de "
                         "control de identificar_competencia."
                         if copiados else
                         "Va sin copias. Sigue lo que dice "
                         "«como_enviarlo».")},
            "asunto": asunto,
            "sin_copias_porque": motivo, "falta_para_copiar": falta,
            "tambien_puedes_escribir_a": otras,
            "cabildo": cabildo and self._al_cabildo(cabildo),
            "aviso_privacidad": AVISO_PRIVACIDAD if copiados else None,
            "como_enviarlo": self._como_enviarlo(
                e, para, linea_para, copiados, listas["sin_correo"],
                listas["por_confirmar"])}
        fijos = ("para", "con_copia", "copias_cc", "encabezado_correo",
                 "sin_correo", "linea_para", "linea_cc", "asunto")
        return {k: v for k, v in salida.items() if v or k in fijos}

    @staticmethod
    def _para_la_canalizacion(canalizado):
        """La oficina a la que la mandaron, con el contacto que le dieron."""
        nombre, dado = canalizado["institucion"], canalizado["contacto"]
        correo = re.search(r"[\w.+-]+@[\w.-]*gob\.mx\b", dado or "",
                           re.IGNORECASE)
        return {"cargo": nombre, "institucion": nombre,
                "por_que": "Es la oficina a la que te mandaron.",
                "canal": dado or "Pregunta su correo o dirección en la "
                                 "oficina que te mandó, o búscalos en su "
                                 "sitio oficial."}, correo[0] if correo else ""

    def _otras_senadurias(self, e, responsable, lugar):
        """Las demás del estado, si el escrito va a una de ellas.

        Son tres por estado y aquí no se elige a ninguna.
        """
        rid = responsable["id"] if responsable else ""
        if not (e.gestion and rid.startswith("sen-")) or lugar["contradice"]:
            return None
        base = rid.rsplit("-", 1)[0]
        otras = [self._registro(f"{base}-{n}") for n in (1, 2, 3)]
        return {
            "por_que": "Tu estado tiene tres senadurías: puedes mandar el "
                       "mismo escrito a cada una, en correos separados.",
            "senadurias": [
                self._entrada({**o, **self.resolver_responsable(o["id"])},
                              "También representa a tu estado.", e.tipo)[0]
                for o in otras if o and o["id"] != rid]}

    @staticmethod
    def _al_cabildo(cabildo):
        """Todo el cabildo, para que la persona decida: no va solo en copia.
        """
        personas = cabildo["integrantes"]
        return {
            "por_que": "Representa al lugar y puede llevar tu petición a "
                       "sesión. No ejecuta obras.",
            "como": f"Son {len(personas)}. Tú decides si les escribes. "
                    "Mándalo a todas las personas del cabildo, sin elegir "
                    "por partido, y con el folio si ya lo tienes.",
            "linea": ", ".join(p["email"] for p in personas),
            "integrantes": [f"{p['nombre']}, {p['cargo']}" for p in personas],
            "fuente_url": cabildo["fuente_url"],
            "verificado_en": cabildo["verificado_en"],
            **({"hablar_en_sesion": cabildo["sesion_abierta"]}
               if cabildo.get("sesion_abierta") else {})}

    def _cabildo(self, responsable):
        municipio = self.catalogo_nacional.nodo(responsable["id"][:9])
        organo = ("Concejo" if municipio["clave_entidad"] == "09"
                  else "Cabildo")
        nombre = f"{organo} de {municipio['nombre']}"
        return {"cargo": nombre, "institucion": nombre,
                "por_que": "Representa al lugar: puede llevar el asunto a "
                           "sesión.",
                "canal": _SIN_CANAL, "aviso": _SIN_CORREO}

    def _repartir(self, grupos, responsable, e, hay_para, listas):
        vistos, correos = {responsable["id"]}, set()
        con_correo = int(hay_para)
        for grupo in grupos:
            entradas = []
            for id_, porque in grupo:
                registro = id_ not in vistos and self._registro(id_)
                if registro:
                    vistos.add(id_)
                    ficha = {**registro, **self.resolver_responsable(id_)}
                    entradas.append(self._entrada(
                        ficha, porque, e.tipo,
                        control="contraloria" in id_
                        or id_ == "anticorrupcion"))
            nuevos = [x for x, donde in entradas if donde == "con_correo"]
            if con_correo + len(nuevos) > MAX_CON_CORREO:
                continue  # el grupo entra completo o no entra
            for entrada, donde in entradas:
                if entrada.get("correo") in correos:
                    continue
                correos.add(entrada.get("correo") or entrada["id"])
                listas[donde].append(entrada)
                con_correo += donde == "con_correo"

    @staticmethod
    def _sin_copias(e, responsable, copias, privado, dato_personal=False):
        """Por qué no lleva copias, o None si las lleva."""
        if e.por_corregir:
            return ("Primero hay que quitar lo que ofende o amenaza: con el "
                    "texto corregido se eligen las copias.")
        if e.datos_de_menor:
            return ("Primero hay que quitar lo que identifica a la niña, niño "
                    "o adolescente.")
        if e.informacion:
            return "Una solicitud de información va solo a quien la responde."
        if e.recurso:
            return "Un recurso de revisión va solo a la autoridad garante."
        if copias is False:
            return "La persona decidió no enviar copias."
        if not responsable or responsable["id"].endswith("-generico"):
            return ("Falta saber a qué institución se dirige: cuando se "
                    "sepa, se eligen las copias.")
        if copias is True:
            return None
        if e.por_confirmar:
            return ("Parece que alguien le hizo algo a otra persona: confírmalo "
                    "antes de copiar a nadie. Si no es así, repite con "
                    "delicado=false y se eligen las copias.")
        if e.escuela_propia and copias is None and not e.riesgo:
            return ("Señalas a quien tiene a cargo a tu hija o hijo: decide "
                    "antes quién lo sabrá. Si quieres copias, repite con "
                    "copias=true.")
        if privado:
            return ("Es un asunto personal o delicado, y más copias pueden "
                    "exponer a la persona. Va solo por el canal que "
                    "corresponde. Ella decide: si quiere sumar copias, "
                    "repite con copias=true.")
        if dato_personal:
            return ("El texto trae un dato personal y todas las copias lo "
                    "verían. Quítalo y vuelve a redactar para sumar copias.")
        if not e.tema:
            return ("Falta el tema para saber a quién conviene copiar. "
                    "Indícalo en «tema».")
        return None

    @staticmethod
    def _como_enviarlo(e, para, linea_para, copiados, sin_correo,
                       por_confirmar):
        if e.informacion:
            return ("Preséntala en la Plataforma Nacional de Transparencia "
                    "o en la Unidad de Transparencia de la institución"
                    + (", también al correo de «linea_para»." if linea_para
                       else "."))
        if e.recurso:
            return ("Preséntalo en la misma Unidad de Transparencia a la que "
                    "le pediste la información: ella lo manda a la autoridad "
                    "garante. Pregunta hoy hasta qué día puedes.")
        if e.por_corregir:
            return ("Todavía no lo envíes: trae una parte que puede "
                    "perjudicarte. Corrige el texto y vuelve a redactarlo.")
        if e.datos_de_menor:
            return ("Todavía no lo envíes: cuenta qué pasó sin nombre, edad, "
                    "grado, grupo ni domicilio de la niña, niño o "
                    "adolescente, y vuelve a redactarlo.")
        if e.va_aparte:
            return ("No lo mandes así: esta oficina atiende el servicio, no "
                    "lo que alguien le hace a otra persona. Eso se denuncia "
                    f"en: {e.va_aparte}; si pasa ahora, llama al 911. Para "
                    "pedir el servicio, haz otro escrito que no lo mencione.")
        if e.lo_recibe and "id" in para:
            return ("No lo entregues en la oficina que señalas. Lo puede "
                    f"recibir: {e.lo_recibe}. Pregunta ahí cómo presentarlo "
                    "y pide un folio.")
        if e.canalizado and not linea_para:
            return (f"Va a {para['institucion']}. {para['canal']} Pide un "
                    "folio." if para["canal"].endswith(".") else
                    f"Va a {para['institucion']}, por el contacto que te "
                    f"dieron: {para['canal']}. Pide un folio.")
        if "id" not in para and not e.canalizado:
            return ("Falta saber a qué institución va: contesta lo que dice "
                    "«preguntas» y vuelve a redactar, o usa "
                    "identificar_competencia con el municipio y el estado.")
        if linea_para:
            texto = "Pega «linea_para» en Para"
            texto += (" y «linea_cc» en CC, a la vista de todos."
                      if copiados else ".")
        else:
            texto = _sin_correo_para(para)
            if copiados:
                texto += (" Después manda copia a «linea_cc» y pon ahí ese "
                          "folio, para que sepan que ya lo entregaste.")
        if por_confirmar:
            texto += (" Los correos de «por_confirmar» no se han comprobado: "
                      "abre la página de cada uno y agrégalo a CC solo si "
                      "ahí dice lo mismo.")
        if sin_correo:
            texto += (" Quienes están en «sin_correo» no tienen un correo "
                      "que sirva: puedes llevarles copia por el canal que "
                      "se indica.")
        return texto

    @staticmethod
    def nombres_en_carta(con_copia):
        """Cargos e instituciones, sin correos ni nombres."""
        # Las que faltan se le explican a la persona, no en la carta.
        todas = sum(c["id"].startswith("sen-") for c in con_copia) >= 3
        nombres = []
        for entrada in con_copia:
            nombre = entrada["cargo"]
            if entrada["id"].startswith("sen-"):
                nombre = (f"Senadurías {de_estado(entrada['id'][4:6])}"
                          f"{'' if todas else ' con correo publicado'}")
            if nombre not in nombres:
                nombres.append(nombre)
        return nombres

    @staticmethod
    def explicar_copias(destinatarios, intensidad):
        """La parte de «estrategia» que habla de las copias."""
        con_copia = destinatarios["con_copia"]
        if not con_copia:
            return destinatarios.get("sin_copias_porque") or " ".join((
                "No hay correos confirmados para mandar copia.",
                destinatarios.get("falta_para_copiar", ""))).strip()
        quienes = "; ".join(DestinatariosMixin.nombres_en_carta(con_copia))
        para_que = {
            "cordial": "para su conocimiento y apoyo, no como reclamo",
            "recordatorio": "para que más oficinas puedan ayudar a "
                            "destrabarlo",
            "formal": "para que también quede ante quienes revisan"
                      if any("contraloria" in c["id"]
                             or c["id"] == "anticorrupcion"
                             for c in con_copia)
                      else "para que conste que ya lo pediste",
        }[intensidad]
        faltan = [c["cargo"] for c in destinatarios["sin_correo"]
                  if c.get("id", "").startswith("sen-")]
        nota = (" A la otra senaduría de tu estado hay que avisarle por el "
                "canal que está en «sin_correo»: no consta su correo."
                if len(faltan) == 1 else
                " A las otras senadurías de tu estado hay que avisarles por "
                "el canal que está en «sin_correo»: no constan sus correos."
                if faltan else "")
        return f"Lleva copia a: {quienes}, {para_que}.{nota}"
