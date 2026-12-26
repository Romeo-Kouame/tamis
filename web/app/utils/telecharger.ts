/* Télécharger en montrant où l'on en est : le serveur prépare, le fichier arrive, il est enregistré. */
export interface Avancement { etat: 'prepare' | 'arrive' | 'fait', recu: number, total: number, texte?: string }

/** Le message du serveur, ou une phrase qui dit quoi faire. */
async function refus(r: Response): Promise<Error> {
  const e = await r.json().then((d: { error?: { message?: string, request_id?: string } }) => d.error, () => undefined)
  return new Error(e?.message ? `${e.message}${r.status >= 500 && e.request_id ? ` Numéro à transmettre : ${e.request_id}.` : ''}` : 'Le fichier n\'a pas pu être préparé. Réessayez dans une minute.')
}

/** Lit le fichier morceau par morceau. `total` vaut 0 quand personne ne connaît sa taille. */
export async function lireFichier(r: Response, connu: number, au: (recu: number, total: number) => void): Promise<Blob> {
  if (!r.ok) throw await refus(r)
  // La longueur annoncée est celle des octets compressés : elle ne sert que sans compression.
  const total = Number(r.headers.get('x-file-size')) || connu || (r.headers.get('content-encoding') ? 0 : Number(r.headers.get('content-length')) || 0)
  const type = r.headers.get('content-type') ?? 'application/octet-stream'
  if (!r.body) return r.blob()
  const lecteur = r.body.getReader(), morceaux: Uint8Array<ArrayBuffer>[] = []
  let recu = 0
  au(0, total)
  for (;;) {
    const { done, value } = await lecteur.read()
    if (done) break
    morceaux.push(value as Uint8Array<ArrayBuffer>)
    recu += value.length
    au(recu, total)
  }
  if (!recu || total && recu < total) throw new Error('Le téléchargement a été coupé. Vérifiez votre réseau, puis réessayez.')
  return new Blob(morceaux, { type })
}

export async function telechargerFichier(adresse: string, nom: string, connu: number, au: (recu: number, total: number) => void) {
  const r = await fetch(adresse).catch(() => {
    throw new Error('Connexion impossible. Vérifiez votre réseau, puis réessayez.')
  })
  const lien = URL.createObjectURL(await lireFichier(r, connu, au))
  Object.assign(document.createElement('a'), { href: lien, download: nom }).click()
  setTimeout(() => URL.revokeObjectURL(lien), 10_000)
}
