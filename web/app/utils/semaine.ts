/* Les visites selon le jour de la semaine : pour savoir quand partager un lien. */
export const SEMAINE = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'] as const
const rang = (jour: string) => (new Date(`${jour}T12:00:00Z`).getUTCDay() + 6) % 7

/** La moyenne de chaque jour de la semaine. Les jours d'avant le premier compté n'existent pas ; aujourd'hui, pas fini, ne compte que sur une semaine. */
export function parSemaine(jours: { day: string, visits: number }[], depuis: string) {
  const comptes = (jours.length > 7 ? jours.slice(0, -1) : jours).filter(j => j.day >= depuis)
  return SEMAINE.map((nom, i) => {
    const v = comptes.filter(j => rang(j.day) === i).map(j => j.visits)
    return { nom, moyenne: v.length ? v.reduce((t, n) => t + n, 0) / v.length : null }
  })
}

/** La phrase sous les barres. Elle n'annonce un meilleur jour que s'il se détache, et vu plus d'une fois. */
export function direSemaine(barres: ReturnType<typeof parSemaine>, semaines: number): { meilleur: number | null, phrase: string } {
  const valeurs = barres.map(b => b.moyenne ?? 0), plus = Math.max(...valeurs)
  if (!plus) return { meilleur: null, phrase: 'Pas encore de visite sur cette période.' }
  if (valeurs.filter(v => v === plus).length > 1) return { meilleur: null, phrase: 'Aucun jour ne se détache des autres.' }
  const i = valeurs.indexOf(plus), nom = barres[i]!.nom, second = Math.max(...valeurs.filter(v => v !== plus))
  // Un écart de moins de 15 % se renverse la semaine suivante.
  if (plus < second * 1.15) return { meilleur: i, phrase: `Les jours se ressemblent\u00a0: le ${nom} devance à peine les autres.` }
  return { meilleur: i, phrase: semaines < 2 ? `Le ${nom} arrive en tête, sur une seule semaine\u00a0: à confirmer sur 30 jours.` : `Le ${nom} est votre meilleur jour\u00a0: c'est le bon moment pour partager un lien.` }
}
