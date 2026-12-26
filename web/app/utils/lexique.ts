/* Les mots du métier, expliqués en deux phrases à qui n'a jamais nettoyé un fichier. La bulle s'ouvre au survol, au clavier ou au toucher. */
export interface Explication { titre: string, texte: string, exemple?: string }

export const LEXIQUE = {
  // Les corrections, une par sorte de problème trouvé par le moteur.
  trim: { titre: 'Espaces en trop', texte: 'Un espace invisible suffit pour que l\'ordinateur voie deux mots différents. L\'enlever ne change pas le sens.', exemple: '« Riz » et « Riz␣ » deviennent un seul produit.' },
  markers: { titre: 'Valeurs vides', texte: 'Chacun note l\'absence à sa façon : N/A, tiret, point d\'interrogation. Tamis en fait de vraies cases vides, pour ne pas les compter comme des valeurs.' },
  convert: { titre: 'Lire comme un nombre ou une date', texte: 'Dans un fichier, « 1 200 » n\'est d\'abord que du texte. Il faut le lire comme un nombre pour l\'additionner, ou comme une date pour le ranger dans le temps.' },
  duplicates: { titre: 'Lignes en double', texte: 'La même ligne apparaît deux fois, souvent après un copier-coller. La garder compterait la même vente deux fois.', exemple: 'Refusez si deux ventes identiques ont vraiment eu lieu.' },
  ambiguous: { titre: 'Deux lectures possibles', texte: 'Le fichier ne dit pas comment lire ces valeurs, et vous seul le savez. Un mauvais choix fausserait toute la suite.', exemple: '03/04 : le 3 avril ici, le 4 mars aux États-Unis.' },
  invalid: { titre: 'Valeur illisible', texte: 'Un texte s\'est glissé dans une colonne de nombres ou de dates. Vider la case est plus honnête que deviner : elle ne comptera pas.', exemple: '« à voir » dans une colonne de prix.' },
  units: { titre: 'Unités mélangées', texte: 'On n\'additionne pas des euros et des francs CFA. Tamis ne convertit pas, car il ne connaît pas le taux de change du jour.' },
  merge: { titre: 'Écritures à réunir', texte: 'Une même chose écrite de plusieurs façons se retrouve coupée en plusieurs barres dans les graphiques. Les réunir donne un seul total, le bon.', exemple: '« abidjan », « Abidjan » et « ABJ ».' },
  outliers: { titre: 'Valeur inhabituelle', texte: 'Elle est très loin des autres : une faute de frappe, ou un vrai cas rare. Une seule peut fausser toute une moyenne, d\'où la question.', exemple: 'Un prix de 250 000 quand les autres sont autour de 2 500.' },
  fill: { titre: 'Remplir une case vide', texte: 'On met une valeur probable à la place de celle qui manque. C\'est pratique pour calculer, mais c\'est une estimation : dans le doute, laissez vide.' },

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
export const estMot = (m: string): m is Mot => m in LEXIQUE
