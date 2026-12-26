/* Appels à l'API par le relais du site. Une seule forme d'erreur, avec un message prêt à afficher. */
import { FetchError } from 'ofetch'

export class ErreurApi extends Error {
  constructor(readonly code: string, message: string, readonly status: number, readonly numero?: string) {
    super(message)
  }

  /** Le serveur dort ou le réseau a coupé : réessayer a un sens. */
  get passagere() { return this.status === 0 || this.status === 503 }
}

export interface Compte { kind: 'owner' | 'account', name: string, email: string | null, daily_quota: number | null, used_today: number }
export const useCompte = () => useState<Compte | null>('compte', () => null)

/** Vrai quand un visiteur peut créer un compte, faux sinon ; indéfini tant que le site n'a pas répondu. */
export function useOuverts() {
  const ouverts = useState<boolean | undefined>('comptes-ouverts', () => undefined)
  onMounted(async () => {
    ouverts.value ??= await $fetch<{ ouverts: boolean }>('/api/comptes', { retry: 1 }).then(r => r.ouverts, () => false)
  })
  return ouverts
}

export function useApi() {
  const compte = useCompte(), router = useRouter()

  /** `au` : la réponse arrive par morceaux, chacun est remis dès son arrivée. */
  async function suivre<T>(chemin: string, body: object, au: (etape: T) => void) {
    const flux = await appeler<ReadableStream<Uint8Array>>(chemin, { method: 'POST', body, responseType: 'stream' })
    try {
      await lireEtapes(flux, au)
    }
    catch {
      throw new ErreurApi('offline', 'La réponse a été coupée. Vérifiez votre réseau, puis réessayez.', 0)
    }
  }

  async function appeler<T>(chemin: string, options: { method?: 'GET' | 'POST' | 'DELETE', body?: object, query?: Record<string, string | undefined>, responseType?: 'stream' } = {}): Promise<T> {
    try {
      return await $fetch<T>(`/api/v1/${chemin}`, { retry: 0, timeout: 30_000, ...options } as object) as T
    }
    catch (e) {
      if (!(e instanceof FetchError)) throw e
      const erreur = (e.data as { error?: { code: string, message: string, request_id?: string } } | undefined)?.error
      if (!e.status) throw new ErreurApi('offline', 'Connexion impossible. Vérifiez votre réseau, puis réessayez.', 0)
      if (e.status === 401 && erreur?.code !== 'wrong_credentials') {
        compte.value = null
        const ici = router.currentRoute.value
        if (ici.path !== '/connexion') void navigateTo({ path: '/connexion', query: { suite: ici.fullPath } })
      }
      throw new ErreurApi(erreur?.code ?? 'internal', erreur?.message ?? 'Une erreur est survenue. Réessayez dans un instant.', e.status, erreur?.request_id)
    }
  }

  /** Attend le réveil du serveur : nouvel essai toutes les 4 secondes pendant une minute. */
  async function patienter<T>(action: () => Promise<T>, dormir: (oui: boolean) => void): Promise<T> {
    const fin = Date.now() + 60_000
    for (;;) {
      try {
        const r = await action()
        dormir(false)
        return r
      }
      catch (e) {
        if (!(e instanceof ErreurApi && e.passagere) || Date.now() > fin) {
          dormir(false)
          throw e instanceof ErreurApi && e.status === 503
            ? new ErreurApi(e.code, 'Le serveur d\'analyse ne répond pas. Réessayez dans une minute.', 503)
            : e
        }
        dormir(true)
        await new Promise(suite => setTimeout(suite, 4000))
      }
    }
  }
  return { appeler, suivre, patienter }
}

export const texteErreur = (e: unknown) => {
  if (!(e instanceof ErreurApi)) return 'Une erreur est survenue. Rechargez la page.'
  return e.numero && e.status >= 500 ? `${e.message} Numéro à transmettre : ${e.numero}.` : e.message
}
/** Une adresse interne seulement : jamais un autre site. */
export const adresseInterne = (v: unknown, defaut = '/analyses') => typeof v === 'string' && /^\/(?![/\\\s])/.test(v) ? v : defaut
