export const PRIVEES = /^\/(analyses|cles|connexion|comparer|messages|comptes?|tableau-de-bord|suivi)(\/|$)/
/** Seules les pages publiques sont comptées, sans filtre ni identifiant dans l'adresse. `null` : ne rien envoyer. */
export const adresseMesuree = (url: string) => {
  const { origin, pathname } = new URL(url)
  return PRIVEES.test(pathname) || /^\/partage(\/|$)/.test(pathname) ? null : origin + pathname
}
