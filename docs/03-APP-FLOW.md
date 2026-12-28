# Tamis : parcours de l'application (App Flow)

| | |
|---|---|
| **Version** | 1.1 |
| **Date** | 24 décembre 2026 |
| **Documents de référence** | [PRD 1.0](01-PRD.md), [TRD 1.0](02-TRD.md) |
| **Document suivant** | UX/UI |

Ce document décrit les écrans et ce qui se passe après chaque action. L'apparence est traitée dans le document UX/UI.

---

## 1. Plan de l'application

| Adresse | Écran | Accès |
|---|---|---|
| `/` | Accueil | Public |
| `/demo` | Démo | Public |
| `/etude-de-cas` | Étude de cas | Public |
| `/documentation` | Guide de l'API | Public |
| `/demander-une-cle`, `/demander-une-cle/merci` | Demande de clé, puis remerciement | Public |
| `/contact`, `/contact/merci` | Écrire à l'auteur, puis remerciement | Public |
| `/desinscription` | Ne plus recevoir les nouvelles | Public |
| `/etat` | État du service et contrôles des 30 derniers jours | Public |
| `/en`, `/en/case-study`, `/en/docs`, `/en/contact`, `/en/status` | Les pages publiques en anglais | Public |
| `/partage` | Résultat ouvert par un lien, en lecture seule | Qui a le lien |
| `/mentions-legales`, `/confidentialite`, `/conditions` | Pages légales | Public |
| `/connexion` | Connexion | Public |
| `/tableau-de-bord` | Chiffres du site, ce qui attend, annonces | Propriétaire |
| `/analyses` | Liste des analyses | Propriétaire, compte |
| `/analyses/nouvelle` | Nouvelle analyse | Propriétaire, compte |
| `/analyses/{id}` | Une analyse, de l'import au résultat | Propriétaire, compte |
| `/comparer` | Comparer deux analyses | Propriétaire, compte |
| `/suivi` | Décisions suivies et leurs mesures | Propriétaire, compte |
| `/compte` | Analyses restantes, données gardées, suppression | Compte |
| `/comptes` | Comptes ouverts et leur consommation | Propriétaire |
| `/cles` | Clés API | Propriétaire |
| `/messages` | Messages reçus, inscrits aux nouvelles et erreurs du site | Propriétaire |
| Toute autre adresse | Page 404 | Public |

**Menu public** : Démo, Étude de cas, Documentation, Contact, Connexion.
**Menu du propriétaire** : Tableau de bord, Analyses, Comptes, Clés API, Messages. « Comparer » et « Décisions suivies » s'ouvrent depuis Analyses. Sur ordinateur, dans ses pages privées, ce menu passe dans une barre sur le côté, avec Suivi, « Voir le site » et « Nouvelle analyse ».
**Menu d'un compte** : Analyses, Suivi, Démo. À droite, dans cet ordre : « Nouvelle analyse », le thème, la cloche des avis et, tout au bout, la pastille du compte. Elle ouvre l'adresse, le nombre d'analyses restantes, « Mon compte » et « Déconnexion ». « Comparer » n'a pas d'onglet : il s'ouvre depuis la page Analyses dès que deux analyses sont terminées, et depuis chaque résultat.
**Pied de page** : inscription aux nouvelles, puis tout le site rangé en trois groupes (Découvrir, Utiliser, Informations). La page de connexion n'en a pas. On y trouve aussi « Économie de données », « Installer l'application » quand le navigateur le permet, et l'autre langue.

**Langue** : « EN », en haut, ouvre la même page en anglais ; « FR » revient. Depuis une page sans traduction, « EN » mène à l'accueil anglais.

**Annonce** : un bandeau sous le menu de toutes les pages, quand le propriétaire en a publié une. « Fermer » la fait disparaître sur cet appareil ; la suivante s'affichera.

**Messages d'erreur** : ils s'affichent juste sous le menu, au-dessus de la page, où que l'on soit dans celle-ci. Un message passager s'efface au bout de cinq secondes, avec une barre qui montre le temps restant. Il attend tant que la souris ou le clavier est dessus. Une page qui n'a pas pu se charger garde son message et son bouton « Réessayer ».

## 2. Vue d'ensemble des parcours

```
Recruteur     : Accueil -> Démo -> Étude de cas -> Contact
Propriétaire  : Connexion -> Analyses -> Nouvelle -> Vérification
                -> Corrections -> Résultat -> Export
Compte        : Connexion -> Nouvelle -> Résultat
Ami ou projet : reçoit une clé -> Documentation -> appels API
```

## 3. Écrans publics

### 3.1 Accueil

Présente Tamis en une phrase, puis en quatre temps par une scène 3D qui suit la lecture : le vrac, la maille, les tours, la grille des pertes. Suivent la décision qui contient sa preuve, le principe « le code calcule, l'IA explique » et un exemple d'appel API.

| Action | Résultat |
|---|---|
| « Voir la démo » (bouton principal) | Ouvre `/demo` |
| « Analyser mon fichier », si les comptes sont ouverts | Ouvre la connexion, puis la nouvelle analyse |
| « Documentation de l'API », sinon | Ouvre `/documentation` |
| Étape du fil, sur ordinateur (« Le tri », « Par mois »…) | La page défile jusqu'à cette étape de la scène |
| « Voir la preuve » | La carte de décision devient un graphique : carte de chaleur, barres par période ou total |
| « Connexion » | Ouvre `/connexion`, ou `/analyses` si la session est active |

### 3.2 Démo

Un bandeau permanent indique : « Données fictives, résultats calculés à l'avance ». Le visiteur suit les mêmes étapes que le propriétaire. Une frise les montre toutes, reste sous le menu et indique où l'on est : Envoyer, Vérifier, Corriger, Analyser, Décider, Explorer, Exporter.

| Action | Résultat |
|---|---|
| Une étape de la frise, ou le bouton de suite en bas du résultat | Change d'étape sans appel au serveur. « Envoyer » et « Analyser », déjà faites, s'expliquent seulement |
| Accepter ou refuser une correction | Le choix s'affiche. Un message précise que le résultat de la démo n'est pas recalculé. |
| Utiliser le tableau de bord | Toutes les interactions fonctionnent, sans appel au serveur |
| Télécharger le rapport d'exemple | Télécharge un PDF déjà prêt |

### 3.3 Documentation

Contient un exemple complet en `curl` et en Python, les états d'une tâche, les erreurs, les quotas et le délai de réveil du serveur. Un lien ouvre la documentation interactive de l'API, hébergée sur Railway. Si le serveur est arrêté, le guide reste lisible.

### 3.4 Connexion

Avec son mot de passe :

| Action ou situation | Résultat |
|---|---|
| Retour sur un appareil connu | « Bon retour » : l'adresse est déjà écrite, le curseur attend dans le mot de passe |
| Adresse et mot de passe justes | Ouvre la page demandée au départ, sinon `/analyses`, ou `/tableau-de-bord` pour le propriétaire |
| Adresse ou mot de passe faux | « Adresse ou mot de passe incorrect. » L'adresse reste écrite, et la page propose de choisir un mot de passe |
| 5 échecs en 15 minutes | « Trop de tentatives. Réessayez dans 15 minutes. » |
| L'œil, dans le champ | Montre ou cache ce qui est écrit |
| « Mot de passe oublié ? » | Un code arrive par e-mail, puis on choisit un nouveau mot de passe. Celui du propriétaire se change en ligne de commande |
| Personne qui entrait avant par un code | « On entre maintenant avec un mot de passe. » et un lien pour choisir le sien |
| Serveur en veille | « Démarrage du serveur… », avec nouvelles tentatives automatiques pendant 1 minute |

Avec « Créer un compte », si les comptes sont ouverts :

| Action ou situation | Résultat |
|---|---|
| « Recevoir mon code » | Un code à 6 chiffres et un lien partent à cette adresse ; la page demande le code |
| Lien de l'e-mail | Montre l'adresse et « Ouvrir mon espace » ; un clic suffit |
| Code juste, première fois | Demande un mot de passe, l'accord sur les conditions et l'âge, puis « Créer mon compte » |
| Code juste, compte existant | Demande un nouveau mot de passe ; on peut garder l'actuel |
| Code faux ou expiré | « Code faux ou expiré », sans quitter l'écran ; 5 essais par code |
| « Renvoyer le code » | Le bouton est visible tout de suite et s'active au bout de 45 secondes |
| Plus de 5 codes en une heure | « Trop de codes demandés. Réessayez plus tard. » |
| Compte bloqué | Le dit et renvoie vers la page Contact |

Sans mot de passe :

| Action ou situation | Résultat |
|---|---|
| « Continuer avec Google » | Choix du compte chez Google, puis retour ; les règles sont demandées la première fois |
| Adresse que Google ne gère pas | Retour au formulaire, adresse déjà écrite : un code la confirme |
| « Clé d'accès » | L'appareil demande l'empreinte, le visage ou son code, puis l'espace s'ouvre |
| Session encore ouverte | L'en-tête montre le compte sur toutes les pages, et la connexion mène à l'espace |

La page tient dans l'écran, sans défilement, pied de page ni bouton flottant.

### 3.5 Assistant

Présent sur toutes les pages, sauf la connexion.

| Action | Résultat |
|---|---|
| Clic sur la bulle « .?. », dans le coin en bas à droite | Le panneau s'ouvre depuis le bouton ; sur téléphone, il couvre l'écran |
| Clic sur une question fréquente | Réponse immédiate, avec un lien vers la page utile |
| Question libre | « Tamis cherche… », ou « Le serveur se réveille… », puis les titres des passages trouvés, puis la réponse au fur et à mesure, signalée comme rédigée par une IA, avec ses sources |
| Clic sur une source | Le passage utilisé s'ouvre, avec un lien vers la page du site quand elle existe |
| IA indisponible | Les trois passages les plus proches s'affichent à la place de la réponse |
| Question hors sujet ou sans réponse connue | L'assistant le dit, donne l'adresse de l'auteur et propose « Transmettre ma question » |
| « Utile » ou « Pas utile », sous une réponse de l'IA | « Merci. » ; après « Pas utile », il propose aussi de transmettre la question |
| « Transmettre ma question » | « Question transmise. » Une seule fois par question ; un échec s'affiche au même endroit |
| Clic sur une question de suite | Elle est posée aussitôt |
| Micro | Le navigateur demande l'accord, puis le texte s'écrit dans le champ pendant qu'on parle. Un second clic arrête. Rien n'est envoyé sans « Envoyer ». Un refus ou un silence s'explique sous le champ |
| Serveur en panne, ou plus de 30 questions en une heure | Message clair ; les questions fréquentes restent utilisables |
| Clic sur un lien | La page s'ouvre ; la conversation est gardée, et le panneau se ferme sur téléphone |
| Échap ou « Fermer » | Le panneau se referme et le clavier revient sur le bouton |

### 3.6 Demander une clé

| Action | Résultat |
|---|---|
| « Envoyer ma demande » sans accord ou avec un champ vide | Rien ne part ; le navigateur montre le champ à compléter |
| Demande valide | Page de remerciement. Un second clic n'envoie rien de plus. |
| Plus de 3 demandes en une heure | Message clair, avec le délai |

### 3.7 Contact et nouvelles

| Action | Résultat |
|---|---|
| « Envoyer le message » | Page de remerciement. Sans accord, rien ne part. |
| « M'inscrire », en bas de page | Le formulaire laisse la place à une confirmation, avec le lien de désinscription |
| « Me désinscrire » | L'adresse est effacée. La réponse est la même si elle n'était pas inscrite. |

### 3.8 Résultat partagé

| Situation | Résultat |
|---|---|
| Lien valable | Décisions, tableau de bord et qualité, sans export ni question |
| Commentaires permis | Un nom, un texte, « Envoyer le commentaire ». Les réponses de la personne qui partage sont marquées |
| Lien expiré, coupé ou incomplet | « Ce lien ne fonctionne plus », avec quoi faire |

### 3.9 État du service

| Situation | Résultat |
|---|---|
| Ouverture | Chaque partie est interrogée : site, serveur, base, IA, e-mails |
| Le serveur dort | « Se réveille », puis la page regarde à nouveau toute seule |
| Les 30 derniers jours | Un carré par jour : réussi, raté, ou aucun contrôle |

## 4. Écrans privés

Les écrans 4.1 à 4.3 servent au propriétaire et aux comptes. Les écrans 4.4 à 4.6 sont réservés au propriétaire.

### 4.1 Liste des analyses

Chaque ligne affiche le nom du fichier, l'objectif, la date, l'état et le score de qualité. La liste est paginée par 20, les plus récentes en premier.

Chacun ne voit que ses propres analyses. Le propriétaire ne voit ni celles des comptes, ni celles lancées avec les clés de ses amis. Pour un compte, l'écran « Nouvelle analyse » indique combien il en reste aujourd'hui.

| Action ou situation | Résultat |
|---|---|
| Aucune analyse | Explication courte et bouton « Lancer ma première analyse » |
| « Nouvelle analyse » | Ouvre `/analyses/nouvelle` |
| Clic sur une ligne | Ouvre l'analyse à l'étape où elle se trouve |
| « Supprimer » | Demande confirmation, puis efface l'analyse et ses fichiers |
| Analyse expirée | Reste visible avec la mention « Expirée » ; elle ne s'ouvre plus |
| « Planifier une analyse » | Lien Google Sheets, nom, jour, question. La feuille est lue une fois pour vérifier ; la première analyse part au jour choisi |
| « Mettre en pause », « Reprendre », « Supprimer » | Sur chaque planification. Une feuille illisible est signalée, avec la raison |

### 4.2 Nouvelle analyse

| Champ | Détail |
|---|---|
| Fichier | Obligatoire. Glisser-déposer ou sélection. Formats et taille maximale affichés. |
| Objectif | Facultatif. Exemple : « Quels produits dois-je arrêter ? » |
| Mode | « Je valide les corrections » (par défaut) ou « Automatique » |
| Explications par IA | Activées par défaut. Texte affiché : « L'objectif et les noms de colonnes sont envoyés à un service externe. Vos lignes de données ne le sont pas. » |

| Action ou situation | Résultat |
|---|---|
| Mauvais format ou fichier trop lourd | Message sous le champ avant tout envoi |
| « Lancer l'analyse » | Bouton désactivé, barre de progression de l'envoi, puis ouverture de `/analyses/{id}` |
| Coupure pendant l'envoi | « L'envoi a échoué. » et bouton « Réessayer ». Aucun doublon n'est créé. |
| Déjà 5 tâches en attente | « Le serveur est occupé. Réessayez dans quelques minutes. » |
| « Coller un tableau », ou Ctrl+V sur la page | Le tableau devient le fichier. Un texte sans colonnes est refusé avec la marche à suivre. |
| « Lien Google Sheets » | Fenêtre avec un champ. Feuille privée : le message dit comment l'ouvrir. |
| « Modèles et exemples » | Quatre lignes : « Essayer l'exemple » remplit le fichier et la question, « Modèle vide » se télécharge. |
| « Ajouter un fichier », ou plusieurs choisis d'un coup | Une liste, où chacun se retire. 12 au plus, 10 Mo en tout |
| « Base PostgreSQL » | Une fenêtre : adresse collée, puis table, puis colonnes. Le mot de passe s'efface quand elle se ferme |
| Fichier choisi | Trois premières lignes, points à regarder, questions tirées des colonnes. Le bouton de lancement reste actif. |

### 4.3 Page d'une analyse

Une seule adresse, dont le contenu suit l'état de la tâche. On peut fermer la page et revenir plus tard.

```
queued -> running -> awaiting_review (feuille, si le classeur en a plusieurs)
                  -> awaiting_review (réunion, s'il y a plusieurs tableaux)
                  -> awaiting_review (types)
                  -> awaiting_review (corrections)
                  -> completed

En mode automatique : queued -> running -> completed
À tout moment       : failed (erreur) ou expired (après 7 jours)
```

#### A. En attente et en cours

- `queued` : « En attente », avec la position dans la file.
- `running` : liste des étapes, avec celle en cours. Mise à jour toutes les 2 secondes.
- « Annuler » demande confirmation, puis supprime la tâche et revient à la liste.

#### B. Vérification du fichier

Affiche les 20 premières lignes et le type détecté de chaque colonne.

| Action | Résultat |
|---|---|
| Choisir une feuille (si plusieurs) | Relance la lecture et affiche l'aperçu de cette feuille |
| Changer le type d'une colonne | Affiche combien de valeurs ne pourraient pas être converties |
| Marquer une colonne comme sensible, ou l'inverse | Une colonne sensible n'est jamais transmise à l'IA, nom compris |
| « Retenir ces choix pour mon prochain fichier du même modèle » | Vide la première fois. Cochée, elle reste cochée à l'étape suivante et pour les fichiers semblables |
| Fichier semblable à un précédent | Un bandeau nomme l'ancien fichier ; ses réponses sont déjà placées. « Repartir de zéro » les enlève, « Oublier ces choix » les efface pour toujours |
| « Continuer » | Lance le diagnostic, puis affiche les corrections |

#### C. Diagnostic et corrections

En haut : score de qualité et détail des quatre critères. Ensuite, deux listes :

1. **Corrections sans risque** : appliquées automatiquement, pour information.
2. **Corrections à valider** : raison, lignes touchées, exemple avant/après. Aucun choix n'est coché d'avance, sauf ceux que l'utilisateur a retenus d'un fichier semblable.

| Action | Résultat |
|---|---|
| « Accepter » ou « Refuser » | Enregistre le choix dans la page ; il reste modifiable |
| Choisir une méthode (pour les valeurs manquantes : médiane, valeur la plus fréquente, suppression) | L'exemple avant/après est mis à jour |
| « Tout refuser » | Refuse toutes les corrections restantes |
| « Appliquer et analyser » | Actif quand chaque correction a une réponse. Lance le nettoyage et l'analyse. |
| Aucune correction à valider | Message « Rien à valider » et bouton « Analyser » |
| Quitter la page avant d'appliquer | Avertissement : les choix non envoyés seront perdus |

Il n'y a pas de bouton « Tout accepter » : une correction à risque mérite d'être lue.

#### D. Résultat

En haut, « Vos données en bref » raconte le fichier et la boîte de questions attend à côté. Ensuite, six onglets, chacun avec son ancre (`#tableau-de-bord`) : la page glisse jusqu'à lui et ses filtres restent en vue. **Décisions** s'ouvre en premier, car c'est le but de l'analyse.

| Onglet | Contenu |
|---|---|
| **Décisions** | Recommandations triées par confiance : constat, preuve, action, niveau de confiance |
| **Tableau de bord** | Indicateurs, graphiques et filtres |
| **Et si ?** | Simulateur : prix, coûts et quantités, total avant et après. Absent si aucune colonne ne s'additionne ou s'il n'y a pas de catégorie |
| **Qualité** | Score avant et après nettoyage, carte des problèmes, « Ce que chaque ligne est devenue », journal des corrections avec leurs raisons, corrections refusées |
| **Exports** | Rapport PDF, présentation PowerPoint, données propres, journal |

| Action ou situation | Résultat |
|---|---|
| « Image », au-dessus d'un graphique | Enregistre le graphique en PNG, avec ses filtres |
| « Voir la preuve » | Ouvre le tableau de bord déjà filtré sur le constat, avec la bonne mesure |
| « Faire un essai », sous la décision principale | Ouvre « Et si ? » avec la bonne valeur déjà choisie |
| « Suivre cette décision », si elle vise un groupe | Fenêtre : ce que vous avez décidé, à partir de quel jour, hausse ou baisse espérée. Ensuite, « C'est noté » explique la suite, et le bouton devient « Décision suivie » |
| Ouvrir un résultat dont le fichier parle d'une décision suivie | « Votre décision a-t-elle marché ? » s'affiche tout en haut, avec le chiffre avant et après, face au reste du fichier |
| Déplacer un curseur | Le total, l'écart et les barres suivent aussitôt ; l'essai est gardé dans l'adresse |
| « Présenter », sous le résumé et à côté des onglets | Plein écran, une décision par écran, avec un graphique aux axes nommés, puis « Par où commencer ». Flèches, espace ou glissement du doigt pour avancer ; Échap, « Quitter » ou le retour du navigateur pour fermer, sans perdre l'onglet |
| Cliquer sur une barre | Filtre tout le tableau de bord sur cette valeur. Plusieurs choix possibles ; un second clic la retire. |
| Glisser sur la courbe | Sélectionne une période. Deux listes « De » et « à » font la même chose au clavier. |
| Changer de mesure (ventes, marge…) | Les graphiques se transforment et les barres se reclassent |
| « Comparer en » barres, évolution ou nuage | Toutes les comparaisons se transforment ensemble ; la forme est gardée dans l'adresse. Cliquer sur une courbe ou un point filtre, comme sur une barre |
| Survoler un point | Affiche la valeur exacte. Sur l'évolution, un même mois se lit sur toutes les courbes ; au clavier, avec les flèches |
| « Voir la preuve » d'un lien entre deux mesures | Ouvre le tableau de bord sur les lignes de ces deux mesures |
| Cliquer sur une case du croisement | Filtre sur les deux valeurs de la case. Les flèches et Entrée font la même chose au clavier. |
| « Chaleur » ou « Surfaces » | Les cases du croisement changent de taille et de place, sans changer de valeur |
| Agrandir la courbe | Montre les périodes en détail et compare à la période précédente, si elle existe |
| « Lien », « Par catégorie », « Répartition » | Les mêmes lignes se rangent autrement. Au-delà de 400 lignes, un échantillon tiré au hasard est affiché et annoncé. |
| « Volume », dès trois mesures | Une troisième mesure donne la profondeur. « En biais », « De face », « De dessus », « De côté », les flèches ou un glissement changent l'angle. Absent si l'appareil ne sait pas l'afficher. |
| Cliquer sur une case de la matrice des liens | Ouvre les lignes des deux mesures. La matrice apparaît à partir de 4 mesures. |
| Onglet Qualité : déplacer le curseur ou « Revoir le nettoyage » | La maille traverse la carte et montre les données avant puis après |
| Cliquer sur l'étiquette d'un filtre actif | Retire ce filtre. « Tout effacer » les retire tous. |
| « Annuler le dernier filtre » | Revient à la sélection précédente |
| Recharger ou partager l'adresse | Les filtres sont conservés dans l'adresse de la page |
| Filtre sur une période | Les indicateurs affichent l'évolution par rapport à la période d'avant, de même durée |
| Tout filtre | Les indicateurs affichent aussi leur part du total. Un message rappelle que les décisions portent sur toutes les données. |
| Filtre sans résultat | « Aucune donnée pour cette sélection » et bouton « Effacer les filtres » |
| « Voir en tableau » | Remplace le graphique par ses valeurs |
| Aucune conclusion fiable | « Les données ne permettent pas de conclure », avec les raisons |
| IA indisponible ou désactivée | Mention « Textes standards, sans IA ». Les chiffres sont identiques. |
| Mode automatique | Bandeau indiquant le nombre de corrections non appliquées, avec un lien vers l'onglet Qualité |
| Onglet Qualité : ouvrir un tas de lignes | « Déjà bonnes », « réparées » ou « retirées » : le détail s'ouvre dessous, avec les raisons et des exemples |
| « Agrandir le tableau » | Le tableau s'ouvre dans une fenêtre à la taille de l'écran ; Échap la ferme |
| Survoler un mot souligné de points | Une bulle l'explique en deux phrases ; aussi au clavier et au toucher |
| Télécharger | Le bouton montre une barre et le poids reçu, puis « Enregistré ». En cas d'échec, le message s'affiche sous le menu et le bouton permet de réessayer |
| Présentation d'une analyse plus ancienne | Elle est écrite à la demande : le premier téléchargement prend quelques secondes de plus |
| Poser une question | Réponse calculée, ses six premières valeurs en barres, et un lien vers le tableau de bord filtré |
| Question non comprise | L'écran le dit et propose des questions |
| « Partager » | Durée du lien, puis lien montré une seule fois. « Couper le lien » l'arrête aussitôt. |
| « Comparer » | Ouvre la page Comparer avec cette analyse déjà choisie. L'adresse garde les deux choix. |

La date jusqu'à laquelle les résultats sont accessibles est toujours visible.

#### E. Échec

Affiche l'étape concernée, une cause compréhensible, une piste de solution et l'identifiant de l'erreur. Boutons : « Nouvelle analyse » et « Supprimer ».

### 4.4 Clés API

Liste : nom, début de la clé, date de création, dernière utilisation, analyses du jour sur le quota.

| Action | Résultat |
|---|---|
| Aucune clé | Explication et bouton « Créer une clé » |
| « Créer une clé » | Demande un nom et un quota (20 par défaut) |
| Validation | Affiche la clé **une seule fois**, avec « Copier » et un avertissement |
| « J'ai copié la clé » | Ferme la fenêtre ; la clé complète n'est plus récupérable |
| « Révoquer » | Confirmation avec le nom de la clé, puis coupure immédiate |
| « Créer sa clé », sur une demande | Même fenêtre, nom déjà rempli, puis un e-mail déjà écrit où il reste à coller la clé |
| « Effacer », sur une demande | Confirmation, puis suppression définitive |

Une clé perdue n'est pas récupérable : il faut la révoquer et en créer une autre.

### 4.5 Messages

| Action | Résultat |
|---|---|
| « Répondre » | Ouvre la messagerie du propriétaire, avec le message d'origine |
| « Effacer » | Confirmation, puis suppression définitive |
| « M'envoyer un essai » | L'annonce part vers l'adresse du propriétaire seulement |
| « Envoyer à … personnes » | Confirmation, puis un e-mail par personne. Une barre montre l'avancée ; un envoi coupé peut reprendre |
| Questions de l'assistant | Réponses des 30 derniers jours, votes, passages à corriger, puis les questions transmises, à effacer une fois traitées |
| Erreurs du site : « Copier le détail » | De quoi demander la correction |
| Erreurs du site : « Effacer » | Retire la ligne ; si l'erreur revient, elle compte comme nouvelle |

### 4.6 Comptes

| Action ou situation | Résultat |
|---|---|
| Ouverture de la page | Nombre de comptes, analyses du jour sur 30, puis la liste : adresse, dates, analyses du jour |
| Comptes fermés | La page explique le réglage qui manque |
| « Changer », à côté du nombre d'analyses | Une fenêtre : de 1 à 100 par jour, avec le message que la personne recevra. « Enregistrer et prévenir » dit ensuite si l'e-mail est parti |
| « Bloquer » | La personne est déconnectée aussitôt et ne peut plus entrer ; « Débloquer » annule |
| « Supprimer » | Confirmation, puis effacement du compte, de ses analyses et de ses fichiers |

### 4.7 Tableau de bord

Première page du propriétaire après sa connexion.

| Action ou situation | Résultat |
|---|---|
| Ouverture | « Bonjour », « Bon après-midi » ou « Bonsoir », selon l'heure de l'appareil |
| Défilement | La barre du haut reste en vue, avec la recherche, la cloche et le thème |
| Rien n'attend | « Rien ne vous attend. » |
| « Répondre », « Lire », « Voir » | Ouvre Clés API, Messages ou les erreurs du site |
| « 7 jours », « 30 jours », « 90 jours » | Tous les chiffres suivent |
| Clic sur un chiffre clé | La courbe montre ce chiffre, jour par jour, et la période d'avant en pointillés |
| Clic sur la cloche | Liste ce qui attend une réponse |
| Ctrl et K | Place le curseur dans la recherche, qui mène à une page ou à une analyse |
| « Réduire le menu » | La barre ne garde que ses icônes ; le choix est gardé sur l'appareil. Devant une analyse ou sur un écran étroit, elle est toujours réduite |
| Clic sur une analyse | Ouvre cette analyse |
| « Liens à partager » | Ouvre la liste des liens marqués |
| « Faire une annonce » | Ouvre le formulaire, avec un aperçu |
| « Copier », à côté d'un lien | Copie l'adresse marquée pour WhatsApp, LinkedIn, Facebook, un e-mail ou un CV |
| Ouverture d'un lien marqué, par un visiteur | La page s'ouvre normalement, et la marque disparaît de l'adresse |
| Pas assez de recul | « Pas encore de comparaison » |
| « Publier l'annonce » | Elle passe sur tout le site d'ici dix minutes, pendant la durée choisie |
| « Retirer » | L'annonce disparaît du site d'ici dix minutes |
| Chiffres indisponibles | Message et « Réessayer » |

### 4.8 Mon compte

| Action | Résultat |
|---|---|
| Ouverture de la page | Le profil, puis une ligne par réglage : utilisation du jour, préférences, données gardées, aide. La liste des rubriques reste à gauche sur ordinateur |
| « Ajouter une clé » | L'appareil demande l'empreinte, le visage ou son code ; la clé s'ajoute à la liste, avec « Retirer » |
| Cloche, dans l'en-tête | Compte les avis non lus ; l'ouvrir les montre et les marque comme lus |
| « Changer » ou « Choisir », sur la ligne « Mot de passe » | Demande l'ancien s'il existe, puis le nouveau. Les autres appareils sont déconnectés |
| « E-mails sur mes analyses » | Cochée : un e-mail quand une analyse est prête, et avant son effacement |
| « Activer », sur « Double vérification » (propriétaire) | Mot de passe, code à scanner, code à six chiffres, puis les codes de secours à garder |
| « Avis par e-mail », dans Préférences | Décochée, les avis n'arrivent plus que dans l'espace |
| « Déconnecter », sur la ligne « Autres appareils » | Ferme toutes les autres sessions ; celle-ci reste ouverte |
| « Supprimer mon compte », dans la « Zone dangereuse », tout en bas | Il faut recopier « supprimer » pour confirmer. Effacement immédiat et retour à l'accueil |

### 4.9 Décisions suivies

| Action ou situation | Résultat |
|---|---|
| Ouverture de la page | Une carte par décision : ce qui a été décidé, la dernière mesure, l'évolution du groupe et du reste |
| Aucune décision suivie | Explication, et bouton « Voir mes analyses » |
| Pas encore de fichier plus récent | « En attente d'un fichier plus récent », avec le chiffre de départ |
| Ouvrir « Les N mesures » | Tableau : période, chiffre du groupe, chiffre du reste, lecture |
| « Arrêter de suivre » | Confirmation, puis effacement de la note et de toutes ses mesures |

### 4.10 Onglet « Comprendre » et lignes d'un chiffre

L'onglet se place entre « Tableau de bord » et « Et si ? ». Une question sans données pour y répondre ne s'affiche pas. « Et ensuite ? » s'affiche dès que le fichier a une date, même pour dire qu'il est trop tôt.

| Action ou situation | Résultat |
|---|---|
| Choisir une question | La réponse s'affiche à côté, ou dessous sur un téléphone. L'adresse la retient |
| Changer la mesure, la colonne ou les périodes | La phrase et le graphique suivent |
| Clic sur une barre, une marche, un jour, une ville | Fenêtre « lignes » : le chiffre recalculé, puis ses lignes, 50 à la fois |
| « Voir les lignes », sous une décision ou une réponse | Même fenêtre, sur le groupe visé |
| Fenêtre ouverte depuis un changement | Deux boutons : avant et après |
| Analyse faite avant cette fonction | « Relancez-la avec le même fichier pour voir ses lignes » |
| Filtres posés dans le tableau de bord | Appliqués à la cascade, à la carte et au créateur, avec « Les retirer ». Ailleurs, une phrase dit qu'ils ne jouent pas |
| « Simple » ou « Détaillé » | Change tous les onglets d'un coup. Au niveau simple, « Tout afficher » dit ce qui est rangé |

### 4.11 Réunir, calculer, viser, refaire

| Action ou situation | Résultat |
|---|---|
| Plusieurs fichiers envoyés | « Comment réunir vos tableaux ? » : la façon conseillée est déjà choisie, avec ce qu'elle donne |
| Classeur à plusieurs feuilles | Choisir une feuille, ou « Réunir les feuilles » |
| Aucune façon de réunir | L'analyse s'arrête et dit pourquoi |
| « Ajouter une colonne » | Nom et formule. « Ajouter » l'essaie : trois lignes d'exemple, ou la faute expliquée |
| Une colonne calculée | S'affiche toujours dans le tableau de bord, « Se totalise » ou « Se moyenne » au choix |
| « Modifier », sur un résultat | Les réponses d'avant, déjà placées. « Refaire l'analyse » garde la même adresse |
| L'analyse refaite échoue | Le résultat d'avant revient, avec la raison |
| « Fixer un objectif », en haut du tableau de bord | Mesure, durée, sens, chiffre. Le niveau actuel est rappelé |
| Fichier suivant | Les objectifs du même nom sont mesurés. Les autres sont comptés, pas affichés |
| Résultat partagé | Ni objectif, ni « Modifier » |

### 4.12 Prévenir et partager

| Action ou situation | Résultat |
|---|---|
| « Me prévenir par e-mail », pendant l'analyse | L'accord est gardé pour les suivantes ; la page peut être fermée |
| « Image », sur un résultat | L'image se dessine, puis « Partager » ou « Enregistrer » |
| « Partager », avec les commentaires cochés | Qui a le lien peut écrire. Un avis arrive dans l'espace |
| Glisser vers la gauche ou la droite, au doigt | Partie suivante ou précédente du résultat |

## 5. Parcours par API

1. L'ami envoie son fichier avec `POST /v1/jobs`. Il reçoit `202` et un numéro.
2. Il interroge `GET /v1/jobs/{id}` toutes les 2 à 5 secondes.
3. Si l'état est `awaiting_review`, le champ `waiting_for` vaut `sheet`, `assembly`, `types` ou `corrections`. Il répond avec `POST /v1/jobs/{id}/decisions`.
4. Quand l'état est `completed`, il lit le résultat et télécharge les fichiers.

En mode automatique, l'étape 3 disparaît. Pour un classeur à plusieurs feuilles, la première est utilisée, sauf si le paramètre `sheet` en indique une autre ; le résultat précise laquelle.

| Situation | Code | Ce que l'ami doit faire |
|---|---|---|
| Clé absente, fausse ou révoquée | `401` | Vérifier la clé ou en demander une autre |
| Tâche inexistante ou appartenant à une autre clé | `404` | Vérifier le numéro |
| Action impossible dans l'état actuel | `409` | Relire l'état de la tâche |
| Fichiers expirés | `410` | Renvoyer le fichier |
| Fichier trop lourd | `413` | Réduire le fichier |
| Format non accepté | `415` | Envoyer un CSV, un `.xlsx`, un `.ods` ou un `.json` |
| Données de requête invalides | `422` | Corriger le champ indiqué |
| Quota ou limite atteint | `429` | Attendre la durée de l'en-tête `Retry-After` |
| Serveur en réveil | `502` | Réessayer après quelques secondes, avec la même `Idempotency-Key` |

Une analyse compte dans le quota dès la création de sa tâche. Un fichier refusé à l'envoi ne compte pas.

## 6. Règles communes

- **Session expirée** : retour à la connexion, puis à la page en cours. L'analyse continue sur le serveur.
- **Page privée sans session** : renvoi vers `/connexion`.
- **Adresse inconnue** : page 404 avec un lien vers l'accueil ou les analyses.
- **Chargement** : emplacement grisé pour les listes et graphiques, jamais d'écran blanc.
- **Panne du serveur** : message clair, bouton « Réessayer » et lien vers la démo.
- **Action irréversible** : confirmation qui nomme l'élément concerné. Le bouton de départ est « Annuler ».
- **Clavier** : ordre logique, focus visible, touche Échap pour fermer une fenêtre.
- **Mobile** : mêmes parcours ; les corrections s'affichent en cartes plutôt qu'en tableau.

## 7. Choix validés le 24 décembre 2026

1. L'onglet **Décisions** s'ouvre avant le tableau de bord.
2. Il n'y a **pas de bouton « Tout accepter »** pour les corrections à risque.
3. Le propriétaire **ne voit pas les analyses de ses amis**, seulement leur consommation. La même règle vaut pour les comptes.
