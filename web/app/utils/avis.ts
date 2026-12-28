/* Les avis de l'espace : ce que le propriétaire a changé pour ce compte. */
export interface Avis { id: string, kind: string, before: number, after: number, created_at: string, read: boolean }
export const direAvis = (a: Pick<Avis, 'before' | 'after'>) => `Vous avez maintenant ${compter(a.after, 'analyse')} par jour. Avant, c'était ${nombre(a.before)}.`

/** Ce que le propriétaire lit après avoir changé un nombre d'analyses. */
export function direEnvoi(email: string, apres: number, envoi: 'parti' | 'rate' | 'inutile') {
  const fait = `${email} a maintenant ${compter(apres, 'analyse')} par jour.`
  if (envoi === 'parti') return `${fait} L'avis est dans son espace et dans sa boîte mail.`
  if (envoi === 'rate') return `${fait} L'avis est dans son espace, mais l'e-mail n'est pas parti.`
  return `${fait} L'avis est dans son espace. Aucun e-mail : cette personne a choisi de ne pas en recevoir.`
}
