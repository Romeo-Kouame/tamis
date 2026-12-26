/* Questions fréquentes : réponses écrites d'avance, affichées tout de suite et sans IA. */
export const PAGES_AIDE: Record<string, string> = {
  '/demo': 'Voir la démo',
  '/documentation': 'Lire la documentation',
  '/etude-de-cas': 'Lire l\'étude de cas',
  '/demander-une-cle': 'Demander une clé',
  '/essai': 'Lancer l\'essai en direct',
  '/connexion': 'Ouvrir la connexion',
  '/confidentialite': 'Lire la page Confidentialité',
  '/conditions': 'Lire les conditions',
  '/contact': 'Écrire à l\'auteur',
  '/mentions-legales': 'Voir les mentions légales',
}

export const FREQUENTES = [
  {
    question: 'Tamis, c\'est quoi ?',
    reponse: 'Vous donnez un fichier CSV ou Excel et une question. Tamis repère les problèmes du fichier, le nettoie, l\'analyse, puis vous rend un tableau de bord et des décisions, chacune avec ses preuves et son niveau de confiance.',
    page: '/demo',
  },
  {
    question: 'Comment analyser mon fichier ?',
    reponse: 'Il vous faut une clé d\'API, gratuite. Demandez-la avec le formulaire du site. Vous envoyez ensuite votre fichier avec le script Python fourni. En attendant, la démo montre le résultat sur des ventes fictives.',
    page: '/demander-une-cle',
  },
  {
    question: 'Mes données sont-elles protégées ?',
    reponse: 'Votre fichier n\'est plus accessible 7 jours après l\'envoi, et vous pouvez l\'effacer avant. Chaque clé ne voit que ses propres analyses. L\'IA reçoit votre question et le nom des colonnes non sensibles, jamais vos lignes ni vos chiffres.',
    page: '/confidentialite',
  },
  {
    question: 'Est-ce gratuit ?',
    reponse: 'Oui. Rien n\'est vendu sur ce site. Avec une clé, vous pouvez lancer 20 analyses par jour.',
    page: '/conditions',
  },
] as const
