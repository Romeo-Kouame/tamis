import type { H3Event } from 'h3'

/** Un autre site ne peut pas agir à la place d'un visiteur. S'ajoute au cookie SameSite=Strict. */
export const vientDuSite = (event: H3Event) => {
  const origine = getHeader(event, 'origin')
  return !!origine && URL.parse(origine)?.host === getRequestHost(event)
}
/** Ce qui prouve à l'API que la demande vient de ce serveur, et de quel visiteur elle vient. */
export const entetesRelais = (event: H3Event, secret: string) => ({
  'X-Relay-Secret': secret,
  'X-Visitor-IP': getHeader(event, 'x-real-ip') ?? getRequestIP(event) ?? 'inconnue',
})
