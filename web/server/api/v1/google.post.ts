/* Fin de l'entrée par Google : l'adresse vient de la session chiffrée, jamais du navigateur. */
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  const refuser = (status: number, code: string, message: string) => {
    setResponseStatus(event, status)
    return { error: { code, message } }
  }
  const { analyseUrl, analyseSecret } = useRuntimeConfig(event)
  if (!vientDuSite(event)) return refuser(403, 'wrong_origin', 'Cette demande ne vient pas du site.')
  if (!googlePret(event) || !analyseSecret) return refuser(404, 'google_closed', 'La connexion par Google n\'est pas ouverte.')
  if (!getHeader(event, 'content-type')?.startsWith('application/json') || Number(getHeader(event, 'content-length') ?? 0) > 1000)
    return refuser(415, 'bad_request', 'Demande refusée.')
  const session = await sessionGoogle(event), { email, rester } = session.data
  if (!email) return refuser(400, 'google_expired', 'Trop de temps a passé. Recommencez avec Google.')
  const { consent } = await readBody<{ consent?: boolean }>(event) ?? {}
  const r = await $fetch.raw('/v1/google', {
    baseURL: analyseUrl, method: 'POST', body: { email, consent: consent === true, remember: rester !== false },
    retry: 0, timeout: 25_000, ignoreResponseError: true, redirect: 'manual', headers: entetesRelais(event, analyseSecret),
  }).catch(() => null)
  if (!r || r.status >= 502) return refuser(503, 'waking', 'Le serveur démarre.')
  setResponseStatus(event, r.status)
  if (r.status !== 204) return r._data
  await session.clear()
  for (const cookie of r.headers.getSetCookie()) appendResponseHeader(event, 'set-cookie', cookie)
  return null
})
