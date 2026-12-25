<script setup lang="ts">
useSeoMeta({ title: 'Politique de confidentialité', description: 'Quelles données le site Tamis utilise, pourquoi, et comment demander leur suppression.' })
</script>

<template>
  <PageTexte titre="Politique de confidentialité" maj="25 décembre 2026">
    <p>En bref : pas d'inscription, pas de publicité, pas de mesure d'audience. L'envoi de vrais fichiers est réservé à l'auteur et aux personnes à qui il a donné une clé.</p>
    <h2>Quand vous visitez le site</h2>
    <p>Notre hébergeur, Vercel, reçoit comme tout serveur web votre adresse IP, la page demandée et le type de navigateur. Ces journaux servent à faire fonctionner et à protéger le site. Nous ne les croisons avec rien.</p>
    <h2>Quand vous utilisez la démo</h2>
    <p>Tout se passe dans votre navigateur. Vos clics et vos filtres ne nous sont pas envoyés. Les filtres apparaissent dans l'adresse de la page, pour que vous puissiez la partager.</p>
    <h2>Quand vous posez une question à l'assistant</h2>
    <p>Les questions proposées ont une réponse déjà écrite : rien n'est envoyé. Une question que vous écrivez passe par notre serveur, hébergé par Railway, puis par le service d'IA Groq, avec vos trois derniers échanges. Tamis ne l'enregistre pas ; la conversation disparaît quand vous fermez la page. Votre adresse IP sert à limiter le nombre de questions par heure et n'est pas transmise à Groq. N'écrivez rien de personnel.</p>
    <h2>Quand vous lancez l'essai en direct</h2>
    <p>Votre navigateur crée des ventes fictives et les envoie à un serveur hébergé par Railway. Ce serveur reçoit aussi votre adresse IP. Aucune donnée personnelle n'est demandée, et seul le fichier fictif prévu est accepté.</p>
    <h2>Quand vous envoyez un fichier avec une clé</h2>
    <p>Le fichier est envoyé au serveur d'analyse, hébergé par Railway. Le serveur garde aussi votre question, le nom et la taille du fichier, l'état de l'analyse et votre consommation du jour, dans une base de données hébergée par Neon.</p>
    <ul>
      <li>Le fichier et ses résultats ne sont plus accessibles 7 jours après l'envoi. Vous pouvez tout effacer avant, avec une seule demande.</li>
      <li>La base de données est copiée chaque nuit, sans vos fichiers. Cette copie est chiffrée et effacée au bout de 14 jours : une trace de votre analyse peut donc y rester jusque-là.</li>
      <li>Chaque clé ne voit que ses propres analyses.</li>
      <li>L'auteur de Tamis administre le serveur. Il a techniquement accès aux fichiers, mais ne les consulte pas.</li>
      <li>Si vous laissez cochées les explications par IA, le service Groq reçoit votre question, le nom des colonnes non sensibles et la nature des constats. Il ne reçoit ni vos lignes ni aucun chiffre du fichier.</li>
    </ul>
    <p>N'envoyez pas de données personnelles sans en avoir le droit, et jamais de données de mineurs sans l'accord de leurs parents.</p>
    <p>Après une connexion refusée à l'espace privé, le serveur garde une empreinte de l'adresse IP, pour limiter le nombre d'essais.</p>
    <h2>Ce qui est gardé sur votre appareil</h2>
    <ul>
      <li>Votre choix de thème clair ou sombre, dans le stockage du navigateur, seulement si vous utilisez le bouton. Il ne nous est jamais envoyé.</li>
      <li>Un cookie nommé <code>tamis_session</code>, seulement si vous vous connectez à l'espace privé. Il dure 12 heures au plus.</li>
      <li>Un cookie nommé <code>tamis-essai</code>, seulement si vous lancez l'essai. Il sert à autoriser l'envoi et expire au bout de 15 minutes.</li>
    </ul>
    <p>Ces éléments sont nécessaires à une fonction que vous demandez. Il n'y a aucun traceur, donc aucun bandeau de consentement.</p>
    <h2>Pays de traitement</h2>
    <p>Vercel, Railway, Neon et Groq sont des entreprises américaines : des données techniques comme l'adresse IP peuvent être traitées aux États-Unis. Leurs politiques : <a href="https://vercel.com/legal/privacy-policy">Vercel</a>, <a href="https://railway.com/legal/privacy">Railway</a>, <a href="https://neon.com/privacy-policy">Neon</a>, <a href="https://groq.com/privacy-policy">Groq</a>.</p>
    <h2>Vos droits</h2>
    <p>Pour consulter, corriger ou faire supprimer des données vous concernant, écrivez à Romeo Kouame, responsable du traitement : <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a>. Votre message ne servira qu'à vous répondre. Vous pouvez aussi vous adresser à l'autorité de protection des données de votre pays.</p>
  </PageTexte>
</template>
