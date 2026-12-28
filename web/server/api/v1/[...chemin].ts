import { FetchError } from 'ofetch'

/* Relais vers l'API : le cookie de session reste sur ce domaine et le secret du relais reste sur le serveur.
   Seules les adresses de l'interface passent, et seul le cookie de Tamis est transmis. */
const ID = '[0-9a-f-]{36}'
const PERMIS: [string, RegExp][] = [
  ['GET', /^me$/],
  ['POST', /^(session|session\/second|second-factor\/(start|confirm|stop)|schedules|mailings|shared\/comments|keys|file-tokens|questions|votes|open-questions|demo\/questions|shared|key-requests|messages|subscribers|unsubscribe|visits|browser-errors|codes\/check|announcements|followups|goals|password|notices\/(read|mail)|passkeys(\/options|\/login(\/options)?)?)$/],
  ['DELETE', /^(session|sessions|me)$/],
  ['GET', /^(jobs|keys|key-requests|messages|subscribers|accounts|browser-errors|assistant|overview|announcements|followups|goals|entry|notices|schedules|mailings|second-factor)$/],
  ['DELETE', new RegExp(`^((jobs|keys|key-requests|messages|accounts|browser-errors|open-questions|recipes|announcements|followups|goals|passkeys|schedules|mailings)/${ID}|jobs/${ID}/share|jobs/${ID}/comments/${ID})$`)],
  ['GET', new RegExp(`^jobs/${ID}(/(preview|corrections|recipe|result|dashboard|share|comments))?$`)],
  ['POST', new RegExp(`^(jobs/${ID}/(decisions|questions|compare|share|comments|followups|rows|rerun|formulas)|accounts/${ID}/block|schedules/${ID}/pause)$`)],
]
/* La réponse de l'assistant arrive par morceaux : elle est transmise de même. */
const AU_FIL = 'questions'
const MAX = 256 * 1024
const refus = (status: number, code: string, message: string) => ({ status, corps: { error: { code, message } } })

export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  const repondre = ({ status, corps }: ReturnType<typeof refus>) => {
    setResponseStatus(event, status)
    return corps
  }
  const { analyseUrl, analyseSecret } = useRuntimeConfig(event)
  const chemin = getRouterParam(event, 'chemin') ?? '', methode = event.method
  if (!PERMIS.some(([m, forme]) => m === methode && forme.test(chemin)))
    return repondre(refus(404, 'not_found', 'Adresse inconnue.'))
  if (methode !== 'GET' && !vientDuSite(event)) return repondre(refus(403, 'wrong_origin', 'Cette demande ne vient pas du site.'))
  // Le propriétaire ne gonfle pas son propre compteur, même déconnecté.
  if (chemin === 'visits' && getCookie(event, 'tamis_proprietaire')) return sendNoContent(event)
  if (!analyseUrl || !analyseSecret)
    return repondre(refus(503, 'unavailable', 'Le serveur d\'analyse n\'est pas relié à ce site.'))

  let body: string | undefined
  if (methode === 'POST') {
    if (!getHeader(event, 'content-type')?.startsWith('application/json') || Number(getHeader(event, 'content-length') ?? 0) > MAX)
      return repondre(refus(415, 'bad_request', 'Demande refusée.'))
    body = await readRawBody(event) ?? '{}'
    if (body.length > MAX) return repondre(refus(413, 'too_large', 'Demande trop lourde.'))
  }
  try {
    const r = await $fetch.raw<ArrayBuffer | ReadableStream>(`/v1/${chemin}`, {
      baseURL: analyseUrl, method: methode as 'GET', query: methode === 'GET' ? getQuery(event) : undefined, body,
      responseType: chemin === AU_FIL ? 'stream' : 'arrayBuffer', timeout: 25_000, retry: 0, ignoreResponseError: true, redirect: 'manual',
      headers: {
        ...entetesRelais(event, analyseSecret),
        ...(body !== undefined && { 'Content-Type': 'application/json' }),
        ...cookieSession(event),
      },
    })
    if (r.status === 502 || r.status === 503) return repondre(refus(503, 'waking', 'Le serveur démarre.'))
    setResponseStatus(event, r.status)
    for (const nom of ['content-type', 'retry-after', 'x-request-id', 'x-accel-buffering']) {
      const valeur = r.headers.get(nom)
      if (valeur) setHeader(event, nom, valeur)
    }
    for (const cookie of r.headers.getSetCookie()) appendResponseHeader(event, 'set-cookie', cookie)
    if (r._data instanceof ReadableStream) return sendStream(event, r._data)
    return r.status === 204 ? null : Buffer.from(r._data ?? new ArrayBuffer(0))
  }
  catch (e) {
    if (!(e instanceof FetchError)) throw e
    return repondre(refus(503, 'waking', 'Le serveur démarre.'))
  }
})
