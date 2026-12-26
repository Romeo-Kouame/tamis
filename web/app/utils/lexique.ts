/* Les mots du métier, expliqués en deux phrases à qui n'a jamais nettoyé un fichier. La bulle s'ouvre au survol, au clavier ou au toucher. */
export interface Explication {
  titre: string
  texte: string
  exemple?: string
  /** Quoi faire. Avec lui, « texte » répond à « pourquoi ». */
  comment?: string
  /** Un petit avant-après, plus parlant qu'une phrase. */
  avant?: string[], apres?: string
}

export const LEXIQUE = {
  // Les corrections, une par sorte de problème trouvé par le moteur : pourquoi, puis comment.
  trim: { titre: 'Espaces en trop', texte: 'Un espace invisible suffit pour que l\'ordinateur voie deux produits au lieu d\'un.', comment: 'Tamis enlève l\'espace. Le mot reste le même.', avant: ['Riz', 'Riz␣'], apres: 'Riz' },
  markers: { titre: 'Valeurs vides', texte: 'Chacun note l\'absence à sa façon. L\'ordinateur, lui, y voit de vraies réponses et les compte.', comment: 'Tamis les remplace par de vraies cases vides.', avant: ['N/A', '-', '?'], apres: 'vide' },
  convert: { titre: 'Lire comme un nombre ou une date', texte: 'Dans un fichier, « 1 200 » n\'est d\'abord que du texte : impossible de l\'additionner.', comment: 'Tamis le lit comme un nombre, ou comme une date pour le ranger dans le temps.', avant: ['« 1 200 »'], apres: '1200' },
  duplicates: { titre: 'Lignes en double', texte: 'La même ligne apparaît deux fois, souvent après un copier-coller. La vente serait comptée deux fois.', comment: 'Acceptez pour n\'en garder qu\'une. Refusez si deux ventes identiques ont vraiment eu lieu.', avant: ['Riz, 3 mars, 12', 'Riz, 3 mars, 12'], apres: 'Riz, 3 mars, 12' },
  ambiguous: { titre: 'Deux lectures possibles', texte: 'Le fichier ne dit pas comment lire ces valeurs, et un mauvais choix fausserait toute la suite.', comment: 'Choisissez la lecture qui correspond à vos habitudes. Vous seul la connaissez.', exemple: '03/04 : le 3 avril ici, le 4 mars aux États-Unis.' },
  invalid: { titre: 'Valeur illisible', texte: 'Un mot s\'est glissé dans une colonne de nombres ou de dates. À cause de lui, toute la colonne resterait du texte.', comment: 'Acceptez pour vider la case : elle ne comptera pas. C\'est plus honnête que deviner.', avant: ['voir facture'], apres: 'vide' },
  units: { titre: 'Unités mélangées', texte: 'On n\'additionne pas des euros et des francs CFA : le total ne voudrait rien dire.', comment: 'Gardez une seule unité. Tamis ne convertit pas, car il ne connaît pas le taux de change du jour.' },
  merge: { titre: 'Écritures à réunir', texte: 'Une même chose écrite de plusieurs façons se retrouve coupée en plusieurs barres dans les graphiques.', comment: 'Acceptez si c\'est bien la même chose. Refusez si ce sont deux choses différentes.', avant: ['abidjan', 'ABJ', 'Abidjan'], apres: 'Abidjan' },
  outliers: { titre: 'Valeur inhabituelle', texte: 'Elle est très loin des autres. Si c\'est une faute de frappe, elle fausse toute la moyenne à elle seule.', comment: 'Acceptez si c\'est une erreur. Refusez si c\'est un vrai cas rare, comme une très grosse commande.', avant: ['250 000'], apres: 'vide' },
  fill: { titre: 'Remplir une case vide', texte: 'Certains calculs ignorent les lignes qui ont un trou.', comment: 'Tamis propose une valeur probable. C\'est une estimation : dans le doute, refusez et laissez vide.', avant: ['vide'], apres: '8 (estimé)' },

  // Le nettoyage en général.
  nettoyer: { titre: 'Pourquoi nettoyer ?', texte: 'Une faute dans le fichier devient une erreur dans le résultat. Une ligne copiée compte deux fois. « abidjan » et « Abidjan » deviennent deux villes, chacune avec une partie des ventes.', avant: ['abidjan : 40 ventes', 'Abidjan : 60 ventes'], apres: 'Abidjan : 100 ventes' },
  repondre: { titre: 'Comment répondre ?', texte: 'Regardez l\'exemple à droite : avant, puis après la flèche. Vous êtes sûr ? Acceptez. Vous hésitez ? Refusez, et la donnée reste telle quelle. Votre fichier d\'origine n\'est jamais modifié.' },
  carte: { titre: 'Comment lire ce dessin ?', texte: 'Chaque bande est une colonne de votre fichier, de la première ligne à gauche à la dernière à droite. Un grain montre où se trouvait un problème. Glissez la maille : à sa gauche, le fichier est nettoyé.' },
  lignes: { titre: 'Comment lire ce dessin ?', texte: 'Chaque ligne de votre fichier finit dans un seul de ces trois tas. Touchez un tas pour voir ce qui lui est arrivé, et pourquoi.' },

  // Les méthodes proposées.
  median: { titre: 'La médiane', texte: 'On range les valeurs de la plus petite à la plus grande et on prend celle du milieu. Une valeur géante ne la fait pas bouger.' },
  mean: { titre: 'La moyenne', texte: 'La somme divisée par le nombre de valeurs. Une seule valeur géante suffit à la tirer vers le haut.' },
  most_frequent: { titre: 'La plus fréquente', texte: 'La réponse qui revient le plus souvent dans la colonne.' },
  clear: { titre: 'Vider la case', texte: 'La valeur douteuse disparaît, mais le reste de la ligne continue de compter.' },
  remove_row: { titre: 'Supprimer la ligne', texte: 'Toute la ligne sort du calcul, y compris ses cases justes. À garder pour une ligne entièrement fausse.' },
  sans_risque: { titre: 'Sans risque', texte: 'Ces corrections changent la façon d\'écrire, jamais le sens. Tamis les fait seul, et les note dans le journal.' },

  // La qualité.
  score: { titre: 'Le score de qualité', texte: 'Une note qui réunit quatre critères. Les cases remplies comptent pour 40 %, les valeurs lisibles pour 30 %, la cohérence et l\'unicité pour 15 % chacune.' },
  completeness: { titre: 'Complétude', texte: 'La part des cases remplies. À 90, une case sur dix est vide.' },
  validity: { titre: 'Validité', texte: 'La part des valeurs qui se lisent comme prévu : un nombre dans une colonne de nombres, une date dans une colonne de dates.' },
  consistency: { titre: 'Cohérence', texte: 'Chaque chose est-elle écrite d\'une seule façon ? « Abidjan » et « ABIDJAN » font baisser cette note.' },
  uniqueness: { titre: 'Unicité', texte: 'La part des lignes qui n\'apparaissent qu\'une fois. Les copies la font baisser.' },
  confiance: { titre: 'Le niveau de confiance', texte: 'Il dit jusqu\'où croire la décision. Il est élevé avec un fichier propre, au moins 200 lignes, un écart net et un hasard quasiment exclu.' },

  // Les mots des décisions et des graphiques.
  colonnes: { titre: 'Comment lire ce graphique ?', texte: 'Chaque colonne de grains est un groupe, ou une période. Plus elle monte, plus la valeur est grande. L\'échelle est à gauche. En jaune, ce dont parle la décision. Sous la ligne du zéro, la valeur est négative.' },
  nuage: { titre: 'Comment lire ce graphique ?', texte: 'Chaque grain est une ligne de votre fichier. Il est d\'autant plus à droite, et d\'autant plus haut, que ses deux valeurs sont grandes. Si les grains montent vers la droite, les deux valeurs augmentent ensemble.' },
  moyenne_ligne: { titre: 'Moyenne par ligne', texte: 'Une ligne est souvent une vente. On additionne la valeur de toutes les lignes du groupe, puis on divise par leur nombre : c\'est ce que rapporte, ou coûte, une ligne ordinaire.' },
  marge: { titre: 'La marge', texte: 'D\'habitude, c\'est ce qui reste d\'une vente une fois son coût enlevé. Une marge négative veut dire que l\'on vend à perte.', exemple: 'Vendu 2 500, acheté 2 000 : marge de 500.' },
  negatif: { titre: 'En négatif', texte: 'La valeur est sous zéro. Pour une marge, cela veut dire que chaque vente fait perdre de l\'argent.' },
  part: { titre: 'Une part', texte: 'Combien de lignes sur cent sont dans ce cas.', exemple: '39 % « En retard » : 39 livraisons sur 100.' },
  points: { titre: 'Des points', texte: 'L\'écart entre deux pourcentages.', exemple: 'De 11 % à 39 %, il y a 28 points.' },
  ecart_reel: { titre: 'L\'écart réel', texte: 'Un fichier n\'est qu\'un extrait de la réalité : l\'écart mesuré n\'est jamais exact. Le vrai se trouve presque sûrement entre ces deux bornes. Plus elles sont proches, plus le chiffre est solide.' },
  tendance: { titre: 'La tendance', texte: 'La ligne droite qui suit le mieux l\'évolution. Elle gomme les hauts et les bas d\'un mois à l\'autre pour montrer la direction générale.' },
  saison: { titre: 'Un effet de saison', texte: 'Un mouvement qui revient chaque année à la même époque, comme les ventes de décembre. Il ne dit pas que l\'activité progresse vraiment.', exemple: 'Comparez avec le même mois de l\'année d\'avant.' },
  correlation: { titre: 'Une corrélation', texte: 'Une note de −1 à 1 qui dit si deux valeurs bougent ensemble. Près de 1, elles montent ensemble. Près de −1, l\'une monte quand l\'autre baisse. Près de 0, aucun lien.' },
  mesures_lien: { titre: 'Pearson et Spearman', texte: 'Deux façons de mesurer un lien. La première cherche une ligne droite. La seconde regarde seulement si l\'ordre est le même, et résiste mieux aux valeurs géantes.' },
  cause: { titre: 'Lien et cause', texte: 'Deux valeurs peuvent monter ensemble sans que l\'une agisse sur l\'autre : une troisième chose les fait peut-être bouger toutes les deux.', exemple: 'Glaces et lunettes de soleil se vendent ensemble, à cause de la chaleur.' },
  hasard: { titre: 'Le hasard', texte: 'Un écart peut apparaître par chance, comme cinq « pile » de suite. Tamis calcule cette possibilité et ne garde que les écarts qui la dépassent nettement.' },

  // Les colonnes.
  type: { titre: 'Le type d\'une colonne', texte: 'Il dit ce qu\'on peut en faire : additionner des nombres, suivre des dates, comparer des catégories. Un identifiant, lui, ne s\'additionne pas.' },
  sensible: { titre: 'Colonne sensible', texte: 'Un nom, un téléphone, un e-mail : ce qui désigne une personne. Tamis ne l\'analyse pas et ne la montre pas à l\'IA.' },

  // Les étapes du parcours.
  envoyer: { titre: 'Envoyer', texte: 'Vous donnez un fichier CSV ou Excel et une question. Dans cette démo, c\'est déjà fait.' },
  verifier: { titre: 'Vérifier', texte: 'Tamis reconnaît chaque colonne : date, nombre, catégorie. Vous corrigez s\'il se trompe.' },
  corriger: { titre: 'Corriger', texte: 'Doublons, cases vides, fautes de frappe : Tamis propose, vous acceptez ou refusez.' },
  analyser: { titre: 'Analyser', texte: 'Tamis calcule seul : il compare, cherche des liens et des tendances, puis écarte ce qui peut venir du hasard. Dans cette démo, c\'est déjà fait.' },
  decider: { titre: 'Décider', texte: 'Vous lisez les actions conseillées, de la plus utile à la moins utile, chacune avec sa preuve.' },
  explorer: { titre: 'Explorer', texte: 'Vous filtrez le tableau de bord, vous testez un changement de prix, vous contrôlez la qualité.' },
  exporter: { titre: 'Exporter', texte: 'Vous gardez le rapport PDF, les données propres et le journal des corrections.' },
} satisfies Record<string, Explication>

export type Mot = keyof typeof LEXIQUE
/* Où ces mots se cachent dans les phrases du moteur. Le premier trouvé l'emporte. */
const TERMES: [string, Mot][] = [
  ['moyennes? par ligne|par ligne, en moyenne', 'moyenne_ligne'], ['écart réel', 'ecart_reel'], ['effet de saison', 'saison'], ['pas une cause', 'cause'],
  ['Pearson|Spearman', 'mesures_lien'], ['corrélation', 'correlation'], ['(?<!a )tendance', 'tendance'], ['en négatif|sous zéro', 'negatif'],
  ['doublons?', 'duplicates'], ['valeurs? inhabituelles?', 'outliers'], ['qualité sur 100|qualité des données', 'score'], ['hasard', 'hasard'],
  ['médiane', 'median'], ['moyenne', 'mean'], ['marge', 'marge'], ['points', 'points'],
]
/* « l' » reste collé à son mot : sinon la ligne peut se couper entre les deux. */
const CHERCHE = new RegExp(`(?<![\\p{L}-])(?:[ldn]['’])?(?:${TERMES.map(([t]) => `(${t})`).join('|')})(?![\\p{L}-])`, 'giu')

/** Découpe un texte autour des mots à expliquer. Chacun ne l'est qu'une fois. */
export function reperer(texte: string): { texte: string, mot?: Mot }[] {
  const sortie: { texte: string, mot?: Mot }[] = [], vus = new Set<Mot>()
  let fin = 0
  for (const t of texte.matchAll(CHERCHE)) {
    const mot = TERMES[t.slice(1).findIndex(g => g !== undefined)]![1]
    if (vus.has(mot)) continue
    vus.add(mot)
    if (t.index > fin) sortie.push({ texte: texte.slice(fin, t.index) })
    sortie.push({ texte: t[0], mot })
    fin = t.index + t[0].length
  }
  if (fin < texte.length) sortie.push({ texte: texte.slice(fin) })
  return sortie
}
export const estMot = (m: string): m is Mot => m in LEXIQUE
