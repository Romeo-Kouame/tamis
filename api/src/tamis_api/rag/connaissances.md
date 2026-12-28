# Ce que l'assistant sait de Tamis

Fiches courtes, lues par la recherche avec les documents du projet. À relire quand une fonction, une limite ou une condition change, puis : `uv run scripts/rag.py index`.

## À quoi sert Tamis
page: /demo
question: À quoi sert Tamis ?

Ce site présente Tamis, un outil qui prend un fichier de données, CSV ou Excel, et une question. Il repère les problèmes du fichier, le nettoie, l'analyse, puis donne un tableau de bord et des décisions justifiées. Exemple de question : quels produits arrêter ? Il convient à tout domaine : ventes, notes d'élèves, récoltes, livraisons, consultations médicales.

## Comment se déroule une analyse
page: /demo
question: Comment se déroule une analyse ?

On envoie un fichier et une question. Tamis détecte le type des colonnes et les données personnelles, qu'on peut corriger. Il propose des corrections, on accepte ou on refuse, puis viennent les décisions et le tableau de bord. Une analyse dure 4 minutes au plus, souvent bien moins.

## Quelles corrections Tamis propose
page: /demo
question: Quelles corrections Tamis propose-t-il ?

Tamis supprime les lignes en double, ou doublons, et propose de corriger les cases vides, les écritures différentes d'un même nom (« Abidjan », « abidjan »), les valeurs extrêmes, les dates et nombres ambigus. Les corrections sans risque sont appliquées d'office. Celles qui présentent un risque attendent un accord. Le fichier original, celui d'origine, n'est jamais modifié ni abîmé : Tamis travaille sur une copie. Chaque changement est noté dans un journal.

## Ce que contient une décision
page: /demo
question: Que contient une décision ?

Chaque décision donne un constat, les chiffres qui le prouvent, une action possible et un niveau de confiance : élevé, moyen ou faible. Un niveau faible est une piste à vérifier. Si rien ne se distingue du hasard, Tamis le dit au lieu d'inventer une conclusion. Un lien entre deux colonnes n'est pas une cause.

## Peut-on faire confiance aux résultats
page: /etude-de-cas
question: Peut-on faire confiance aux résultats ?

Une analyse automatique peut se tromper : relisez toujours les preuves et le niveau de confiance avant de décider. Chaque écart est testé et vérifié par une seconde méthode. Sur 264 tableaux tirés au hasard, aucune décision n'a reçu une confiance élevée. Tous les chiffres viennent du code, jamais de l'IA.

## Ce qu'on obtient à la fin
page: /demo
question: Qu'est-ce que j'obtiens à la fin ?

Un tableau de bord interactif avec des filtres et des graphiques en barres, en courbes ou en nuage de points, les décisions, un rapport PDF, une présentation PowerPoint, les données propres en CSV ou Parquet, et le journal de chaque correction.

## Exporter vers PowerPoint ou en image
page: /demo
question: Peut-on exporter vers PowerPoint ?

L'onglet « Exports » d'un résultat donne une présentation PowerPoint : une diapo par décision, avec sa preuve et l'action conseillée. Textes et graphiques se modifient dans PowerPoint. Dans le tableau de bord, le bouton « Image » au-dessus d'un graphique l'enregistre en PNG, à coller dans un document ou à envoyer.

## Réutiliser le même nettoyage chaque mois
page: /documentation
question: Peut-on réutiliser le même nettoyage chaque mois ?

Quand un fichier revient avec les mêmes colonnes, par exemple les ventes de chaque mois, on peut cocher « Retenir ces choix ». Au fichier suivant, Tamis place déjà les mêmes réponses pour les types de colonnes et les corrections. On les vérifie, puis on valide : rien n'est appliqué tout seul. Un bouton permet d'oublier ces choix.

## Poser une question sur un résultat
page: /demo
question: Peut-on poser une question sur un résultat ?

On peut écrire une question en français sur un résultat, par exemple « quelle ville vend le plus ? », dans la démo aussi. Le code calcule la réponse, et dit quand il ne peut pas répondre. Cette boîte se trouve dans la page du résultat : l'assistant du site, lui, ne voit aucun résultat.

## Comprendre un résultat sans être spécialiste
page: /demo
question: Faut-il être spécialiste pour comprendre un résultat ?

En haut d'un résultat, « Vos données en bref » raconte le fichier en quelques phrases simples : de quoi il parle, les chiffres à retenir, ce qui pèse le plus, l'évolution et la confiance à lui accorder. Dans la page, un mot souligné de points s'explique au survol ou au toucher : doublon, médiane, valeur inhabituelle, score de qualité. Dans « Ligne par ligne », chaque point est une ligne du fichier, avec une phrase qui dit comment lire le graphique et ce que l'on y voit.

## Trouver quoi demander à son fichier
page: /demo
question: Je ne sais pas quoi demander à mon fichier : que faire ?

Dès qu'un fichier est choisi, Tamis propose des questions faites avec ses propres colonnes. Il les prépare dans le navigateur, avant l'envoi. Sur un résultat, d'autres questions sont proposées à côté du résumé.

## Simuler un changement de prix, de coût ou de quantités
page: /demo
question: Peut-on simuler un changement de prix ?

L'onglet « Et si ? » d'un résultat permet de changer un prix, un coût ou des quantités, par exemple arrêter un produit, et montre l'effet sur la marge totale. Il donne aussi le prix à partir duquel un produit ne perd plus d'argent. Le calcul porte sur les ventes passées : ce n'est pas une prévision, car Tamis ne sait pas comment les clients réagiraient.

## Présenter un résultat en réunion
page: /demo
question: Comment présenter un résultat en réunion ?

Le bouton « Présenter » d'un résultat ouvre un mode plein écran : une décision par écran, avec l'action conseillée, la preuve et un graphique aux axes nommés, puis une page « Par où commencer ». On avance avec les flèches du clavier ou en glissant le doigt, et on quitte avec Échap.

## Comparer deux fichiers ou deux périodes
page: /documentation
question: Peut-on comparer deux fichiers ?

On peut comparer deux analyses qui ont les mêmes colonnes, par exemple janvier et février, pour voir l'évolution entre deux mois. Tamis montre les écarts et signale quand les durées ne sont pas comparables. Cela se fait depuis l'espace privé ou par l'API.

## Savoir si une décision a marché
page: /documentation
question: Comment savoir si une décision a marché ?

Le bouton « Suivre cette décision » d'un résultat note ce que vous avez décidé, par exemple un prix relevé. Le mois suivant, analysez un fichier plus récent avec les mêmes colonnes : Tamis refait la mesure sur les lignes d'après la décision et dit si le chiffre a bougé, avant et après. Il regarde aussi si le reste du fichier a bougé autant. Ce n'est jamais une preuve : une saison peut aussi expliquer un changement. Cela demande un compte ou une clé.

## Partager un résultat avec quelqu'un
page: /confidentialite
question: Comment partager un résultat ?

Pour montrer un résultat à un patron, un collègue ou un client sans donner son compte, on le partage par un lien en lecture seule, valable 1, 3 ou 7 jours, qu'on peut couper à tout moment. La personne qui ouvre le lien ne peut ni télécharger les données, ni voir les autres analyses. On peut lui permettre d'écrire des commentaires sous le résultat. Autre moyen : le bouton « Image » dessine un résumé à envoyer sur WhatsApp.

## Place de l'intelligence artificielle
page: /confidentialite
question: À quoi sert l'intelligence artificielle dans Tamis ?

Le code calcule tous les chiffres ; l'IA ne fait que rédiger des explications. Elle reçoit la question, le nom des colonnes non sensibles et la nature des constats, jamais les lignes ni les chiffres du fichier. On peut la désactiver : les chiffres restent les mêmes. Le service d'IA est Groq.

## Essayer sans compte
page: /demo
question: Peut-on essayer sans compte ?

La démo, sur des ventes fictives, est ouverte à tous, sans compte ni inscription. L'essai en direct envoie un fichier fictif au vrai serveur pour le voir travailler.

## Analyser son propre fichier
page: /connexion
question: Comment analyser mon propre fichier ?

Il y a deux façons d'analyser son propre fichier. Depuis le site : ouvrir un compte avec son e-mail, sur la page Connexion, puis envoyer ou téléverser le fichier ; 5 analyses par jour. Depuis un programme : demander une clé d'API gratuite, que l'auteur donne à la main par e-mail ; 20 analyses par jour. Si la page Connexion ne propose pas de créer un compte, les comptes sont fermés pour le moment : il reste la clé d'API.

## Créer un compte, s'inscrire, se connecter
page: /connexion
question: Comment créer un compte ?

On crée un compte sur la page Connexion, bouton « Créer un compte », avec une adresse e-mail : Tamis y envoie un code à 6 chiffres, à recopier sur la page, et un lien qui évite de le recopier. On choisit ensuite un mot de passe de 10 caractères au moins. Aucun numéro de téléphone n'est demandé. Il faut accepter les conditions et avoir 16 ans, ou l'accord de ses parents. Si la page ne propose pas de créer un compte, les comptes sont fermés pour le moment.

## Revenir sur son compte, rester connecté
page: /connexion
question: Comment rester connecté ?

Pour se reconnecter, l'adresse e-mail et le mot de passe suffisent. L'adresse est déjà écrite sur un appareil connu. On reste connecté 90 jours, prolongés à chaque visite. On peut aussi entrer avec une clé d'accès, c'est-à-dire l'empreinte, le visage ou le code de son téléphone ou de son ordinateur, ou avec son compte Google si la page montre ce bouton. La même adresse ouvre toujours le même compte. Sur un appareil partagé, décochez « Rester connecté sur cet appareil ». La page Mon compte permet de retirer une clé d'accès et de déconnecter ses autres appareils.

Mot de passe oublié, ou pas encore choisi : « Mot de passe oublié ? » envoie un code par e-mail, puis on en choisit un nouveau. Pour le changer sans l'avoir oublié : page Mon compte, rubrique Connexion.

## Code de connexion non reçu
page: /connexion
question: Que faire si je ne reçois pas le code de connexion ?

Le code arrive en général en moins d'une minute. S'il manque, regardez les courriers indésirables, ou spam, et vérifiez l'adresse saisie. On peut en demander un autre au bout d'une minute, 5 par heure au plus. Il est valable 10 minutes, et seul le dernier code envoyé fonctionne.

## Supprimer son compte
page: /confidentialite
question: Comment supprimer mon compte ?

On supprime son compte depuis la page « Mon compte », avec le bouton « Supprimer mon compte ». L'adresse e-mail, les analyses et les fichiers sont effacés aussitôt. Une trace peut rester 14 jours dans les sauvegardes chiffrées. Un compte inutilisé pendant un an est supprimé.

## Clé perdue, volée ou qui fuit
page: /documentation
question: Que faire si ma clé est perdue ou volée ?

Une clé n'est affichée qu'une fois et ne peut pas être retrouvée. Si elle est perdue ou si elle a fuité, écrivez à l'auteur : il la révoque aussitôt et en crée une autre.

## Prix
page: /conditions
question: Est-ce gratuit ?

Tamis est gratuit. Rien n'est vendu : ni abonnement, ni paiement, ni carte bancaire.

## Formats et taille des fichiers acceptés
page: /documentation
question: Quels fichiers sont acceptés ?

Fichier CSV, TSV, Excel .xlsx, LibreOffice .ods ou JSON de 10 Mo, 200 colonnes et 3 millions de cellules au maximum. Un fichier plus gros est refusé : on peut le découper, ou retirer les colonnes inutiles. On ne peut pas envoyer de PDF, d'image ou de photo : il faut d'abord un tableau CSV ou Excel.

## Nombre d'analyses par jour
page: /conditions
question: Combien d'analyses par jour ?

5 analyses par jour avec un compte, 20 par jour avec une clé d'API, sauf si l'auteur a fixé un autre nombre. Tous les comptes réunis ont aussi une limite commune, 30 par jour au départ. Le compteur repart à minuit, heure UTC. Supprimer une analyse ne rend pas de crédit. L'auteur peut donner plus d'analyses à un compte, à demander depuis la page Contact ; la personne reçoit un avis dans son espace et par e-mail.

## Téléphone et application mobile
page: /demo
question: Est-ce que ça marche sur téléphone ?

Il n'y a pas d'application mobile à installer, mais le site marche sur téléphone et sur tablette.

## Combien de temps les données sont gardées
page: /confidentialite
question: Combien de temps mes données sont-elles gardées ?

Un fichier et ses résultats ne sont plus accessibles 7 jours après l'envoi, puis sont effacés. On peut tout effacer avant, tout de suite. Une trace de l'analyse, sans le fichier, peut rester 14 jours dans les sauvegardes chiffrées.

## Qui peut voir les données
page: /confidentialite
question: Qui peut voir mes données ?

Chaque compte et chaque clé ne voit que ses propres analyses. L'auteur administre le serveur : il a techniquement accès aux fichiers mais ne les consulte pas. Pas de publicité, pas de revente. Il ne faut pas envoyer de données personnelles sans en avoir le droit.

## Compteur de visites et cookies
page: /confidentialite
question: Le site utilise-t-il des cookies ?

Les visiteurs ne sont ni suivis ni pistés d'un site à l'autre. L'accueil affiche un nombre de visites, compté sans cookie. L'auteur voit aussi d'où elles viennent, par grandes familles de sites (WhatsApp, LinkedIn, moteur de recherche), en totaux seulement. La mesure détaillée des visites ne se charge qu'avec l'accord du visiteur, et on peut changer d'avis avec le lien « Cookies » en bas de page.

## Le site est lent ou ne répond pas
page: /documentation
question: Pourquoi le site est-il lent ?

Le serveur s'endort quand personne ne l'utilise : la première réponse est plus longue à charger, quelques secondes, le temps qu'il se réveille. Si rien ne vient, réessayez après 5 secondes.

## Technologies utilisées
page: /etude-de-cas
question: Quelles technologies sont utilisées ?

Python, DuckDB et FastAPI pour l'analyse et l'API ; PostgreSQL pour la base ; Nuxt et Vue pour le site ; Three.js pour les dessins 3D. Hébergement : Vercel, Railway et Neon. L'IA vient de Groq.

## Code source
page: /contact

Le site ne propose pas le code source de Tamis. Pour en parler avec l'auteur, par exemple pour un recrutement ou un projet, écrivez-lui depuis la page Contact. L'étude de cas explique comment Tamis est construit.

## Qui a créé Tamis
page: /mentions-legales
question: Qui a créé Tamis ?

Romeo Kouame a fait ce site et l'outil. Tamis est un projet personnel.

## Contacter l'auteur
page: /contact
question: Comment contacter l'auteur ?

On écrit à l'auteur avec le formulaire de la page Contact, pour une question, une idée ou un problème. Il lit chaque message et répond par e-mail. Le message est effacé après la réponse, au plus tard au bout de 60 jours. Son adresse e-mail est aussi sur cette page.

## Recevoir les nouvelles, ou newsletter
page: /contact
question: Comment recevoir les nouvelles de Tamis ?

On s'inscrit aux nouvelles de Tamis en bas de chaque page, avec son e-mail. L'auteur écrit quand il y a une nouveauté importante, sans rythme fixe. On se désinscrit à tout moment avec le lien présent dans chaque envoi ou la page « Ne plus recevoir les nouvelles ».

## Ce que Tamis ne fait pas encore
page: /etude-de-cas
question: Qu'est-ce que Tamis ne fait pas encore ?

Tamis n'envoie pas d'alerte quand un chiffre dépasse un seuil. Cette fonction est envisagée pour plus tard, sans date. Il ne lit pas d'autre base de données que PostgreSQL. Il ne traite ni images, ni sons, ni longs textes.

## Site en anglais, application à installer et connexion lente
page: /demo
question: Le site existe-t-il en anglais ou en application ?

Oui. « EN », en haut du site, ouvre les pages publiques en anglais : accueil, étude de cas, documentation, contact. La démo, l'espace privé et les pages légales restent en français. Tamis s'installe aussi comme une application, sur téléphone ou ordinateur, depuis le bas de page ou le menu du navigateur. Pour une connexion lente ou un petit forfait, « Économie de données », en bas de page, retire les dessins 3D, les animations et les polices.

## Savoir si Tamis est en panne
page: /etat
question: Comment savoir si Tamis est en panne ?

La page « État du service », en bas du site, interroge le serveur, la base de données, l'IA et l'envoi des e-mails, et montre les contrôles des 30 derniers jours, y compris ceux qui ont échoué. Quand personne ne l'utilise, le serveur s'endort : son réveil prend moins d'une minute, ce n'est pas une panne.

## Accessibilité du site
page: /demo
question: Le site est-il accessible aux personnes handicapées ?

Le site s'utilise entièrement au clavier et avec un lecteur d'écran, pour les personnes malvoyantes ou aveugles. Les contrastes sont vérifiés, chaque graphique a sa version en tableau, et les animations s'arrêtent si l'appareil le demande.

## Comment fonctionne l'assistant du site
page: /confidentialite
question: Comment fonctionne l'assistant du site ?

L'assistant cherche les passages utiles dans la documentation du projet, puis une IA rédige la réponse à partir de ces seuls passages et cite ses sources. Les titres des passages trouvés s'affichent pendant que l'IA écrit. Cette méthode s'appelle le RAG, pour génération augmentée par la recherche. Il ne peut ni lire un fichier, ni faire un calcul, ni voir un compte ou une analyse. Les questions ne sont pas enregistrées, sauf celle qu'on choisit de transmettre à l'auteur avec le bouton prévu, quand la réponse manque ou n'aide pas. On peut aussi dicter sa question au micro.

## Commencer sans fichier : exemples, modèles et tableau collé
page: /connexion
question: Peut-on commencer sans fichier ?

Avec un compte, la page « Nouvelle analyse » propose quatre exemples fictifs à essayer en un clic : ventes, stock, dépenses et notes d'élèves. Les mêmes tableaux existent en modèles Excel vides, à télécharger et à remplir. On peut aussi copier des cellules dans Excel et les coller sur la page. Essayer un exemple compte comme une analyse.

## Analyser une feuille Google Sheets
page: /connexion
question: Peut-on analyser une feuille Google Sheets ?

Oui, avec le lien de partage. La feuille doit être ouverte à « Tous les utilisateurs disposant du lien » : dans Google Sheets, bouton Partager. Tamis en lit une copie, une seule fois ; il ne modifie rien dans le compte Google et ne garde pas le lien. Une feuille privée est refusée.

## Planifier une analyse automatique chaque semaine
page: /connexion
question: Tamis peut-il refaire une analyse tout seul ?

Oui, pour une feuille Google Sheets. Avec un compte, en bas de la page « Analyses », le bouton « Planifier une analyse » demande le lien, le jour et la question. Tamis relit alors la feuille et relance la même analyse toutes les semaines, par exemple tous les lundis. Trois planifications par compte, à mettre en pause ou à supprimer quand on veut. Dans ce cas, le lien est gardé, chiffré. Un fichier Excel ou CSV ne se planifie pas.

## Recevoir un e-mail quand l'analyse est prête
page: /confidentialite
question: Peut-on être prévenu quand l'analyse est prête ?

Oui, avec un compte. Pendant l'analyse, « Me prévenir par e-mail » envoie un message à la fin : on peut fermer la page. Un rappel part aussi un ou deux jours avant l'effacement des résultats. Rien ne part sans accord, l'e-mail ne dit rien du fichier, et un lien l'arrête.

## Vérifier un chiffre : voir les lignes qui le donnent
page: /demo
question: Comment vérifier un chiffre ?

Dans un résultat, un clic sur une barre, un jour, une ville ou le bouton « Voir les lignes » ouvre les lignes du fichier qui font ce chiffre. Tamis le recalcule sur ces lignes : on peut donc le vérifier soi-même. Les colonnes personnelles restent masquées, et un lien partagé ne montre aucune ligne.

## Expliquer un résultat avec l'onglet « Comprendre »
page: /demo
question: À quoi sert l'onglet « Comprendre » ?

Sept questions, une phrase et un graphique pour chacune : ce qui pèse le plus (80/20), d'où vient une hausse ou une baisse entre deux mois, quand un chiffre a changé de niveau, ce qui vient ensuite, quels jours et quelles heures sont les plus forts, une carte de Côte d'Ivoire (les autres pays n'en ont pas encore), et un graphique à composer soi-même, avec sa mesure, son axe, sa forme et son titre. Tamis trouve la date d'un changement, pas sa cause.

## Lecture simple ou détaillée
page: /demo
question: Quelle est la différence entre lecture simple et détaillée ?

Un bouton « Simple / Détaillé », au-dessus d'un résultat, règle la quantité d'informations. Simple montre l'essentiel ; Détaillé ajoute les tests, le journal des corrections et d'autres graphiques. Le choix reste dans le navigateur.

## Prévoir les ventes des prochains mois
page: /demo
question: Peut-on prévoir les ventes des prochains mois ?

Oui, avec prudence. Dans un résultat, l'onglet « Comprendre », question « Et ensuite ? », donne la valeur probable des trois prochains mois, avec un bas et un haut : la vraie valeur devrait tomber entre les deux environ huit fois sur dix. Cette marge vient d'essais sur le passé du fichier. Il faut une date et au moins 12 mois entiers, 16 semaines ou 42 jours. Trop court ou trop irrégulier, Tamis ne prédit rien et dit pourquoi. Il ne devine ni une promotion ni un concurrent.

## Réunir plusieurs fichiers ou croiser deux tableaux
page: /connexion
question: Peut-on réunir plusieurs fichiers ?

On peut envoyer jusqu'à 12 fichiers ensemble, 10 Mo en tout : cela compte pour une seule analyse. Des mois séparés, comme janvier, février et mars, se mettent bout à bout. Une liste de clients ou de prix complète des ventes grâce à une colonne commune, comme RECHERCHEV dans Excel. Tamis propose la façon de faire et montre combien de lignes se correspondent, puis on choisit. Les feuilles d'un même classeur Excel se réunissent aussi.

## Ajouter une marge, changer une correction, fixer un objectif
page: /connexion
question: Peut-on ajouter une marge ou fixer un objectif ?

Avant l'analyse, on peut ajouter jusqu'à cinq colonnes calculées avec une formule, par exemple [Montant] - [Coût] pour une marge. Après, le bouton « Modifier » d'un résultat permet d'annuler ou de changer une correction, puis de refaire le calcul sans renvoyer le fichier ni utiliser une analyse du jour. « Fixer un objectif », en haut du tableau de bord, suit un chiffre à atteindre, par exemple 5 millions par mois, et le retrouve dans les fichiers suivants.

## Analyser une base de données PostgreSQL
page: /connexion
question: Peut-on analyser une base de données PostgreSQL ?

Oui, en lecture seule. Sur la page « Nouvelle analyse », le bouton « Base PostgreSQL » demande l'adresse et les identifiants de la base, puis montre les tables à lire. Tamis ne modifie rien dans la base et n'enregistre jamais ces identifiants. La base, chez Neon, Supabase ou ailleurs, doit être joignable depuis Internet. Mieux vaut un compte qui ne peut que lire. MySQL et MongoDB ne sont pas acceptés.
