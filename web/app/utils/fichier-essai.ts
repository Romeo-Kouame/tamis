/* Fichier fictif de l'essai. Il est identique à l'octet près dans tous les navigateurs :
   le serveur vérifie son empreinte et refuse tout autre contenu. */
export const LIGNES = 200_000
export const DOUBLONS = 200

const VILLES = ['Abidjan', 'Bouaké', 'Yamoussoukro', 'San-Pédro', 'Korhogo']
const PRODUITS = ['Riz 25 kg', 'Huile 5 L', 'Lait en poudre', 'Sucre', 'Café', 'Savon parfumé', 'Pâtes']

export function creerFichierEssai(): Blob {
  let graine = 11
  const tirer = (n: number) => (graine = (graine * 48271) % 2147483647) % n
  const deux = (n: number) => String(n).padStart(2, '0')
  const morceaux = ['date,ville,produit,quantite,prix,reference\n']
  let bloc = ''
  for (let i = 1; i <= LIGNES; i++) {
    const ligne = `2025-${deux(tirer(12) + 1)}-${deux(tirer(28) + 1)},${VILLES[tirer(5)]},${PRODUITS[tirer(7)]},${tirer(40) + 1},${500 + tirer(400) * 50},V${String(i).padStart(6, '0')}\n`
    bloc += ligne
    if (i % (LIGNES / DOUBLONS) === 0) {
      morceaux.push(bloc + ligne)
      bloc = ''
    }
  }
  return new Blob(morceaux, { type: 'text/csv' })
}
