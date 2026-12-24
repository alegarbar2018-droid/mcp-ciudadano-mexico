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
    del Senado, cartografía INE (SIGE8). Ya están 500 diputaciones y
    128 senadurías; faltan los distritos y congresos locales.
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
- **CONDUSEF:** bancos, tarjetas, seguros, Afore, créditos (tras reclamar
  en la UNE de la institución).
- **CNDH / comisión estatal:** abuso de autoridad y derechos humanos.
- **INE / instituto local:** credencial para votar y elecciones.
- **Transparencia:** solicitud de información al sujeto obligado que la
  tiene; si no responden, niegan o entregan incompleto, **recurso de
  revisión** ante la autoridad garante competente. A nivel federal hoy es
  **Transparencia para el Pueblo**; el INAI se extinguió en 2025 y no hay
  un sucesor único de todo: datos personales y garantes por poder/sector
  se cargan solo con fuente oficial. El garante estatal se carga por
  entidad cuando conste; mientras tanto, pendiente honesto.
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

## 5. Tono ciudadano: firme y respetuoso

Instrucciones sensatas, coherentes y profesionales. Nada de insultar.

- Mostrar **inconformidad** con hechos verificables, esperando **respuesta
  o solución**.
- Ubicación general, petición concreta, plazo/folio que se pide.
- Sin amenazas, insultos, descalificaciones ni spam.
- Escalamiento institucional: si no responden en el plazo informado, se
  sigue por contraloría/instancia competente citando el mismo folio.
- Presión institucional segura: directo → coadyuvante → control, un solo
  mensaje claro, solo cuentas institucionales verificadas, nunca cuentas
  personales ni handles adivinados.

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
- Distritos y diputaciones locales, cabildos, y correos de las diputaciones
  federales (§1).
- Titulares y correos de la mayoría de los municipios (§9): se completan con
  [verificacion-por-estado.md](verificacion-por-estado.md).
- Autoridad garante y plazos de transparencia de cada entidad (§2): mientras no
  consten en fuente oficial, se dicen pendientes.
- Cuánto puede durar una prórroga en transparencia federal: falta confirmarlo
  en fuente oficial.
- Réplica del piloto de Prados de Aragón en otras colonias (§4).
