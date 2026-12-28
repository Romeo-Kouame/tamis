import { createHash, timingSafeEqual } from 'node:crypto'
import type { H3Event } from 'h3'

/** Un autre site ne peut pas agir à la place d'un visiteur. S'ajoute au cookie SameSite=Strict. */
export const vientDuSite = (event: H3Event) => {
  const origine = getHeader(event, 'origin')
  return !!origine && URL.parse(origine)?.host === getRequestHost(event)
}
/** La demande vient-elle de l'API ? Elle partage un secret avec ce serveur. */
export const vientDeLApi = (event: H3Event, secret: string) => {
  const donne = createHash('sha256').update(getHeader(event, 'x-relay-secret') ?? '').digest()
  return !!secret && timingSafeEqual(donne, createHash('sha256').update(secret).digest())
}
/** La session de Tamis, seule. Une valeur inattendue pourrait glisser un autre cookie : elle n'est pas transmise. */
export const cookieSession = (event: H3Event): Record<string, string> => {
  const session = getCookie(event, 'tamis_session')
  return session && /^[\w-]{20,200}$/.test(session) ? { Cookie: `tamis_session=${session}` } : {}
}
/** Ce qui prouve à l'API que la demande vient de ce serveur, et de quel visiteur elle vient. */
export const entetesRelais = (event: H3Event, secret: string) => ({
  'X-Relay-Secret': secret,
  'X-Visitor-IP': getHeader(event, 'x-real-ip') ?? getRequestIP(event) ?? 'inconnue',
})
