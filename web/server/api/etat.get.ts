/* Ce que montre la page « État du service » : chaque partie est interrogée pour de vrai, au plus une fois par minute. */
interface Memoire { ai: boolean, last: string | null, days: { day: string, checks: number, site: number, api: number, base: number }[] }
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'public, max-age=0, s-maxage=60')
  const { analyseUrl, analyseSecret } = useRuntimeConfig(event), depart = Date.now()
  /* L'API endormie met jusqu'à une minute à répondre : passé dix secondes, elle « se réveille », elle n'est pas en panne. */
  const memoire = await $fetch.raw<Memoire>('/v1/status', { baseURL: analyseUrl, retry: 0, timeout: 10_000, ignoreResponseError: true, headers: entetesRelais(event, analyseSecret) }).catch(() => null)
  const reveil = !memoire || memoire.status === 502 || memoire.status === 503, bon = memoire?.status === 200
  if (!bon) setHeader(event, 'Cache-Control', 'no-store')
  return {
    a: new Date().toISOString(), duree: Date.now() - depart,
    api: reveil ? 'reveil' : 'ok', base: bon ? 'ok' : reveil ? 'inconnu' : 'panne',
    ia: bon ? (memoire._data!.ai ? 'ok' : 'arret') : 'inconnu', courrier: courrierPret(event) ? 'ok' : 'arret',
    dernier: memoire?._data?.last ?? null, jours: bon ? memoire._data!.days : [],
  }
})
