<script setup lang="ts">
useSeoMeta({ title: 'Conditions d\'utilisation', description: 'Ce que Tamis propose aujourd\'hui, ses limites, et les règles des comptes et de l\'API.' })
</script>

<template>
  <PageTexte titre="Conditions d'utilisation" maj="28 décembre 2026" forme="balance">
    <h2>Ce que propose le site</h2>
    <p>Une démo sur des données fictives, un essai technique du serveur, des comptes ouverts avec une adresse e-mail pour analyser ses propres fichiers, et une API pour les personnes à qui l'auteur a donné une clé. <mark>L'accès est gratuit.</mark> Rien n'est vendu ici : il n'y a donc ni paiement ni remboursement.</p>
    <h2>Limites</h2>
    <p>Tamis est un projet personnel. Le site peut changer, ralentir ou s'arrêter sans préavis. Les résultats de la démo servent d'exemple : ils ne constituent pas un conseil pour votre activité.</p>
    <p><mark>Une analyse automatique peut se tromper.</mark> Relisez toujours les corrections, les preuves et le niveau de confiance avant de décider.</p>
    <h2 id="compte">Règles des comptes</h2>
    <ul>
      <li>Il faut avoir <mark>16 ans, ou l'accord de ses parents</mark>.</li>
      <li>Un compte par personne, avec une adresse qui vous appartient. Ne donnez votre mot de passe, un code reçu ou le lien qui l'accompagne à personne.</li>
      <li>N'envoyez que des fichiers que vous avez le droit d'utiliser.</li>
      <li>Le nombre d'analyses est limité à <mark>5 par jour</mark>. L'auteur peut changer ce nombre pour un compte, qui en est prévenu. Une limite commune à tous les comptes, 30 par jour plus ce qu'il accorde en plus, protège le serveur : les jours chargés, une analyse peut être refusée plus tôt.</li>
      <li>Une analyse planifiée compte dans les analyses du jour. Si la limite est atteinte, elle repart la nuit suivante.</li>
      <li>Un compte utilisé pour nuire au service, ou pour contourner ces limites, peut être bloqué ou supprimé.</li>
      <li>Vous pouvez supprimer votre compte à tout moment, depuis la page « Mon compte ». Gardez une copie de vos résultats : ils sont effacés au bout de 7 jours.</li>
    </ul>
    <h2 id="commentaires">Règles des commentaires</h2>
    <p>Restez poli, et n'écrivez rien de privé sur vous ou sur d'autres. La personne qui partage un résultat peut effacer un commentaire.</p>
    <h2>Règles de l'API</h2>
    <ul>
      <li>Votre clé est personnelle. Si elle fuit, demandez sa révocation.</li>
      <li>N'envoyez que des fichiers que vous avez le droit d'utiliser.</li>
      <li>Le nombre d'analyses est limité à <mark>20 par jour</mark>, sauf accord. Une clé utilisée pour nuire au service est révoquée.</li>
    </ul>
    <h2>Règles de l'essai en direct</h2>
    <p>Le nombre d'essais par heure est limité pour que le serveur reste disponible. Ne cherchez pas à contourner cette limite ni à perturber le service.</p>
    <h2>Contact</h2>
    <p>Romeo Kouame, <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a></p>
  </PageTexte>
</template>
