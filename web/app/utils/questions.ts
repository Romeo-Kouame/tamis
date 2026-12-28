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
  '/etat': 'Voir l\'état du service',
  '/mentions-legales': 'Voir les mentions légales',
}

interface Frequente { question: string, reponse: string, page: string, /** Quand les comptes sont ouverts. */ compte?: { reponse: string, page: string } }
export const FREQUENTES: Frequente[] = [
  {
    question: 'Tamis, c\'est quoi ?',
    reponse: 'Vous donnez un fichier CSV ou Excel et une question. Tamis repère les problèmes du fichier, le nettoie, l\'analyse, puis vous rend un tableau de bord et des décisions, chacune avec ses preuves et son niveau de confiance.',
    page: '/demo',
  },
  {
    question: 'Comment analyser mon fichier ?',
    reponse: 'Il vous faut une clé d\'API, gratuite. Demandez-la avec le formulaire du site. Vous envoyez ensuite votre fichier avec le script Python fourni. En attendant, la démo montre le résultat sur des ventes fictives.',
    page: '/demander-une-cle',
    compte: {
      reponse: 'Ouvrez la page Connexion et créez un compte : un code vérifie votre e-mail, puis vous choisissez un mot de passe. Vous y envoyez votre fichier, 5 fois par jour. Pour appeler Tamis depuis un programme, demandez plutôt une clé d\'API, gratuite elle aussi.',
      page: '/connexion',
    },
  },
  {
    question: 'Mes données sont-elles protégées ?',
    reponse: 'Votre fichier n\'est plus accessible 7 jours après l\'envoi, et vous pouvez l\'effacer avant. Chacun ne voit que ses propres analyses. L\'IA reçoit votre question et le nom des colonnes non sensibles, jamais vos lignes ni vos chiffres.',
    page: '/confidentialite',
  },
  {
    question: 'Est-ce gratuit ?',
    reponse: 'Oui. Rien n\'est vendu sur ce site. Avec une clé, vous pouvez lancer 20 analyses par jour.',
    page: '/conditions',
    compte: { reponse: 'Oui. Rien n\'est vendu sur ce site. Vous avez 5 analyses par jour avec un compte, 20 avec une clé d\'API.', page: '/conditions' },
  },
]
