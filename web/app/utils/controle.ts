/* Un premier regard sur le fichier, dans le navigateur, avant tout envoi. Il prévient ; il n'empêche jamais d'envoyer. */
import { DATE, NOMBRE, PERSONNEL, simple } from './proposer.ts'
import type { Debut, Ligne } from './proposer.ts'

export interface Remarque { titre: string, conseil: string, attention: boolean }
export interface Controle { entete: string[], lignes: Ligne[], vues: number, tout: boolean, remarques: Remarque[] }

const remplies = (l: Ligne) => l.filter(Boolean).length
const nommer = (noms: string[]) => noms.slice(0, 3).map(n => `« ${n} »`).join(', ') + (noms.length > 3 ? ` et ${noms.length - 3} de plus` : '')
const rang = (i: number) => `la ${i + 1}${i ? 'e' : 're'}`

export function controler({ lignes, feuilles, tout }: Debut): Controle {
  const remarques: Remarque[] = [], dire = (titre: string, conseil: string, attention = true) => remarques.push({ titre, conseil, attention })
  if (feuilles > 1) dire(`Ce classeur a ${feuilles} feuilles`, 'Si plusieurs contiennent un tableau, Tamis vous demandera laquelle lire, ou s\'il faut les réunir.', false)
  if (!lignes.length) return { entete: [], lignes: [], vues: 0, tout, remarques }

  /* Un titre posé au-dessus du tableau remplit moins de cases que le tableau. Le moteur fait le même calcul. */
  const comptes = lignes.map(remplies).sort((a, b) => a - b), usuel = comptes[(comptes.length - 1) >> 1]!
  const debut = Math.max(0, lignes.slice(0, 20).findIndex(l => remplies(l) >= 0.6 * usuel))
  const entete = lignes[debut]!, corps = lignes.slice(debut + 1), largeur = Math.max(entete.length, usuel)
  if (debut) dire(debut > 1 ? `${debut} lignes au-dessus du tableau` : 'Une ligne au-dessus du tableau', 'Tamis les saute et commence aux titres des colonnes.', false)

  const donnee = entete.some(c => c && (DATE.test(c) || (NOMBRE.test(c) && !/^(19|20)\d\d$/.test(c))))
  if (donnee) dire('Les titres des colonnes semblent manquer', 'Ajoutez une première ligne qui nomme chaque colonne : les résultats seront bien plus clairs.')
  else {
    const colonnes = Array.from({ length: largeur }, (_, i) => ({ i, nom: entete[i] ?? '', pleine: corps.some(l => l[i]) }))
    const sansNom = colonnes.filter(c => !c.nom && c.pleine), vides = colonnes.filter(c => c.nom && !c.pleine).map(c => c.nom)
    const vus = new Set<string>(), doubles = new Set<string>()
    for (const { nom } of colonnes) if (nom) (vus.has(simple(nom)) ? doubles : vus).add(simple(nom))
    const personnelles = colonnes.filter(c => c.pleine && PERSONNEL.test(simple(c.nom).replace(/[_\W]+/g, ' '))).map(c => c.nom)
    if (sansNom.length) dire(sansNom.length > 1 ? `${sansNom.length} colonnes sans titre` : 'Une colonne sans titre', `Donnez un nom à ${sansNom.slice(0, 3).map(c => rang(c.i)).join(', ')} : sinon elle s'appellera « colonne_${sansNom[0]!.i + 1} ».`)
    if (corps.length && vides.length) dire(vides.length > 1 ? `${vides.length} colonnes vides` : 'Une colonne vide', `${nommer(vides)} ${vides.length > 1 ? 'n\'ont' : 'n\'a'} aucune valeur${tout ? '' : ' dans les premières lignes'}.`)
    if (doubles.size) dire('Des titres en double', `${nommer([...doubles])} revient plusieurs fois. Donnez à chaque colonne un nom différent.`)
    if (personnelles.length) dire('Des informations personnelles', `${nommer(personnelles)} : Tamis n'en a pas besoin. Retirez-les si vous le pouvez.`)
  }
  if (largeur === 1) dire('Une seule colonne', 'Vérifiez que les valeurs sont bien séparées en colonnes. Il en faut au moins deux pour comparer.')
  if (tout && !corps.length) dire('Aucune donnée sous les titres', 'Ajoutez vos lignes avant de lancer l\'analyse.')
  else if (tout && corps.length < 30) dire('Peu de lignes', `Avec ${corps.length} ${corps.length > 1 ? 'lignes' : 'ligne'}, Tamis pourra décrire vos données, mais rarement recommander.`)
  if (tout && corps.length > 3 && corps.at(-1)!.some(c => /^(sous-)?(total|totaux|somme)\b/i.test(c))) dire('La dernière ligne est un total', 'Retirez-la : elle serait comptée comme une ligne de plus.')
  return { entete, lignes: corps.slice(0, 3), vues: corps.length, tout, remarques }
}
