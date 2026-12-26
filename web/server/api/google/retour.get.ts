/* Google renvoie ici, avec un code à usage unique. L'adresse vérifiée est gardée, chiffrée, le temps que la page finisse l'entrée :
   le serveur d'analyse peut dormir, et une première venue demande d'accepter les règles. */
export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  const session = await sessionGoogle(event), { etat, nonce, preuve, suite, rester } = session.data
  const { state, code, error } = getQuery(event)
  const revenir = (google: string, email?: string) => {
    const vers = new URLSearchParams({ google, ...(suite && { suite }), ...(rester === false && { rester: '0' }) })
    // L'adresse passe après le dièse : elle n'est écrite dans aucun journal.
    return sendRedirect(event, `/connexion?${vers}${email ? `#email=${encodeURIComponent(email)}` : ''}`)
  }
  const sortir = async (pourquoi: string, email?: string) => {
    await session.clear()
    return revenir(pourquoi, email)
  }
  // Un retour que ce navigateur n'a pas demandé est refusé.
  if (!googlePret(event) || !etat || !nonce || !preuve || state !== etat) return sortir('panne')
  if (typeof code !== 'string') return sortir(error === 'access_denied' ? 'annule' : 'panne')
  const lu = await adresseGoogle(event, code, preuve, nonce).catch((e: { status?: number }) => {
    console.error('Google ne confirme pas la connexion :', e.status ?? 'sans réponse')
    return null
  })
  if (!lu) return sortir('panne')
  if (!lu.sure) return sortir('code', lu.email)
  await session.update({ etat: undefined, nonce: undefined, preuve: undefined, email: lu.email })
  return revenir('ok')
})
