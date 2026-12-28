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
  const ouverts = useState<boolean | undefined>('comptes-ouverts', () => undefined), google = useGoogle()
  onMounted(async () => {
    if (ouverts.value !== undefined) return
    const r = await $fetch<{ ouverts: boolean, google: boolean }>('/api/comptes', { retry: 1 }).catch(() => ({ ouverts: false, google: false }))
    google.value = r.google
    ouverts.value = r.ouverts
  })
  return ouverts
}
/** Vrai quand la connexion par Google est réglée. */
export const useGoogle = () => useState('google-ouvert', () => false)

export function useApi() {
  const compte = useCompte(), router = useRouter(), { public: { analyseUrl } } = useRuntimeConfig()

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
    const qui = compte.value
    try {
      return await $fetch<T>(`/api/v1/${chemin}`, { retry: 0, timeout: 30_000, ...options } as object) as T
    }
    catch (e) {
      if (!(e instanceof FetchError)) throw e
      const erreur = (e.data as { error?: { code: string, message: string, request_id?: string } } | undefined)?.error
      if (!e.status) throw new ErreurApi('offline', 'Connexion impossible. Vérifiez votre réseau, puis réessayez.', 0)
      if (e.status === 401 && erreur?.code !== 'wrong_credentials') {
        // Quelqu'un vient de fermer sa session pendant cette lecture : il sort, on ne le renvoie pas à la connexion.
        const sorti = qui && !compte.value
        compte.value = null
        const ici = router.currentRoute.value
        if (!sorti && ici.path !== '/connexion') void navigateTo({ path: '/connexion', query: { suite: ici.fullPath } })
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
  /** Une réponse trop lourde pour le relais, comme un tableau entier, vient droit du serveur d'analyse. Un jeton court remplace la session. */
  async function direct(chemin: string, corps: object, dormir: (oui: boolean) => void): Promise<Response> {
    const { token } = await patienter(() => appeler<{ token: string }>('file-tokens', { method: 'POST', body: {} }), dormir)
    const r = await fetch(`${analyseUrl}/v1/${chemin}`, {
      method: 'POST', headers: { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' }, body: JSON.stringify(corps), signal: AbortSignal.timeout(60_000),
    }).catch(() => undefined)
    if (!r) throw new ErreurApi('offline', 'La lecture a échoué. Vérifiez votre connexion, puis réessayez.', 0)
    if (r.ok) return r
    const e = (await r.json().catch(() => undefined) as { error?: { code: string, message: string, request_id?: string, fields?: { message: string }[] } } | undefined)?.error
    throw new ErreurApi(e?.code ?? 'internal', e?.fields?.[0]?.message ?? e?.message ?? 'La lecture a échoué. Réessayez.', r.status, e?.request_id)
  }
  return { appeler, suivre, patienter, direct }
}

export const texteErreur = (e: unknown) => {
  if (!(e instanceof ErreurApi)) return 'Une erreur est survenue. Rechargez la page.'
  return e.numero && e.status >= 500 ? `${e.message} Numéro à transmettre : ${e.numero}.` : e.message
}
