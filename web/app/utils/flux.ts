/* Lit une réponse envoyée par morceaux : une étape JSON par bloc « data: … ». */
export async function lireEtapes<T>(flux: ReadableStream<Uint8Array>, au: (etape: T) => void) {
  const lecteur = flux.getReader(), texte = new TextDecoder()
  let reste = ''
  for (;;) {
    const { done, value } = await lecteur.read()
    reste += texte.decode(value, { stream: !done })
    // Un bloc peut arriver coupé en deux : le dernier morceau attend sa suite.
    const blocs = reste.split('\n\n')
    reste = blocs.pop()!
    for (const b of blocs) if (b.startsWith('data: ')) au(JSON.parse(b.slice(6)) as T)
    if (done) return
  }
}
