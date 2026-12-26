/* Les comptes sont-ils ouverts ? Seulement si le site peut envoyer les codes. */
export default defineEventHandler((event) => {
  setHeader(event, 'Cache-Control', 'public, max-age=0, s-maxage=60')
  return { ouverts: courrierPret(event) }
})
