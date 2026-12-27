/* Un chiffre visé, comparé au fichier ouvert. Le serveur ne garde que l'objectif ; tout le calcul se fait ici. */
import { type Cube, EFFECTIF, type Mesure, regrouper, valeurDe } from './cube.ts'
import { ecrireMesure, titreMesure } from './comprendre.ts'
import { ajouterJours, debutPeriode, finPeriode } from './lignes.ts'
import { compter, lier, nombre, periode } from './nombres.ts'

export type Duree = 'file' | 'day' | 'week' | 'month' | 'year'
export interface Objectif { id: string, measure: string, value: string | null, per: Duree, /** 1 : au moins. −1 : au plus. */ direction: 1 | -1, target: number }
export interface PeriodeVisee { debut: string, valeur: number, atteint: boolean }
export interface SuiviObjectif {
  mesure: Mesure, titre: string
  /** Null : ce fichier ne permet pas de le dire, et « detail » dit pourquoi. */
  atteint: boolean | null
  valeur: string, detail: string
  /** Part de l'objectif, pour la barre. Vide si elle n'aurait pas de sens. */
  part: number | null
  periodes: PeriodeVisee[]
}

export const PAR_DUREE: Record<Duree, string> = { file: 'sur tout le fichier', day: 'par jour', week: 'par semaine', month: 'par mois', year: 'par an' }
const MOTS: Record<Exclude<Duree, 'file'>, [string, string]> = { day: ['jour', 'jours'], week: ['semaine', 'semaines'], month: ['mois', 'mois'], year: ['an', 'ans'] }
const JOUR = 86_400_000
const longueur = (de: string, a: string) => (Date.parse(a) - Date.parse(de)) / JOUR + 1
const reduire = (t: string) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim()

/** La mesure visée dans ce fichier : même nom de colonne, sans regarder les accents ni les majuscules. */
export const mesureVisee = (cube: Cube, o: Pick<Objectif, 'measure' | 'value'>): Mesure | undefined =>
  [EFFECTIF, ...cube.measures].find(m => reduire(m.label) === reduire(o.measure) && reduire(m.value ?? '') === reduire(o.value ?? ''))

/** La valeur de chaque période, et si le fichier la couvre en entier. */
export function parPeriode(cube: Cube, m: Mesure, duree: Exclude<Duree, 'file'>): { debut: string, valeur: number | null, entiere: boolean }[] {
  const j = cube.days
  if (!j) return []
  const k = cube.measures.findIndex(x => x.id === m.id), tas = new Map<string, { somme: number, n: number, jours: number }>()
  for (let i = 0; i < j.n.length; i++) {
    const debut = debutPeriode(ajouterJours(j.start, i), duree)
    let t = tas.get(debut)
    if (!t) tas.set(debut, t = { somme: 0, n: 0, jours: 0 })
    t.jours++
    t.somme += k < 0 ? j.n[i]! : j.m[k]!.sum[i]!
    t.n += k < 0 ? j.n[i]! : j.m[k]!.count[i]!
  }
  return [...tas].map(([debut, t]) => ({
    debut, valeur: m.role === 'sum' ? t.somme : t.n ? t.somme / t.n : null,
    // Un ou deux jours sans ligne au bord d'un mois ne le rendent pas incomplet.
    entiere: t.jours >= 0.9 * longueur(debut, finPeriode(debut, duree)),
  }))
}

const juge = (o: Objectif, v: number) => o.direction > 0 ? v >= o.target : v <= o.target
const partDe = (o: Objectif, v: number) => o.target > 0 && v >= 0 ? v / o.target : null

export function suivreObjectif(cube: Cube, o: Objectif): SuiviObjectif | null {
  const mesure = mesureVisee(cube, o)
  if (!mesure) return null
  const ecrire = (v: number) => ecrireMesure(mesure, v)
  const titre = lier(`${titreMesure(mesure)} : ${o.direction > 0 ? 'au moins' : 'au plus'} ${ecrire(o.target)} ${PAR_DUREE[o.per]}`)
  const base = { mesure, titre, periodes: [] as PeriodeVisee[] }
  if (o.per === 'file') {
    const v = valeurDe(mesure.role, regrouper(cube, mesure.id, null, { valeurs: {}, periode: null }).get(null))
    if (v === null) return { ...base, atteint: null, valeur: 'vide', detail: 'Cette colonne est vide dans ce fichier.', part: null }
    return { ...base, atteint: juge(o, v), valeur: ecrire(v), part: partDe(o, v), detail: ecartDit(o, v, ecrire, mesure) }
  }
  const toutes = parPeriode(cube, mesure, o.per), mots = MOTS[o.per]
  const pleines = toutes.filter(p => p.entiere && p.valeur !== null) as { debut: string, valeur: number }[]
  const encours = toutes.at(-1) && !toutes.at(-1)!.entiere && toutes.at(-1)!.valeur !== null ? toutes.at(-1)! as { debut: string, valeur: number } : null
  if (!pleines.length) {
    const detail = !cube.days ? 'Ce fichier n\'a pas de date : impossible de compter par période.' : `Ce fichier ne couvre pas encore ${o.per === 'week' ? 'une semaine entière' : `un ${mots[0]} entier`}.`
    return { ...base, atteint: null, valeur: encours ? ecrire(encours.valeur) : 'inconnu', part: encours ? partDe(o, encours.valeur) : null, detail }
  }
  const periodes = pleines.map(p => ({ ...p, atteint: juge(o, p.valeur) })), dernier = periodes.at(-1)!, reussis = periodes.filter(p => p.atteint).length
  const suite = [`${majuscule(periode(dernier.debut, o.per))} : ${minuscule(ecartDit(o, dernier.valeur, ecrire, mesure))}`]
  if (periodes.length > 1) suite.push(`Atteint ${nombre(reussis)} fois sur ${compter(periodes.length, ...mots)}.`)
  if (encours) suite.push(enCours(o, encours, ecrire, mesure))
  const prevu = previsionDe(cube, o, mesure)
  if (prevu) suite.push(prevu)
  return { ...base, atteint: dernier.atteint, valeur: ecrire(dernier.valeur), part: partDe(o, dernier.valeur), periodes, detail: suite.join(' ') }
}
const majuscule = (t: string) => t[0]!.toUpperCase() + t.slice(1)
const minuscule = (t: string) => t[0]!.toLowerCase() + t.slice(1)

function ecartDit(o: Objectif, v: number, ecrire: (v: number) => string, m: Mesure): string {
  const manque = Math.abs(v - o.target)
  if (!manque) return 'Pile sur l\'objectif.'
  const dit = m.role === 'rate' ? `${nombre(Math.round(manque * 1000) / 10)}\u00a0points` : ecrire(manque)
  if (juge(o, v)) return o.direction > 0 ? `${dit} de mieux que prévu.` : `${dit} sous la limite.`
  return o.direction > 0 ? `Il manque ${dit}.` : `${dit} au-dessus de la limite.`
}
/** Une période commencée ne se juge pas : elle n'a pas fini de s'additionner. */
function enCours(o: Objectif, p: { debut: string, valeur: number }, ecrire: (v: number) => string, m: Mesure): string {
  const quand = `${majuscule(periode(p.debut, o.per))}, pas encore fini${o.per === 'week' ? 'e' : ''}`
  if (m.role !== 'sum') return `${quand} : ${ecrire(p.valeur)} pour l'instant.`
  const reste = o.target - p.valeur
  if (o.direction > 0) return reste > 0 ? `${quand} : encore ${ecrire(reste)} à faire.` : `${quand} : déjà atteint.`
  return reste >= 0 ? `${quand} : il reste ${ecrire(reste)} avant la limite.` : `${quand} : limite déjà dépassée.`
}
/** Ce que dit la prévision, quand elle suit le même rythme que l'objectif. */
function previsionDe(cube: Cube, o: Objectif, m: Mesure): string {
  const f = cube.forecast
  if (!f || f.unit !== o.per) return ''
  const point = f.measures.find(x => x.id === m.id)?.points?.[0]
  if (!point) return ''
  const [, bas, haut] = point, [pire, mieux] = o.direction > 0 ? [bas, haut] : [haut, bas]
  const avis = juge(o, pire) ? 'l\'objectif est probable' : juge(o, mieux) ? 'l\'objectif est possible, sans être sûr' : 'l\'objectif paraît hors de portée'
  return `Pour ${f.unit === 'week' ? 'la ' : f.unit === 'day' ? 'le ' : ''}${periode(f.ahead[0]!, f.unit)}, ${avis} d'après la prévision.`
}

/** Le rythme actuel, pour aider à choisir un chiffre : la moyenne des périodes entières. */
export function rythmeActuel(cube: Cube, m: Mesure, duree: Duree): { valeur: number, sur: number } | null {
  if (duree === 'file') {
    const v = valeurDe(m.role, regrouper(cube, m.id, null, { valeurs: {}, periode: null }).get(null))
    return v === null ? null : { valeur: v, sur: 0 }
  }
  const v = parPeriode(cube, m, duree).filter(p => p.entiere && p.valeur !== null).map(p => p.valeur!)
  return v.length ? { valeur: v.reduce((a, b) => a + b, 0) / v.length, sur: v.length } : null
}

/** « 5 000 000 », « 5000000 FCFA » ou « 12,5 % ». Rien si ce n'est pas un nombre. */
export function lireChiffre(t: string): number | null {
  const net = t.replace(/[\s\u00a0\u202f]/g, '').replace(/(fcfa|cfa|xof|eur|usd|€|\$|%|kg)$/i, '').replace(',', '.').replace('−', '-')
  return /^-?\d+(\.\d+)?$/.test(net) && Math.abs(Number(net)) <= 1e15 ? Number(net) : null
}
