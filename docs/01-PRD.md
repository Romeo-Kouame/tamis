# Tamis : exigences produit (PRD)

| | |
|---|---|
| **Version** | 1.1, validée |
| **Date** | 24 décembre 2026 |
| **Document suivant** | TRD (exigences techniques) |

---

## 1. Résumé

Tamis transforme un jeu de données brut en décisions justifiées. L'utilisateur fournit un fichier et la question qu'il se pose. Tamis diagnostique les données, propose un nettoyage, les analyse, puis produit un tableau de bord et des recommandations.

Tamis s'utilise depuis une interface web ou une API, ce qui permet de l'intégrer à d'autres projets, quel que soit leur domaine.

**Principe central : le code calcule, l'IA explique.** Aucun chiffre affiché ne vient d'un modèle de langage.

## 2. Problème

- Nettoyer un jeu de données est long, répétitif et à refaire pour chaque projet.
- Les outils automatiques modifient souvent les données sans dire clairement ce qu'ils ont changé.
- Un graphique montre une situation, mais ne dit pas quoi décider ni avec quel degré de certitude.
- Un modèle de langage utilisé seul peut inventer des chiffres.

## 3. Objectifs

1. **Apprendre** : comprendre et maîtriser chaque étape d'un pipeline de données.
2. **Réutiliser** : disposer d'un moteur unique pour tous les projets du propriétaire.
3. **Partager** : donner un accès contrôlé à quelques amis.
4. **Démontrer** : présenter un projet solide à des recruteurs.

**Contraintes** : budget de 0 FCFA, développement par une seule personne, PC de 8 Go de RAM sans carte graphique dédiée. Pas d'échéance fixe, mais une V1 présentable le plus tôt possible.

## 4. Utilisateurs

| Profil | Besoin | Accès en V1 |
|---|---|---|
| **Propriétaire** | Analyser ses données, gérer les accès | Interface web et API |
| **Ami** | Utiliser Tamis dans son propre travail | API, avec une clé personnelle |
| **Projet tiers** | Envoyer des données et récupérer un résultat | API, avec une clé dédiée |
| **Personne avec un compte** | Analyser ses fichiers sans programmer | Interface web, 5 analyses par jour (F19) |
| **Recruteur** | Comprendre le projet en quelques minutes | Démo publique, sans compte |

Le propriétaire crée lui-même chaque clé d'API. Depuis le 26 décembre 2026, chacun peut aussi ouvrir un compte avec son e-mail (F19).

## 5. Fonctionnalités de la V1

### F1. Cadrage

L'utilisateur indique la décision à prendre ou la question à résoudre.

- Le champ est facultatif. Sans objectif, Tamis fait une analyse exploratoire et le signale.
- L'objectif oriente le choix des analyses, des graphiques et des recommandations.

### F2. Import

- Formats acceptés : CSV, TSV, Excel (`.xlsx`), LibreOffice (`.ods`) et JSON.
- Détection automatique de l'encodage, du séparateur et du type de chaque colonne.
- Aperçu des premières lignes ; les types détectés sont modifiables.
- Si un classeur contient plusieurs feuilles, l'utilisateur en choisit une.
- Taille maximale : 10 Mo en ligne. En local, la limite dépend du PC et sera fixée après des tests.
- Un fichier vide, illisible, trop lourd ou de type non autorisé est refusé avec un message clair.

### F3. Diagnostic

- Score de qualité sur 100, avec le détail de son calcul.
- Détection des valeurs manquantes, doublons, types incohérents, valeurs aberrantes et variantes d'une même catégorie (« Abidjan », « abidjan »).
- Signalement des colonnes qui semblent contenir des données personnelles.
- Chaque problème indique la colonne, le nombre de lignes touchées et sa gravité.

### F4. Nettoyage validé

Chaque correction proposée affiche sa raison, le nombre de lignes touchées et un exemple avant/après.

| Sans risque : appliquée automatiquement | À risque : demande un accord |
|---|---|
| Espaces inutiles en début et fin de texte | Suppression de lignes, y compris les doublons exacts |
| Marqueurs de vide unifiés (`N/A`, `-`, vide) | Remplissage des valeurs manquantes |
| Conversion de type si toutes les valeurs sont converties sans ambiguïté | Traitement des valeurs aberrantes |
| | Fusion de catégories proches |
| | Dates et nombres ambigus (`03/04/2026`, `1.234`) |
| | Valeurs illisibles pour le type de la colonne, et montants dans une autre unité |

- **Mode validation** : l'utilisateur accepte ou refuse chaque correction à risque.
- **Mode automatique** : seules les corrections sans risque sont appliquées. Les autres sont listées dans le résultat.
- Le fichier original n'est jamais modifié.
- Toutes les corrections, automatiques ou non, figurent dans un journal.
- Le même fichier avec les mêmes choix produit toujours les mêmes données nettoyées.

### F5. Analyse

- Statistiques descriptives, répartitions, comparaisons entre segments, corrélations et anomalies.
- Tendances dans le temps si une colonne de date existe.
- Une analyse impossible ou peu fiable (trop peu de lignes, par exemple) est écartée, avec la raison.
- Une corrélation n'est jamais présentée comme une cause.

### F6. Tableau de bord

- Indicateurs clés en tête, puis graphiques choisis selon le type de données et l'objectif.
- Filtres par période et par catégorie, appliqués à tout le tableau de bord.
- Graphiques liés : cliquer sur une barre ou glisser sur une courbe filtre tous les autres éléments, avec retour en arrière.
- Les comparaisons changent de forme ensemble : des barres pour comparer, des courbes pour voir l'évolution de chaque valeur, un nuage pour croiser le nombre de lignes et la valeur moyenne.
- Chaque graphique a un titre explicite et une version en tableau.
- Lisible sur mobile et utilisable au clavier.

### F7. Décisions

Chaque recommandation contient :

- **le constat** ;
- **la preuve** : des chiffres reliés au calcul d'origine ;
- **l'action suggérée** ;
- **le niveau de confiance** : faible, moyen ou élevé, selon des règles calculées (volume, qualité des données, force du signal), jamais selon l'avis de l'IA.

Si les données ne permettent pas de conclure, Tamis le dit au lieu de forcer une recommandation.

### F8. Export

- Données nettoyées en CSV et Parquet.
- Rapport PDF : objectif, qualité, corrections, graphiques et décisions.
- Présentation PowerPoint et images des graphiques : F20.
- Journal des modifications en JSON.

### F9. API

- Toutes les étapes sont accessibles par API ; l'interface web utilise cette même API.
- Traitement asynchrone : le client envoie un fichier, reçoit un numéro de tâche, suit son état, puis récupère le résultat.
- Le mode validation est aussi disponible : la tâche se met en attente jusqu'à réception des choix.
- Résultat au format JSON documenté, fichiers téléchargeables à part.
- Documentation interactive avec exemples.

### F10. Gestion des accès

- Le propriétaire se connecte à l'interface pour créer, nommer et révoquer des clés API.
- Une clé n'est affichée qu'une fois, puis stockée sous forme hachée.
- Quota par clé, 20 analyses par jour par défaut.
- Une clé ne donne accès qu'à ses propres tâches et fichiers.
- La révocation prend effet immédiatement.

### F11. Démo publique

- Un exemple complet sur des données fictives, sans compte et sans envoi de fichier.
- Les résultats sont calculés à l'avance et servis avec l'interface : la démo reste disponible même si le moteur en ligne est arrêté.
- Les données sont clairement présentées comme fictives.

### F12. Assistant du site

Ajouté le 25 décembre 2026, à la demande du propriétaire.

- Un bouton « Une question ? » sur toutes les pages. Quatre questions fréquentes ont une réponse écrite d'avance, sans IA.
- Une question libre lance une recherche dans la documentation du projet. L'IA rédige ensuite une réponse à partir des seuls passages trouvés. Cette méthode s'appelle le RAG, pour génération augmentée par la recherche.
- Chaque réponse montre ses sources : le passage exact, et un lien quand il vient d'une page du site. Une réponse sans source n'est pas affichée.
- L'attente est lisible : les passages trouvés apparaissent d'abord, puis le texte au fur et à mesure. Les passages que l'IA n'utilise pas disparaissent, les autres deviennent les sources.
- Hors sujet ou réponse inconnue : l'assistant le dit et donne l'adresse de l'auteur. IA en panne : il montre les passages trouvés.
- Il ne voit ni fichier, ni compte, ni résultat d'analyse. Les questions ne sont pas enregistrées, sauf celles qu'un visiteur transmet lui-même (F36).

### F13. Suites d'un résultat

Ajouté le 25 décembre 2026.

- **Questions** : une question en français reçoit un chiffre calculé par le code, avec les lignes et la période utilisées. Si Tamis ne comprend pas, il le dit et propose des questions.
- **Comparaison** : deux analyses aux mêmes colonnes, avec les écarts et un avertissement quand les périodes ne sont pas comparables.
- **Partage** : un lien en lecture seule de 1, 3 ou 7 jours, qu'on peut couper. Ni téléchargement, ni accès aux autres analyses.

### F14. Présentation et accès

Ajouté le 25 décembre 2026.

- **Étude de cas** : une histoire complète sur les données fictives de la démo, dont tous les nombres viennent des résultats.
- **Demande de clé** : un formulaire, une page de remerciement, et la liste des demandes chez le propriétaire, prévenu par e-mail.
- **Compteur de visites** sur l'accueil : un vrai total, parti de zéro, une visite par personne et par jour, sans cookie. Il s'affiche à partir de 50 visites. Les appareils du propriétaire ne comptent pas.

### F15. Simulateur « Et si ? »

Ajouté le 26 décembre 2026.

- On change le prix, les coûts ou les quantités d'une valeur (un produit, une ville), de plusieurs, ou de toutes. Le total se recalcule aussitôt, avec le total d'aujourd'hui à côté.
- Calcul exact sur les ventes passées : marge simulée = (ventes × prix − coûts × coût) × quantités. Ce n'est pas une prévision : la réaction des clients est une hypothèse de l'utilisateur, et l'écran le dit.
- Il donne le changement de prix qui ramène une perte à zéro, et les quantités qu'on peut perdre avant de gagner moins qu'aujourd'hui.
- Les colonnes de ventes, de marge ou de coût sont reconnues par leur nom, et modifiables. Sans elles, seules les quantités se règlent.
- L'essai est gardé dans l'adresse de la page.

### F16. Mode présentation

Ajouté le 26 décembre 2026.

- Le résultat en plein écran, une décision par écran : ce qu'il faut faire, la preuve en une phrase et son graphique. Un dernier écran donne l'ordre des actions, « Par où commencer ».
- Une information n'est dite qu'une fois. La confiance n'apparaît que lorsqu'elle est moyenne ou faible, car c'est là qu'elle change la lecture.
- Chaque graphique a ses repères : axes nommés, unités et graduations rondes. Les mots techniques s'expliquent au survol.
- L'essai réglé dans « Et si ? » a son propre écran.
- Se pilote au clavier, à la souris ou au doigt. Disponible dans la démo, pour vos analyses et dans un lien partagé.

### F17. Comprendre sans être du métier

Ajouté le 26 décembre 2026, à la demande du propriétaire.

- **Vos données en bref** : après chaque analyse, le fichier est raconté en cinq ou six phrases : de quoi il parle, les chiffres à retenir, ce qui pèse le plus, l'évolution, la confiance à lui accorder. Le code calcule tout, sans IA. Le résumé se copie.
- **Explications au survol** : les corrections, les méthodes, les critères de qualité, le niveau de confiance et les mots techniques des décisions s'expliquent en deux phrases, au survol, au clavier ou au toucher.
- **Pourquoi nettoyer** : chaque correction a sa bulle, avec la raison, un exemple avant et après, et le choix à faire.
- **Ce que chaque ligne est devenue** : trois tas à ouvrir, les lignes déjà bonnes, réparées et retirées. Chacun montre combien de lignes, pourquoi, et de vrais exemples.
- **Tableaux** : des cases aérées, un en-tête qui reste en vue, et un bouton pour agrandir le tableau à tout l'écran.
- **Questions proposées** : le fichier choisi est lu dans le navigateur, avant l'envoi, et donne jusqu'à quatre questions faites avec ses propres colonnes. Une colonne qui semble personnelle n'est jamais citée.
- **Ligne par ligne** : des axes nommés, une phrase « Comment lire », une conclusion calculée, le milieu de chaque groupe, et la place de chaque ligne parmi les autres.
- **Frise de la démo** : les sept étapes du parcours, avec celle où l'on se trouve.

### F18. Contact et nouvelles

Ajouté le 26 décembre 2026.

- **Contact** : un formulaire, une page de remerciement, et une page Messages chez le propriétaire, prévenu par e-mail.
- **Nouvelles** : une inscription en bas de chaque page et une page pour se désinscrire. Tamis n'envoie pas d'e-mail : le propriétaire écrit depuis sa messagerie, avec le lien de désinscription. Conséquence à connaître : l'adresse n'est pas confirmée à l'inscription.

### F19. Comptes par e-mail

Ajouté le 26 décembre 2026, à la demande du propriétaire.

- **S'inscrire** : une adresse e-mail, vérifiée par un code à 6 chiffres, puis un mot de passe. Aucun numéro de téléphone. Il faut accepter les conditions et avoir 16 ans, ou l'accord de ses parents.
- **Entrer** : l'adresse et le mot de passe (F25).
- **Analyser** : 5 analyses par jour et par compte au départ (F35), 30 par jour pour tous les comptes réunis, afin de rester dans les offres gratuites. Mêmes écrans que le propriétaire ; chacun ne voit que ses analyses.
- **Partir** : un bouton supprime le compte, ses analyses et ses fichiers. Un compte inutilisé pendant un an est supprimé.
- **Suivre** : le propriétaire voit les comptes et leur nombre d'analyses, jamais leurs fichiers. Il peut bloquer ou supprimer un compte.
- **Fermé par défaut** : sans boîte d'envoi réglée, le site ne propose pas de compte.
- **SMS écarté** : chaque message est payant, ce que le budget de zéro franc ne permet pas.

### F20. Présentation PowerPoint et images

Ajouté le 26 décembre 2026.

- **Présentation** : une couverture, l'essentiel, une diapo par décision avec sa preuve et l'action conseillée, une vue d'ensemble, puis la qualité et ses limites. Ce sont de vrais graphiques PowerPoint : textes, couleurs et chiffres se modifient.
- **Fichiers plus anciens** : une analyse faite avant l'arrivée de la présentation la reçoit à la demande, tant que ses résultats sont en ligne.
- **Avancement** : chaque téléchargement montre une barre et le poids déjà reçu, puis « Enregistré ». Un échec s'affiche sous le menu.
- **Images** : la courbe, les barres et la répartition du tableau de bord s'enregistrent en PNG, avec le nom du fichier, les filtres et le nombre de lignes. Le croisement, les grains et la matrice des liens n'ont pas ce bouton.
- **Même analyse, mêmes chiffres** : la présentation est écrite par le moteur, comme le rapport.

### F21. Réutiliser un nettoyage

Ajouté le 26 décembre 2026.

- **Retenir** : une case, vide la première fois, garde les types et les réponses aux corrections pour le prochain fichier du même modèle.
- **Reprendre** : un fichier qui partage au moins 70 % des colonnes retrouve ces réponses déjà placées, signalées « Comme la dernière fois ». L'utilisateur valide toujours lui-même : aucune correction à risque n'est appliquée toute seule.
- **Redemander en cas de doute** : une fusion d'écritures n'est reprise que si ce sont exactement les mêmes. Toute correction nouvelle attend une réponse.
- **Oublier** : un bouton efface le modèle. Sinon, il disparaît après un an sans servir. 20 modèles au plus par personne.

### F22. Erreurs chez les visiteurs

Ajouté le 26 décembre 2026.

- Quand une page plante dans un navigateur, le site le signale au propriétaire : le message, la partie de la page, le navigateur. Ni adresse, ni compte, ni contenu de fichier.
- La page Messages les liste, une ligne par erreur différente. Un e-mail prévient la nuit suivante s'il y en a une nouvelle.

### F23. Tableau de bord du propriétaire et annonces

Ajouté le 26 décembre 2026, à la demande du propriétaire.

- **Chiffres clés** : visites, comptes ouverts, clés données et analyses, sur 7, 30 ou 90 jours, comparés à la période d'avant.
- **À traiter** : demandes de clé, messages et erreurs qui attendent une réponse, avec un lien vers chacun.
- **Annonces** : un texte court, une durée et un lien facultatif. L'annonce passe en bandeau sous le menu de tout le site ; le visiteur peut la fermer.
- **Origine des visites** : WhatsApp, LinkedIn, moteur de recherche… en totaux par jour. Le site n'envoie qu'une famille, jamais l'adresse de la page précédente, et rien si les cookies ont été refusés. Des liens marqués (`?de=whatsapp`) comptent au bon endroit les visites que les applications ne signalent pas.
- **Parcours** : combien de visites, d'accès demandés, d'accès donnés, puis de personnes qui analysent un fichier. Ce sont des totaux par jour : personne n'est suivi d'une étape à l'autre.
- **Santé** : analyses réussies, en échec ou en attente d'une réponse, durée habituelle, part du quota d'IA déjà utilisée.
- **Ses propres analyses** : le propriétaire retrouve les siennes dans un tableau, avec leur qualité et leur état, et les cherche par leur nom.
- **Quand partager** : la moyenne des visites selon le jour de la semaine. Un meilleur jour n'est annoncé que s'il devance les autres d'au moins 15 %, sur plus d'une semaine.
- **Ce qu'il ne montre pas** : ni le contenu des fichiers des autres, ni les questions posées, ni ce que fait une personne en particulier.

### F24. Suivi des décisions

Ajouté le 26 décembre 2026.

- **Noter** : sur une décision qui vise un groupe (un produit, une ville…), l'utilisateur écrit ce qu'il a décidé, à partir de quel jour, et s'il espère une hausse ou une baisse.
- **Mesurer** : à chaque nouvelle analyse d'un fichier qui a les mêmes colonnes, Tamis refait le calcul sur les seules lignes d'après la décision. Les lignes du premier fichier ne comptent jamais deux fois.
- **Ne pas conclure trop vite** : un écart minime, dû au hasard ou calculé sur moins de 30 lignes n'est jamais présenté comme un effet. Si le reste du fichier a bougé autant, Tamis dit que la décision n'y est sans doute pour rien. Il rappelle toujours qu'un chiffre qui bouge n'est pas une preuve.
- **Retrouver** : une page liste les décisions suivies, leur dernière mesure et leur évolution, face au reste du fichier. 30 au plus par personne.
- **Oublier** : « Arrêter de suivre » efface tout. Sinon, tout disparaît un an après la dernière mesure.
- **Limite** : un lien entre deux colonnes ou une tendance ne vise pas un groupe. Ces décisions ne se suivent pas.

### F25. Revenir facilement

Ajouté le 26 décembre 2026 : se reconnecter demandait un nouvel e-mail et un code à recopier. Simplifié le 28 décembre, à la demande du propriétaire : une adresse déjà remplie et un mot de passe.

- **Mot de passe** : 10 caractères au moins, sans autre règle. Oublié ou pas encore choisi, il se choisit avec un code reçu par e-mail. Le changer déconnecte les autres appareils.
- **Rester connecté** : 90 jours, prolongés à chaque visite, un an au plus. La case est cochée au départ ; décochée, la session se ferme avec le navigateur. L'en-tête reconnaît la personne dès l'accueil.
- **Adresse déjà remplie** : l'appareil la retient, et le curseur attend dans le mot de passe.
- **Lien dans l'e-mail** : un bouton ouvre l'espace, sans recopier le code. La page montre l'adresse avant d'entrer.
- **Google** : « Continuer avec Google ». Même adresse, même compte. Tamis ne demande à Google que l'adresse.
- **Clé d'accès** : empreinte, visage ou code de l'appareil, à ajouter depuis « Mon compte ». Le propriétaire peut aussi en créer une, dans le quart d'heure qui suit son mot de passe.
- **Garder la main** : « Mon compte » liste les clés, les retire, et ferme les autres sessions.

### F26. Commencer sans effort

Ajouté le 26 décembre 2026 : une page vide et un fichier à préparer arrêtaient les débutants.

- **Exemples** : quatre jeux fictifs (ventes, stock, dépenses, notes d'élèves), à analyser en un clic, avec leur question. Un essai compte comme une analyse.
- **Modèles** : les mêmes colonnes, vides, dans un classeur Excel. Chaque titre explique ce qu'il faut écrire.
- **Coller un tableau** : copier dans un tableur, coller sur la page.
- **Lien Google Sheets** : seulement une feuille ouverte à tous ceux qui ont le lien. Tamis en lit une copie, une fois.
- **Regard avant l'envoi** : le navigateur lit le début du fichier et signale les colonnes sans titre, vides ou en double, les titres absents, une ligne de total, les informations personnelles. Il prévient sans jamais bloquer.
- **Questions selon l'activité** : trois pour le commerce, trois pour les études, trois pour une association. Un fichier choisi les remplace par des questions sur ses colonnes.
- **Visite guidée** : quatre repères à la première connexion, à revoir depuis « Mon compte ».

### F27. Comprendre un chiffre

Ajouté le 27 décembre 2026. Un onglet « Comprendre » répond à sept questions, chacune par une phrase, puis par le graphique qui la montre. Aucune IA.

- **Ce qui pèse le plus** : combien de valeurs font 80 % d'un total. Si rien ne domine, la phrase le dit.
- **D'où vient la différence** : une cascade montre ce que chaque valeur a ajouté ou retiré, entre deux périodes ou dans un total. Un dernier mois à peine commencé est laissé de côté.
- **Quand ça a changé** : les changements de niveau nets et durables, avec leur date. Tamis dit quand, jamais pourquoi.
- **Les jours les plus forts** : une semaine type, un calendrier colorié, et les heures si le fichier les donne. Un écart qui peut venir du hasard n'est pas présenté comme un résultat.
- **Où ça se passe** : la carte de Côte d'Ivoire quand une colonne contient des villes, des communes d'Abidjan, des régions ou des districts. Les lieux inconnus sont listés sous la carte.
- **Mon propre graphique** : mesure, axe, découpage, forme et titre au choix. L'adresse garde tout, et se partage.

### F28. La preuve partout, et deux niveaux de lecture

Ajouté le 27 décembre 2026.

- **Les lignes derrière un chiffre** : un clic sur une barre, un jour, une ville ou une décision ouvre les lignes du fichier qui la font. Le chiffre est recalculé sur ces lignes. Les colonnes personnelles restent masquées.
- **Jamais dans un partage** : un lien partagé ne donne accès à aucune ligne.
- **Simple ou Détaillé** : au niveau simple, l'essentiel ; le reste est rangé, et un bouton le dit. Le choix reste dans le navigateur.

### F29 à F34. Aller plus loin avec ses fichiers

Ajouté le 27 décembre 2026.

**F29. Prévoir, avec une marge d'erreur**

- **« Et ensuite ? »** : la valeur probable des prochaines périodes (14 jours, 4 semaines, 3 mois ou 2 ans), avec un bas et un haut. La vraie valeur devrait tomber entre les deux environ huit fois sur dix.
- **Une marge mesurée** : Tamis cache la fin du passé, essaie de la prévoir, et compte ses erreurs. La marge vient de là, jamais d'une supposition.
- **Savoir se taire** : passé trop court, valeur toujours égale, périodes manquantes ou erreurs trop fortes. La raison remplace la prévision.
- **Aucune IA**, et un rappel : une prévision ne sait rien d'une promotion, d'un concurrent ou d'une panne.

**F30. Réunir plusieurs fichiers**

Douze fichiers au plus, 10 Mo en tout.

- **Mettre bout à bout** : janvier, février, mars… Une colonne « Fichier » dit d'où vient chaque ligne. Les feuilles d'un même classeur se réunissent aussi.
- **Croiser** : compléter des ventes avec une liste de clients ou de prix. Tamis essaie les colonnes communes sur les vraies lignes et dit combien trouvent leur correspondance. Chaque ligne de départ reste, une seule fois.
- **Vous choisissez** : Tamis conseille, montre le résultat attendu et attend votre accord.

**F31. Colonnes calculées**

Cinq au plus par analyse.

- **Une formule comme dans un tableur** : `[Montant] - [Coût]`, `jours([Livraison] ; [Commande])`, `si([Âge] < 18 ; "Mineur" ; "Adulte")`.
- **Essayée avant** : trois lignes d'exemple s'affichent. Une faute est expliquée, avec sa place.
- **Des idées** : marge, prix moyen ou délai, proposés quand les colonnes existent.
- **Honnête** : une marge et le montant dont elle vient ne sont jamais présentés comme une découverte.

**F32. Changer d'avis après l'analyse**

« Modifier » rouvre les réponses données : on en change une, on ajoute une colonne, et Tamis refait le calcul à partir du fichier d'origine. Cela ne compte pas comme une nouvelle analyse, dix fois au plus. Un essai qui échoue laisse le résultat d'avant.

**F33. Objectifs**

Au moins ou au plus un chiffre, par jour, semaine, mois, année, ou pour le fichier entier.

- **Seulement des périodes entières** : un mois à peine commencé n'est jamais « raté ».
- **Relié à la prévision** : l'objectif du mois suivant est probable, possible ou hors de portée.
- **Retrouvé au fichier suivant** : Tamis garde le nom de la colonne et le chiffre visé. 20 au plus.

**F34. Lire une base PostgreSQL**

- **Lecture seule** : choisir une table et ses colonnes. Personne ne peut écrire de requête, et la transaction interdit toute écriture.
- **Identifiants jamais gardés** : ils servent à une lecture, puis sont oubliés.
- **Prudence** : un modèle de compte limité à la lecture est fourni, et les colonnes qui désignent des personnes sont décochées d'avance.

### F35. Nombre d'analyses réglable, et avis

Ajouté le 28 décembre 2026, à la demande du propriétaire.

- **Régler** : depuis « Comptes », le propriétaire donne de 1 à 100 analyses par jour à une personne. Il lit d'avance le message qu'elle recevra.
- **Prévenir** : un avis dans son espace, sous la cloche, et un e-mail. Le propriétaire voit si l'e-mail est parti.
- **Choisir** : la personne peut arrêter ces e-mails, depuis le message ou « Mon compte ». L'avis reste dans son espace pendant 90 jours.

### F36. Un assistant qui s'améliore

Ajouté le 28 décembre 2026. C'est le quatrième lot de la liste des cinquante.

- **Mesurer** : un jeu de questions avec les faits attendus note les vraies réponses de l'IA. Le résultat est écrit dans le TRD, bon ou mauvais.
- **Voter** : « Utile » ou « Pas utile » sous une réponse de l'IA. Le vote est compté sur le passage qui a servi : le propriétaire voit quel texte corriger.
- **Enchaîner** : après une réponse, jusqu'à deux questions proches, dont la réponse existe.
- **Dicter** : un micro à côté du champ, dans l'assistant et sur un résultat. Le navigateur écrit le texte, que la personne relit avant d'envoyer. Sans cette fonction dans le navigateur, le bouton n'apparaît pas.
- **Transmettre** : quand la réponse manque ou n'aide pas, la personne peut envoyer sa question à l'auteur, sans nom ni adresse. Rien ne part sans son clic. Le propriétaire la lit dans « Messages ».

### F37. Partager et être prévenu

Ajouté le 28 décembre 2026. C'est le cinquième lot de la liste des cinquante.

- **Être prévenu** : un e-mail quand l'analyse est prête, seulement après un accord explicite. Il ne dit rien du fichier, pas même son nom. Un lien l'arrête.
- **Rappel** : deux jours au plus avant l'effacement, un seul avis par personne, dans son espace et par e-mail si elle l'a accepté.
- **Image résumé** : l'essentiel d'un résultat sur une image à envoyer dans une conversation. Elle est dessinée dans le navigateur.
- **Commentaires** : sur un résultat partagé, si la personne qui partage l'a permis. 50 au plus, effacés avec l'analyse.
- **Planifier** : une feuille Google Sheets relue et analysée chaque semaine. 3 planifications par compte. Chaque passage compte dans les analyses du jour.
- **Annonces** : le propriétaire écrit aux inscrits depuis « Messages », après un essai vers sa propre adresse. Chacun reçoit son e-mail, avec un lien de désinscription.

### F38. Un site pour plus de monde

- **Anglais** : l'accueil, l'étude de cas, la documentation, le contact et l'état du service, sous `/en`. La démo, l'application, l'assistant et les pages légales restent en français, et le site le dit.
- **Application** : le site s'installe sur un téléphone ou un ordinateur. Sans réseau, il le dit ; rien n'est gardé pour être lu hors ligne.
- **Économie de données** : ni dessin 3D, ni animation, ni police à charger.
- **Au doigt** : glisser d'une partie du résultat à la suivante.
- **Vidéo** : soixante secondes de vraie démo, chargées seulement au clic, avec sous-titres et texte.

### F39. Confiance

- **État du service** : ce qui marche en ce moment, et les contrôles des 30 derniers jours, ratés compris.
- **Double vérification** : le propriétaire peut exiger, après son mot de passe, un code de son téléphone. Huit codes de secours servent une fois chacun.

## 6. Place de l'IA

| L'IA fait | L'IA ne fait pas |
|---|---|
| Comprendre l'objectif de l'utilisateur | Calculer ou estimer un chiffre |
| Suggérer des analyses parmi celles du moteur | Modifier les données |
| Rédiger explications et recommandations | Fixer le niveau de confiance |

- **En ligne** : API d'IA externe gratuite. **En local** : Ollama.
- L'API externe reçoit l'objectif, la structure du fichier et des statistiques masquées, **jamais de lignes de données**. Les libellés de catégories sont remplacés par des codes (« Catégorie A »), puis rétablis à l'affichage.
- L'utilisateur est prévenu que son objectif et les noms de colonnes sont transmis, et peut désactiver l'IA.
- Tout nombre rédigé par l'IA est comparé aux résultats du moteur. S'il n'y figure pas, le texte est rejeté.
- Si l'IA est indisponible ou son quota épuisé, l'analyse se termine avec des textes standards.

## 7. Versions

| Version | Contenu |
|---|---|
| **V1** | F1 à F11, fichiers CSV et Excel |
| **V2** | Connexion à PostgreSQL en lecture seule, pipelines enregistrés et réutilisables. Faits le 27 décembre 2026 |
| **V3** | Prédictions, toujours affichées avec leur marge d'erreur et comparées à une méthode simple |
| **V4** | Analyses planifiées. Faites le 28 décembre 2026, pour les feuilles Google Sheets. Restent les alertes quand un chiffre dépasse un seuil |

**Hors périmètre** : MongoDB et autres bases, connexion par SMS, paiement, travail collaboratif, données en temps réel, images, sons et textes longs, application mobile.

## 8. Exigences générales

### Sécurité et données personnelles

- Droits vérifiés côté serveur, RLS activée sur PostgreSQL, HTTPS et CORS configurés.
- Secrets uniquement dans les variables d'environnement.
- Connexion du propriétaire : mot de passe haché, session qui expire, nombre de tentatives limité, message d'erreur générique.
- Connexion d'un compte : mot de passe haché, mêmes limites et même message que pour le propriétaire. Le code de vérification sert une fois, dure 10 minutes et accepte 5 essais ; seule son empreinte est gardée. Google ou une clé d'accès peuvent remplacer le mot de passe.
- Type réel et taille des fichiers vérifiés, y compris la taille une fois décompressés.
- Exports CSV protégés contre l'injection de formules dans les tableurs.
- Fichiers en ligne supprimés après 7 jours, ou à tout moment sur demande de leur propriétaire.
- Aucune donnée de fichier dans les journaux techniques.

### Fiabilité

- États de chargement, vides et d'erreur prévus sur chaque écran.
- Une étape qui échoue indique laquelle et pourquoi, sans détail technique.
- Un double envoi ne crée pas deux tâches.
- Sauvegarde automatique de la base et test de restauration.

### Performance

- Fichier de 10 Mo traité en ligne en moins de 2 minutes, hors validation et démarrage du serveur. Cet objectif sera confirmé par des tests sur l'hébergement réel.
- Une seule analyse à la fois en ligne ; les suivantes attendent.

### Légal et accessibilité

- Mentions légales, politique de confidentialité et conditions d'utilisation publiées avec la V1.
- Mesure des visites par Vercel Web Analytics, sans cookie publicitaire, seulement après « Accepter ». « Accepter » est mis en avant, « Refuser » reste à côté, en un clic ; le choix dure six mois et se change en pied de page. Pages privées, filtres et liens partagés ne sont jamais mesurés.
- Contrastes suffisants, navigation au clavier, textes alternatifs.
- Interface en français.

Les règles de `CLAUDE.md` sur les paiements, les remboursements, les avis clients et le référencement local ne s'appliquent pas à ce projet.

## 9. Critères de réussite de la V1

- [x] Au moins 5 jeux de données de domaines différents traités de bout en bout.
- [x] Sur un jeu de test contenant des erreurs connues, au moins 90 % sont détectées.
- [x] 100 % des chiffres affichés proviennent du moteur de calcul.
- [x] Deux exécutions identiques donnent les mêmes données nettoyées et les mêmes chiffres.
- [ ] Un projet externe obtient un résultat en suivant uniquement la documentation de l'API. (Exemples du guide essayés le 25 décembre 2026 depuis un dossier isolé ; à confirmer par le premier ami.)
- [x] Une clé ne peut pas accéder aux données d'une autre, ce qui est prouvé par un test.
- [x] La démo fonctionne avec le moteur en ligne arrêté.
- [x] Coût mensuel : 0 FCFA. (Railway est en période d'essai ; son offre gratuite prend la suite.)

## 10. Risques

| Risque | Réponse prévue |
|---|---|
| Crédit Railway épuisé, moteur arrêté | Démo indépendante du moteur, mise en veille, quotas, image Docker transférable ailleurs |
| 0,5 Go de RAM insuffisant en ligne | Fichiers de 10 Mo maximum, une tâche à la fois, tests de charge précoces |
| Peu de RAM libre sur le PC pour Ollama | Petits modèles, IA désactivable |
| Offre d'IA gratuite modifiée ou supprimée | Fournisseur interchangeable, fonctionnement sans IA |
| Recommandation trompeuse | Preuve et confiance affichées, droit de ne pas conclure |
| V1 trop large | Construction du moteur d'abord, puis de l'API, puis de l'interface |

## 11. Parcours type

1. Le propriétaire importe `ventes.csv` et demande : « Quels produits dois-je arrêter ? »
2. Tamis affiche un score de qualité et les problèmes trouvés.
3. Le propriétaire accepte certaines corrections et en refuse d'autres.
4. Tamis analyse les données et affiche le tableau de bord.
5. Il consulte les recommandations et les chiffres qui les appuient.
6. Il télécharge le rapport et les données propres.

## 12. Choix validés le 24 décembre 2026

1. **Accès des amis** : par API uniquement en V1, sans compte sur l'interface web.
2. **Quota** : 20 analyses par jour et par clé.
3. **Conservation** : fichiers en ligne supprimés après 7 jours.
