/* Les réponses de l'onglet « Comprendre » : un calcul, puis une phrase qui dit ce qu'il montre. Aucune IA. */
import { type Choix, croiser, type Cube, type Dimension, EFFECTIF, type Jours, type Mesure, type Part, regrouper, type Rupture, type Ruptures, valeurDe } from './cube.ts'
import { ajouterJours, finPeriode, jourSemaine } from './lignes.ts'
import { compter, lier, nombre, periode } from './nombres.ts'
import { dire } from './resume.ts'

const NBSP = '\u00a0'
export const enPourcent = (v: number) => `${nombre(Math.round(v * 1000) / 10)}${NBSP}%`
export const enPourcentRond = (v: number) => `${nombre(Math.round(v * 100))}${NBSP}%`
export const titreMesure = (m: Mesure) => m.role === 'rate' ? lier(`Part « ${m.value ?? 'Oui'} »`) : m.label
export const ecrireMesure = (m: Mesure, v: number) => m.role === 'rate' ? enPourcent(v) : dire(v, m.unit)
/** Avec un signe : « +12 000 FCFA », « −3 points ». */
export const ecrireEcart = (m: Mesure, v: number) => m.role === 'rate'
  ? `${v > 0 ? '+' : v < 0 ? '−' : ''}${nombre(Math.abs(Math.round(v * 1000) / 10))}${NBSP}points`
  : `${v > 0 ? '+' : v < 0 ? '−' : ''}${dire(Math.abs(v), m.unit)}`
export const titreValeur = (d: Dimension, i: number) => i === d.empty ? 'Case vide' : d.values[i]!.label

/* --- 80/20 --- */
export interface Barre80 { nom: string, valeur: number, part: number, cumul: number, pese: boolean }
export interface Pareto { barres: Barre80[], reste: { valeur: number, n: number }, besoin: number, total: number, atteint: number, phrase: string, conseil: string }

/** Les valeurs de la plus lourde à la plus légère, et combien il en faut pour 80 % du total. */
export function lirePareto(part: Part, m: Mesure): Pareto | null {
  const p = part.measures.find(x => x.id === m.id)
  if (!p) return null
  let cumul = 0
  const barres = p.top.map(([nom, valeur], i) => {
    cumul += valeur / p.total
    return { nom, valeur, part: valeur / p.total, cumul, pese: i < p.needed }
  })
  const quoi = m.id === EFFECTIF.id ? 'des lignes' : `du total de « ${m.label} »`, colonne = `« ${part.label} »`
  const inegal = p.needed / p.count <= 0.5
  const phrase = inegal
    ? `${compter(p.needed, 'valeur')} de ${colonne} sur ${nombre(p.count)} ${p.needed > 1 ? 'font' : 'fait'} ${enPourcentRond(p.reached)} ${quoi}.`
    : `Rien ne domine : il faut ${compter(p.needed, 'valeur')} de ${colonne} sur ${nombre(p.count)} pour atteindre 80${NBSP}% ${quoi}.`
  const premier = barres[0]!
  const conseil = inegal
    ? `« ${premier.nom} » arrive en tête avec ${enPourcentRond(premier.part)}. ${p.needed > 1 ? 'Ce sont elles qui méritent' : 'C\'est elle qui mérite'} votre attention d'abord : un petit progrès y change plus le total que partout ailleurs.`
    : `Le poids est bien réparti. « ${premier.nom} », la première, ne fait que ${enPourcentRond(premier.part)}.`
  return {
    barres, besoin: p.needed, total: p.total, atteint: p.reached,
    reste: { valeur: p.total * (1 - cumul), n: p.count - barres.length },
    phrase: lier(phrase),
    conseil: lier(conseil + (p.negative ? ` ${p.negative > 1 ? `${nombre(p.negative)} valeurs négatives ne sont pas comptées` : 'Une valeur négative n\'est pas comptée'} : une perte ne pèse pas dans un total.` : '')),
  }
}

/* --- Cascade --- */
export interface Marche { cle: string, nom: string, de: number, a: number, genre: 'borne' | 'plus' | 'moins', valeurs?: number[] }
export interface Cascade { marches: Marche[], phrase: string, detail: string, depart: number, arrivee: number }
const MARCHES = 7

function monter(depart: number | null, noms: [string, string], pas: { nom: string, v: number, i: number }[]): Marche[] {
  const forts = [...pas].filter(x => x.v).sort((a, b) => Math.abs(b.v) - Math.abs(a.v))
  const gardes = forts.length > MARCHES ? forts.slice(0, MARCHES - 1) : forts, autres = forts.slice(gardes.length)
  // Les hausses, puis les baisses : l'escalier monte puis descend, il se lit d'un trait.
  const ordre = [...gardes].sort((a, b) => b.v - a.v)
  const suite: { nom: string, v: number, is: number[] }[] = ordre.map(x => ({ nom: x.nom, v: x.v, is: [x.i] }))
  if (autres.length) suite.push({ nom: `${autres.length} autres`, v: autres.reduce((s, x) => s + x.v, 0), is: autres.map(x => x.i) })
  let ici = depart ?? 0
  const marches: Marche[] = depart === null ? [] : [{ cle: 'depart', nom: noms[0], de: 0, a: depart, genre: 'borne' }]
  for (const x of suite) {
    marches.push({ cle: `${x.is.join('.')}`, nom: x.nom, de: ici, a: ici + x.v, genre: x.v > 0 ? 'plus' : 'moins', valeurs: x.is })
    ici += x.v
  }
  marches.push({ cle: 'arrivee', nom: noms[1], de: 0, a: ici, genre: 'borne' })
  return marches
}

/** Ce que chaque valeur a ajouté ou retiré entre deux périodes. Seulement pour ce qui s'additionne. */
export function cascadePeriodes(cube: Cube, m: Mesure, d: Dimension, sel: Choix, de: number, a: number): Cascade {
  const table = croiser(cube, m, d.id, 't', sel)
  const pas = [...table].map(([i, l]) => ({ i, nom: titreValeur(d, i), v: (l.get(a) ?? 0) - (l.get(de) ?? 0) }))
  const somme = (t: number) => [...table.values()].reduce((s, l) => s + (l.get(t) ?? 0), 0)
  const depart = somme(de), arrivee = somme(a), ecart = arrivee - depart
  const noms = [de, a].map(t => periode(cube.periods[t]!, cube.period)) as [string, string]
  const marches = monter(depart, noms, pas)
  const nom = m.id === EFFECTIF.id ? 'Le nombre de lignes' : `« ${m.label} »`
  const relatif = depart > 0 && arrivee >= 0 ? ` (${ecart > 0 ? '+' : '−'}${enPourcentRond(Math.abs(ecart / depart))})` : ''
  const phrase = ecart
    ? `${nom} ${ecart > 0 ? 'augmente' : 'baisse'} de ${dire(Math.abs(ecart), m.unit)}${relatif} entre ${noms[0]} et ${noms[1]}.`
    : `${nom} ne change pas entre ${noms[0]} et ${noms[1]}.`
  const tries = [...pas].sort((x, y) => y.v - x.v), haut = tries[0], bas = tries.at(-1)
  const [pour, contre] = ecart >= 0 ? [haut, bas] : [bas, haut]
  const detail = !pour?.v ? 'Aucune valeur n\'a bougé.'
    : `Le plus gros changement dans ce sens vient de « ${pour.nom} » (${ecrireEcart(m, pour.v)}).${contre && contre.v * pour.v < 0 ? ` « ${contre.nom} » va dans l'autre sens (${ecrireEcart(m, contre.v)}).` : ' Aucune valeur ne va dans l\'autre sens.'}`
  return { marches, phrase: lier(phrase), detail: lier(detail), depart, arrivee }
}

/** De quoi le total est fait, valeur par valeur. */
export function cascadeTotal(cube: Cube, m: Mesure, d: Dimension, sel: Choix): Cascade {
  const g = regrouper(cube, m.id, d.id, { ...sel, valeurs: { ...sel.valeurs, [d.id]: [] } })
  const pas = [...g].map(([i, x]) => ({ i: i!, nom: titreValeur(d, i!), v: valeurDe('sum', x)! }))
  const marches = monter(null, ['', 'Total'], pas)
  const total = pas.reduce((s, x) => s + x.v, 0), pertes = pas.filter(x => x.v < 0), haut = [...pas].sort((a, b) => b.v - a.v)[0]
  const perdu = pertes.reduce((s, x) => s + x.v, 0)
  const nom = m.id === EFFECTIF.id ? 'Le fichier compte' : `Le total de « ${m.label} » vaut`
  return {
    marches, depart: 0, arrivee: total,
    phrase: lier(pertes.length
      ? `${pertes.length > 1 ? `${nombre(pertes.length)} valeurs de « ${d.label} » retirent` : `« ${pertes[0]!.nom} » retire`} ${dire(-perdu, m.unit)} au total de « ${m.label} ».`
      : `${nom} ${dire(total, m.unit)}${m.id === EFFECTIF.id ? ' lignes' : ''}, et chaque valeur de « ${d.label} » y ajoute sa part.`),
    detail: lier(pertes.length ? `Sans ${pertes.length > 1 ? 'elles' : 'elle'}, il serait de ${dire(total - perdu, m.unit)} au lieu de ${dire(total, m.unit)}.` : haut && total > 0 ? `« ${haut.nom} » en apporte le plus : ${enPourcentRond(haut.v / total)}.` : ''),
  }
}

/** Les deux dernières périodes entières : un mois à peine commencé ferait une fausse chute. */
export function deuxDernieres(cube: Cube): [number, number] {
  const fin = cube.periods.length - 1
  if (fin < 2) return [Math.max(0, fin - 1), fin]
  return arretee(cube) ? [fin - 2, fin - 1] : [fin - 1, fin]
}
/** Le dernier jour du fichier, s'il tombe bien avant la fin de sa période : ce total-là ne se compare pas aux autres. */
export function arretee(cube: Cube): string | null {
  const j = cube.days, fin = cube.periods.length - 1
  if (fin < 1 || !j) return null
  const dernier = ajouterJours(j.start, j.n.length - 1), complet = finPeriode(cube.periods[fin]!, cube.period)
  const manque = (Date.parse(complet) - Date.parse(dernier)) / 86_400_000
  const long = (Date.parse(complet) - Date.parse(cube.periods[fin]!)) / 86_400_000 + 1
  return manque > 0.1 * long ? dernier : null
}

/* --- Ruptures --- */
const PAR: Record<string, string> = { day: 'par jour', week: 'par semaine', month: 'par mois', year: 'par an' }
export function direRupture(r: Rupture, b: Ruptures): { titre: string, phrase: string, sens: 'hausse' | 'baisse' } {
  const m = r.measure, quand = periode(b.starts[r.at]!, b.unit)
  const debut = b.unit === 'day' ? `Le ${quand}` : b.unit === 'week' ? `La ${quand}` : `En ${quand}`
  const suite = m.role === 'sum' ? ` ${PAR[b.unit]}` : ' en moyenne', quoi = m.id === EFFECTIF.id ? 'le nombre de lignes' : m.role === 'rate' ? `la part « ${m.value ?? 'Oui'} »` : `« ${m.label} »`
  const change = r.percent !== null ? ` (${r.after > r.before ? '+' : '−'}${nombre(Math.round(Math.abs(r.percent)))}${NBSP}%)` : ` (${ecrireEcart(m, r.after - r.before)})`
  return {
    titre: lier(`${m.id === EFFECTIF.id ? 'Nombre de lignes' : titreMesure(m)}${r.value !== null ? `, ${r.value}` : ''}`),
    phrase: lier(`${debut}, ${quoi}${r.value !== null ? ` pour « ${r.value} »` : ''} passe de ${ecrireMesure(m, r.before)} à ${ecrireMesure(m, r.after)}${suite}${change}, et ${r.after > r.before ? 'reste plus haut' : 'reste plus bas'}.`),
    sens: r.after > r.before ? 'hausse' : 'baisse',
  }
}

/* --- Jours et heures --- */
export const JOURS_SEMAINE = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'] as const
export interface JourType { jour: number, valeur: number | null, jours: number }
/** « net » : le jour qui se détache pour de bon. Null : aucun. */
export interface LectureJours { types: JourType[], net: number | null, phrase: string, detail: string }
const rang = (cube: Cube, m: Mesure) => cube.measures.findIndex(x => x.id === m.id)

/** La valeur de chaque date : total du jour, ou moyenne de ses lignes. */
export function parJour(cube: Cube, j: Jours, m: Mesure): (number | null)[] {
  const k = rang(cube, m)
  if (k < 0) return j.n
  const { sum, count } = j.m[k]!
  return m.role === 'sum' ? sum : sum.map((s, i) => count[i] ? s / count[i]! : null)
}

/** Une semaine type. Un samedi sans vente compte pour zéro : c'est aussi une information. */
export function lireJours(cube: Cube, m: Mesure): LectureJours | null {
  const j = cube.days
  if (!j) return null
  const premier = jourSemaine(j.start), valeurs = parJour(cube, j, m), k = rang(cube, m)
  const tas = JOURS_SEMAINE.map(() => [] as number[]), poids = JOURS_SEMAINE.map(() => ({ somme: 0, n: 0 }))
  valeurs.forEach((v, i) => {
    const s = (premier + i) % 7
    if (v !== null) tas[s]!.push(v)
    if (m.role !== 'sum') Object.assign(poids[s]!, { somme: poids[s]!.somme + j.m[k]!.sum[i]!, n: poids[s]!.n + j.m[k]!.count[i]! })
  })
  const types = tas.map((t, jour): JourType => ({
    jour, jours: t.length,
    valeur: m.role === 'sum' ? (t.length ? t.reduce((a, b) => a + b, 0) / t.length : null) : poids[jour]!.n ? poids[jour]!.somme / poids[jour]!.n : null,
  }))
  const remplis = types.filter(t => t.valeur !== null).sort((a, b) => b.valeur! - a.valeur!)
  if (remplis.length < 2) return { types, net: null, phrase: 'Pas assez de jours différents pour les comparer.', detail: '' }
  const haut = remplis[0]!, bas = remplis.at(-1)!
  // Un jour se détache si son avance dépasse ce que le hasard ferait d'une semaine à l'autre, sept jours essayés.
  const tous = tas.flat(), moyenne = tous.reduce((a, b) => a + b, 0) / tous.length
  const net = (t: JourType) => {
    const x = tas[t.jour]!, mi = x.reduce((a, b) => a + b, 0) / x.length
    const erreur = Math.sqrt(x.reduce((s, v) => s + (v - mi) ** 2, 0) / Math.max(1, x.length - 1) / x.length)
    return x.length >= 4 && Math.abs(mi - moyenne) > 2.9 * erreur && Math.abs(mi - moyenne) > 0.1 * Math.abs(moyenne)
  }
  const nom = m.id === EFFECTIF.id ? 'le nombre de lignes' : m.role === 'rate' ? `la part « ${m.value ?? 'Oui'} »` : `« ${m.label} »`
  const dit = (t: JourType) => `${m.role === 'mean' || m.role === 'rate' ? ecrireMesure(m, t.valeur!) : dire(Math.round(t.valeur! * 10) / 10, m.unit)}`
  if (!net(haut) && !net(bas)) return { types, net: null, phrase: 'Aucun jour de la semaine ne se détache vraiment.', detail: lier(`Pour ${nom}, l'écart entre le ${JOURS_SEMAINE[haut.jour]} (${dit(haut)}) et le ${JOURS_SEMAINE[bas.jour]} (${dit(bas)}) peut venir du hasard.`) }
  const [vise, autre] = net(haut) ? [haut, bas] : [bas, haut], fort = net(haut)
  return {
    types, net: vise.jour,
    phrase: lier(`Le ${JOURS_SEMAINE[vise.jour]} est le jour le plus ${fort ? 'fort' : 'faible'} pour ${nom} : ${dit(vise)}${m.role === 'sum' ? ` en moyenne par ${JOURS_SEMAINE[vise.jour]}` : ''}.`),
    detail: `Le ${JOURS_SEMAINE[autre.jour]} est le plus ${fort ? 'faible' : 'fort'} : ${dit(autre)}. Calcul sur ${compter(valeurs.length, 'jour')}, jours sans ligne compris.`,
  }
}

export interface CaseHeure { jour: number, heure: number, valeur: number, n: number }
/** Une case par jour de la semaine et par heure. */
export function lireHeures(cube: Cube, m: Mesure): { cases: CaseHeure[], heures: [number, number], phrase: string } | null {
  if (!cube.hours?.length) return null
  const k = rang(cube, m)
  const cases = cube.hours.flatMap(([jour, heure, n, ...v]): CaseHeure[] => {
    const somme = k < 0 ? n! : v[2 * k]!, rempli = k < 0 ? n! : v[2 * k + 1]!
    const valeur = m.role === 'sum' ? somme : rempli ? somme / rempli : null
    return valeur === null ? [] : [{ jour: jour!, heure: heure!, valeur, n: n! }]
  })
  if (!cases.length) return null
  // Une moyenne sur deux lignes ne dit rien : elle ne peut pas être la meilleure case.
  const sures = cases.filter(c => m.role === 'sum' || c.n >= 5), haut = [...sures.length ? sures : cases].sort((a, b) => b.valeur - a.valeur)[0]!
  const h = cases.map(c => c.heure)
  return {
    cases, heures: [Math.min(...h), Math.max(...h)],
    phrase: `Le créneau le plus fort est le ${JOURS_SEMAINE[haut.jour]} entre ${haut.heure}${NBSP}h et ${haut.heure + 1}${NBSP}h : ${ecrireMesure(m, haut.valeur)}${m.role === 'sum' ? ' au total' : ' en moyenne'}.`,
  }
}

/** Cinq teintes qui se partagent les valeurs en parts égales : un jour géant n'éteint pas tous les autres. Zéro : rien à colorier. */
export function niveler(valeurs: (number | null)[]): (v: number | null) => number {
  const tailles = valeurs.filter(v => v).map(v => Math.abs(v!)).sort((a, b) => a - b)
  const seuils = [0.2, 0.4, 0.6, 0.8].map(p => tailles[Math.floor(p * tailles.length)] ?? 0)
  return v => v ? 1 + seuils.filter(s => Math.abs(v) >= s && s > tailles[0]!).length : 0
}

/* --- L'onglet --- */
/** Ce que l'adresse retient : la question ouverte et ses réglages. « m » est la mesure, la même que dans le tableau de bord. */
export interface EtatComprendre { c?: string, m: string, par?: string, entre?: string, g?: string, gt?: string }
/** Les filtres posés dans le tableau de bord, en toutes lettres. */
export const direFiltres = (cube: Cube, sel: Choix, avecPeriode = true) => [
  ...(avecPeriode && sel.periode ? [`de ${periode(cube.periods[sel.periode[0]]!, cube.period)} à ${periode(cube.periods[sel.periode[1]]!, cube.period)}`] : []),
  ...cube.dimensions.flatMap(d => sel.valeurs[d.id]?.length ? [`${d.label} : ${sel.valeurs[d.id]!.map(i => titreValeur(d, i)).join(', ')}`] : []),
]
/** « Montant », « Montant, moyenne par ligne » : un même nom peut porter un total ou une moyenne. */
export const optionMesure = (m: Mesure) => m.role === 'mean' ? `${m.label} (moyenne)` : titreMesure(m)
