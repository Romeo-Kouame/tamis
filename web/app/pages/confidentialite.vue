<script setup lang="ts">
useSeoMeta({ title: 'Politique de confidentialité', description: 'Quelles données le site Tamis utilise, pourquoi, et comment demander leur suppression.' })
</script>

<template>
  <PageTexte titre="Politique de confidentialité" maj="25 décembre 2026">
    <p>En bref : pas de compte, pas de publicité, pas de mesure d'audience, et vous ne pouvez pas encore envoyer vos propres fichiers.</p>
    <h2>Quand vous visitez le site</h2>
    <p>Notre hébergeur, Vercel, reçoit comme tout serveur web votre adresse IP, la page demandée et le type de navigateur. Ces journaux servent à faire fonctionner et à protéger le site. Nous ne les croisons avec rien.</p>
    <h2>Quand vous utilisez la démo</h2>
    <p>Tout se passe dans votre navigateur. Vos clics et vos filtres ne nous sont pas envoyés. Les filtres apparaissent dans l'adresse de la page, pour que vous puissiez la partager.</p>
    <h2>Quand vous lancez l'essai en direct</h2>
    <p>Votre navigateur crée des ventes fictives et les envoie à un serveur hébergé par Railway. Ce serveur reçoit aussi votre adresse IP. Aucune donnée personnelle n'est demandée, et seul le fichier fictif prévu est accepté.</p>
    <h2>Ce qui est gardé sur votre appareil</h2>
    <ul>
      <li>Votre choix de thème clair ou sombre, dans le stockage du navigateur, seulement si vous utilisez le bouton. Il ne nous est jamais envoyé.</li>
      <li>Un cookie nommé <code>tamis-essai</code>, seulement si vous lancez l'essai. Il sert à autoriser l'envoi et expire au bout de 15 minutes.</li>
    </ul>
    <p>Ces éléments sont nécessaires à une fonction que vous demandez. Il n'y a aucun traceur, donc aucun bandeau de consentement.</p>
    <h2>Pays de traitement</h2>
    <p>Vercel et Railway sont des entreprises américaines : des données techniques comme l'adresse IP peuvent être traitées aux États-Unis. Leurs politiques : <a href="https://vercel.com/legal/privacy-policy">Vercel</a>, <a href="https://railway.com/legal/privacy">Railway</a>.</p>
    <h2>Vos droits</h2>
    <p>Pour consulter, corriger ou faire supprimer des données vous concernant, écrivez à Romeo Kouame, responsable du traitement : <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a>. Votre message ne servira qu'à vous répondre. Vous pouvez aussi vous adresser à l'autorité de protection des données de votre pays.</p>
    <p>Cette page changera avant l'ouverture de l'analyse de vrais fichiers.</p>
  </PageTexte>
</template>
