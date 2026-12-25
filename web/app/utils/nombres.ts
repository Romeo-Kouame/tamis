/* Mêmes règles d'écriture que le moteur (engine/src/tamis_engine/wording.py). */
const NBSP = '\u00a0'

/** Garde les guillemets collés à leur texte. */
export const lier = (t: string) => t.replaceAll('« ', `«${NBSP}`).replaceAll(' »', `${NBSP}»`)

export function nombre(v: number, unite?: string | null): string {
  const taille = Math.abs(v)
  let t: string
  if (taille >= 1000 || Number.isInteger(v)) t = Math.round(v).toString().replace(/\B(?=(\d{3})+(?!\d))/g, NBSP)
  else t = taille >= 100 ? v.toFixed(1) : taille >= 1 ? v.toFixed(2) : v.toPrecision(3)
  if (t.includes('.')) t = t.replace(/\.?0+$/, '')
  t = t.replace('.', ',').replace('-', '−')
  return (t === '−0' ? '0' : t) + (unite ? NBSP + unite.toUpperCase() : '')
}

/** Version courte, pour les axes : 1,2 M ; 350 k. */
export function court(v: number): string {
  const [d, s] = Math.abs(v) >= 1e6 ? [1e6, 'M'] : Math.abs(v) >= 1e4 ? [1e3, 'k'] : [1, '']
  return nombre(Math.round(v / d * 100) / 100) + (s && NBSP + s)
}

const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
const MOIS_COURTS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']

export function periode(iso: string, unite: string | null, abrege = false): string {
  const [a, m, j] = iso.split('-') as [string, string, string]
  if (unite === 'year') return a
  if (unite === 'month') return abrege ? MOIS_COURTS[+m - 1]! : `${MOIS[+m - 1]} ${a}`
  return abrege ? `${j}/${m}` : `${unite === 'week' ? 'semaine du ' : ''}${j}/${m}/${a}`
}

export const poids = (octets: number) => `${nombre(Math.max(1, Math.round(octets / 1000)))}${NBSP}ko`

const jour = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' })
const moment = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
/* Le premier du mois s'écrit « 1er ». */
export const dateLongue = (iso: string) => jour.format(new Date(iso)).replace(/^1 /, '1er ')
export const dateHeure = (iso: string) => moment.format(new Date(iso))
/** « 1 ligne », « 1 234 lignes ». */
export const compter = (n: number, mot: string, pluriel = `${mot}s`) => `${nombre(n)}${NBSP}${n > 1 ? pluriel : mot}`
