/* Mode économie de données : ni dessin 3D, ni police à charger, ni vidéo, ni mouvement. Choisi ici, ou demandé par le téléphone.
   Un petit script, dans l'en-tête de chaque page, pose la marque avant le premier affichage. */
export const economie = () => import.meta.client && document.documentElement.dataset.economie === '1'
export function choisirEconomie(oui: boolean) {
  try {
    localStorage.setItem('economie', oui ? '1' : '0')
  }
  catch { /* stockage refusé : le réglage dure le temps de la page */ }
  document.documentElement.dataset.economie = oui ? '1' : '0'
}
