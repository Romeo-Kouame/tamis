/* Réveille l'API et dit depuis quand elle est allumée. */
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  try {
    const { allume_depuis_s } = await $fetch<{ allume_depuis_s: number }>('/health', {
      baseURL: useRuntimeConfig(event).apiUrl,
      timeout: 25_000,
      retry: 1,
    })
    return { allumeDepuis: allume_depuis_s }
  }
  catch {
    throw createError({ statusCode: 503, message: 'Le serveur d\'analyse ne répond pas. Réessayez dans une minute.' })
  }
})
