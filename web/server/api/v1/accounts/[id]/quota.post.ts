/* Nouveau nombre d'analyses pour un compte. L'API vérifie que c'est bien le propriétaire et écrit l'avis ; ce serveur envoie l'e-mail. */
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  const refuser = (status: number, code: string, message: string) => {
    setResponseStatus(event, status)
    return { error: { code, message } }
  }
  const { analyseUrl, analyseSecret } = useRuntimeConfig(event), id = getRouterParam(event, 'id') ?? ''
  if (!vientDuSite(event)) return refuser(403, 'wrong_origin', 'Cette demande ne vient pas du site.')
  if (!/^[0-9a-f-]{36}$/.test(id)) return refuser(404, 'not_found', 'Adresse inconnue.')
  if (!getHeader(event, 'content-type')?.startsWith('application/json') || Number(getHeader(event, 'content-length') ?? 0) > 1000)
    return refuser(415, 'bad_request', 'Demande refusée.')
  const session = getCookie(event, 'tamis_session')
  const r = await $fetch.raw<{ email: string, before: number, after: number, mail: boolean }>(`/v1/accounts/${id}/quota`, {
    baseURL: analyseUrl, method: 'POST', body: await readRawBody(event) ?? '{}', retry: 0, timeout: 25_000, ignoreResponseError: true, redirect: 'manual',
    headers: { ...entetesRelais(event, analyseSecret), 'Content-Type': 'application/json', ...(session && /^[\w-]{20,200}$/.test(session) && { Cookie: `tamis_session=${session}` }) },
  }).catch(() => null)
  if (!r || r.status >= 502) return refuser(503, 'waking', 'Le serveur démarre.')
  if (r.status !== 200) {
    setResponseStatus(event, r.status)
    return r._data
  }
  const { email, before, after, mail } = r._data!
  // Le nombre est déjà changé : un e-mail qui ne part pas n'annule rien, mais le propriétaire le sait.
  let envoi: 'parti' | 'rate' | 'inutile' = 'inutile'
  if (mail) {
    envoi = 'rate'
    try {
      if (courrierPret(event)) {
        await envoyerQuota(event, email, before, after)
        envoi = 'parti'
      }
    }
    catch (e) {
      console.error('Envoi de l\'avis impossible :', (e as { code?: string }).code ?? 'inconnu', (e as { responseCode?: number }).responseCode ?? '')
    }
  }
  return { before, after, envoi }
})
