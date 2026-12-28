/* Mêmes règles d'écriture que le moteur (engine/src/tamis_engine/wording.py). */
const NBSP = '\u00a0'
/* La version anglaise écrit 1,234.5 et « March ». Une page n'a qu'une langue : le réglage vaut pour toutes ces fonctions. */
let anglais = false
export const parler = (langue: 'fr' | 'en') => anglais = langue === 'en'

/** Garde les guillemets collés à leur texte. */
export const lier = (t: string) => t.replaceAll('« ', `«${NBSP}`).replaceAll(' »', `${NBSP}»`)

export function nombre(v: number, unite?: string | null): string {
  const taille = Math.abs(v)
  let t: string
  if (taille >= 1000 || Number.isInteger(v)) t = Math.round(v).toString().replace(/\B(?=(\d{3})+(?!\d))/g, anglais ? ',' : NBSP)
  else t = taille >= 100 ? v.toFixed(1) : taille >= 1 ? v.toFixed(2) : v.toPrecision(3)
  if (t.includes('.')) t = t.replace(/\.?0+$/, '')
  t = (anglais ? t : t.replace('.', ',')).replace('-', '−')
  return (t === '−0' ? '0' : t) + (unite ? NBSP + unite.toUpperCase() : '')
}

/** Version courte, pour les axes : 1,2 M ; 350 k. */
export function court(v: number): string {
  const [d, s] = Math.abs(v) >= 1e6 ? [1e6, 'M'] : Math.abs(v) >= 1e4 ? [1e3, 'k'] : [1, '']
  return nombre(Math.round(v / d * 100) / 100) + (s && NBSP + s)
}

const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
const MOIS_COURTS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

export function periode(iso: string, unite: string | null, abrege = false): string {
  const [a, m, j] = iso.split('-') as [string, string, string]
  if (unite === 'year') return a
  if (unite === 'month' && anglais) return abrege ? MONTHS[+m - 1]!.slice(0, 3) : `${MONTHS[+m - 1]} ${a}`
  if (unite === 'month') return abrege ? MOIS_COURTS[+m - 1]! : `${MOIS[+m - 1]} ${a}`
  return abrege ? `${j}/${m}` : `${unite === 'week' ? 'semaine du ' : ''}${j}/${m}/${a}`
}

/** Un nom court pour un axe. L'année s'ajoute quand la série en couvre plusieurs : « mars » serait ambigu. */
export const periodesCourtes = (debuts: string[], unite: string | null) => {
  const plusieurs = unite !== 'year' && debuts[0]?.slice(0, 4) !== debuts.at(-1)?.slice(0, 4)
  return debuts.map(d => `${periode(d, unite, true)}${plusieurs ? (unite === 'month' ? ' ' : '/') + d.slice(unite === 'month' ? 0 : 2, 4) : ''}`)
}

export const poids = (octets: number) => `${nombre(Math.max(1, Math.round(octets / 1000)))}${NBSP}ko`

const jour = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' })
const moment = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
/* Le premier du mois s'écrit « 1er ». */
export const dateLongue = (iso: string) => anglais ? new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }) : jour.format(new Date(iso)).replace(/^1 /, '1er ')
export const dateHeure = (iso: string) => anglais ? new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) : moment.format(new Date(iso))
/** « 1 ligne », « 1 234 lignes ». */
export const compter = (n: number, mot: string, pluriel = `${mot}s`) => `${nombre(n)}${NBSP}${n > 1 ? pluriel : mot}`
