/* Des colonnes calculées prêtes à l'emploi, faites avec les colonnes du fichier. Le serveur vérifie et calcule. */
import type { Formule, TypeColonne } from './types.ts'

export const MAX_CALCULEES = 5
export interface IdeeFormule extends Formule { pourquoi: string }
const reduire = (t: string) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[_\W]+/g, ' ').trim()
/** Une colonne se cite entre crochets : son nom peut alors contenir des espaces ou des signes. */
export const citer = (nom: string) => `[${nom}]`

export function proposerFormules(colonnes: { name: string, type: TypeColonne }[]): IdeeFormule[] {
  const cles = colonnes.map(c => ({ ...c, cle: reduire(c.name) })), pris = new Set(cles.map(c => c.cle))
  const nombres = cles.filter(c => c.type === 'number'), dates = cles.filter(c => c.type === 'date')
  const chercher = (forme: RegExp, sauf?: string) => nombres.find(c => forme.test(c.cle) && c.name !== sauf)?.name
  const cout = chercher(/\b(couts?|achats?|depenses?|charges?|cost)\b/)
  const vente = chercher(/\b(montant|ventes?|ca|chiffre d affaires|recettes?|total|revenus?|sales|amount)\b/, cout)
  const prix = chercher(/\b(prix|tarif|price)\b/, cout), quantite = chercher(/\b(quantites?|qte|qty|nombre|unites?|quantity)\b/)
  const idees: IdeeFormule[] = []
  const ajouter = (i: IdeeFormule) => {
    if (!pris.has(reduire(i.name))) idees.push(i)
  }
  if (vente && cout) {
    ajouter({ name: 'Marge', formula: `${citer(vente)} - ${citer(cout)}`, total: true, pourquoi: 'Ce qui reste une fois le coût enlevé.' })
    ajouter({ name: 'Taux de marge', formula: `arrondi((${citer(vente)} - ${citer(cout)}) / ${citer(vente)} * 100; 1)`, total: false, pourquoi: 'La marge pour 100 vendus.' })
  }
  if (prix && quantite && !vente) ajouter({ name: 'Montant', formula: `${citer(prix)} * ${citer(quantite)}`, total: true, pourquoi: 'Le prix fois la quantité.' })
  if (vente && quantite) ajouter({ name: 'Prix moyen', formula: `${citer(vente)} / ${citer(quantite)}`, total: false, pourquoi: 'Ce que rapporte une unité.' })
  if (dates.length > 1) {
    const fin = dates.find(c => /\b(fin|livraison|retour|sortie|reception|paiement|end)\b/.test(c.cle)) ?? dates[1]!, debut = dates.find(c => c !== fin)!
    ajouter({ name: 'Délai en jours', formula: `jours(${citer(fin.name)}; ${citer(debut.name)})`, total: false, pourquoi: 'Le temps passé entre les deux dates.' })
  }
  if (dates.length) ajouter({ name: 'Jour de la semaine', formula: `jour(${citer(dates[0]!.name)})`, pourquoi: 'Pour comparer les lundis et les samedis.' })
  const age = chercher(/\bage\b/)
  if (age) ajouter({ name: 'Tranche d\'âge', formula: `tranche(${citer(age)}; 10)`, pourquoi: 'Des groupes de dix ans, plus faciles à comparer.' })
  return idees.slice(0, 4)
}

/** Ce qu'on peut écrire, avec un exemple. */
export const FONCTIONS: { ecrire: string, quoi: string }[] = [
  { ecrire: '+  -  *  /', quoi: 'Ajouter, soustraire, multiplier, diviser. Les parenthèses fonctionnent.' },
  { ecrire: 'arrondi(x; 1)', quoi: 'Garde une décimale.' },
  { ecrire: 'si(x > 100; "Grand"; "Petit")', quoi: 'Range chaque ligne dans l\'un ou l\'autre groupe.' },
  { ecrire: 'tranche(x; 10)', quoi: 'Groupe les nombres de dix en dix.' },
  { ecrire: 'jours(fin; début)', quoi: 'Compte les jours entre deux dates.' },
  { ecrire: 'mois(date)', quoi: 'Le nom du mois. Aussi : jour, trimestre, annee.' },
  { ecrire: 'min(x; y)  max(x; y)', quoi: 'Le plus petit, ou le plus grand.' },
]
