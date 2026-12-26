/* Ce que Google dit de la personne. Tout est vérifié ici, à part, pour être testé sans réseau. */
const EMETTEURS = ['https://accounts.google.com', 'accounts.google.com']

/** `sure` : Google gère lui-même cette adresse (Gmail ou messagerie d'entreprise). Sinon, il l'a vérifiée un jour, mais elle a pu changer de mains. */
export function lireJeton(jeton: unknown, attendu: { id: string, nonce: string }, maintenant = Date.now()): { email: string, sure: boolean } | null {
  try {
    const milieu = (jeton as string).split('.')[1]!.replace(/-/g, '+').replace(/_/g, '/')
    const dit = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(milieu), c => c.charCodeAt(0)))) as Record<string, unknown>
    const valable = EMETTEURS.includes(dit.iss as string) && dit.aud === attendu.id && typeof dit.exp === 'number' && dit.exp * 1000 > maintenant
      && !!attendu.nonce && dit.nonce === attendu.nonce && dit.email_verified === true && typeof dit.email === 'string'
    if (!valable) return null
    const email = (dit.email as string).toLowerCase()
    return { email, sure: email.endsWith('@gmail.com') || (typeof dit.hd === 'string' && !!dit.hd) }
  }
  catch {
    return null
  }
}
