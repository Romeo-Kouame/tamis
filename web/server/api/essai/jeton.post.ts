import { FetchError } from 'ofetch'

/* Le navigateur ne voit jamais le secret du relais, seulement un jeton à usage unique. */
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  const session = await sessionEssai(event)
  if (!session.data.ouverte)
    throw createError({ statusCode: 401, message: 'La session a expiré. Relancez l\'essai.' })

  const { apiUrl, relaySecret } = useRuntimeConfig(event)
  try {
    return await $fetch<{ jeton: string }>('/essai/jeton', {
      baseURL: apiUrl,
      method: 'POST',
      headers: { 'Authorization': `Bearer ${relaySecret}`, 'X-Visitor-IP': getHeader(event, 'x-real-ip') ?? getRequestIP(event) ?? 'inconnue' },
      timeout: 25_000,
    })
  }
  catch (e) {
    if (e instanceof FetchError && e.status === 429)
      throw createError({ statusCode: 429, message: 'Beaucoup d\'essais ont été lancés cette heure-ci. Revenez un peu plus tard.' })
    throw createError({ statusCode: 502, message: 'Le serveur d\'analyse n\'a pas donné d\'autorisation d\'envoi. Réessayez.' })
  }
})
