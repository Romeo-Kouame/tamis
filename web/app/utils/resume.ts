/* Le fichier raconté en quelques phrases, pour quelqu'un qui ne l'a jamais ouvert. Tout est calculé ici : aucune IA, aucun chiffre inventé. */
import { type Cube, type Mesure, regrouper, valeurDe } from './cube.ts'
import { lier, nombre, periode } from './nombres.ts'
import { devinerRoles } from './simulation.ts'
import type { Resultat } from './types.ts'

export interface Passage { titre: string, texte: string }

const RIEN = { valeurs: {}, periode: null }
const enumerer = (t: string[]) => t.length < 2 ? t.join('') : `${t.slice(0, -1).join(', ')} et ${t.at(-1)}`
const citer = (m: { label: string }) => `« ${m.label} »`
/** Un grand nombre se dit mieux qu'il ne se lit : 23,4 millions de FCFA. */
export function dire(v: number, unite: string | null): string {
  const t = Math.abs(v), u = unite?.toUpperCase()
  for (const [d, mot] of [[1e9, 'milliard'], [1e6, 'million']] as const) {
    if (t < d) continue
    const n = Math.round(v / d * 10) / 10
    return `${nombre(n)}\u00a0${mot}${Math.abs(n) >= 2 ? 's' : ''}${u ? ` de\u00a0${u}` : ''}`
  }
  return nombre(t >= 100 ? Math.round(v) : v, unite)
}
const pourcent = (v: number) => `${nombre(Math.round(v * 100))}\u00a0%`

export function resumer(cube: Cube, res: Pick<Resultat, 'rows' | 'quality' | 'cleaning' | 'decisions'>): Passage[] {
  const nombres = cube.measures.filter(m => m.role !== 'rate'), roles = devinerRoles(cube)
  const de = (id: string | null) => cube.measures.find(m => m.id === id)
  const phare = de(roles.ventes) ?? nombres.find(m => m.role === 'sum') ?? nombres[0], marge = de(roles.marge)
  const total = (m: Mesure) => regrouper(cube, m.id, null, RIEN).get(null)
  const sortie: Passage[] = []

  const fin = cube.periods.length - 1
  const quand = fin > 0 ? `, de ${periode(cube.periods[0]!, cube.period)} à ${periode(cube.periods[fin]!, cube.period)}` : ''
  sortie.push({
    titre: 'De quoi parle ce fichier',
    texte: [
      `Il contient ${nombre(res.rows)} lignes${quand}. Une ligne est un fait enregistré : une vente, une visite, une réponse.`,
      nombres.length && `Chacune donne des chiffres : ${enumerer(nombres.map(citer))}.`,
      cube.dimensions.length && `On peut les comparer par ${enumerer(cube.dimensions.map(citer))}.`,
    ].filter(Boolean).join(' '),
  })

  const g = phare && total(phare)
  if (phare && g?.remplies) {
    const texte = phare.role === 'sum'
      ? [`Au total, ${citer(phare)} atteint ${dire(g.somme, phare.unit)}, soit ${dire(g.somme / g.remplies, phare.unit)} par ligne en moyenne.`]
      : [`${citer(phare)} vaut ${dire(g.somme / g.remplies, phare.unit)} en moyenne.`]
    const m = marge && marge !== phare && marge.unit === phare.unit ? total(marge) : undefined
    if (m?.remplies && g.somme > 0) {
      const part = m.somme / g.somme
      texte.push(part > 0 && part < 1
        ? `Sur 100${phare.unit ? `\u00a0${phare.unit.toUpperCase()}` : ''} encaissés, il en reste environ ${nombre(Math.round(part * 100))} une fois les coûts payés (${citer(marge!)}).`
        : `${citer(marge!)} vaut ${dire(m.somme, marge!.unit)} au total.`)
    }
    sortie.push({ titre: 'Les chiffres à retenir', texte: texte.join(' ') })
  }

  const d = cube.dimensions[0]
  if (phare && d) {
    const parts = (m: Mesure) => [...regrouper(cube, m.id, d.id, RIEN)].flatMap(([i, x]) => {
      const v = valeurDe(m.role, x)
      return v === null || i === null || i === d.empty ? [] : [{ nom: d.values[i]!.label, v }]
    }).sort((a, b) => b.v - a.v)
    const liste = parts(phare), somme = liste.reduce((s, x) => s + x.v, 0), haut = liste[0], bas = liste.at(-1)
    if (haut && bas && liste.length > 1) {
      const additif = phare.role === 'sum' && bas.v >= 0 && somme > 0
      const texte = [additif
        ? `Du côté de ${citer(d)}, « ${haut.nom} » pèse le plus lourd : ${pourcent(haut.v / somme)} du total de ${citer(phare)}. À l'opposé, « ${bas.nom} » en fait ${pourcent(bas.v / somme)}.`
        : `Du côté de ${citer(d)}, ${citer(phare)} va de ${dire(bas.v, phare.unit)} (« ${bas.nom} ») à ${dire(haut.v, phare.unit)} (« ${haut.nom} »).`]
      const pertes = marge ? parts(marge).filter(x => x.v < 0) : []
      if (pertes.length) texte.push(`Attention : ${enumerer(pertes.slice(-2).map(x => `« ${x.nom} » coûte plus qu'il ne rapporte (${dire(x.v, marge!.unit)})`))}.`)
      sortie.push({ titre: 'Ce qui pèse le plus', texte: texte.join(' ') })
    }
  }

  // Deux moitiés de même durée. Une période impaire au milieu n'est comptée d'aucun côté.
  const moitie = Math.floor(cube.periods.length / 2)
  if (phare && moitie >= 2) {
    const [a, b] = [[0, moitie - 1], [fin - moitie + 1, fin]].map(p => valeurDe(phare.role, regrouper(cube, phare.id, null, { valeurs: {}, periode: p as [number, number] }).get(null)))
    if (a != null && b != null && a > 0) {
      const ecart = b / a - 1
      sortie.push({
        titre: 'Comment ça évolue',
        texte: Math.abs(ecart) < 0.03
          ? `${citer(phare)} reste stable entre la première et la seconde moitié de la période.`
          : `${citer(phare)} ${ecart > 0 ? 'monte' : 'baisse'} de ${pourcent(Math.abs(ecart))} entre la première et la seconde moitié de la période : de ${dire(a, phare.unit)} à ${dire(b, phare.unit)}.`,
      })
    }
  }

  const retirees = res.cleaning?.flow.removed.reduce((s, r) => s + r.count, 0) ?? 0, note = res.quality.after.score
  sortie.push({
    titre: 'Peut-on s\'y fier',
    texte: [
      `Après nettoyage, les données obtiennent ${note} sur 100${res.quality.before.score < note ? `, contre ${res.quality.before.score} à la réception` : ''}.`,
      retirees && `${nombre(retirees)} ${retirees > 1 ? 'lignes ont été retirées' : 'ligne a été retirée'}.`,
      note < 60 ? 'C\'est peu : prenez les conclusions comme des pistes.' : '',
      res.decisions.length ? `Tamis en tire ${nombre(res.decisions.length)} ${res.decisions.length > 1 ? 'conseils, chacun avec sa preuve' : 'conseil, avec sa preuve'}.` : 'Tamis n\'a rien trouvé d\'assez solide pour conseiller une action.',
    ].filter(Boolean).join(' '),
  })
  return sortie.map(p => ({ ...p, texte: lier(p.texte) }))
}
