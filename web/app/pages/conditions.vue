<script setup lang="ts">
useSeoMeta({ title: 'Conditions d\'utilisation', description: 'Ce que Tamis propose aujourd\'hui, ses limites et les règles d\'utilisation de l\'API.' })
</script>

<template>
  <PageTexte titre="Conditions d'utilisation" maj="25 décembre 2026" forme="balance">
    <h2>Ce que propose le site</h2>
    <p>Une démo sur des données fictives, un essai technique du serveur, et une API pour les personnes à qui l'auteur a donné une clé. <mark>L'accès est gratuit.</mark> Rien n'est vendu ici : il n'y a donc ni paiement ni remboursement.</p>
    <h2>Limites</h2>
    <p>Tamis est un projet personnel. Le site peut changer, ralentir ou s'arrêter sans préavis. Les résultats de la démo servent d'exemple : ils ne constituent pas un conseil pour votre activité.</p>
    <p><mark>Une analyse automatique peut se tromper.</mark> Relisez toujours les corrections, les preuves et le niveau de confiance avant de décider.</p>
    <h2>Règles de l'API</h2>
    <ul>
      <li>Votre clé est personnelle. Si elle fuit, demandez sa révocation.</li>
      <li>N'envoyez que des fichiers que vous avez le droit d'utiliser.</li>
      <li>Le nombre d'analyses est limité à <mark>20 par jour</mark>, sauf accord. Une clé utilisée pour nuire au service est révoquée.</li>
    </ul>
    <h2>Règles de l'essai en direct</h2>
    <p>Le nombre d'essais par heure est limité pour que le serveur reste disponible. Ne cherchez pas à contourner cette limite ni à perturber le service.</p>
    <h2>Code source</h2>
    <p>Vous pouvez réutiliser le code selon la <a href="https://github.com/Romeo-Kouame/tamis/blob/main/LICENSE">licence MIT</a>, fournie sans garantie.</p>
    <h2>Contact</h2>
    <p>Romeo Kouame, <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a></p>
  </PageTexte>
</template>
