/* L'annonce en cours, ou null. Vercel la garde dix minutes : la montrer ne réveille presque jamais le serveur. */
export default defineEventHandler(async (event) => {
  const { analyseUrl, analyseSecret } = useRuntimeConfig(event)
  try {
    const annonce = await $fetch<object | null>('/v1/announcements/current', {
      baseURL: analyseUrl, headers: entetesRelais(event, analyseSecret), timeout: 20_000, retry: 0,
    })
    setHeader(event, 'Cache-Control', 'public, max-age=0, s-maxage=600, stale-while-revalidate=86400')
    return { annonce: annonce ?? null }
  }
  catch {
    setHeader(event, 'Cache-Control', 'no-store')
    throw createError({ statusCode: 503, message: 'Annonce indisponible.' })
  }
})
