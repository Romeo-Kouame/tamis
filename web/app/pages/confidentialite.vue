<script setup lang="ts">
useSeoMeta({ title: 'Politique de confidentialité', description: 'Quelles données le site Tamis utilise, pourquoi, et comment demander leur suppression.' })
</script>

<template>
  <PageTexte titre="Politique de confidentialité" maj="28 décembre 2026" forme="bouclier">
    <p>En bref : pas de publicité, pas de revente, et <mark>aucune mesure de votre navigation sans votre accord</mark>. La démo se visite sans compte. Pour analyser vos fichiers, un compte ne demande qu'une adresse e-mail.</p>
    <h2>Quand vous visitez le site</h2>
    <p>Notre hébergeur, Vercel, reçoit comme tout serveur web votre adresse IP, la page demandée et le type de navigateur. Ces journaux servent à faire fonctionner et à protéger le site. Nous ne les croisons avec rien.</p>
    <p>L'accueil affiche un nombre de visites. Pour ne pas compter deux fois la même personne le même jour, notre serveur garde une empreinte de l'adresse IP, qui change chaque jour et est effacée dans la nuit qui suit. <mark>Seul le total reste</mark>. Rien n'est écrit sur votre appareil. Les visites de l'auteur du site ne sont pas comptées.</p>
    <p>Le site compte aussi d'où viennent les visites, par grandes familles : WhatsApp, LinkedIn, moteur de recherche… Nous gardons <mark>un total par jour et par famille</mark>, jamais l'adresse de la page précédente, et rien ne le relie à vous. Si vous avez refusé les cookies, cette origine n'est pas envoyée.</p>
    <h2 id="erreurs">Quand une page plante</h2>
    <p>Votre navigateur signale l'erreur à notre serveur : le message technique, la partie de la page, le nom du navigateur et celui du système. Les textes cités et les longs nombres y sont masqués. <mark>Ni votre adresse IP ni votre compte n'y sont attachés</mark> ; l'adresse sert seulement, sur le moment, à limiter le nombre de signalements. L'erreur est effacée une fois corrigée, au plus tard 30 jours après sa dernière apparition.</p>
    <h2>Quand vous utilisez la démo</h2>
    <p>Vos clics et vos filtres restent dans votre navigateur. Les filtres apparaissent dans l'adresse de la page, pour que vous puissiez la partager.</p>
    <h2>Quand vous posez une question à l'assistant</h2>
    <p>Les questions proposées ont une réponse déjà écrite : rien n'est envoyé. Une question que vous écrivez passe par notre serveur, hébergé par Railway, qui y cherche les passages utiles de sa documentation, puis par le service d'IA Groq, avec ces passages et vos trois derniers échanges. <mark>Tamis ne l'enregistre pas</mark> ; la conversation disparaît quand vous fermez la page. Votre adresse IP sert à limiter le nombre de questions par heure et n'est pas transmise à Groq. N'écrivez rien de personnel.</p>
    <ul>
      <li>Le serveur compte les réponses par jour, et les votes « Utile » ou « Pas utile » par passage de la documentation. Ces totaux ne disent ni qui, ni quelle question. Ils sont effacés au bout de 90 jours.</li>
      <li>Quand la réponse manque ou n'aide pas, un bouton propose de transmettre votre question à l'auteur. <mark>Rien ne part sans ce bouton</mark>, et seule la question part : ni nom, ni adresse IP. Les e-mails, les liens et les longs numéros y sont masqués. Elle est effacée une fois traitée, au plus tard au bout de 60 jours, et n'est pas copiée dans les sauvegardes.</li>
      <li>Si vous dictez au lieu d'écrire, le micro s'ouvre seulement après votre clic et votre accord. Tamis reçoit le texte, <mark>jamais le son</mark>. C'est votre navigateur qui transforme la voix en texte. Selon le modèle, il l'envoie pour cela à son éditeur, par exemple Google pour Chrome ou Apple pour Safari.</li>
    </ul>
    <h2>Quand vous posez une question sur un résultat</h2>
    <p>Dans la démo comme dans une vraie analyse, votre question va à notre serveur, qui calcule la réponse et ne l'enregistre pas. S'il ne comprend pas vos mots, il demande à l'IA Groq quelle colonne regarder. Groq reçoit alors votre question et le nom des colonnes ; <mark>les catégories du fichier que Tamis reconnaît sont masquées, et aucun chiffre ne part</mark>. Une analyse envoyée sans IA n'utilise jamais Groq.</p>
    <h2>Quand vous partagez un résultat</h2>
    <p>La personne qui crée un lien choisit sa durée, sept jours au plus, et peut le couper à tout moment. Quiconque possède le lien voit les décisions, le tableau de bord, la qualité et le nom du fichier. Les colonnes personnelles repérées par Tamis n'y figurent pas, et les lignes du fichier ne s'y ouvrent pas. Rien n'est téléchargeable.</p>
    <p id="commentaires">Si cette personne l'a permis, vous pouvez laisser un commentaire. Le nom que vous donnez et votre texte sont alors <mark>lus par quiconque a le lien</mark>. Ils sont effacés avec l'analyse, au plus tard au bout de 7 jours, et ne sont pas copiés dans les sauvegardes. Pour en faire retirer un, demandez à la personne qui partage. L'image à partager, elle, est dessinée dans votre navigateur : elle ne passe pas par notre serveur.</p>
    <h2 id="compte">Quand vous ouvrez un compte</h2>
    <p>Le compte garde votre adresse e-mail, la date d'ouverture, celle de votre dernière connexion et votre nombre d'analyses par jour. <mark>Ni nom, ni numéro de téléphone.</mark> L'adresse sert à vous reconnaître, à vous envoyer vos codes et vos avis, rien d'autre.</p>
    <ul>
      <li>De votre mot de passe, le serveur ne garde qu'une empreinte : <mark>personne ne peut le relire</mark>, pas même l'auteur. Oublié, il se remplace avec un code reçu par e-mail.</li>
      <li>Si l'auteur change votre nombre d'analyses par jour, vous recevez un avis dans votre espace et par e-mail. Un réglage de « Mon compte » et un lien dans chaque message arrêtent ces e-mails. Un avis s'efface au bout de 90 jours.</li>
      <li>Vous pouvez demander un e-mail quand une analyse est prête, et avant son effacement. <mark>Il ne part qu'avec votre accord</mark>, et ne contient ni le nom du fichier ni un résultat. Le même réglage et le même lien l'arrêtent.</li>
      <li>Codes, avis et nouvelles partent de la boîte Gmail de Tamis, un code seulement quand quelqu'un le demande. Google reçoit donc votre adresse et ce message, et la boîte peut en garder une copie. Notre serveur ne garde du code qu'une empreinte, effacée au bout de deux jours au plus.</li>
      <li>Vos fichiers et leurs résultats suivent les mêmes règles qu'avec une clé, décrites plus bas : <mark>7 jours</mark>, et vous seul les voyez dans Tamis.</li>
      <li>L'auteur voit la liste des comptes et leur nombre d'analyses, qu'il peut changer, pas leurs fichiers. Il peut bloquer un compte qui nuit au service.</li>
      <li>Le bouton « Supprimer mon compte » efface aussitôt l'adresse, les analyses et les fichiers. Un compte inutilisé pendant un an est supprimé. Une trace de l'adresse, de l'empreinte du mot de passe et des analyses peut rester 14 jours dans les sauvegardes chiffrées.</li>
      <li>Il faut avoir 16 ans, ou l'accord de ses parents.</li>
    </ul>
    <p>Vous avez reçu un code sans l'avoir demandé ? Quelqu'un a saisi votre adresse, peut-être par erreur. Ignorez le message : sans le code, aucun compte n'est ouvert.</p>
    <h2 id="entrer">Quand vous entrez avec Google ou une clé d'accès</h2>
    <ul>
      <li>Si vous choisissez « Continuer avec Google », Google nous confirme votre adresse et sait que vous utilisez Tamis. <mark>Nous ne demandons que l'adresse</mark> : ni votre nom, ni votre photo, ni vos contacts ne nous servent, et rien d'autre n'est gardé. Vous pouvez retirer cet accès dans les réglages de votre compte Google.</li>
      <li>Si vous créez une clé d'accès, votre empreinte ou votre visage <mark>ne quittent jamais votre appareil</mark>. Le serveur garde une clé publique, qui ne permet pas de les retrouver, le nom du navigateur et la date du dernier usage. La clé s'efface depuis « Mon compte ».</li>
    </ul>
    <h2 id="feuille-google">Quand vous donnez un lien Google Sheets</h2>
    <p>Notre serveur lit la feuille chez Google, qui voit l'adresse de notre serveur et non la vôtre. <mark>Le lien n'est pas gardé</mark>, sauf si vous planifiez une analyse. La feuille devient un fichier comme un autre : elle est effacée au bout de 7 jours. Le regard sur votre fichier avant l'envoi, lui, se fait dans votre navigateur.</p>
    <h2 id="planifier">Quand vous planifiez une analyse</h2>
    <p>Le serveur garde le lien de la feuille, <mark>chiffré</mark>, avec le nom, le jour et la question que vous avez choisis. Il s'en sert une fois par semaine pour relire la feuille. « Supprimer » efface tout cela aussitôt. Après deux mois sans visite, les relectures s'arrêtent d'elles-mêmes. Une trace, toujours chiffrée, peut rester 14 jours dans les sauvegardes.</p>
    <h2 id="base">Quand vous lisez une base PostgreSQL</h2>
    <p>Notre serveur se connecte à votre base avec les identifiants que vous donnez, sur une connexion chiffrée. <mark>Ces identifiants ne sont jamais enregistrés</mark> : ils servent à cette lecture, puis sont oubliés. Tamis ne fait que lire, et seulement la table et les colonnes choisies. La table devient un fichier comme un autre, effacé au bout de 7 jours.</p>
    <h2 id="demande-cle">Quand vous demandez une clé</h2>
    <p>Le formulaire enregistre votre nom, votre e-mail, votre message et la date, <mark>avec votre accord</mark>, pour vous répondre. Seul l'auteur y a accès. La demande est effacée une fois traitée, au plus tard au bout de 60 jours, et n'est pas copiée dans les sauvegardes. La clé créée garde le nom que vous avez donné.</p>
    <h2 id="contact">Quand vous écrivez à l'auteur</h2>
    <p>La page Contact enregistre votre nom, votre e-mail, votre message et la date, <mark>avec votre accord</mark>, pour vous répondre. Seul l'auteur y a accès. Le message est effacé une fois traité, au plus tard au bout de 60 jours, et n'est pas copié dans les sauvegardes. La réponse, elle, part de la messagerie de l'auteur.</p>
    <h2 id="nouvelles">Quand vous suivez les nouvelles</h2>
    <p>L'inscription garde votre e-mail et la date, rien d'autre, jusqu'à votre <NuxtLink to="/desinscription">désinscription</NuxtLink>, qui les efface aussitôt. Chaque envoi contient ce lien. L'envoi part de la boîte Gmail de Tamis, un message par personne, sans montrer votre adresse aux autres inscrits et <mark>sans mesurer si vous ouvrez le message</mark>. Si vous recevez ces nouvelles sans les avoir demandées, quelqu'un a donné votre adresse à votre place : la désinscription suffit.</p>
    <h2>Quand vous lancez l'essai en direct</h2>
    <p>Votre navigateur crée des ventes fictives et les envoie à un serveur hébergé par Railway. Ce serveur reçoit aussi votre adresse IP. Aucune donnée personnelle n'est demandée, et seul le fichier fictif prévu est accepté.</p>
    <h2>Quand vous envoyez un fichier</h2>
    <p>Le fichier est envoyé au serveur d'analyse, hébergé par Railway. Le serveur garde aussi votre question, le nom et la taille du fichier, l'état de l'analyse et votre consommation du jour, dans une base de données hébergée par Neon.</p>
    <ul>
      <li>Le fichier et ses résultats ne sont plus accessibles <mark>7 jours</mark> après l'envoi. Vous pouvez tout effacer avant, avec une seule demande.</li>
      <li>La base de données est copiée chaque nuit, sans vos fichiers. Cette copie est chiffrée et effacée au bout de 14 jours : une trace de votre analyse peut donc y rester jusque-là.</li>
      <li>Si vous cochez « Retenir ces choix », le serveur garde le nom du fichier, celui des colonnes, vos formules et vos réponses, <mark>jamais les valeurs du fichier</mark>. Le bouton « Oublier ces choix » les efface. Sinon, ils disparaissent au bout d'un an sans servir. Une trace peut rester 14 jours dans les sauvegardes.</li>
      <li>Chaque compte, comme chaque clé, <mark>ne voit que ses propres analyses</mark>.</li>
      <li>L'auteur de Tamis administre le serveur. Il a techniquement accès aux fichiers, mais ne les consulte pas.</li>
      <li>Si vous laissez cochées les explications par IA, le service Groq reçoit votre question, le nom des colonnes non sensibles et la nature des constats. Il ne reçoit <mark>ni vos lignes ni aucun chiffre</mark> du fichier.</li>
    </ul>
    <p><mark>N'envoyez pas de données personnelles sans en avoir le droit</mark>, et jamais de données de mineurs sans l'accord de leurs parents.</p>
    <p>Après une connexion refusée à l'espace privé, le serveur garde une empreinte de l'adresse IP, pour limiter le nombre d'essais.</p>
    <h2 id="suivi">Quand vous suivez une décision</h2>
    <p>Si vous choisissez « Suivre cette décision », le serveur garde votre note, le nom du groupe visé, par exemple un produit, son chiffre moyen et celui du reste, à chaque mesure. <mark>Aucune ligne du fichier</mark>, et rien dans les sauvegardes. « Arrêter de suivre » efface tout. Sinon, tout disparaît un an après la dernière mesure.</p>
    <h2 id="objectifs">Quand vous fixez un objectif</h2>
    <p>Le serveur garde le nom de la colonne visée, le statut suivi s'il y en a un, la durée et le chiffre à atteindre, <mark>aucune valeur du fichier</mark>. « Retirer » l'efface aussitôt. Sinon, il disparaît un an après votre dernière visite. Une trace peut rester 14 jours dans les sauvegardes.</p>
    <h2 id="cookies">Cookies et mesure des visites</h2>
    <p>À votre première visite, le site vous demande votre accord. <mark>Sans accord, cet outil n'est pas chargé.</mark> Seul le compteur de visites décrit plus haut fonctionne toujours, car il ne lit et n'écrit rien sur votre appareil. Si vous acceptez, l'outil de Vercel compte les pages publiques vues, avec le type d'appareil, le navigateur, le pays et le site d'où vous venez. Il ne dépose pas de cookie et ne vous suit pas sur d'autres sites. Les pages privées, les filtres et vos fichiers ne sont jamais mesurés. Le lien « Cookies », en bas de chaque page, permet de changer d'avis à tout moment.</p>
    <h2>Ce qui est gardé sur votre appareil</h2>
    <ul>
      <li>Votre réponse sur les cookies, pendant six mois, dans le stockage du navigateur. Elle ne nous est jamais envoyée.</li>
      <li>Votre choix de thème clair ou sombre, dans le stockage du navigateur, seulement si vous utilisez le bouton. Il ne nous est jamais envoyé.</li>
      <li>Le numéro de la dernière annonce que vous avez fermée, dans le stockage du navigateur, pour ne pas vous la remontrer. Il ne nous est jamais envoyé.</li>
      <li>Un cookie nommé <code>tamis_session</code>, seulement si vous vous connectez à l'espace privé. Il dure 90 jours, prolongés à chaque visite, un an au plus. Si vous ne restez pas connecté, il disparaît avec la fermeture du navigateur. La déconnexion l'efface.</li>
      <li>Votre adresse e-mail et votre façon d'entrer, dans le stockage du navigateur, seulement si vous restez connecté sur cet appareil. Elles servent au bouton « Continuer » et restent après la déconnexion ; « Utiliser une autre adresse » les efface. Le navigateur note aussi qu'une session est ouverte, et si vous avez refusé la clé d'accès.</li>
      <li>Un cookie nommé <code>tamis_proprietaire</code>, seulement sur les appareils de l'auteur du site, pour ne pas compter ses visites. Vous ne le recevez jamais.</li>
      <li>Un cookie nommé <code>tamis-google</code>, seulement si vous passez par Google. Il est chiffré et expire au bout de 10 minutes.</li>
      <li>Un cookie nommé <code>tamis-essai</code>, seulement si vous lancez l'essai. Il sert à autoriser l'envoi et expire au bout de 15 minutes.</li>
      <li>Le fait que vous avez vu la visite guidée, dans le stockage du navigateur, pour ne pas la rouvrir. Il ne nous est jamais envoyé.</li>
      <li>Votre choix d'économie de données, dans le stockage du navigateur, seulement si vous utilisez l'interrupteur. Il ne nous est jamais envoyé.</li>
      <li>Une page qui dit « Pas de connexion », gardée pour les moments sans réseau, et rien d'autre. Installer l'application n'ajoute aucune collecte.</li>
      <li>Votre niveau de lecture, simple ou détaillé, dans le stockage du navigateur, seulement si vous utilisez le bouton. Il ne nous est jamais envoyé.</li>
    </ul>
    <p>Ces éléments sont nécessaires à une fonction que vous demandez : ils ne dépendent pas de votre réponse. Il n'y a ni publicité, ni revente de données.</p>
    <h2>Pays de traitement</h2>
    <p>Vercel, Railway, Neon, Groq et Google sont des entreprises américaines : des données techniques comme l'adresse IP peuvent être traitées aux États-Unis. Leurs politiques : <a href="https://vercel.com/legal/privacy-policy">Vercel</a>, <a href="https://railway.com/legal/privacy">Railway</a>, <a href="https://neon.com/privacy-policy">Neon</a>, <a href="https://groq.com/privacy-policy">Groq</a>, <a href="https://policies.google.com/privacy">Google</a>.</p>
    <h2>Vos droits</h2>
    <p>Pour consulter, corriger ou faire supprimer des données vous concernant, écrivez à Romeo Kouame, responsable du traitement : <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a>. Votre message ne servira qu'à vous répondre. Vous pouvez aussi vous adresser à l'autorité de protection des données de votre pays.</p>
  </PageTexte>
</template>
