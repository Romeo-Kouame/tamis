/* Demande d'un code de connexion. L'API le crée, ce serveur l'envoie par e-mail : le navigateur ne le reçoit jamais.
   La réponse est la même que l'adresse ait un compte ou non. */
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  const refuser = (status: number, code: string, message: string) => {
    setResponseStatus(event, status)
    return { error: { code, message } }
  }
  const { analyseUrl, analyseSecret } = useRuntimeConfig(event)
  if (!vientDuSite(event)) return refuser(403, 'wrong_origin', 'Cette demande ne vient pas du site.')
  if (!courrierPret(event) || !analyseSecret) return refuser(404, 'accounts_closed', 'Les comptes ne sont pas encore ouverts.')
  if (!getHeader(event, 'content-type')?.startsWith('application/json') || Number(getHeader(event, 'content-length') ?? 0) > 1000)
    return refuser(415, 'bad_request', 'Demande refusée.')
  const body = await readRawBody(event) ?? '{}'

  const r = await $fetch.raw<{ email: string, code: string | null }>('/v1/codes', {
    baseURL: analyseUrl, method: 'POST', body, retry: 0, timeout: 25_000, ignoreResponseError: true, redirect: 'manual',
    headers: { ...entetesRelais(event, analyseSecret), 'Content-Type': 'application/json' },
  }).catch(() => null)
  if (!r || r.status >= 502) return refuser(503, 'waking', 'Le serveur démarre.')
  if (r.status !== 201) {
    setResponseStatus(event, r.status)
    return r._data
  }
  const { email, code } = r._data!
  if (code) {
    try {
      await envoyerCode(event, email, code)
    }
    catch (e) {
      // Ni l'adresse ni le code dans le journal.
      console.error('Envoi du code impossible :', (e as { code?: string }).code ?? 'inconnu', (e as { responseCode?: number }).responseCode ?? '')
      return refuser(502, 'mail_failed', 'Le code n\'a pas pu être envoyé. Vérifiez l\'adresse, puis réessayez dans quelques minutes.')
    }
  }
  setResponseStatus(event, 202)
  return null
})
