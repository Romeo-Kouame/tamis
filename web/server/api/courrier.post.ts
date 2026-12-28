/* L'API décide d'un e-mail, ce serveur l'envoie : lui seul a la boîte. Fermé à tout autre appelant. */
const GENRES = ['ready', 'failed', 'expiry', 'schedule']
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  if (!vientDeLApi(event, useRuntimeConfig(event).analyseSecret)) throw createError({ statusCode: 404 })
  if (!courrierPret(event)) throw createError({ statusCode: 503 })
  const l = await readBody<Lettre>(event)
  const bon = GENRES.includes(l?.kind) && typeof l.email === 'string' && l.email.length <= 254 && /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(l.email)
    && (l.job === null || /^[0-9a-f-]{36}$/.test(l.job)) && (l.count === null || Number.isInteger(l.count)) && (l.due === null || !Number.isNaN(Date.parse(l.due)))
  if (!bon) throw createError({ statusCode: 422 })
  try {
    await envoyerLettre(event, l)
  }
  catch (e) {
    console.error('Envoi impossible :', (e as { code?: string }).code ?? 'inconnu', (e as { responseCode?: number }).responseCode ?? '')
    throw createError({ statusCode: 502 })
  }
  setResponseStatus(event, 202)
  return null
})
