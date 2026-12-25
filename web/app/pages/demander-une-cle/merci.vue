<script setup lang="ts">
useSeoMeta({ title: 'Demande envoyée', robots: 'noindex' })
</script>

<template>
  <div class="w page">
    <div class="une">
      <div class="mots">
        <h1>Merci, votre demande est arrivée</h1>
        <p>L'auteur la lit et vous répond <mark>par e-mail</mark>. Sans réponse, regardez dans vos courriers indésirables.</p>
        <p>En attendant, voyez ce que Tamis tire d'un fichier de ventes, ou préparez votre premier appel.</p>
        <div class="rang"><NuxtLink class="btn principal" to="/demo">Voir la démo</NuxtLink><NuxtLink class="btn" to="/documentation">Lire la documentation</NuxtLink></div>
      </div>
      <div class="dessin"><SculptureGrains forme="coche" /></div>
    </div>
  </div>
</template>

<style scoped>
.page { padding-block: 24px 96px; }
.une, .mots { display: grid; gap: 18px; }
.mots p { max-width: 52ch; font-size: 18px; }
@media (min-width: 1000px) { .page { padding-block: 0; } .une { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: center; min-height: 520px; padding-block: 24px 42px; } }
</style>
