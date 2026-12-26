import { createHash, randomBytes } from 'node:crypto'
import type { H3Event } from 'h3'

/* Entrer avec Google (OpenID Connect). Tout se passe entre ce serveur et Google : le navigateur ne reçoit ni secret
   ni jeton, et Tamis ne demande que l'adresse e-mail. */
const reglages = (event: H3Event) => useRuntimeConfig(event).google
/** Sans identifiants réglés, le bouton Google reste caché. */
export const googlePret = (event: H3Event) => !!reglages(event).id && !!reglages(event).secret && !!useRuntimeConfig(event).sessionPassword

interface Passage { etat?: string, nonce?: string, preuve?: string, suite?: string, rester?: boolean, email?: string }
/** Chiffré, dix minutes : le temps d'aller chez Google et d'en revenir. Lax : le retour vient d'un autre site. */
export const sessionGoogle = (event: H3Event) =>
  useSession<Passage>(event, {
    name: 'tamis-google',
    password: useRuntimeConfig(event).sessionPassword,
    maxAge: 10 * 60,
    cookie: { httpOnly: true, secure: true, sameSite: 'lax', path: '/api' },
  })

const adresseRetour = (event: H3Event) => `${useRuntimeConfig(event).site}/api/google/retour`
const alea = () => randomBytes(32).toString('base64url')

export function partir(event: H3Event) {
  const etat = alea(), nonce = alea(), preuve = alea()
  const vers = new URL(reglages(event).autorisation)
  vers.search = new URLSearchParams({
    client_id: reglages(event).id, redirect_uri: adresseRetour(event), response_type: 'code', scope: 'openid email',
    state: etat, nonce, code_challenge: createHash('sha256').update(preuve).digest('base64url'), code_challenge_method: 'S256',
    prompt: 'select_account',
  }).toString()
  return { vers: vers.href, etat, nonce, preuve }
}

/** L'adresse que Google garantit, ou rien si la réponse ne tient pas. */
export async function adresseGoogle(event: H3Event, code: string, preuve: string, nonce: string) {
  const { id, secret, jeton } = reglages(event)
  const { id_token } = await $fetch<{ id_token?: string }>(jeton, {
    method: 'POST', retry: 0, timeout: 10_000,
    body: new URLSearchParams({ code, client_id: id, client_secret: secret, redirect_uri: adresseRetour(event), grant_type: 'authorization_code', code_verifier: preuve }),
  })
  // Reçu directement de Google par une liaison chiffrée : la norme dispense alors de vérifier la signature (OpenID Connect Core, 3.1.3.7).
  return lireJeton(id_token, { id, nonce })
}
