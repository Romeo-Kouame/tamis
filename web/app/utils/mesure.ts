/** Seules les pages publiques sont comptées, sans filtre ni identifiant dans l'adresse. `null` : ne rien envoyer. */
export const adresseMesuree = (url: string) => {
  const { origin, pathname } = new URL(url)
  return /^\/(analyses|cles|connexion|partage)(\/|$)/.test(pathname) ? null : origin + pathname
}
