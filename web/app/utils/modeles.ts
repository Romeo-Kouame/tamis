/* Les 4 modèles et leurs exemples fictifs, créés par scripts/modeles.py, et des questions selon l'activité. */
export interface ModeleFichier { id: string, nom: string, contient: string, question: string }
export const MODELES: ModeleFichier[] = [
  { id: 'ventes', nom: 'Ventes', contient: 'Date, point de vente, article, quantité, montant, marge', question: 'Quels articles dois-je arrêter ?' },
  { id: 'stock', nom: 'Stock', contient: 'Date, rayon, article, stock restant, ventes de la semaine, jours de rupture', question: 'Quels rayons sont le plus souvent en rupture ?' },
  { id: 'depenses', nom: 'Dépenses', contient: 'Date, catégorie, bénéficiaire, moyen de paiement, montant, justificatif', question: 'Quelles dépenses n\'ont pas de justificatif ?' },
  { id: 'notes', nom: 'Notes d\'élèves', contient: 'Date, numéro de l\'élève, classe, matière, note, absences', question: 'Dans quelle matière les notes sont-elles les plus basses ?' },
]
export const adresseModele = (id: string) => `/modeles/modele-${id}.xlsx`
export async function lireExemple(id: string): Promise<File> {
  const r = await fetch(`/modeles/exemple-${id}.csv`)
  if (!r.ok) throw new Error('exemple')
  return new File([await r.blob()], `exemple-${id}.csv`, { type: 'text/csv' })
}

export type Metier = 'commerce' | 'etudes' | 'association'
export const QUESTIONS: Record<Metier, string[]> = {
  commerce: ['Quels produits dois-je arrêter ?', 'Quel point de vente rapporte le moins ?', 'Pendant quels mois mes ventes baissent-elles ?'],
  etudes: ['Dans quelle matière les notes sont-elles les plus basses ?', 'Quelles réponses reviennent le plus dans mon enquête ?', 'Y a-t-il un lien entre les absences et les notes ?'],
  association: ['Quelles dépenses pèsent le plus ?', 'Pendant quels mois les cotisations baissent-elles ?', 'Quelles activités attirent le plus de monde ?'],
}
