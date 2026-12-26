<script setup lang="ts">
/* La phrase que le propriétaire veut faire passer. La même forme sert au bandeau du site et à l'aperçu de son tableau de bord. */
import { ArrowRight, Megaphone, X } from '@lucide/vue'

const { texte, lien = null, fermable = false } = defineProps<{ texte: string, lien?: string | null, fermable?: boolean }>()
defineEmits<{ fermer: [] }>()
const interne = computed(() => !!lien?.startsWith('/'))
</script>

<template>
  <div class="bande">
    <Megaphone :size="20" :stroke-width="2" aria-hidden="true" />
    <p><TexteTamis :texte="lier(texte)" /></p>
    <NuxtLink v-if="lien && interne" class="suite" :to="lien">Voir<span class="cache"> : {{ texte }}</span><ArrowRight :size="18" :stroke-width="2.25" aria-hidden="true" /></NuxtLink>
    <a v-else-if="lien" class="suite" :href="lien" target="_blank" rel="noopener noreferrer">Voir<span class="cache"> : {{ texte }}, dans un nouvel onglet</span><ArrowRight :size="18" :stroke-width="2.25" aria-hidden="true" /></a>
    <button v-if="fermable" type="button" aria-label="Fermer l'annonce" @click="$emit('fermer')"><X :size="20" :stroke-width="2" aria-hidden="true" /></button>
  </div>
</template>

<style scoped>
.bande { display: flex; align-items: center; justify-content: center; gap: 6px 14px; min-height: 52px; padding: 6px max(12px, 2vw); background: var(--citron); color: var(--sur-citron); font-weight: 600; }
svg { flex: none; }
p { text-align: left; line-height: 1.35; overflow-wrap: anywhere; hyphens: manual; }
.suite { display: inline-flex; align-items: center; gap: 5px; flex: none; min-height: 40px; padding: 0 14px; border-radius: 10px; background: #14173a; color: #fff; text-decoration: none; }
.suite:hover { background: #2a349f; }
.suite svg { transition: transform .25s var(--sortie); }
.suite:hover svg { transform: translateX(3px); }
button { display: grid; place-items: center; flex: none; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; color: inherit; cursor: pointer; }
button:hover { background: #14173a1f; }
.bande :focus-visible { outline-color: #14173a; }
</style>
