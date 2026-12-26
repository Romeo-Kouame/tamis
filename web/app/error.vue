<script setup lang="ts">
import type { NuxtError } from '#app'

const { error } = defineProps<{ error: NuxtError }>()
const absente = computed(() => error.status === 404)
useHead({ title: () => absente.value ? 'Page introuvable' : 'Page indisponible', htmlAttrs: { lang: 'fr' } })
useSeoMeta({ description: 'Cette page de Tamis n\'existe pas ou n\'a pas pu s\'afficher.', robots: 'noindex' })
</script>

<template>
  <main class="w">
    <svg viewBox="0 0 320 90" aria-hidden="true">
      <circle class="grain" cx="160" cy="45" r="11" />
      <rect class="trait" y="57" width="320" height="4" rx="2" />
    </svg>
    <h1>{{ absente ? 'Cette page est restée sur le tamis' : 'Cette page n\'a pas pu s\'afficher' }}</h1>
    <p class="muet">{{ absente ? 'L\'adresse n\'existe pas ou a changé.' : 'Rechargez la page dans quelques instants.' }}</p>
    <div class="rang">
      <button class="btn principal" type="button" @click="clearError({ redirect: '/' })">Revenir à l'accueil</button>
      <button class="btn" type="button" @click="clearError({ redirect: '/demo' })">Voir la démo</button>
    </div>
  </main>
</template>

<style scoped>
main { display: grid; justify-items: start; align-content: center; gap: 18px; min-height: 100svh; }
svg { width: min(320px, 100%); }
.grain { fill: var(--citron); stroke: var(--encre); stroke-width: 1.5; animation: tombe .7s cubic-bezier(.5, 0, .9, .6) both; }
.trait { fill: var(--action); }
@keyframes tombe { from { transform: translateY(-70px); opacity: 0; } }
</style>
