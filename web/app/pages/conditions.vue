<script setup lang="ts">
useSeoMeta({ title: 'Conditions d\'utilisation', description: 'Ce que Tamis propose aujourd\'hui, ses limites et les règles de l\'essai en direct.' })
</script>

<template>
  <PageTexte titre="Conditions d'utilisation" maj="25 décembre 2026">
    <h2>Ce que propose le site</h2>
    <p>Une démo sur des données fictives et un essai technique du serveur. L'accès est gratuit et sans compte. Rien n'est vendu ici : il n'y a donc ni paiement ni remboursement.</p>
    <h2>Limites</h2>
    <p>Tamis est en construction. Le site peut changer, ralentir ou s'arrêter sans préavis. Les résultats montrés servent d'exemple : ils ne constituent pas un conseil pour votre activité.</p>
    <p>Une analyse automatique peut se tromper. Relisez toujours les corrections, les preuves et le niveau de confiance avant de décider.</p>
    <h2>Règles de l'essai en direct</h2>
    <p>Le nombre d'essais par heure est limité pour que le serveur reste disponible. Ne cherchez pas à contourner cette limite ni à perturber le service.</p>
    <h2>Code source</h2>
    <p>Vous pouvez réutiliser le code selon la <a href="https://github.com/Romeo-Kouame/tamis/blob/main/LICENSE">licence MIT</a>, fournie sans garantie.</p>
    <h2>Contact</h2>
    <p>Romeo Kouame, <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a></p>
  </PageTexte>
</template>
