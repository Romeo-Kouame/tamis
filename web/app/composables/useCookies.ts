/* Le choix du visiteur sur la mesure d'audience. Rien ne se charge avant un « oui », et un « non » l'arrête aussitôt. */
type Choix = 'oui' | 'non'
type Envoi = { type: string, url: string }
const CLE = 'tamis-cookies', DUREE = 182 * 24 * 3600e3 // six mois, puis la question est reposée

const lire = (): Choix | null => {
  try {
    const { choix, le } = JSON.parse(localStorage.getItem(CLE) ?? '{}') as { choix?: Choix, le?: number }
    return (choix === 'oui' || choix === 'non') && Date.now() - (le ?? 0) < DUREE ? choix : null
  }
  catch {
    return null
  }
}

let charge = false
function mesurer() {
  if (charge || !location.hostname.endsWith('.vercel.app')) return
  charge = true
  const w = window as unknown as { va?: (...p: unknown[]) => void, vaq?: unknown[] }
  w.va = (...p) => (w.vaq ??= []).push(p)
  w.va('beforeSend', (e: Envoi) => {
    const url = lire() === 'oui' ? adresseMesuree(e.url) : null
    return url && { ...e, url }
  })
  const script = document.createElement('script')
  script.defer = true
  script.src = '/_vercel/insights/script.js'
  document.head.append(script)
}

export function useCookies() {
  const ouvert = useState('cookies-ouvert', () => false), choix = useState<Choix | null>('cookies-choix', () => null)
  return {
    ouvert, choix,
    demarrer() {
      choix.value = lire()
      ouvert.value = !choix.value
      if (choix.value === 'oui') mesurer()
    },
    choisir(c: Choix) {
      choix.value = c
      ouvert.value = false
      try {
        localStorage.setItem(CLE, JSON.stringify({ choix: c, le: Date.now() }))
      }
      catch { /* stockage refusé : la question sera reposée à la prochaine visite */ }
      if (c === 'oui') mesurer()
    },
  }
}
