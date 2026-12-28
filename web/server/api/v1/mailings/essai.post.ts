/* L'annonce telle qu'elle arrivera, envoyée au propriétaire seul. */
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  const refuser = (status: number, code: string, message: string) => {
    setResponseStatus(event, status)
    return { error: { code, message } }
  }
  const { analyseUrl, analyseSecret } = useRuntimeConfig(event)
  if (!vientDuSite(event)) return refuser(403, 'wrong_origin', 'Cette demande ne vient pas du site.')
  if (!courrierPret(event)) return refuser(503, 'mail_closed', 'La boîte d\'envoi n\'est pas réglée. Rien n\'est parti.')
  const moi = await $fetch<{ kind: string, email: string | null }>('/v1/me', {
    baseURL: analyseUrl, retry: 0, timeout: 25_000, headers: { ...entetesRelais(event, analyseSecret), ...cookieSession(event) },
  }).catch(() => null)
  if (moi?.kind !== 'owner' || !moi.email) return refuser(403, 'owner_only', 'Cette action est réservée au propriétaire.')
  const { subject, body } = await readBody<{ subject?: unknown, body?: unknown }>(event) ?? {}
  if (typeof subject !== 'string' || typeof body !== 'string' || subject.trim().length < 3 || subject.length > 120 || /\n/.test(subject) || body.trim().length < 10 || body.length > 5000)
    return refuser(422, 'invalid', 'Écrivez un titre et un message.')
  try {
    await envoyerAnnonce(event, moi.email, subject.trim(), body.trim())
  }
  catch (e) {
    console.error('Envoi de l\'essai impossible :', (e as { code?: string }).code ?? 'inconnu', (e as { responseCode?: number }).responseCode ?? '')
    return refuser(502, 'mail_failed', 'L\'essai n\'est pas parti. Réessayez dans quelques minutes.')
  }
  setResponseStatus(event, 204)
  return null
})
