export const meta = {
  name: 'funcionarios-por-estado',
  description: 'Varios agentes Haiku por estado buscan titulares y correos en fuentes oficiales y otros abren cada fuente para confirmarlos',
  whenToUse: 'Para revisar o completar el catálogo de funcionarios. args = {hoy: "AAAA-MM-DD", lotes: [...]} con el indice.json de scripts/lista_trabajo_funcionarios.py. abrir: true exige una red que llegue a sitios gob.mx; sin abrir solo salen candidatos',
  phases: [{ title: 'Descubrir', detail: 'un agente por lote (estatal y municipal) de cada estado', model: 'haiku' },
    { title: 'Verificar', detail: 'otro agente abre cada URL citada; solo con abrir: true', model: 'haiku' }],
}
const nul = t => ({ type: [t, 'null'] })
const SALIDA = {
  type: 'object', required: ['registros'],
  properties: { registros: { type: 'array', items: {
    type: 'object',
    required: ['id', 'veredicto', 'titular', 'rol', 'fuente_url', 'fecha_fuente', 'cita', 'email', 'email_fuente_url', 'email_cita', 'nota'],
    properties: {
      id: { type: 'string' },
      veredicto: { type: 'string', enum: ['confirma', 'cambio', 'nuevo', 'contradictorio', 'no_encontrado'] },
      titular: nul('string'), rol: nul('string'),
      fuente_url: nul('string'), fecha_fuente: nul('string'), cita: nul('string'),
      email: nul('string'), email_fuente_url: nul('string'), email_cita: nul('string'),
      telefono: nul('string'), sitio: nul('string'), nota: nul('string'),
    } } } },
}
const prompt = l => `Revisas el catálogo de funcionarios públicos de ${l.estado}, México. Hoy es ${args.hoy}.
Lee ${l.ruta}: trae ${l.registros} registros con lo que hoy dice el catálogo. Devuelve UN registro de salida por cada uno, con el mismo id.
Usa la herramienta WebSearch (si no está cargada: ToolSearch "select:WebSearch"), mode "standard", al menos una búsqueda por registro; prueba allowed_domains ["gob.mx"] y repite sin ese filtro si no sale nada. ${args.abrir ? 'Puedes abrir páginas con WebFetch para confirmar.' : 'Esta sesión no puede abrir páginas: no intentes WebFetch ni curl.'} No escribas archivos.

Qué buscar: quién ocupa HOY el cargo (presidencia municipal, gubernatura, secretaría, presidencia del congreso o del tribunal) y el correo institucional publicado de esa oficina.

Reglas duras:
- Prohibido responder de memoria. Sin resultado de búsqueda que lo diga: veredicto "no_encontrado" y titular null. "No encontrado" es una respuesta correcta; inventar no lo es.
- fuente_url y email_fuente_url: copia exacta de una URL que apareció en tus resultados. Prefiere sitio oficial (gob.mx, congreso, poder judicial, gaceta, periódico oficial, instituto electoral). Si solo hay prensa o Wikipedia, úsala y dilo en nota.
- cita: el fragmento del resultado que nombra a la persona Y su cargo. fecha_fuente: fecha o año del documento, null si no consta.
- Vigencia: las administraciones municipales no empiezan igual en todos los estados (algunas renovaron en 2025 o 2026). Un documento de la administración anterior no sirve. Busca licencias, suplencias, renuncias o fallecimientos de 2026. Si dos fuentes chocan: "contradictorio" y explica en nota.
- email: solo si el correo aparece literal en un resultado, institucional y de esa oficina. Nunca deducirlo por patrón ni usar gmail/hotmail/outlook/yahoo. Si es de un área (transparencia, oficialía), dilo en nota.
- Nada de vida privada, partido político, domicilio o teléfono particular. En nota habla solo de vigencia y fuentes: nunca de denuncias, procesos penales ni acusaciones contra nadie.
- cita es texto literal del resultado, no una paráfrasis; si no tienes texto literal, null.
veredicto: "confirma" si coincide con titular_catalogo; "cambio" si hoy es otra persona; "nuevo" si el catálogo no tenía titular.`

const VEREDICTOS = {
  type: 'object', required: ['registros'],
  properties: { registros: { type: 'array', items: {
    type: 'object', required: ['id', 'titular_verificado', 'titular_cita', 'email_verificado', 'email_cita', 'motivo'],
    properties: {
      id: { type: 'string' },
      titular_verificado: { type: 'boolean' }, titular_cita: nul('string'),
      email_verificado: { type: 'boolean' }, email_cita: nul('string'),
      motivo: { type: 'string' },
    } } } },
}
const promptVerificar = (l, regs) => `Verificas candidatos para el catálogo de funcionarios públicos de ${l.estado}, México. Hoy es ${args.hoy}. Otro agente los propuso y puede estar equivocado: tu trabajo es intentar refutarlos.
Por cada registro abre fuente_url con WebFetch (si no está cargada: ToolSearch "select:WebFetch") y, si hay email, abre también email_fuente_url. No escribas archivos.
- titular_verificado = true solo si la página abierta nombra a esa persona en ese cargo y corresponde a la administración vigente hoy. Copia en titular_cita el texto literal.
- email_verificado = true solo si la página abierta muestra ese correo literal, institucional y de esa oficina. Copia el texto en email_cita.
- Si la página no abre, no lo menciona, es de otra administración o tienes duda: false y explica en motivo. Nunca completes de memoria ni con el texto del propio candidato.
Devuelve un registro por cada id.
Candidatos: ${JSON.stringify(regs)}`

// Los modelos a veces agregan u omiten registros: se compara contra los ids del lote.
const depurar = (r, l) => {
  if (!r) return { registros: null, faltantes: l.ids }
  const vistos = new Set()
  const registros = r.registros.filter(x => l.ids.includes(x.id) && !vistos.has(x.id) && vistos.add(x.id))
  const faltantes = l.ids.filter(id => !vistos.has(id))
  if (registros.length < r.registros.length || faltantes.length)
    log(`${l.lote}: ${r.registros.length - registros.length} registros ajenos o repetidos descartados, ${faltantes.length} faltantes`)
  return { registros, faltantes }
}
const descubrir = l => agent(prompt(l), { label: `${l.clave} ${l.estado} · ${l.lote.slice(3)}`, phase: 'Descubrir', model: 'haiku', schema: SALIDA })
  .then(r => ({ lote: l.lote, estado: l.estado, ...depurar(r, l) }))
const verificar = async (r, l) => {
  if (!args.abrir || !r.registros) return r
  const regs = r.registros.filter(x => (x.fuente_url && x.titular) || (x.email_fuente_url && x.email))
  if (!regs.length) return r
  const v = await agent(promptVerificar(l, regs), { label: `verifica ${l.lote}`, phase: 'Verificar', model: 'haiku', schema: VEREDICTOS })
  const porId = Object.fromEntries((v ? v.registros : []).map(x => [x.id, x]))
  // Sin veredicto = sin verificar, nunca aprobado por omisión.
  return { ...r, registros: r.registros.map(x => ({ ...x, verificacion: porId[x.id] || null })) }
}

log(`${args.lotes.length} lotes, ${args.lotes.reduce((s, l) => s + l.registros, 0)} registros; ${args.abrir ? 'con' : 'SIN'} apertura de fuentes`)
const res = await pipeline(args.lotes, descubrir, verificar)
const out = res.map((r, i) => r || { lote: args.lotes[i].lote, estado: args.lotes[i].estado, registros: null })
const fallidos = out.filter(r => !r.registros).map(r => r.lote)
if (fallidos.length) log(`Sin resultado: ${fallidos.join(', ')}`)
return out
