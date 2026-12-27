<script setup lang="ts">
useSeoMeta({ title: 'Mentions légales', description: 'Éditeur, hébergeurs et droits d\'utilisation du site Tamis.' })
</script>

<template>
  <PageTexte titre="Mentions légales" maj="27 décembre 2026" forme="carte">
    <h2>Éditeur</h2>
    <p>Tamis est un projet personnel et gratuit, édité et publié par Romeo Kouame.<br>Contact : <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a></p>
    <h2>Hébergement</h2>
    <ul>
      <li>Site : Vercel Inc., 440 N Barranca Avenue #4133, Covina, CA 91723, États-Unis. <a href="https://vercel.com">vercel.com</a></li>
      <li>Serveur d'analyse et fichiers : Railway Corporation, 548 Market St Suite 68956, San Francisco, CA 94104, États-Unis. <a href="https://railway.com">railway.com</a></li>
      <li>Base de données : Neon, service de Databricks Inc., États-Unis. <a href="https://neon.com">neon.com</a></li>
    </ul>
    <h2>Droits d'utilisation</h2>
    <p>Les polices Atkinson Hyperlegible Next, Atkinson Hyperlegible Mono et Mona Sans (version réduite et renommée « Tamis Titres ») sont sous licence SIL Open Font License 1.1.</p>
    <p>La carte de Côte d'Ivoire utilise les limites de région de <a href="https://www.geoboundaries.org">geoBoundaries</a> (Banque mondiale, OCHA) et les villes de <a href="https://www.geonames.org">GeoNames</a>, sous licence <a href="https://creativecommons.org/licenses/by/4.0/deed.fr">Creative Commons Attribution 4.0</a>. Les tracés ont été simplifiés.</p>
    <p>Les ventes, produits et clients montrés sur ce site sont <mark>fictifs</mark>.</p>
    <p>Voir aussi la <NuxtLink to="/confidentialite">politique de confidentialité</NuxtLink> et les <NuxtLink to="/conditions">conditions d'utilisation</NuxtLink>.</p>
  </PageTexte>
</template>
