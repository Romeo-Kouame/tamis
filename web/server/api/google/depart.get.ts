/* Le bouton « Continuer avec Google » mène ici, puis chez Google. */
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  if (!googlePret(event)) return sendRedirect(event, '/connexion')
  const { vers, ...garde } = partir(event), { suite, rester } = getQuery(event)
  const session = await sessionGoogle(event)
  await session.update({ ...garde, suite: adresseInterne(suite, ''), rester: rester !== '0', email: undefined })
  return sendRedirect(event, vers)
})
