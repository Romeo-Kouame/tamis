/* Un petit lot d'une annonce : l'API donne les adresses et les marque, ce serveur écrit à chacune, puis rend compte.
   Une personne, un e-mail : personne ne voit l'adresse des autres, et le navigateur n'en voit aucune. */
interface Lot { subject: string, body: string, emails: string[], left: number, tomorrow: boolean }
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  const refuser = (status: number, code: string, message: string) => {
    setResponseStatus(event, status)
    return { error: { code, message } }
  }
  const { analyseUrl, analyseSecret } = useRuntimeConfig(event), id = getRouterParam(event, 'id') ?? ''
  if (!vientDuSite(event)) return refuser(403, 'wrong_origin', 'Cette demande ne vient pas du site.')
  if (!/^[0-9a-f-]{36}$/.test(id)) return refuser(404, 'not_found', 'Adresse inconnue.')
  if (!courrierPret(event)) return refuser(503, 'mail_closed', 'La boîte d\'envoi n\'est pas réglée. Rien n\'est parti.')
  const demander = <T>(chemin: string, body: object) => $fetch.raw<T>(`/v1/mailings/${id}/${chemin}`, {
    baseURL: analyseUrl, method: 'POST', body, retry: 0, timeout: 25_000, ignoreResponseError: true, redirect: 'manual',
    headers: { ...entetesRelais(event, analyseSecret), ...cookieSession(event) },
  }).catch(() => null)
  const r = await demander<Lot>('next', {})
  if (!r || r.status >= 502) return refuser(503, 'waking', 'Le serveur démarre.')
  if (r.status !== 200) {
    setResponseStatus(event, r.status)
    return r._data
  }
  const { subject, body, emails, left, tomorrow } = r._data!
  let sent = 0
  for (const email of emails) {
    try {
      await envoyerAnnonce(event, email, subject, body)
      sent++
    }
    catch (e) {
      console.error('Envoi de l\'annonce impossible :', (e as { code?: string }).code ?? 'inconnu', (e as { responseCode?: number }).responseCode ?? '')
    }
  }
  if (emails.length) await demander('report', { sent, failed: emails.length - sent })
  return { sent, failed: emails.length - sent, left, tomorrow }
})
