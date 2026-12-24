# Guía ciudadana: 3 poderes, instancias, ubicación y tono

Este documento anota, bien redactado, cómo debe funcionar el MCP Ciudadano
de México. Es la memoria del proyecto: justo, transparente, imparcial y
open source. Sin datos personales ni secretos.

Es la meta, no un inventario de lo que ya existe. Lo que falta está al final,
en «Qué falta».

## 0. La emergencia va primero

Si alguien corre peligro, lo primero que se dice es que **llame al 911**. El
trámite va después. Otros teléfonos de ayuda se muestran solo si constan en una
fuente oficial con fecha. Ninguna lista reconoce todas las formas de pedir
ayuda: si el problema no se entiende, también se menciona el 911.

## 1. Los 3 poderes del lugar

Al hablar de un lugar (colonia, municipio/alcaldía, estado), el MCP muestra
los **3 poderes** de ese territorio, no solo el ejecutivo:

- **Ejecutivo:** ayuntamiento/alcaldía → gobierno estatal → Presidencia.
- **Legislativo:** cabildo/concejo → congreso estatal → Cámara de Diputados
  → Senado. Representación por territorio, sin inventar:
  - Diputado federal: sección electoral INE → distrito federal uninominal.
  - Senadores: entidad federativa (3 por entidad + representación proporcional).
  - Diputado local: distrito local de la entidad.
  - Nunca inferir al representante solo por colonia o municipio: un
    municipio puede partirse en distritos y secciones. Datasets oficiales:
    listado/perfiles de la Cámara de Diputados, directorio y datos abiertos
    del Senado, cartografía INE (SIGE8). Ya están 500 diputaciones
    federales, 128 senadurías y los 679 distritos locales; faltan los nombres
    de los congresos locales y de los cabildos, salvo Nezahualcóyotl.
  - Primero la autoridad responsable, luego quien representa al lugar. Según
    su cargo puede gestionar, supervisar, exhortar, presupuestar o legislar;
    no ejecuta obras ni da órdenes. El MCP explica eso y redacta la petición de apoyo, con el folio
    del reporte previo. Sin partido ni preferencias.
- **Judicial:** poder judicial/tribunal superior estatal → Suprema Corte.
  Delitos se denuncian en fiscalía; defensa gratuita en defensoría pública.

Cada perfil trae titular verificado o `pendiente_verificacion`, rol,
secretario particular/oficialía cuando consta en fuente oficial, correo
institucional verificado o pendiente, fuente y fecha. Nada inventado.

## 2. Instancias según el problema

Además del responsable directo, el MCP sugiere la instancia competente:

- **PROFECO:** compras, garantías, publicidad engañosa, proveedores.
- **CONDUSEF:** bancos, tarjetas, seguros, Afore, créditos. La persona elige
  si reclama ante la unidad de atención (UNE) de su institución o ante la
  CONDUSEF, que recomienda empezar por la UNE.
- **CNDH / comisión estatal:** abuso de autoridad y derechos humanos.
- **INE / instituto local:** credencial para votar y elecciones.
- **Transparencia:** solicitud de información al sujeto obligado que la
  tiene; si no responden, niegan o entregan incompleto, **recurso de
  revisión** ante la autoridad garante competente. A nivel federal hoy es
  **Transparencia para el Pueblo**; el INAI se extinguió en 2025 y no hay
  un sucesor único de todo.
  - **Si no publican o no contestan**, `reclamar_transparencia` redacta el
    escrito y dice dónde se presenta, hasta cuándo y qué sigue. Son dos
    caminos: la **denuncia por falta de publicación** (artículos 88 a 101 de la
    Ley General de Transparencia; en cualquier momento y con nombre opcional) y
    el **recurso de revisión** (artículos 144 a 160; 15 días). El recurso se
    puede dejar en la misma Unidad de Transparencia, que debe turnarlo a más
    tardar al día siguiente. Si no dan la razón, sigue el amparo; si es dinero
    federal, también la inconformidad (artículos 161 a 164).
  - **Quién revisa** (artículo 3, fracciones III a V):

    | Si la información es de | La revisa |
    |---|---|
    | Gobierno federal | Transparencia para el Pueblo |
    | Gobierno del estado y sus municipios | La contraloría del estado |
    | Congreso federal o estatal | Su contraloría interna |
    | Poder Judicial de la Federación | Su órgano de control y disciplina |
    | Poder judicial del estado | Su contraloría interna |
    | Organismos autónomos | Su órgano interno de control |

    Un estado que aún no armoniza su ley conserva su instituto (transitorio
    décimo noveno). Por eso solo se nombra a la autoridad estatal si consta en
    una fuente oficial (`entidades` en `reclamos.json`). Hoy solo está el
    **Estado de México**: el INFOEM se extinguió y sus sistemas pasaron a la
    Secretaría de la Contraloría
    ([Gaceta del 2 de octubre de 2026](https://infoem.org.mx/doc/oct021d.pdf)).
    No consta si ya recibe estos reclamos ni a quién alcanza la suspensión de
    plazos, y la herramienta lo dice.
  - **Si no se sabe quién atiende o cuál es su correo**, primero se investiga:
    `solicitar_directorio` dice qué área confirmar, dónde buscar y qué cuenta
    como prueba (una página oficial abierta, con el puesto y vigente; no basta
    el resumen de un buscador ni un correo deducido). El servidor no navega:
    busca el asistente o la persona. Si no queda claro, la misma herramienta
    redacta la solicitud de transparencia. El directorio es público en
    los tres niveles de gobierno (artículo 65, fracción VI, de la Ley General
    de Transparencia). Solo se piden datos del cargo, nunca los personales, y
    la carta de la persona no espera la respuesta: va dirigida al cargo.
  - **Antes de pedir algo por transparencia, se revisa el sitio oficial
    completo**: `investigar_sitio_oficial` da las secciones que hay que abrir
    según sea municipio, alcaldía, estado, congreso o dependencia federal, y
    qué sacar de cada una. Más en [investigar-un-sitio.md](investigar-un-sitio.md).
- **Contralorías / ASF / Anticorrupción:** corrupción y gasto público.
- **Fiscalías:** delitos. **Defensorías:** PRODECON (contribuyente), IFDP
  (defensa pública federal), PROFEDET (laboral), CONAMED (queja médica).
- **Sectoriales:** CONAGUA (aguas nacionales), CFE (electricidad), CRT
  (telecomunicaciones; consumo telecom va a PROFECO), PROFEPA (ambiente),
  COFEPRIS (riesgos sanitarios), IMSS/ISSSTE (derechohabiencia).

## 3. Correos: prioridad de verificación

Lo que más ayuda es un correo que sí exista. Regla dura:

- Solo correo **institucional publicado en fuente oficial** (directorio,
  transparencia, oficialía de partes, secretaría particular, atención
  ciudadana), con **URL exacta y fecha de verificación**.
- **Nunca** correos personales, nunca patrones inferidos
  (`presidencia@…` adivinado), nunca correos de terceros sin constancia.
- Si el correo es de un área específica (transparencia, quejas,
  farmacovigilancia), se marca como tal; no se presenta como oficialía
  general.
- Secretario particular y oficialía se cargan cuando constan en directorio
  oficial; si no, pendiente.

## 4. Ubicación con permiso (Muse + MCP) y modelo Prados

Al reportar, Muse confirma la ubicación **con permiso** de la persona:
colonia, municipio/alcaldía, código postal y, si la persona quiere, pin o
coordenadas exactas para enrutar bien (territorio, distrito, responsables
de los 3 poderes, instancias y correo verificado).

- Lo público se agrega por **colonia/municipio**. Nunca domicilio exacto
  sin consentimiento; coordenadas solo para enrutar, no para publicar.
- **Prados de Aragón (Nezahualcóyotl, CP 57179) es el piloto replicable:**
  GIS con INEGI/OSM, calles reales, ficha del punto con información
  pública (calle cercana, parque/equipamiento, manzana aproximada, AGEB,
  lugares cercanos) y responsables por tema. El modelo se replica por
  fases a otras colonias/municipios con las mismas reglas: geometría real,
  fuentes abiertas, límites honestos (polígono postal ≠ límite legal;
  clave catastral/propietario no disponible en datos abiertos).

## 5. Tono ciudadano: primero invitar, luego insistir

Quien recibe una exigencia suele defenderse; quien ve una oportunidad ayuda.
Por eso el primer escrito invita a resolver y el tono sube solo si hace falta.

| Escalón | Cuándo | Cómo |
|---|---|---|
| Cordial | Primer escrito | «Solicito su apoyo» y una frase de qué mejoraría |
| Recordatorio | No han contestado | Igual de amable, con folio y fecha |
| Formal | Venció un plazo o lo negaron | Directo, con la ley al principio |

- El beneficio es concreto, creíble y en condicional («ayudaría a prevenir
  accidentes»). Sin cifras ni hechos inventados. Lo redacta el asistente para
  ese caso («que las niñas lleguen sin rodear»); si falta, hay una frase por
  tema. Una propuesta «beneficiaría a» alguien; no lo «afecta».
- Un «casi choco» no es un accidente: solo se dice «otro» si ya hubo uno.
- Sin halagos falsos ni promesas de votos, dinero o publicidad. Un derecho no
  se pide como favor: siempre se piden folio y respuesta por escrito.
- Abusos, corrupción, violencia, discriminación, delitos, desapariciones y
  salud: escrito sobrio, sin frase de beneficio. Lo que falta para cualquiera
  («en el centro de salud no hay medicina») sí va amable y con copias; «no me dan
  mi medicina» es personal. Las solicitudes de información son neutras.
- Un delito, un abuso o el miedo a que se sepa quién avisó cuentan aunque el
  tema sea otro (una casa donde venden droga, un chofer que toca a alguien).
  Se pregunta si quiere dar su nombre y se avisa que el escrito no es una
  denuncia penal.
- La gente lo cuenta con rodeos y ninguna lista los reconoce todos. Por eso hay
  tres barreras: lo que el texto dice; la duda, cuando alguien le hace algo a
  otra persona (se pregunta antes de copiar a nadie), y la marca `delicado`
  del asistente, que es la más importante: sin decidirla no se redacta nada.
- En un asunto delicado se pregunta primero: ¿quieres contarlo a la autoridad o
  solo pedir lo que necesitas? Quien lo hizo podría deducir quién habló. Si solo
  quieres el trámite, lo delicado no va en la carta ni se guarda.
- El caso guarda ese peligro y esa marca: todos sus seguimientos los respetan.
- Un golpe o una venta de droga no se cuentan al área de alumbrado: van a la
  fiscalía, y el servicio se pide en otro escrito.
- Si señala a una autoridad, se dice ante quién presentarlo: nunca en su misma
  oficina.
- Ubicación general, petición concreta, plazo/folio que se pide.
- Sin amenazas, insultos, descalificaciones ni spam.
- Escalamiento institucional: si no responden en el plazo informado, se
  sigue por contraloría/instancia competente citando el mismo folio.
- Presión institucional segura: directo → coadyuvante → control, un solo
  mensaje claro, solo cuentas institucionales verificadas, nunca cuentas
  personales ni handles adivinados.

### Cómo se redacta

- La persona cuenta el problema como pueda, por voz o con faltas. Nunca se le
  pide saber leyes ni redactar. El asistente pregunta de una en una.
- Los hechos son los suyos: se aclaran, no se agregan. Lo que no se sabe se
  omite; solo quedan entre corchetes nombre, medio de respuesta y lugar.
- Es una carta, no un formulario: párrafos cortos y sin etiquetas. El pedido va
  en la primera frase; siguen los hechos con lugar y tiempo; luego una frase de
  qué mejoraría; y al final se agradecen el folio, la fecha estimada y una
  respuesta por escrito, con su base legal en la misma frase.
- Solo se numera si hay varias cosas que pedir, tres como máximo.
- El asunto lo redacta el asistente con los hechos: específico y sin alarmar.
  Nunca es la frase cruda de la persona.
- Solo se ofrecen fotos si la persona dijo que las tiene.

Modelo aprobado:

> Asunto: Un bache que se puede resolver antes de que cause otro accidente
>
> Solicito su apoyo para reparar un bache en [calle y colonia]. Lleva unos tres
> meses y una señora ya se cayó ahí.
>
> Atenderlo ahora ayudaría a evitar otro accidente y sería una mejora que toda
> la cuadra notaría. Puedo enviar fotos y confirmar cuando quede listo.
>
> Le agradeceré que me comparta el folio, la fecha estimada y una respuesta por
> escrito, con base en el artículo 8o. constitucional.

- Solo se citan normas de `fundamentos.json` que aplican a ese tema y nivel.
- `documentos_publicos.json` guarda documentos que la autoridad ya publicó: un
  compromiso que se le puede recordar, lo que está obligada a tener en su
  página y formatos de vigilancia vecinal. Solo entra lo que alguien abrió y
  leyó, con cita, enlace y fecha. Hoy solo hay de Nezahualcóyotl. Se ofrecen
  aparte: la carta no cambia si la persona no los agrega, y no salen en delitos
  ni asuntos delicados.
- Si se cuenta de una obra o de un programa social, se explica la contraloría
  social: vecinas y vecinos que se organizan para vigilarlo. La ley federal la
  respalda en programas sociales y en obras del fondo de infraestructura
  social; en las demás depende de cada estado, y así se dice.
  Si no consta ninguna, basta el derecho de petición (artículo 8o.).
- Se lee a la persona con palabras sencillas y se pide su visto bueno.
- Un insulto o una amenaza no se copia al escrito: queda «[cuenta aquí qué
  pasó]», no se llenan las líneas para enviarlo y se le dice por qué. El
  asistente redacta los hechos que sí sirven. De las ofertas de votos y los
  gritos en mayúsculas solo se avisa.
- Posible abuso a una niña, niño o adolescente: primero 911 si hay peligro,
  denuncia en la fiscalía, no enfrentar ni interrogar, no borrar mensajes y
  procuraduría de protección. El escrito va después y sin datos que lo
  identifiquen.
- No se afirma nada que no conste: ni que ya había escrito, ni qué artículo se
  violó. Una palabra parecida no basta para citar una ley.
- Pedir datos propios o de un familiar (un expediente, una pensión) es otro
  trámite: acceso a datos personales, no información pública.
- El seguimiento cuida lo mismo que el primer escrito: lo que se agrega después
  también pasa por los filtros, y una emergencia se dice antes que el texto.
- Si la mandaron a otra oficina, lo que sigue es un primer escrito para esa,
  cordial, que dice qué día la mandaron.
- Una mordida de animal empieza por la salud: lavar la herida e ir hoy a una
  unidad de salud.
- El seguimiento se entiende solo: repite qué pasó, dónde y qué se pidió.

### A quién se copia

- Las peticiones salen con copia visible, de 3 a 6 correos cuando los hay: la
  autoridad responsable, quien la coordina o apoya y quienes representan al
  lugar. El recordatorio suma a la dependencia del ramo; el formal, al órgano
  de control.
- Si se escribe a una diputación o a un congreso, que rara vez publican correo,
  se copia también a las senadurías del estado.
- Las senadurías del estado van todas, sin mirar partido. A una diputación se
  copia solo si se sabe cuál es; si hay varias, se pide la sección.
- Solo correos verificados y hechos para ese uso. Los dudosos se muestran
  aparte y nunca se deduce uno.
- Asuntos personales o delicados: sin copias, salvo que la persona las quiera.
  Tampoco si el texto trae un dato personal, hasta que se quite.
- Si la queja es contra quien tiene a cargo a una hija o un hijo, se pregunta
  antes de sumar copias.
- En un caso de corrupción no se copia a la jefatura ni al cabildo.
- Si la autoridad no tiene correo, las copias siguen: se entrega primero en la
  oficialía de partes y se pone ese folio en la copia. De cada destinatario se
  dice la institución y el canal.
- Siempre se avisa que quien recibe copia ve el nombre y todo el texto.

## 6. Comunidad que califica, preguntando al usuario

El asistente de cada persona puede calificar ideas, propuestas, casos y
resultados **a nombre de su usuario, preguntándole antes**:

- Detecta algo calificable y pregunta: “¿Quieres calificar esto?”.
- La persona aprueba el puntaje y el texto exacto antes de guardarlos o
  publicarlos.
- Se publica agregado, sin datos personales, mismas reglas para todos.
- Cuenta pública: ideas mejor calificadas, instituciones que mejor/peor
  responden, resultados validados por ciudadanos.

**Hoy** solo existe la primera parte: `calificar_caso` guarda la calificación
en la base local de cada persona. Publicarla y compararla entre personas
requiere una base compartida, una forma de evitar cuentas falsas y control de
abuso. Mientras no existan, no se presenta ninguna calificación como opinión
de la comunidad.

## 7. Seguridad del ciudadano y cuenta pública

- No se envían mensajes a autoridades sin aprobación humana del texto exacto.
- En el borrador van solo los datos necesarios: hecho, ubicación general,
  petición y canal oficial. Evitar INE, domicilio exacto, teléfono personal
  y datos de terceros salvo que el trámite los exija.
- **Cuenta pública y transparente:** enviados, con folio, respondidos,
  resueltos y vencidos, por institución/nivel/tema/territorio agregado.
  Un acuse automático o acuse con folio **no** cuenta como respuesta.
- Que la autoridad emita una resolución no significa que el problema se haya
  resuelto: eso lo confirma la persona.
- La cuenta abarca solo los casos de cada instalación. El servidor público no
  guarda casos y debe decirlo, en lugar de mostrar ceros.
- Mismas definiciones y métricas para todas las instituciones y partidos.

## 7.1 Deber ser aprendido de casos reales

El asistente no debe esperar a que el ciudadano promedio corrija el proceso.
`crear_borrador` y `reclamar_transparencia` devuelven `deber_ser`:

- **Parque o espacio público:** evidencia con fotos actuales, mapa marcado y
  ficha del predio o punto; propuesta e estimación como posible solución a
  consideración. La ciudadanía investiga y propone; la autoridad valida,
  decide obras, fases y presupuesto oficial, inspecciona y responde con
  folio y fecha.
- **Para/CC/escalamiento:** Para al responsable directo, CC a coadyuvantes
  relevantes y escalamiento a control citando el mismo folio. Solo correos
  institucionales verificados; sin verificar, `pendiente_verificacion`.
- **Transparencia sin bloqueo:** pedir información tal como obre en archivos
  o sistemas, no tablas ad hoc; delimitar periodo y corte; liga directa si
  está publicada; áreas buscadas y acuerdo de inexistencia si aplica. Una
  petición grande se divide: expediente específico, presupuesto/gasto,
  planeación/cartera y relación de contratos primero, facturas puntuales
  después, para evitar consulta directa.
- **SAIMEX y portales:** anticipar que la persona puede no tener cuenta.
  Registro nuevo con correo de notificación elegido por ella, aviso de
  privacidad explicado y contraseña solo por flujo seguro, nunca en chat.
  Seudónimo solo si el flujo lo permite; no prometer anonimato si queda
  nombre real. Cada solicitud dividida lleva su folio y su fecha oficial.
- **Plazos y escalamiento:** confirmar inhábiles y suspensiones, prevención
  o aclaración, prórroga avisada, recurso de revisión con folio y, si el
  incumplimiento persiste, denuncia ante autoridad garante y fiscalía cuando
  aplique, con evidencia.

## 8. Jev / OpenRouter con catálogo

Solo actúa en la herramienta `catalogo_jev`; `identificar_competencia` y el
sitio usan reglas y no mandan tu texto a ninguna IA.

Jev (TypeSafe, `typesafe/jev-1.16` vía OpenRouter) decide tema, nivel,
urgencia y riesgo con preguntas Choice/Score/Noul acotadas. El catálogo
verificado pone funcionario, rol, contacto y fuente: **Jev no inventa
personas ni correos**. Sin llave, con error o baja confianza, fallback por
palabras clave. La llave vive solo en variable de entorno; nunca en repo
o chat. El servidor público no la usa aunque exista, salvo que quien lo opera lo
autorice aparte (`MCP_JEV_REMOTO=1`), porque cualquiera podría gastar su saldo.

## 9. Cobertura nacional honesta por fases

Estructura nacional completa no es lo mismo que catálogo completo:

- Federal, 32 estados, 2,478 municipios/alcaldías INEGI y colonias piloto
  como nodos territoriales.
- Titulares, correos, fotos y cuentas solo verificados; el resto es
  `pendiente_verificacion`, con conteos reales vs pendientes por nivel y
  estado en `cobertura_catalogo`.
- Prioridad de llenado: capitales y municipios grandes, congresos y
  judiciarios estatales, secretarías estatales por tema, instancias
  federales, representantes legislativos por territorio y correos
  institucionales verificados.

## 10. Qué falta

- Cuenta pública y calificaciones compartidas entre personas (§6 y §7).
- Nombres de las diputaciones locales y de los cabildos (salvo
  Nezahualcóyotl), y 168
  correos de diputaciones federales (§1); los otros 332 están por confirmar.
  Los distritos locales ya están.
- Titulares y correos de la mayoría de los municipios (§9): se completan con
  [verificacion-por-estado.md](verificacion-por-estado.md).
- Autoridad garante y plazos de transparencia de cada entidad (§2; solo está la
  autoridad del Estado de México, sin confirmar plazos): mientras no
  consten en fuente oficial, se dicen pendientes.
- Réplica del piloto de Prados de Aragón en otras colonias (§4).
