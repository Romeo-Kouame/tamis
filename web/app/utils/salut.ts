/* La salutation suit l'heure de la personne, pas celle du serveur. */
export function saluer(date: Date) {
  const h = date.getHours()
  if (h < 5) return { mot: 'Bonsoir', quand: 'cette nuit' }
  if (h < 12) return { mot: 'Bonjour', quand: 'ce matin' }
  return h < 18 ? { mot: 'Bon après-midi', quand: 'cet après-midi' } : { mot: 'Bonsoir', quand: 'ce soir' }
}
