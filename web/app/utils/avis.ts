import { compter, dateHeure, nombre } from './nombres.ts'

/* Les avis de l'espace : le nombre d'analyses, une suppression proche, un commentaire, une planification. */
export interface Avis {
  id: string, kind: 'quota' | 'ready' | 'expiry' | 'schedule' | 'comment', before: number | null, after: number | null
  job_id: string | null, due: string | null, detail: string | null, created_at: string, read: boolean
}
export const direQuota = (avant: number, apres: number) => `Vous avez maintenant ${compter(apres, 'analyse')} par jour. Avant, c'était ${nombre(avant)}.`
const PLANIFICATION: Record<string, string> = {
  failed: 'Une analyse planifiée n\'a pas pu lire sa feuille cette semaine. Tamis réessaiera la semaine prochaine.',
  failures: 'Une planification s\'est arrêtée : sa feuille n\'a pas pu être lue trois semaines de suite.',
  away: 'Vos planifications sont en pause : vous n\'êtes pas venu depuis deux mois.',
}
/** Le texte d'un avis, et la page où il mène. */
export function direAvis(a: Omit<Avis, 'id' | 'created_at' | 'read'>): { texte: string, vers?: string, lien?: string } {
  if (a.kind === 'quota') return { texte: direQuota(a.before ?? 0, a.after ?? 0) }
  if (a.kind === 'ready') return { texte: 'Votre analyse planifiée est prête.', vers: `/analyses/${a.job_id}`, lien: 'La lire' }
  if (a.kind === 'comment') return { texte: 'Quelqu\'un a commenté un résultat que vous avez partagé.', vers: `/analyses/${a.job_id}#commentaires`, lien: 'Lire le commentaire' }
  if (a.kind === 'schedule') return { texte: PLANIFICATION[a.detail ?? ''] ?? PLANIFICATION.failed!, vers: '/analyses#planifiees', lien: 'Voir la planification' }
  const n = a.after ?? 1
  return {
    texte: `${n > 1 ? `${n} analyses vont être effacées` : 'Une analyse va être effacée'}${a.due ? `, ${n > 1 ? 'les premières ' : ''}le ${dateHeure(a.due)}` : ' bientôt'}. Téléchargez avant ce qui vous sert encore.`,
    vers: '/analyses', lien: 'Ouvrir mes analyses',
  }
}

/** Ce que le propriétaire lit après avoir changé un nombre d'analyses. */
export function direEnvoi(email: string, apres: number, envoi: 'parti' | 'rate' | 'inutile') {
  const fait = `${email} a maintenant ${compter(apres, 'analyse')} par jour.`
  if (envoi === 'parti') return `${fait} L'avis est dans son espace et dans sa boîte mail.`
  if (envoi === 'rate') return `${fait} L'avis est dans son espace, mais l'e-mail n'est pas parti.`
  return `${fait} L'avis est dans son espace. Aucun e-mail : cette personne a choisi de ne pas en recevoir.`
}
