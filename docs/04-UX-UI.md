# Tamis : design et charte graphique (UX/UI)

| | |
|---|---|
| **Version** | 2.2 : sculptures de grains, thème sombre plus net, menu fixe |
| **Date** | 25 décembre 2026 |
| **Documents de référence** | [PRD 1.0](01-PRD.md), [App Flow 1.0](03-APP-FLOW.md) |
| **Référence de la refonte** | Accueil et démo du site |
| **Maquette de la version 1** | [maquettes/index.html](maquettes/index.html) |
| **Document suivant** | Schéma backend |

En cas d'écart entre la maquette, le prototype et ce document, **ce document fait foi**.

---

## 1. Direction

**Idée : le tamis.** Des grains en désordre traversent une maille et en ressortent triés. Ce motif raconte le produit sans texte. Il sert au logo, à l'accueil, aux chargements et aux états vides.

**Un grain, une ligne.** Un grain représente toujours une vraie ligne du fichier. Il tombe à l'import, reste sur la maille s'il pose problème, puis devient une barre, un point ou une case. Seule exception : la sculpture du haut de page, dont les grains dessinent le sujet de la page et ne prétendent pas être des données.

**Personnalité** : précis, franc, calme.

| Tamis est | Tamis n'est pas |
|---|---|
| Net, avec une hiérarchie forte | Un mur de graphiques |
| Coloré avec intention | Décoratif |
| Honnête sur ses limites | Spectaculaire ou « magique » |

### Principes d'expérience

1. **La réponse d'abord.** Le premier élément du résultat répond à la question posée.
2. **La preuve à un clic.** Toute recommandation mène à ses chiffres.
3. **Une action principale par écran.**
4. **Rien n'est modifié en silence.** Avant et après sont toujours visibles.
5. **Le doute se voit.** Une piste fragile ne ressemble jamais à une certitude.

## 2. Logo

Neuf grains en carré, trois par trois. Celui du centre est citron : c'est le grain retenu. Le nom « Tamis » suit, en gras.

- Espace libre autour : la largeur d'un grain.
- Taille minimale : 20 px pour le symbole. En dessous, et pour le favicon, utiliser quatre grains dont un citron.
- Une couleur : les huit grains pleins, celui du centre en contour.
- À éviter : déformer, incliner, ajouter une ombre, changer la place du citron.

## 3. Couleurs

L'application suit le thème clair ou sombre de l'appareil.

| Rôle | Nom technique | Clair | Sombre |
|---|---|---|---|
| Fond de page | `fond` | `#FFFFFF` | `#04050C` |
| Cartes | `surface` | `#FFFFFF` | `#0D1022` |
| Zone discrète | `brume` | `#EEF0FB` | `#161A35` |
| Texte principal | `encre` | `#14173A` | `#F5F6FF` |
| Texte secondaire | `gris` | `#565A78` | `#B0B6DE` |
| Séparateur | `trait` | `#DCDEEE` | `#272D55` |
| Bordure de champ | `champ` | `#8085A6` | `#7780B8` |
| Action et liens | `action` | `#2A349F` | `#98A4FF` |
| Texte sur action | `sur-action` | `#FFFFFF` | `#04050C` |
| Bouton secondaire | `bouton` | `#E2E5FB` | `#232956` |
| Mot important | `marque` | `#E0E4FF` | `#2A3270` |
| Aplat de marque | `indigo` | `#2A349F` | `#080A1C` |
| Lumière dans l'aplat | `lueur` | `#4A57D6` | `#3440D6` |
| Résultat retenu | `citron` | `#D8F24A` | `#D8F24A` |

**Thème sombre** : l'indigo ne s'assombrit pas, il s'éteint. L'aplat devient noir bleuté et une lumière bleue vive éclaire le dessin. C'est ce contraste qui fait sentir la nuit.

**Règle du citron** : il désigne ce que Tamis retient. Une seule zone citron par écran : la décision principale, ou le bouton principal de l'accueil. L'accent des sculptures s'y ajoute. Son texte est toujours `#14173A`. Le citron ne sert jamais de couleur de texte sur fond clair.

### États de la donnée

| État | Couleur des grains | Sens |
|---|---|---|
| Brut | `#7F89E6`, taille irrégulière | Pas encore vérifié |
| Propre | `indigo`, ou `#B4BBFF` sur l'aplat de marque | Vérifié et compté |
| Conclusion | `citron` | Une seule zone par écran |
| Écarté ou négatif | `#FF8A4C` | Toujours avec un mot ou un signe |

### États

| État | Texte clair / fond clair | Texte sombre / fond sombre | Signe |
|---|---|---|---|
| Réussi | `#146C43` / `#E3F5EA` | `#7FDCAA` / `#12352A` | ✓ |
| À vérifier | `#7A4A00` / `#FDF0D3` | `#F6CF7A` / `#3A2C10` | ! |
| Échec | `#B3202C` / `#FDEAEA` | `#FFB0B0` / `#451C26` | × |

Un état associe toujours couleur, signe et mot.

### Graphiques

| Série | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Clair | `#3A45C9` | `#EB6834` | `#109B74` | `#B0368F` | `#A88400` | `#338FBF` |
| Sombre | `#7C88F5` | `#E06A2C` | `#22B58C` | `#B54A8F` | `#BF9620` | `#3F9FD0` |

- Ordre fixe, une couleur par élément, conservée après filtrage.
- Au-delà de 6 séries : regrouper en « Autres » ou faire plusieurs petits graphiques.
- Une seule série : toujours la couleur 1.

**Contrôles effectués** : tous les couples texte/fond testés dépassent 4,5:1, le minimum recommandé (WCAG AA). Les bordures de champ dépassent 3:1. Les deux palettes de graphiques passent un contrôle automatique de distinction entre couleurs voisines, y compris pour les daltonismes simulés.

## 4. Typographie

**Atkinson Hyperlegible Next** pour toute l'interface, et sa version **Mono** pour les données brutes et le code. Elle a été conçue pour distinguer les caractères proches, comme `O` et `0` ou `l` et `1` : un vrai avantage quand on corrige des données. Licence libre (SIL OFL) ; fichiers hébergés avec l'application, sans appel à Google.

**Tamis Titres** pour les titres et les grands chiffres. C'est Mona Sans, réduite aux caractères du français et à une largeur légèrement étendue : 31 Ko. Sa licence OFL réserve le nom « Mona », d'où le nouveau nom. Elle se régénère avec `scripts/police_titres.py`.

| Usage | Taille | Graisse | Interligne |
|---|---|---|---|
| Titre d'accueil | 36 à 100 px | 800 | 1,02 |
| Titre de page | 32 à 76 px | 800 | 1,05 |
| Grand chiffre | 64 à 116 px | 800 | 0,95 |
| Titre de section | 24 px | 700 | 1,2 |
| Titre de carte | 18 px | 700 | 1,3 |
| Texte | 16 px, jusqu'à 18 px sur grand écran | 400 | 1,55 |
| Texte secondaire | 14 px | 400 | 1,5 |
| Indicateur clé | 30 px | 700 | 1,15 |

- Minimum : 13 px, réservé aux axes des graphiques.
- Chiffres à largeur fixe dans les tableaux et indicateurs.
- Format français : `1 248`, `12,6 %`, `3 avril 2025`.
- Pas de texte tout en majuscules.
- Un signe double (« : », « ? », « ! ») ne passe jamais seul à la ligne : l'espace insécable est posée à la construction du site.
- **Nom du projet** : « Tamis » est en gras dans chaque phrase. Le gras est posé à la construction du site.
- **Mots à retenir** : surlignés (`<mark>`, fond `marque`, graisse 650), un ou deux par paragraphe, jamais une phrase longue.
- **Paragraphes justifiés**, avec coupure des mots. Les titres, les colonnes étroites et les valeurs restent alignés à gauche : justifiés, ils s'étireraient.

## 5. Mise en page

- **Une scène dominante par écran**, en pleine largeur ; les détails en retrait. Pas de cadre systématique autour de chaque bloc.
- **Largeur** : 82 % de l'écran, entre 1160 et 1520 px (`--large`) ; marges de 16 px au moins.
- **Menu** : il reste en haut de l'écran, sur toutes les pages. Transparent en haut de l'accueil. Sur un écran très bas (430 px ou moins), il défile avec la page.
- **Haut de page** : à partir de 1000 px, un aplat indigo de bord à bord porte le titre, une sculpture de grains et les vrais chiffres de la page. Aucune bande décorative ne le borde. En dessous, la sculpture tient dans un cadre arrondi.
- **Espacements** : 4, 8, 12, 16, 24, 32, 48, 64 px.
- **Arrondis** : boutons et champs 10 px, cartes 14 px, grandes zones 18 px.
- **Relief** : bordures fines et aplats, pas d'ombre, sauf sous une fenêtre de dialogue.

| Écran | Adaptation |
|---|---|
| 1100 px ou plus | Tableau de bord en 12 colonnes, mesures toujours visibles, aperçu du graphique à côté de chaque décision |
| 1000 px ou plus | Aplat indigo en haut de page |
| Plus de 820 px | Plusieurs colonnes |
| Téléphone couché | À l'accueil, texte à gauche et scène à droite |
| Téléphone court | Texte resserré ; la scène se cadre dans la place libre sous le texte |
| 820 px ou moins | Une colonne, indicateurs par deux |
| 480 px ou moins | Boutons d'action sur toute la largeur |

## 6. Composants

| Composant | Règles |
|---|---|
| **Bouton principal** | Plein, couleur `action`. Un seul par écran. |
| **Bouton secondaire** | Fond teinté `bouton`, sans contour. |
| **Petit bouton dans une page** | Fond teinté léger, jamais souligné. |
| **Lien dans un texte** | Gras, couleur `action`, souligné en permanence pour ne pas dépendre de la couleur. Au survol, le fond se teinte ; aucun trait n'apparaît. |
| **Onglets** | Une pastille pleine glisse sous l'onglet actif. |
| **Retour en haut** | Bouton rond en bas à droite, après un écran de défilement. Un anneau montre la progression dans la page. |
| **Cookies** | Carte au bas de l'écran à la première visite. « Accepter », vert et grand, est mis en avant ; « Refuser », rouge et plus petit, reste sur la même ligne, lisible et en un clic. Choix du propriétaire, qui s'écarte de la règle « aussi visible » du projet. La page reste utilisable sans répondre ; « Cookies », en pied de page, rouvre la question. |
| **Bouton destructeur** | Contour et texte rouges, plein seulement dans la confirmation. |
| **Relief** | Les boutons sont épais : ils se soulèvent au survol et s'enfoncent au clic. Une lumière suit la souris, une onde part du point touché. Le bouton citron laisse échapper quatre grains au survol. Effets inspirés de [Evil Buttons](https://evilbuttons.com) (Apache 2.0), refaits en CSS sans dépendance. Ses boutons qui fuient ou culpabilisent sont exclus. |
| **Tous les boutons** | 44 px de haut minimum. Verbe précis : « Appliquer et analyser », jamais « OK ». Pendant l'action : désactivé, avec texte d'avancement. |
| **Champ** | Étiquette toujours visible au-dessus. Erreur dessous, avec la solution. |
| **Scène des lignes** | Un grain est une ligne, 1 400 au plus ; au-delà, un échantillon régulier et sa taille sont écrits. Le citron marque ce que vise la décision, blanc si sa confiance n'est pas élevée. Chaque colonne garde son nom et son nombre en texte. |
| **Zone d'import** | Grande zone en pointillés, utilisable au clavier. Au survol d'un fichier : fond `brume`, bordure `action`. |
| **Confiance** | Trois points, remplis selon le niveau, suivis du mot : élevée, moyenne, faible. |
| **Correction** | Titre avec le nombre touché, raison, avant barré, après en gras, « Refuser » et « Accepter » de même poids visuel. |
| **Score de qualité** | Grand nombre et quatre barres. Pas de cadran. |
| **Tableau de données** | Police Mono, cases aérées, en-tête et première colonne fixes. « Agrandir le tableau » l'ouvre à la taille de l'écran. Une valeur manquante s'affiche « vide », en gris. |
| **Fenêtre de dialogue** | Titre en question, conséquence, deux boutons. Départ sur « Annuler ». |
| **Assistant** | Bulle « .?. » dans le coin en bas à droite, nommée « Aide » pour les lecteurs d'écran, absente de la connexion ; il passe au-dessus d'une barre fixe. Le panneau sort du bouton. Questions du visiteur sur fond `brume` à droite, réponses derrière un filet `action`, puis leurs sources à déplier. « Utile » et « Pas utile » suivent la réponse, puis deux questions proches. Trois grains passent la maille pendant l'attente seulement. Les passages trouvés se posent un par un ; ceux qui ne servent pas tombent. |
| **Micro** | À côté du champ d'une question. En citron, avec un anneau qui bat, seulement pendant l'écoute ; une phrase dit alors où va la voix. |
| **Message temporaire** | Pour les réussites simples. |
| **Message d'erreur** | Il flotte juste sous le menu, visible depuis n'importe quel endroit de la page. Il s'efface au bout de 5 secondes, avec une barre qui se vide. Le survol ou le clavier l'arrête. Une page qui n'a pas pu se charger garde le sien, avec « Réessayer ». |
| **Barre de téléchargement** | Elle se remplit dans la ligne du fichier, avec le poids reçu. Taille inconnue : la barre va et vient, sans faux pourcentage. |
| **Annonce** | Bandeau sous le menu, une phrase, un lien facultatif et « Fermer ». |
| **Mot expliqué** | Souligné de points, sans icône. Deux phrases dans une bulle, au survol, au clavier ou au toucher. Échap la ferme. |
| **Frise** | Sept étapes sur une ligne, collée sous le menu. Étape faite, en cours et à venir se distinguent par la forme, pas seulement par la couleur. |
| **Présenter** | Bouton citron, sous le résumé et à côté des onglets : c'est la meilleure entrée pour comprendre ses données. |

**Icônes** : Lucide, trait de 1,75 px, taille 20 px, avec un texte. Seuls le bouton de thème et ceux dont le dessin suffit (supprimer, tourner) s'affichent sans ; leur nom reste lu par les lecteurs d'écran. Pas d'émoji.

## 7. Graphiques

| Question | Forme |
|---|---|
| Évolution dans le temps | Courbe |
| Comparaison entre catégories | Barres horizontales triées |
| Évolution de chaque catégorie | Une petite courbe par catégorie, depuis zéro, chacune à son échelle |
| Nombre de lignes et valeur moyenne par catégorie | Nuage : un point par catégorie, nommé là où il y a la place |
| Répartition d'une valeur | Histogramme |
| Lien entre deux mesures | Nuage de points : un grain par ligne réelle, 400 au plus |
| Lien entre trois mesures | Volume 3D, facultatif : il part du nuage à plat et y revient |
| Liens entre toutes les mesures | Matrice, à partir de 4 mesures |
| Chiffre unique | Indicateur, sans graphique |
| Deux catégories croisées | Carte de chaleur, ou surfaces si aucun total n'est négatif |
| Étapes d'un traitement | Flux : largeur proportionnelle au nombre de lignes |
| Emplacement des problèmes d'un fichier | Carte : colonnes du fichier, lignes regroupées par tranches |

- Le titre dit ce qui est mesuré ; l'unité est dessous.
- Les barres partent toujours de zéro. Jamais deux échelles verticales.
- Pas de camembert, de radar ni de jauge circulaire.
- **3D** : interdite pour montrer des chiffres, sauf dans deux scènes validées, l'accueil et l'exploration à trois mesures. Elles ne remplacent jamais la preuve à plat, et une version légère existe toujours. De face, de dessus et de côté, le volume perd sa perspective : les distances y sont exactes.
- Un graphique qui change de forme déplace ses éléments : une case devient une barre, elle n'est pas remplacée.
- Au survol et au clavier : valeur exacte. Bouton « Voir en tableau » sur chaque graphique.
- Quadrillage discret. Seules les valeurs utiles sont écrites.
- **Motifs** : les hachures montrent une place vide (piste d'une barre) ou une référence (l'ancienne valeur, dans une comparaison). Un seul traitement par série.
- **Lecture** : un viseur glisse d'une valeur à l'autre, la date suit sur l'axe, le morceau lu reste vif et le reste pâlit.

### Interactions

- **Graphiques liés** : une sélection dans l'un filtre tous les autres.
- **Contexte conservé** : dans le graphique utilisé pour filtrer, les valeurs non choisies pâlissent mais restent visibles et cliquables.
- **Rien n'est caché** : chaque filtre actif a son étiquette, retirable d'un clic.
- **Sans risque** : « Annuler le dernier filtre » et « Tout effacer ».
- **Clavier et tactile** : tout geste à la souris a un équivalent.
- **Réponse** : le graphique réagit en moins de 100 ms.

## 8. Écrans

| Écran | Élément dominant | Points clés |
|---|---|---|
| **Accueil** | Grains et tamis sur aplat indigo | « Voir la démo » en citron ; un fil de quatre étapes cliquables sur ordinateur |
| **Démo** | Le résultat lui-même | Bandeau « Données fictives » permanent |
| **Documentation** | Exemple de code copiable | Sommaire à gauche, en haut sur mobile |
| **Connexion** | Formulaire | Panneau de verre dépoli sur l'aplat indigo, cadenas en grains dans l'espace libre à gauche. Tout tient dans l'écran : ni défilement, ni pied de page, ni bouton flottant |
| **Contact** | Formulaire | Ce qui se passe après l'envoi est écrit à côté |
| **Analyses** | Les lignes de la dernière analyse, versées sur un trait de lumière puis rangées | Sa décision à gauche, sa liste dessous : état, étapes faites ou qualité avant et après. Sans analyse terminée, la scène montre la démo, annoncée comme exemple. Un fichier se lâche n'importe où sur la page |
| **Nouvelle analyse** | Zone d'import | Options ensuite ; sur ordinateur, les étapes à venir selon le mode choisi |
| **Vérification** | Tableau des données | Type modifiable dans l'en-tête de colonne |
| **Corrections** | Score, puis liste | Barre d'action fixe en bas, avec le nombre restant. Les réponses reprises d'un fichier semblable sont annoncées par un bandeau `brume` et une mention sous chacune |
| **Décisions** | Carte citron avec la preuve intégrée | Les autres en dessous, plus discrètes, avec un aperçu réel de leur graphique sur ordinateur |
| **Tableau de bord** | Indicateurs, puis courbe | Graphiques liés et cliquables, filtres actifs toujours visibles |
| **Et si ?** | Le total après changement | Curseurs à gauche, barres avant et après à droite ; citron si le total monte, rouge s'il baisse. Sur téléphone, le total reste en vue |
| **Présentation** | Une phrase et son graphique | Plein écran indigo dans les deux thèmes ; les mêmes 400 grains passent d'un graphique au suivant ; axes nommés et graduations rondes ; hauteur des colonnes proportionnelle aux valeurs |
| **Qualité** | Score avant et après | Carte du nettoyage traversée par la maille, trois tas de lignes à ouvrir, journal en tableau |
| **Décisions suivies** | Ce que la personne a décidé, dans ses mots | Le groupe suivi en indigo, le reste du fichier en gris. Vert ou rouge seulement si le groupe a bougé plus que le reste ; sinon, `brume` |
| **Exports** | Une ligne par fichier | Contenu, format et taille de chaque fichier |
| **Clés API** | Tableau | Clé nouvelle dans une fenêtre, bouton « Copier » |
| **404** | Un grain resté sur le tamis | Lien de retour |

**Présentation PowerPoint** : couverture indigo avec les neuf grains, pages blanches, un filet citron devant l'action conseillée, la valeur visée en indigo et les autres en lavande. Police Calibri : celles du site manquent sur la plupart des ordinateurs. **Images** : toujours en clair, 1600 × 900, avec les polices du site.

Si aucune décision n'a une confiance élevée, la zone principale devient `brume` au lieu de citron. **Le citron n'est pas donné à une conclusion fragile.**

## 9. Mouvement

Le mouvement raconte le produit : **les données tombent, passent la maille et se rangent.** Le départ est rapide et l'arrivée douce, sans rebond : `cubic-bezier(.2, .8, .2, 1)`.

| Moment | Mouvement | Durée |
|---|---|---|
| Accueil | Les grains tombent sur la maille, puis la scène suit la lecture : passage, tours par produit, puis par mois | 2,8 s, une fois ; ensuite 2 s environ par étape, sans rebond |
| Volume à trois mesures | Le nuage à plat prend de la profondeur, tourne vers la vue choisie, puis revient à plat | 1,7 s |
| Ouverture d'une preuve | La carte de décision s'agrandit, ses barres rejoignent celles des autres produits | 620 ms |
| Lancement d'une analyse | Le bouton s'étire et devient la barre de progression, puis le bouton du résultat | 500 ms |
| Changement d'écran | L'aplat du haut se transforme, le texte se fond ; le menu reste fixe, l'onglet actif glisse | 280 à 600 ms |
| Sculpture | Les mêmes grains quittent une forme et composent la suivante : d'une page à l'autre, d'une étape à l'autre, d'une section à l'autre | 1,5 s |
| D'une section à la suivante | Le bloc arrive arrondi puis s'ouvre jusqu'aux bords, ou monte à sa place | Suit le défilement |
| Arrivée des décisions | La carte principale d'abord, puis les autres ; les barres poussent depuis zéro | 500 à 600 ms |
| Filtre du tableau de bord | La courbe se transforme, les nombres défilent, les barres se reclassent | 480 à 500 ms |
| Changement de forme d'un graphique | Chaque case ou grain glisse de son ancienne place à la nouvelle | 620 à 760 ms |
| Barres, évolution, nuage | Chaque barre est un trait : il s'étire en courbe, puis se ramasse en point ; son nom le suit | 560 ms |
| Première apparition d'un graphique | La courbe se trace, les barres poussent l'une après l'autre, les grains se posent | 1,1 s au plus, une fois |
| Lecture d'une courbe | Le viseur, la valeur et la date glissent jusqu'au point suivant | 160 à 200 ms |
| Carte du nettoyage | La maille traverse les données et retire les problèmes | 1,9 s, ou au curseur |
| Après la connexion | L'aplat indigo s'étend et devient le haut de la page des analyses | 600 ms |
| Arrivée sur les analyses | Les lignes tombent, traversent la maille et se rangent ; celles que Tamis a retirées restent dessus | 2,6 s, une fois, sans rien bloquer |
| Changement de rangement | Chaque ligne quitte sa colonne et rejoint la nouvelle | 1,2 s |
| Nouvelle analyse | Le bouton s'agrandit et devient la zone d'import | 500 ms |
| Toile de fond des analyses | Elle se creuse sous le pointeur ou sous un fichier, puis revient au repos | Le temps du geste |
| Ouverture d'une analyse de la liste | Le nom du fichier se déplace jusqu'au titre de la page | 420 ms |
| Correction acceptée ou refusée | La valeur retenue avance ou s'efface, la progression s'allonge | 300 ms |
| Attente | Le tamis en réduction, avec le nom réel de l'étape en cours | Durée du traitement |
| Boutons | Soulèvement, enfoncement, onde au point touché | 150 à 500 ms |
| Copier | L'icône devient une coche, une lumière passe sur le texte copié | 600 ms environ |
| Réponse aux cookies | Accepter : le cookie est croqué. Refuser : il roule. Même durée pour les deux | Moins d'une seconde |
| Demande envoyée | L'avion décolle quand l'envoi part vraiment | Moins d'une seconde |

**Règles** :
- Une animation ne retarde jamais une action : un nouveau clic l'interrompt et repart de l'état affiché.
- Une courbe se transforme depuis ses valeurs précédentes ; elle ne repart pas de zéro à chaque filtre.
- Un graphique hors de l'écran se met à jour sans s'animer.
- Pas de mouvement permanent, de défilement détourné ni de texte qui apparaît lettre par lettre.
- Une scène liée à la lecture suit le défilement normal de la page, dans les deux sens. Elle ne le bloque ni ne l'accélère, et ne dessine rien quand elle est immobile.
- L'attente suit la vraie progression. On n'ajoute jamais de délai pour montrer l'animation.
- Si l'appareil demande moins d'animations, le résultat s'affiche immédiatement.
- Objectif : 60 images par seconde sur le PC du projet, 30 au minimum sur un téléphone modeste.

## 10. Ton des textes

On vouvoie, avec des phrases courtes et sans jargon. On dit ce qui se passe et quoi faire.

| À éviter | À écrire |
|---|---|
| « Erreur 413 : payload too large » | « Ce fichier dépasse 10 Mo. Réduisez-le ou traitez-le en local. » |
| « Oups ! Une erreur est survenue » | « La lecture du fichier a échoué. Vérifiez qu'il s'ouvre dans Excel. » |
| « Notre IA a découvert que… » | « Le savon parfumé est vendu à perte. » |
| « Imputation par la médiane » | « Remplir les vides par la valeur médiane » |

## 11. Accessibilité

Objectif : WCAG 2.2, niveau AA.

- Contour visible de 3 px sur tout élément sélectionné au clavier. Il ne s'affiche pas après un clic à la souris.
- Aucune information donnée par la couleur seule.
- Zones cliquables de 44 px.
- Changements d'état annoncés aux lecteurs d'écran.
- Texte agrandi à 200 % sans perte de contenu.
- Une barre qui reste à l'écran ne cache jamais l'élément choisi au clavier.
- Vérification au clavier et avec un outil automatique avant chaque version.

## 12. Choix validés le 24 décembre 2026

1. Thèmes clair et sombre dès la V1.
2. Vouvoiement dans l'interface.
3. Tableau de bord très interactif, site animé et fluide.

## 13. Choix validés le 25 décembre 2026

1. Direction « un grain, une ligne », avec l'indigo et le citron conservés.
2. Mona Sans pour les titres et les grands chiffres.
3. Deux scènes 3D, malgré la règle de la version 1.
4. Three.js, D3 par morceaux et Lucide ; ni GSAP, ni ECharts, ni Lenis, ni Lottie.
5. Écrans privés construits directement dans le nouveau style.

6. Une sculpture 3D en haut de chaque page, une seule scène partagée ; dessin à plat si la 3D manque, si l'économie de données est active, sans mouvement si l'appareil le demande.
7. Menu fixe, bouton de retour en haut, mots importants surlignés, boutons distincts du texte.
8. Mesure des visites seulement après accord.

9. Effets de graphiques inspirés de Bklit UI (licence MIT) : révélation, barres décalées, fond en points, hachures et viseur. Recréés en Vue, car la bibliothèque est faite pour React ; aucune dépendance ajoutée.

Motion était aussi validé. Le prototype l'a écarté : 62 Ko pour deux glissements, réalisables avec les animations du navigateur.

## 14. Demandes du 26 décembre 2026

1. **Fond de page** : la maille du tamis et deux lueurs très légères, sur toutes les pages. Le milieu reste calme pour que le texte se lise.
2. **Verre dépoli** : réservé au formulaire de connexion. Ailleurs, les surfaces restent pleines.
3. **Pied de page** : aplat indigo, inscription aux nouvelles, trois groupes de liens.
4. **Connexion** : adresse et mot de passe sur le même écran. L'inscription se fait en étapes, dans le même cadre : e-mail, code, puis mot de passe et règles. Le code s'écrit en grands chiffres espacés, et le clavier du téléphone passe en chiffres.
5. **Analyses restantes** : un rond par analyse, plein quand elle est faite, et une barre au-delà de vingt, avec le nombre écrit à côté.
6. **Ne pas répéter** : la présentation dit chaque chose une fois. La confiance n'y apparaît que si elle est moyenne ou faible.
7. **Tableau de bord du propriétaire** : une barre latérale indigo, puis une grille de cartes, d'après un modèle choisi par le propriétaire. Ce qui attend une réponse passe avant tout le reste. Une seule carte est pleine, celle de la courbe : indigo, la période en citron, celle d'avant en pointillés. L'anneau des origines va du plus foncé au plus clair selon leur poids. Sur sept barres, seule la plus haute est en pleine couleur. Chaque carte porte un vrai chiffre ou une vraie action. La barre du haut reste en vue : salutation selon l'heure, recherche, ce qui attend, thème. Sur téléphone, seule la recherche reste.
8. **Revenir vite** : sur un appareil connu, l'adresse est déjà écrite et le curseur attend dans le mot de passe. Le bouton Google garde son fond blanc et son logo officiel.
9. **Enseigner sans gêner** : une explication ne s'ouvre jamais seule et ne cache jamais ce qu'elle explique. Seule exception, la visite guidée, une fois, à la première connexion : la page s'assombrit sauf l'élément montré, et « Passer » la ferme pour de bon.

## 15. Choix du 27 décembre 2026

1. **Une phrase avant le graphique** : dans « Comprendre », la réponse s'écrit en grand titre. Le graphique la montre, il ne la remplace pas.
2. **Un geste, un sens** : cliquer sur un chiffre ouvre ses lignes. Passer dessus le lit. Au clavier, les flèches et Entrée font la même chose.
3. **Couleur ou taille** : un total se lit par la taille, une moyenne par la force d'une seule couleur. L'orange est réservé à ce qui retire ou à ce qui est négatif.
4. **Échelle qui ne part pas de zéro** : seulement dans la cascade, quand les marches seraient invisibles. Les barres coupées s'effacent à gauche, et une phrase le dit.
5. **Ne rien cacher en silence** : le niveau simple annonce toujours ce qu'il range.
6. **Le probable ne ressemble pas au mesuré** : trait plein pour le passé, pointillé orange et bande claire pour la suite. La fourchette s'écrit à côté de chaque valeur.
7. **Un objectif se lit sans couleur** : « Atteint » ou « Pas atteint » en toutes lettres, un signe différent, une barre avec son repère.
8. **Conseiller sans décider** : pour réunir des fichiers, la meilleure façon est cochée et marquée « Conseillé ». Rien ne part sans un clic.
9. **Prévenir la personne** : le propriétaire lit le message avant de l'envoyer. Chez elle, la cloche porte un nombre en citron, et l'avis neuf un contour, jamais la couleur seule.
10. **Une langue, un endroit** : « EN » et « FR » tiennent toujours la même place, à côté du thème. L'autre langue s'écrit dans sa propre langue : « Read in English ».
11. **La vidéo attend** : une image et un bouton ; rien ne se charge avant le clic. Elle n'a pas de son, ses sous-titres et son texte sont toujours là.
12. **Dire l'état sans couleur seule** : un signe et un mot (« En service », « En panne »). Un jour raté est aussi plus petit que les autres.
13. **Moins lourd, pas moins bien** : en économie de données, les dessins et les polices disparaissent ; aucune fonction ne manque.
