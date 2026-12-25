/* Le compteur de l'accueil. Vercel garde la réponse dix minutes : l'afficher ne réveille presque jamais le serveur. */
export default defineEventHandler(async (event) => {
  const { analyseUrl, analyseSecret } = useRuntimeConfig(event)
  try {
    const vu = await $fetch<{ total: number, since: string | null }>('/v1/visits', {
      baseURL: analyseUrl, headers: { 'X-Relay-Secret': analyseSecret, 'X-Visitor-IP': getHeader(event, 'x-real-ip') ?? getRequestIP(event) ?? 'inconnue' }, timeout: 20_000, retry: 0,
    })
    setHeader(event, 'Cache-Control', 'public, max-age=0, s-maxage=600, stale-while-revalidate=604800')
    return { total: vu.total, depuis: vu.since }
  }
  catch {
    setHeader(event, 'Cache-Control', 'no-store')
    throw createError({ statusCode: 503, message: 'Compteur indisponible.' })
  }
})
