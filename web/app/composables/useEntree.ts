/* Revenir facilement. Cet appareil retient, si on l'accepte, l'adresse et la façon d'entrer : jamais un code ni un secret. */
export type Facon = 'code' | 'google' | 'cle' | 'motdepasse'
/** `cle` : une clé d'accès a été créée ici. */
export interface Connu { email: string, par: Facon, cle?: boolean }
const CONNU = 'tamis-connu', OUVERTE = 'tamis-session', SANS_CLE = 'tamis-sans-cle'

const garder = (nom: string, valeur: string | null) => {
  try {
    if (valeur === null) localStorage.removeItem(nom)
    else localStorage.setItem(nom, valeur)
  }
  catch { /* stockage refusé : on se connecte sans raccourci */ }
}
const lire = (nom: string) => {
  try {
    return localStorage.getItem(nom)
  }
  catch {
    return null
  }
}

export function lireConnu(): Connu | null {
  try {
    const { email, par, cle } = JSON.parse(lire(CONNU) ?? '{}') as Partial<Connu>
    return typeof email === 'string' && email && ['code', 'google', 'cle', 'motdepasse'].includes(par!) ? { email, par: par!, cle: cle === true } : null
  }
  catch {
    return null
  }
}
export const retenir = (connu: Connu | null) => garder(CONNU, connu && JSON.stringify(connu))
/** La proposition « Entrer avec votre empreinte » ne revient pas après un « Plus tard ». */
export const refuserCle = () => garder(SANS_CLE, '1')
export const cleRefusee = () => lire(SANS_CLE) !== null

/* --- Clés d'accès --- */
export const clePossible = () => isSecureContext && typeof PublicKeyCredential !== 'undefined' && 'parseRequestOptionsFromJSON' in PublicKeyCredential
/** L'appareil lui-même sait reconnaître une empreinte, un visage ou un code. */
export const lecteurPresent = () => clePossible() ? PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable().catch(() => false) : Promise.resolve(false)

/** Ce qui ouvre le compte, et ses choix. */
export interface Acces { passkeys: CleAcces[], other_sessions: number, has_password: boolean, mail_notices: boolean, mail_jobs: boolean }
export interface CleAcces { id: string, name: string, created_at: string, last_used_at: string | null }
/** Fenêtre fermée ou délai dépassé : ce n'est pas une panne, rien n'est à signaler. */
export const cleAnnulee = (e: unknown) => e instanceof DOMException && ['NotAllowedError', 'AbortError'].includes(e.name)
export const texteCle = (e: unknown) => {
  if (!(e instanceof DOMException)) return texteErreur(e)
  return e.name === 'InvalidStateError' ? 'Cet appareil a déjà une clé d\'accès pour ce compte.' : 'Votre appareil n\'a pas pu utiliser de clé d\'accès. Entrez avec un code par e-mail.'
}
export function useCles() {
  const { appeler, patienter } = useApi()
  return {
    async creer() {
      const options = await appeler<PublicKeyCredentialCreationOptionsJSON>('passkeys/options', { method: 'POST', body: {} })
      const cle = await navigator.credentials.create({ publicKey: PublicKeyCredential.parseCreationOptionsFromJSON(options) }) as PublicKeyCredential
      const name = navigateur(navigator.userAgent).replace(/ \d+/, '')
      return await appeler<CleAcces>('passkeys', { method: 'POST', body: { credential: cle.toJSON() as object, name } })
    },
    async entrer(remember: boolean, dormir: (oui: boolean) => void) {
      const options = await patienter(() => appeler<PublicKeyCredentialRequestOptionsJSON>('passkeys/login/options', { method: 'POST', body: {} }), dormir)
      const cle = await navigator.credentials.get({ publicKey: PublicKeyCredential.parseRequestOptionsFromJSON(options) }) as PublicKeyCredential
      await appeler('passkeys/login', { method: 'POST', body: { credential: cle.toJSON() as object, remember } })
    },
  }
}

/* --- Session déjà ouverte --- */
/** Sur une page publique, l'en-tête reconnaît la personne. Un simple visiteur ne réveille pas le serveur : seul un appareil déjà entré demande. */
export function useReconnaissance() {
  const compte = useCompte(), route = useRoute(), layout = computed(() => route.meta.layout)
  watch(compte, c => garder(OUVERTE, c ? '1' : null))
  onMounted(async () => {
    if (compte.value || lire(OUVERTE) === null || layout.value === 'prive' || route.path === '/connexion') return
    for (let essai = 0; essai < 8 && !compte.value; essai++) {
      try {
        compte.value = await $fetch<Compte>('/api/v1/me', { retry: 0, timeout: 30_000 })
      }
      catch (e) {
        if ((e as { status?: number }).status === 401) return garder(OUVERTE, null)
        await new Promise(suite => setTimeout(suite, 4000))
      }
    }
  })
}
