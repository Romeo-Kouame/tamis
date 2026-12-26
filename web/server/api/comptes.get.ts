/* Les comptes sont-ils ouverts ? Seulement si le site peut envoyer les codes. Google s'y ajoute quand il est réglé. */
export default defineEventHandler((event) => {
  setHeader(event, 'Cache-Control', 'public, max-age=0, s-maxage=60')
  const ouverts = courrierPret(event)
  return { ouverts, google: ouverts && googlePret(event) }
})
