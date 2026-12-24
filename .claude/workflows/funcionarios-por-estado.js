export const meta = {
  name: 'funcionarios-por-estado',
  description: 'Varios agentes Haiku por estado buscan titulares y correos en fuentes oficiales y otros abren cada fuente para confirmarlos',
  whenToUse: 'Para revisar o completar el catálogo de funcionarios. args = {hoy: "AAAA-MM-DD", abrir: true, lotes: [...]} con el indice.json de scripts/lista_trabajo_funcionarios.py. abrir: true exige una red que llegue a sitios gob.mx; sin abrir solo salen candidatos',
  phases: [{ title: 'Descubrir', detail: 'agentes con pocos registros cada uno abren páginas oficiales y revisan licencias', model: 'haiku' },
    { title: 'Verificar', detail: 'otro agente intenta refutar cada dato con esa u otra fuente oficial; solo con abrir: true', model: 'haiku' }],
}
const nul = t => ({ type: [t, 'null'] })
// Los mismos usos que USOS_EMAIL en scripts/fuentes.py; una prueba los compara.
const USOS = ['titular', 'secretaria_particular', 'atencion_ciudadana', 'general', 'transparencia', 'quejas_oic', 'denuncia', 'tema_especifico', 'buzon_web']
const USO = { type: ['string', 'null'], enum: [...USOS, null] }
const REGLA_USO = `email_uso: para qué sirve el correo según el texto de esa misma página: ${USOS.join(', ')}. Si la página no lo dice, null: no lo deduzcas de la dirección.`
const REGLA_FECHA = 'AAAA-MM-DD, o solo el año si es lo único que muestra; null si no consta. No uses la fecha de hoy ni el periodo de gobierno.'
const SALIDA = {
  type: 'object', required: ['registros'],
  properties: { registros: { type: 'array', items: {
    type: 'object',
    required: ['id', 'veredicto', 'titular', 'rol', 'fuente_url', 'fecha_fuente', 'cita', 'vigente_hasta', 'fuentes_alternas', 'relevo', 'email', 'email_fuente_url', 'email_cita', 'email_uso', 'nota'],
    properties: {
      id: { type: 'string' },
      fuentes_alternas: { type: 'array', items: { type: 'string' } },
      relevo: { type: 'string' },
      veredicto: { type: 'string', enum: ['confirma', 'cambio', 'nuevo', 'contradictorio', 'no_encontrado'] },
      titular: nul('string'), rol: nul('string'),
      fuente_url: nul('string'), fecha_fuente: nul('string'), cita: nul('string'), vigente_hasta: nul('string'),
      email: nul('string'), email_fuente_url: nul('string'), email_cita: nul('string'), email_uso: USO,
      telefono: nul('string'), sitio: nul('string'), nota: nul('string'),
    } } } },
}
const AL_FALLAR = 'Si una página no abre, prueba con y sin "www." y luego OTRA página oficial. Si es un PDF que llega sin texto, ábrelo con Read (pages) en el archivo que guardó WebFetch. No evadas bloqueos ni desactives la seguridad de la conexión.'
const prompt = l => `Revisas el catálogo de funcionarios públicos de ${l.estado}, México. Hoy es ${args.hoy}.
Lee ${l.ruta}: trae lo que hoy dice el catálogo. Devuelve UN registro de salida por cada id de tu lista, con el mismo id.
Trabaja SOLO estos ids: ${l.ids.join(', ')}. No escribas archivos.
Herramientas: WebSearch, mode "standard"${args.abrir ? ', y WebFetch' : ''} (si no están cargadas: ToolSearch "select:WebSearch${args.abrir ? ',WebFetch' : ''}").${args.abrir ? '' : ' Esta sesión no puede abrir páginas: no intentes WebFetch ni curl y apóyate solo en los resultados de búsqueda.'}

Qué buscar: quién ocupa HOY el cargo (presidencia municipal, gubernatura, secretaría, presidencia del congreso o del tribunal) y el correo institucional publicado de esa oficina.

Pasos para CADA registro:
1. Localiza el sitio oficial (campo sitio si existe, o búscalo con allowed_domains ["gob.mx"]; repite sin filtro si no sale nada).${args.abrir ? `
2. ABRE páginas antes de proponer un nombre. Empieza por directorio, gabinete, cabildo, ayuntamiento o contacto; luego boletines recientes. Un resumen de búsqueda no basta. ${AL_FALLAR}` : `
2. Compara varios resultados: directorio, gabinete, cabildo y boletines recientes.`}
3. Busca el relevo ANTES de proponer: "<cargo> <lugar> licencia suplente rinde protesta 2026" y "<nombre> licencia". Escribe en relevo qué buscaste y qué salió. Si la persona dejó el cargo, propone a quien lo ejerce hoy, no a quien fue electo.
4. Da en fuentes_alternas hasta 3 URL oficiales más que nombren a la misma persona en el cargo; [] si no hay.
5. Busca el correo aunque no encuentres titular: son datos independientes.

Reglas duras:
- Prohibido responder de memoria. Sin página o resultado que lo diga: veredicto "no_encontrado" y titular null. "No encontrado" es una respuesta correcta; inventar no lo es.
- fuente_url y email_fuente_url: copia exacta de una URL que apareció en tus resultados o que abriste. Prefiere sitio oficial (gob.mx, congreso, poder judicial, gaceta, periódico oficial, instituto electoral). Si solo hay prensa o Wikipedia, úsala y dilo en nota.
- cita: el fragmento del resultado que nombra a la persona Y su cargo. fecha_fuente: fecha de ese documento: ${REGLA_FECHA}
- vigente_hasta: último día del encargo (AAAA-MM-DD), solo si la misma página publica la fecha completa; si no, null: no la calcules. Búscala siempre en los congresos, porque la mesa directiva rota.
- Vigencia: las administraciones municipales no empiezan igual en todos los estados (algunas renovaron en 2025 o 2026). Un documento de la administración anterior no sirve. Prefiere fuentes de los últimos 6 meses o un directorio vigente. Si solo hay un documento viejo pero de la administración actual y no encontraste relevo, propón el nombre y dilo en nota: otro agente decide si basta. Si dos fuentes chocan: "contradictorio" y explica en nota.
- email: solo si el correo aparece literal en un resultado, institucional y de esa oficina. Nunca deducirlo por patrón ni usar gmail/hotmail/outlook/yahoo. Si es de un área (transparencia, oficialía), dilo en nota.
- ${REGLA_USO}
- Nada de vida privada, partido político, domicilio o teléfono particular. En nota habla solo de vigencia y fuentes: nunca de denuncias, procesos penales ni acusaciones contra nadie.
- cita es texto literal del resultado, no una paráfrasis; si no tienes texto literal, null.
veredicto: "confirma" si coincide con titular_catalogo; "cambio" si hoy es otra persona; "nuevo" si el catálogo no tenía titular.`

const VEREDICTOS = {
  type: 'object', required: ['registros'],
  properties: { registros: { type: 'array', items: {
    type: 'object', required: ['id', 'titular_verificado', 'titular_fuente', 'titular_fecha', 'titular_cita', 'vigencia', 'vigencia_motivo', 'vigente_hasta', 'vigente_hasta_cita', 'email_verificado', 'email_fecha', 'email_cita', 'email_uso', 'motivo'],
    properties: {
      id: { type: 'string' },
      titular_verificado: { type: 'boolean' }, titular_fuente: nul('string'), titular_fecha: nul('string'), titular_cita: nul('string'),
      vigencia: { type: 'string', enum: ['vigente', 'en_duda', 'sustituido'] }, vigencia_motivo: { type: 'string' },
      vigente_hasta: nul('string'), vigente_hasta_cita: nul('string'),
      email_verificado: { type: 'boolean' }, email_fuente: nul('string'), email_fecha: nul('string'), email_cita: nul('string'), email_uso: USO,
      motivo: { type: 'string' },
    } } } },
}
const promptVerificar = (l, regs) => `Verificas candidatos para el catálogo de funcionarios públicos de ${l.estado}, México. Hoy es ${args.hoy}. Otro agente los propuso y puede estar equivocado: tu trabajo es intentar refutarlos.
Herramientas: WebFetch y WebSearch (si no están cargadas: ToolSearch "select:WebFetch,WebSearch"). No escribas archivos.
Por cada registro con titular:
1. Abre fuente_url. Si no abre, no se lee o no sirve, abre las de fuentes_alternas y, si hace falta, busca otra página OFICIAL del mismo cargo. ${AL_FALLAR}
2. Haz al menos una búsqueda propia de relevo: "<nombre> licencia", "<cargo> <lugar> suplente rinde protesta 2026".
- vigencia: "sustituido" si alguien más ejerce el cargo hoy; "en_duda" si la única página es vieja (más de 6 meses y sin ser un directorio vigente) o si las fuentes chocan; "vigente" en otro caso. Explica en vigencia_motivo, solo sobre fechas y fuentes.
- titular_verificado = true solo si una página oficial que TÚ abriste nombra a esa persona en ese cargo. titular_fuente = URL exacta de esa página; titular_cita = su texto literal con el nombre completo. titular_fecha = fecha de ese documento: ${REGLA_FECHA}
- vigente_hasta = último día del encargo (AAAA-MM-DD), solo si titular_fuente publica la fecha completa; vigente_hasta_cita = su texto literal con esa fecha. Si no, null en los dos: no la calcules ni copies la del candidato. Búscala siempre en los congresos, porque la mesa directiva rota.
Por cada registro con email: abre email_fuente_url o, si falla, la página oficial de contacto.
- email_verificado = true solo si la página abierta muestra ese correo literal, institucional y de esa oficina. email_fuente = su URL; email_cita = su texto. email_fecha = fecha de ese documento: ${REGLA_FECHA}
- ${REGLA_USO}
- Si el documento es de un año anterior, busca una página más reciente. Si no la hay, da su fecha real: una persona decidirá.
- Si no lo menciona, es de otra administración o tienes duda: false y explica en motivo. Nunca completes de memoria ni con el texto del propio candidato.
Devuelve un registro por cada id.
Candidatos: ${JSON.stringify(regs)}`

// Los modelos a veces agregan u omiten registros: se compara contra los ids del lote.
// Algunas URL de documentos traen espacios sin codificar.
const limpiaUrl = u => u ? u.trim().replace(/ /g, '%20') : u
const depurar = (r, l) => {
  if (!r) return { registros: null, faltantes: l.ids }
  const vistos = new Set()
  const registros = r.registros.filter(x => l.ids.includes(x.id) && !vistos.has(x.id) && vistos.add(x.id))
    .map(x => ({ ...x, fuente_url: limpiaUrl(x.fuente_url), email_fuente_url: limpiaUrl(x.email_fuente_url) }))
  const faltantes = l.ids.filter(id => !vistos.has(id))
  if (registros.length < r.registros.length || faltantes.length)
    log(`${l.parte}: ${r.registros.length - registros.length} registros ajenos o repetidos descartados, ${faltantes.length} faltantes`)
  return { registros, faltantes }
}
const descubrir = l => agent(prompt(l), { label: `${l.clave} ${l.estado} · ${l.parte.slice(3)}`, phase: 'Descubrir', model: 'haiku', schema: SALIDA })
  .then(r => ({ lote: l.parte, estado: l.estado, ...depurar(r, l) }))
const verificar = async (r, l) => {
  if (!args.abrir || !r.registros) return r
  const regs = r.registros.filter(x => (x.fuente_url && x.titular) || (x.email_fuente_url && x.email))
  if (!regs.length) return r
  const v = await agent(promptVerificar(l, regs), { label: `verifica ${l.parte}`, phase: 'Verificar', model: 'haiku', schema: VEREDICTOS })
  const porId = Object.fromEntries((v ? v.registros : []).map(x => [x.id, x]))
  return { ...r, registros: r.registros.map(x => combinar(x, porId[x.id])) }
}
// Sin veredicto = sin verificar. La URL final es la que abrió el verificador,
// para que la cita y la fuente sean de la misma página.
const combinar = (x, v) => {
  if (!v) return { ...x, verificacion: null }
  const titularOk = v.titular_verificado && v.vigencia === 'vigente' && !!v.titular_fuente
  const emailOk = v.email_verificado && !!(v.email_fuente || x.email_fuente_url)
  return {
    ...x,
    fuente_url: titularOk ? limpiaUrl(v.titular_fuente) : x.fuente_url,
    fuente_propuesta: x.fuente_url,
    vigente_hasta: v.vigente_hasta,
    email_fuente_url: emailOk && v.email_fuente ? limpiaUrl(v.email_fuente) : x.email_fuente_url,
    // Si los dos agentes no coinciden, el uso no consta.
    email_uso: v.email_uso === x.email_uso ? x.email_uso : null,
    nota: [x.nota, v.vigencia !== 'vigente' ? `${v.vigencia}: ${v.vigencia_motivo}` : null, v.motivo].filter(Boolean).join(' | ') || null,
    verificacion: { ...v, titular_verificado: titularOk, email_verificado: emailOk },
  }
}
// Con muchos registros un agente deja de abrir páginas: grupos chicos.
const POR_AGENTE = args.por_agente || 5
const partes = args.lotes.flatMap(l => Array.from({ length: Math.ceil(l.ids.length / POR_AGENTE) }, (_, i) => {
  const ids = l.ids.slice(i * POR_AGENTE, (i + 1) * POR_AGENTE)
  return { ...l, ids, registros: ids.length, parte: `${l.lote}.${i + 1}` }
}))

log(`${args.lotes.length} lotes, ${args.lotes.reduce((s, l) => s + l.registros, 0)} registros; ${args.abrir ? 'con' : 'SIN'} apertura de fuentes`)
const res = await pipeline(partes, descubrir, verificar)
const out = res.map((r, i) => r || { lote: partes[i].parte, estado: partes[i].estado, registros: null })
const fallidos = out.filter(r => !r.registros).map(r => r.lote)
if (fallidos.length) log(`Sin resultado: ${fallidos.join(', ')}`)
return out
