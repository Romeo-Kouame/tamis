# Tamis : plan d'implémentation

| | |
|---|---|
| **Version** | 1.0, validée |
| **Date** | 24 décembre 2026 |
| **Documents de référence** | [PRD](01-PRD.md), [TRD](02-TRD.md), [App Flow](03-APP-FLOW.md), [UX/UI](04-UX-UI.md), [Schéma backend](05-SCHEMA-BACKEND.md) |

Ce plan couvre la V1. Les étapes se font dans l'ordre : chacune s'appuie sur la précédente.

---

## 1. Logique de l'ordre

1. **Les risques d'abord.** On vérifie que Railway, Neon, Vercel et Groq fonctionnent ensemble avant de construire dessus.
2. **Le moteur ensuite.** Il est utile seul, sur le PC, sans site ni API.
3. **La démo avant la partie privée.** Elle n'a besoin d'aucun serveur : le projet devient montrable aux recruteurs à l'étape 5.
4. **L'ouverture aux amis en dernier**, une fois la sécurité et les sauvegardes vérifiées.

| Étape | Résultat visible |
|---|---|
| 0. Fondations | Projet versionné, tests automatiques |
| 1. Prototype en ligne | Hébergement et limites confirmés |
| 2. Import et diagnostic | Score de qualité d'un fichier |
| 3. Nettoyage | Fichier propre et journal |
| 4. Analyse et décisions | **Tamis utilisable sur le PC** |
| 5. Site public et démo | **Projet montrable aux recruteurs** |
| 6. API | Analyses par clé |
| 7. IA | Explications rédigées |
| 8. Interface privée | Parcours complet dans le navigateur |
| 9. Ouverture | **V1 terminée, accès aux amis** |

## 2. Règles de travail

- Une étape est terminée quand **tous ses critères de fin** sont vérifiés.
- Chaque règle du moteur a son test, écrit en même temps que le code.
- Une branche par sujet, fusionnée seulement si les tests passent.
- Un changement de décision est d'abord reporté dans le document concerné.
- Aucun secret dans le code ni dans l'historique Git.
- À la fin de chaque étape, le propriétaire essaie le résultat avant la suite.

## 3. Étapes

### Étape 0. Fondations

- [x] Initialiser Git, avec `.gitignore` excluant `.env`, données et fichiers générés
- [x] Créer `engine/`, `api/`, `web/`, `datasets/` et `.env.example`
- [x] Installer les outils : uv, pytest, Ruff, mypy ; Nuxt, ESLint
- [x] Préparer PostgreSQL local avec Docker
- [x] Configurer les tests automatiques sur GitHub, Dependabot et la détection de secrets

**Terminé quand** : une commande lance les tests sur le PC, et les mêmes passent sur GitHub.

### Étape 1. Prototype en ligne

Code minimal, destiné à répondre à des questions.

- [x] Déployer une mini-API sur Railway, dans Docker limité à 0,5 Go
- [x] Traiter un CSV et un Excel de 10 Mo : mesurer mémoire, durée et crédit consommé
- [x] Exécuter `schema.sql` sur Neon et créer les deux rôles
- [x] Écrire, lire et effacer un fichier dans le bucket
- [x] Déployer un écran Nuxt sur Vercel : cookie, relais vers l'API, envoi direct de 10 Mo
- [x] Observer la mise en veille et le temps de réveil
- [x] Lire les quotas du compte Groq et tester une réponse au format JSON strict (fait à l'étape 7)

**Terminé quand** : chaque hypothèse du TRD est confirmée ou le TRD est corrigé.

**Point de décision** : si la mémoire ou le crédit ne suffit pas, réduire la taille maximale ou changer d'hébergeur **avant** l'étape 2.

### Étape 2. Moteur : import et diagnostic

- [x] Créer 5 jeux de données fictifs de domaines différents, avec erreurs connues et liste des réponses attendues
- [x] Lire CSV et Excel : encodage, séparateur, feuilles, limites de taille
- [x] Détecter les types sans perdre d'information (`01000` reste `01000`)
- [x] Détecter manques, doublons, valeurs aberrantes, variantes et colonnes sensibles
- [x] Calculer le score de qualité

**Terminé quand** : au moins 90 % des erreurs injectées sont détectées, et les fichiers vides, abîmés ou piégés sont refusés proprement.

### Étape 3. Moteur : nettoyage

- [x] Proposer les corrections avec raison, risque et exemple avant/après
- [x] Appliquer les choix reçus, en mode validation et automatique
- [x] Produire les données propres et le journal

**Terminé quand** : aucune correction à risque ne s'applique sans accord, l'original est intact, et deux exécutions donnent le même résultat.

### Étape 4. Moteur : analyse et décisions

- [x] Statistiques, segments, corrélations, tendances, anomalies
- [x] Niveau de confiance selon les règles du TRD
- [x] Recommandations avec textes standards, sans IA
- [x] Cube du tableau de bord, vérifié contre DuckDB
- [x] Exports CSV, Parquet, JSON et rapport PDF
- [x] Commande locale : `tamis analyser fichier.csv --objectif "…"`

**Terminé quand** : les 5 jeux passent de bout en bout, chaque chiffre renvoie à un calcul, et un jeu de données aléatoires ne produit aucune décision de confiance élevée.

### Étape 5. Site public et démo

- [x] Couleurs, police, thèmes clair et sombre, composants de base
- [x] Animation du tamis et transitions, avec mouvement réduit
- [x] Écrans d'analyse : corrections, décisions, tableau de bord interactif, qualité, exports
- [x] Démo alimentée par de vrais résultats du moteur, calculés à l'avance
- [x] Accueil, page 404, mentions légales, confidentialité
- [x] Titres et descriptions uniques, plan du site, `robots.txt`, favicon, image de partage
- [x] README présentant le projet, avec captures

**Terminé quand** : la démo est en ligne et fonctionne sans l'API, au clavier, sur un vrai téléphone et dans les deux thèmes.

### Étape 6. API

- [x] Migrations Alembic à partir de `schema.sql`, rôles et RLS
- [x] Clés, sessions, limites de connexion, compte créé en ligne de commande
- [x] Création de tâche : vérification du fichier, quota, double envoi
- [x] Répartiteur, processus séparé, délai maximal, reprise après arrêt
- [x] Validation, résultats, filtres, téléchargements, suppression
- [x] Stockage local et bucket
- [x] Erreurs uniformes et documentation interactive

**Terminé quand** : un script Python externe obtient un résultat avec une clé, en suivant seulement la documentation, et les tests d'isolation, de quota et de demandes simultanées passent.

### Étape 7. IA

- [x] Interface commune pour Groq et Ollama
- [x] Masquage des catégories et des chiffres, exclusion des colonnes sensibles
- [x] Classer selon l'objectif et rédiger avec des repères, en un seul appel (TRD, section 8)
- [x] Rejet des nombres inventés, délai maximal, compteur quotidien, repli sur les textes standards
- [x] Comparer `qwen2.5:3b` et `phi4-mini` en français
- [x] Vérifier avec le vrai service Groq, puis l'activer en ligne
- [x] Assistant du site : questions fréquentes sans IA, questions libres sur Tamis (TRD, section 8)

**Terminé quand** : les chiffres sont identiques avec et sans IA, une panne de l'IA ne bloque rien, et un test prouve qu'aucune ligne de données ne sort.

### Étape 8. Refonte visuelle et interface privée

Fusion décidée le 25 décembre 2026 : les écrans privés sont construits directement dans le nouveau style. Chaque phase attend l'accord du propriétaire.

- [x] Phase 1 : audit du site
- [x] Phase 2 : direction, système de design et prototype (page retirée en phase 3, remplacée par l'accueil)
- [x] Phase 3 : accueil, démo, page API et écrans privés ci-dessous ; titres et conseils des décisions corrigés dans le moteur
- [x] Phase 4 : transformations, filtres et nouveaux graphiques (lignes réelles, croisement, matrice, carte et trajet du nettoyage)
- [x] Phase 5 : les deux scènes 3D finalisées (accueil, exploration de trois mesures) et mise en page pour grand écran
- [x] Phase 6 : clavier, agrandissement à 400 %, moteur de Safari, téléphones courts et couchés, chargement de l'accueil. Parcours automatique : `scripts/parcours.py`
- [ ] Phase 6, suite : essai sur de vrais téléphones par le propriétaire

Écrans privés, en phase 3 :

- [x] Connexion et relais Nuxt
- [x] Liste, nouvelle analyse, suivi en direct, vérification du fichier
- [x] Relier à l'API les écrans d'analyse construits pour la démo
- [x] Gestion des clés
- [x] États de chargement, vides et d'erreur ; réveil du serveur

**Terminé quand** : le parcours type du PRD fonctionne en entier, y compris après une coupure réseau, un double clic et une session expirée.

### Étape 9. Ouverture

- [x] Purge quotidienne et surveillance de `/health`
- [x] Sauvegarde chiffrée quotidienne et **restauration réellement testée**
- [x] Revue de sécurité : droits, fichiers piégés, secrets, en-têtes, CORS, dépendances
- [x] Essai avec plusieurs utilisateurs en même temps : 7 envois au même instant, aucune donnée mélangée, dernière analyse finie en 37 s
- [x] Vitesse des pages (à relancer dans GitHub, onglet Actions, « Vitesse ») et contrôle d'accessibilité
- [x] Conditions d'utilisation, guide de l'API avec exemples `curl` et Python
- [ ] Première clé donnée à un ami, puis corrections selon son retour

**Terminé quand** : les 8 critères de réussite du PRD sont vérifiés.

### Étape 10. Après l'ouverture

- [x] Habillage : menu fixe, sculptures 3D, thème sombre net, choix des cookies
- [x] Questions sur un résultat, comparaison de deux analyses, partage par un lien
- [x] Étude de cas, demande de clé, compteur de visites
- [x] Effets de graphiques inspirés de Bklit UI
- [x] Assistant du site fondé sur une vraie recherche dans la documentation (RAG), avec ses sources et une mesure de sa qualité
- [x] Simulateur, mode présentation, comparaisons qui changent de forme
- [x] Résumé du fichier, explications au survol, frise de la démo, contact et nouvelles
- [x] Comptes par e-mail : code à 6 chiffres, 5 analyses par jour, page « Comptes » du propriétaire
- [x] Connexion simple : adresse déjà remplie et mot de passe ; nombre d'analyses réglable par compte, avec avis dans l'espace et par e-mail
- [x] Présentation PowerPoint, images des graphiques, choix de nettoyage retenus, erreurs du site signalées
- [x] Assistant : réponses notées sur un jeu de questions, votes, questions de suite, dictée, questions transmises à l'auteur
- [x] Régler la boîte d'envoi dans Vercel (propriétaire), puis essayer un vrai code

**Terminé quand** : chaque nouveauté a son parcours automatique dans un vrai navigateur.

## 4. Ce que le propriétaire doit préparer

| Quand | Quoi |
|---|---|
| Étape 0 | Un dépôt GitHub. Public de préférence : visible des recruteurs. |
| Étape 1 | Des comptes gratuits Railway, Neon, Vercel et Groq, **sans carte bancaire** |
| Étape 5 | Les informations des mentions légales : nom et moyen de contact |
| Étape 9 | Un ami prêt à essayer l'API |
| Étape 10 | Une boîte Gmail réservée à Tamis et son mot de passe d'application, à saisir dans Vercel (TRD, « Envoi des codes ») |

Les clés et mots de passe sont saisis par le propriétaire dans `.env` ou dans les réglages des services, jamais dans une conversation.

## 5. Règles du projet : où elles sont traitées

| Section de `CLAUDE.md` | Étape |
|---|---|
| Sécurité | 0, 6 et 9 |
| Légal et conformité | 5 et 9 |
| Robustesse et erreurs | 6 et 8 |
| Performance et coûts | 1, 6 et 9 |
| Surveillance et sauvegardes | 9 |
| SEO et accessibilité | 5 et 9 |

**Non applicables à ce projet** : paiement, remboursement, avis clients, fiche d'entreprise locale. Depuis les comptes, l'adresse est confirmée par le code reçu. Les avis par e-mail portent un lien pour les arrêter ; le message du code n'a pas de lien de désinscription, car il ne part qu'à la demande de la personne.

**Mesure des visites** : absente à l'ouverture, ajoutée le 25 décembre 2026 avec un bandeau de choix.

**Les cinq lots de la liste des cinquante** : revenir et commencer facilement, comprendre un chiffre, aller plus loin avec ses fichiers, l'assistant, puis partage, site et confiance (F37 à F39). Tous sont faits au 28 décembre 2026. Restent trois points qui ne sont pas du code : des testeurs, de vrais avis, un nom de domaine.

## 6. Si le temps manque

À réduire dans cet ordre, sans toucher à la fiabilité des chiffres ni à la sécurité :

1. Export PDF : le remplacer d'abord par l'impression de la page
2. Animations secondaires, en gardant celle de l'accueil
3. Classeurs Excel à plusieurs feuilles : lire seulement la première

## 7. Après la V1

| Version | Premier travail |
|---|---|
| **V2** | Connexion PostgreSQL en lecture seule, puis pipelines réutilisables |
| **V3** | Prédictions comparées à une méthode simple |
| **V4** | Analyses planifiées (faites), puis alertes |

Chaque version commence par la mise à jour des six documents.
