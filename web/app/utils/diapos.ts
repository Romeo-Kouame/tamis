/* Le mode présentation : une idée par écran, et la place des grains sur chacun. Les grains gardent leur numéro : ils se déplacent d'un graphique au suivant. */
import { type Cube, EFFECTIF, type Mesure, regrouper, valeurDe } from './cube.ts'
import { hasard } from './grains.ts'
import { crans } from './echelle.ts'
import { court, nombre, periode } from './nombres.ts'
import type { Trace } from './toile.ts'
import type { Decision, Resultat } from './types.ts'

export interface Colonne { nom: string, v: number, texte: string, vise: boolean }
export type Figure =
  | { sorte: 'pluie' | 'sol' }
  | { sorte: 'colonnes', axes: Axes, colonnes: Colonne[], taux?: boolean }
  | { sorte: 'nuage', axes: Axes, points: [number, number][] }
/** Ce que mesure chaque axe, en toutes lettres : un graphique sans eux ne parle de rien. */
export interface Axes { x: string, y: string, note?: string }
export interface Cadre { x: number, y: number, l: number, h: number }

export const GRAINS = 400
const VIDE = { valeurs: {}, periode: null }

/** La moyenne par ligne : c'est elle que compare une décision, jamais le total. */
const parLigne = (m: Mesure, g: { somme: number, remplies: number, lignes: number }) => g.remplies ? g.somme / g.remplies : null
const avecUnite = (nom: string, unite?: string | null) => unite && unite !== '%' ? `${nom} (${unite.toUpperCase()})` : nom
const PERIODES: Record<string, string> = { day: 'Jours', week: 'Semaines', month: 'Mois', year: 'Années' }
const ecrire = (m: Mesure, v: number) => m.role === 'rate' ? `${nombre(Math.round(v * 1000) / 10)}\u00a0%` : nombre(v)

export function figureDe(cube: Cube, res: Resultat, d: Decision): Figure | null {
  const constat = res.findings.find(f => f.id === d.finding)
  const mesure = [EFFECTIF, ...cube.measures].find(m => m.id === d.filter.measure)
  if (d.finding.startsWith('correlation')) {
    const e = res.dashboard.sample, rang = (id?: string) => e?.measures.findIndex(m => m.id === id) ?? -1
    const x = rang(constat?.measure?.id), y = rang(constat?.other?.id)
    if (!e || x < 0 || y < 0) return null
    const points = e.v[x]!.flatMap((v, i): [number, number][] => v === null || e.v[y]![i] == null ? [] : [[v, e.v[y]![i]!]])
    return { sorte: 'nuage', points: points.slice(0, GRAINS), axes: {
      x: avecUnite(e.measures[x]!.label, constat!.measure?.unit), y: avecUnite(e.measures[y]!.label, constat!.other?.unit),
      note: `Un grain est une ligne${e.rows > points.length ? ' tirée au hasard' : ''}.${points.some(p => p[1] < 0) ? ' En orange, sous zéro.' : ''}`,
    } }
  }
  const dimension = cube.dimensions.find(x => x.id === d.filter.dimension)
  const part = (m: { label: string, value: string | null }) => `${m.label}, part «\u00a0${m.value ?? 'Oui'}\u00a0»`
  if (dimension && mesure && mesure !== EFFECTIF) {
    const colonnes = [...regrouper(cube, mesure.id, dimension.id, VIDE)].flatMap(([i, g]): Colonne[] => {
      const v = parLigne(mesure, g)
      return v === null || i === dimension.empty ? [] : [{ nom: dimension.values[i!]!.label, v, texte: ecrire(mesure, v), vise: dimension.values[i!]!.label === d.filter.value }]
    }).sort((a, b) => b.v - a.v)
    const taux = mesure.role === 'rate', y = taux ? part(mesure) : avecUnite(`${mesure.label}, moyenne par ligne`, mesure.unit)
    return colonnes.length > 1 ? { sorte: 'colonnes', colonnes, taux, axes: { x: dimension.label, y } } : null
  }
  if (d.filter.dimension) {
    // La mesure n'est pas dans le tableau de bord : le constat porte ses deux moyennes.
    const chiffre = (id: string) => constat?.figures.find(f => f.id === id) as { value?: number, text: string } | undefined
    const ici = chiffre('mean'), autres = chiffre('rest')
    if (typeof ici?.value !== 'number' || typeof autres?.value !== 'number') return null
    const m = constat!.measure!, taux = m.role === 'rate'
    return { sorte: 'colonnes', taux, axes: { x: constat!.dimension?.label ?? 'Groupes comparés', y: taux ? part(m) : avecUnite(`${m.label}, moyenne par ligne`, m.unit) }, colonnes: [
      { nom: d.filter.value ?? 'Ce groupe', v: ici.value, texte: ici.text, vise: true },
      { nom: 'Les autres', v: autres.value, texte: autres.text, vise: false },
    ] }
  }
  if (!mesure || cube.periods.length < 3) return null
  const g = regrouper(cube, mesure.id, 't', VIDE), [de, a] = (d.filter.period ?? []).map(p => cube.periods.indexOf(p))
  const precis = de !== undefined && de >= 0 && a !== undefined && a - de < cube.periods.length - 1
  const colonnes = cube.periods.map((p, i): Colonne => {
    const v = valeurDe(mesure.role, g.get(i)) ?? 0
    return { nom: periode(p, cube.period, true), v, texte: ecrire(mesure, v), vise: precis && i >= de && i <= a }
  })
  const y = mesure.role === 'rate' ? part(mesure) : avecUnite(mesure.role === 'mean' ? `${mesure.label}, en moyenne` : mesure.label, mesure.unit)
  return { sorte: 'colonnes', colonnes, taux: mesure.role === 'rate', axes: { x: `${PERIODES[cube.period ?? ''] ?? 'Périodes'}, de ${periode(cube.periods[0]!, cube.period)} à ${periode(cube.periods.at(-1)!, cube.period)}`, y } }
}

/** La preuve, sans redire les deux chiffres du titre : le graphique les montre déjà. */
export function justifier(res: Resultat, d: Decision): string {
  if (d.explanation) return d.explanation
  const f = res.findings.find(x => x.id === d.finding), dit = (id: string) => f?.figures.find(x => x.id === id)?.text
  const suite = d.evidence.indexOf('L\'écart réel')
  return f?.kind === 'comparison' && suite > 0 && dit('rows') && dit('rest_rows') ? `Calculé sur ${dit('rows')} lignes, comparées à ${dit('rest_rows')} autres. ${d.evidence.slice(suite)}` : d.evidence
}

/** La dernière page : non pas les titres une seconde fois, mais dans quel ordre s'en occuper. */
export function suiteDe(res: Resultat): { titre: string, points: { cle: string, nom: string, texte: string }[] }[] {
  const groupes = { regarder: [] as { cle: string, nom: string, texte: string }[], suivre: [] as { cle: string, nom: string, texte: string }[], verifier: [] as { cle: string, nom: string, texte: string }[] }
  for (const d of res.decisions) {
    const f = res.findings.find(x => x.id === d.finding), dit = (id: string) => f?.figures.find(x => x.id === id)?.text, quoi = f?.measure?.label ?? d.title
    const point = (nom: string, texte: string) => ({ cle: d.id, nom, texte })
    if (f?.kind === 'comparison' && d.mixed) groupes.verifier.push(point((f.segment ?? d.title), `${quoi} : ${dit('mean')}, contre ${dit('rest')} ailleurs. Un autre chiffre dit l'inverse.`))
    else if (f?.kind === 'comparison') groupes.regarder.push(point((f.segment ?? d.title), `${f.measure?.value ? `«\u00a0${f.measure.value}\u00a0»` : `${quoi} par ligne`} : ${dit('mean')}, contre ${dit('rest')} ailleurs.`))
    else if (f?.kind === 'trend') groupes.suivre.push(point(quoi, `De ${dit('start')} à ${dit('end')} sur ${dit('periods')} périodes.`))
    else if (f?.kind === 'correlation') groupes.verifier.push(point(`${quoi} et ${f.other?.label.toLowerCase()}`, 'Liés, mais l\'un n\'explique pas forcément l\'autre.'))
    else groupes.verifier.push(point(d.title, d.action))
  }
  return [
    { titre: 'À regarder en premier', points: groupes.regarder }, { titre: 'À suivre dans le temps', points: groupes.suivre }, { titre: 'À vérifier avant d\'agir', points: groupes.verifier },
  ].filter(g => g.points.length)
}

/** Sur un écran étroit, on garde la valeur visée et les plus grandes. */
export function reduire(colonnes: Colonne[], max: number): Colonne[] {
  if (colonnes.length <= max) return colonnes
  const vise = colonnes.find(c => c.vise)
  const gardees = new Set([...(vise ? [vise] : []), ...[...colonnes].sort((a, b) => Math.abs(b.v) - Math.abs(a.v))].slice(0, max))
  return colonnes.filter(c => gardees.has(c))
}

/** Hauteur de la ligne du zéro et taille d'un pas de valeur, dans un cadre. */
export function mettreAEchelle(colonnes: { v: number }[], h: number) {
  const haut = Math.max(0, ...colonnes.map(c => c.v)), bas = Math.min(0, ...colonnes.map(c => c.v))
  return { parUnite: h / (haut - bas || 1), zero: haut / (haut - bas || 1) * h }
}

/** Le plus petit grain qui remplit toutes les colonnes sans dépasser le nombre de grains. */
export function calibrer(colonnes: { v: number }[], l: number, h: number) {
  const { parUnite, zero } = mettreAEchelle(colonnes, h), pas = l / colonnes.length
  for (let d = 5; ; d += 0.5) {
    const parRang = Math.max(1, Math.floor(pas * 0.74 / d)), nombres = colonnes.map(c => c.v ? Math.max(1, Math.round(Math.abs(c.v) * parUnite / d * parRang)) : 0)
    // Au-delà de cette taille, une colonne ne tient plus dans sa largeur : le surplus est coupé.
    if (d > 60 || nombres.reduce((a, b) => a + b, 0) <= GRAINS) return { d, parRang, zero, pas, nombres, hauteurs: nombres.map(n => Math.ceil(n / parRang) * d) }
  }
}

/** La place d'un nuage dans son cadre : la même pour les grains et pour les graduations. */
export function placerNuage(points: [number, number][], l: number, h: number) {
  const xs = points.map(p => p[0]), ys = points.map(p => p[1])
  const x0 = Math.min(...xs), y0 = Math.min(...ys), x1 = Math.max(...xs), y1 = Math.max(...ys), d = Math.max(5, Math.min(12, l / 60))
  return { d, x0, x1, y0, y1, x: (v: number) => d + (v - x0) / (x1 - x0 || 1) * (l - 2 * d), y: (v: number) => h - d - (v - y0) / (y1 - y0 || 1) * (h - 2 * d) }
}

/** Les lignes de repère d'un graphique : leur texte et leur place, dans un cadre de l par h. */
export function graduations(f: Figure, l: number, h: number): { x: { p: number, texte: string }[], y: { p: number, texte: string, zero: boolean }[] } {
  const rangs = Math.max(2, Math.min(5, Math.floor(h / 60)))
  if (f.sorte === 'colonnes') {
    const vs = f.colonnes.map(c => c.v), { parUnite, zero } = mettreAEchelle(f.colonnes, h)
    return { x: [], y: crans(Math.min(0, ...vs), Math.max(0, ...vs), rangs).map(v => ({ p: zero - v * parUnite, zero: v === 0, texte: f.taux ? `${nombre(Math.round(v * 1000) / 10)}\u00a0%` : court(v) })) }
  }
  if (f.sorte !== 'nuage') return { x: [], y: [] }
  const e = placerNuage(f.points, l, h)
  return {
    x: crans(e.x0, e.x1, Math.max(2, Math.min(6, Math.floor(l / 90)))).map(v => ({ p: e.x(v), texte: court(v) })),
    y: crans(e.y0, e.y1, rangs).map(v => ({ p: e.y(v), zero: v === 0, texte: court(v) })),
  }
}

const grain = (i: number, x: number, y: number, d: number, teinte: Trace['teinte'], opacite = 1): Trace =>
  ({ cle: `g${i}`, x: x - d / 2, y: y - d / 2, l: d, h: d, arrondi: d / 2, teinte, opacite, retard: i % 40 * 6 })

/** La place de tous les grains. Ceux qui ne servent pas s'effacent sur place. */
export function disposer(figure: Figure | null, zone: Cadre, ecran: { l: number, h: number }): Trace[] {
  const r = hasard(23), sortie: Trace[] = []
  if (figure?.sorte === 'nuage') {
    const e = placerNuage(figure.points, zone.l, zone.h)
    figure.points.forEach(([x, y], i) => sortie.push(grain(i, zone.x + e.x(x), zone.y + e.y(y), e.d, y < 0 ? 's2' : 's1', 0.85)))
  }
  else if (figure?.sorte === 'colonnes') {
    const { colonnes } = figure, { d, parRang, zero, pas, nombres } = calibrer(colonnes, zone.l, zone.h)
    colonnes.forEach((c, k) => {
      const n = nombres[k]!, sens = c.v < 0 ? 1 : -1
      for (let j = 0; j < n && sortie.length < GRAINS; j++) {
        const rang = Math.floor(j / parRang), x = zone.x + (k + 0.5) * pas + (j % parRang - (parRang - 1) / 2) * d
        sortie.push(grain(sortie.length, x, zone.y + zero + sens * (rang + 0.5) * d, d * 0.88, c.vise ? 'citron' : c.v < 0 ? 's2' : 's1'))
      }
    })
  }
  else if (figure?.sorte === 'sol') {
    // Tout est tamisé : les grains sont rangés en bas de l'écran.
    const rangs = 4, colonnes = GRAINS / rangs, pas = ecran.l / colonnes, d = Math.min(pas * 0.78, 14)
    for (let i = 0; i < GRAINS; i++) sortie.push(grain(i, (i % colonnes + 0.5) * pas, ecran.h - (Math.floor(i / colonnes) + 0.6) * Math.max(d * 1.3, 7), d, i % 37 === 5 ? 'citron' : 's1', 0.9))
  }
  else {
    for (let i = 0; i < GRAINS; i++) {
      const d = 4 + r() * 11
      sortie.push(grain(i, zone.x + r() * zone.l, zone.y + r() * zone.h, d, i % 23 === 7 ? 'citron' : 's1', 0.35 + r() * 0.6))
    }
  }
  for (let i = sortie.length; i < GRAINS; i++) sortie.push(grain(i, zone.x + r() * zone.l, zone.y + zone.h, 4, 's1', 0))
  return sortie
}
