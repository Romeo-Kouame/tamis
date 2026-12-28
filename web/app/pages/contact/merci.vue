<script setup lang="ts">
const { t } = useLangue()
useSeoMeta({ title: t('Message envoyé'), robots: 'noindex' })
</script>

<template>
  <div class="w page">
    <div class="une">
      <div class="mots">
        <h1>Merci, votre message est arrivé</h1>
        <p>L'auteur le lit et vous répond <mark>par e-mail</mark>. Sans réponse, regardez dans vos courriers indésirables.</p>
        <div class="rang"><NuxtLink class="btn principal" to="/demo">Voir la démo</NuxtLink><NuxtLink class="btn" to="/etude-de-cas">Lire l'étude de cas</NuxtLink></div>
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
