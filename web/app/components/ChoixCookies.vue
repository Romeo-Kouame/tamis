<script setup lang="ts">
/* Deux réponses de même poids. La page reste utilisable sans répondre. */
import { Cookie } from '@lucide/vue'

const { ouvert, choix, demarrer, choisir } = useCookies()
const titre = useTemplateRef('titre')
let demande = false
onMounted(demarrer)
// Rouvert depuis le bas de page : le clavier va à la question.
watch(ouvert, async (o) => {
  if (o && demande) {
    await nextTick()
    titre.value?.focus()
  }
  demande = true
})
</script>

<template>
  <Transition name="cookies">
    <section v-if="ouvert" class="cookies" aria-labelledby="titre-cookies">
      <Cookie class="dessin-cookie" :size="34" :stroke-width="1.5" aria-hidden="true" />
      <div class="texte">
        <h2 id="titre-cookies" ref="titre" tabindex="-1">Acceptez-vous les cookies ?</h2>
        <p>Avec votre accord, Tamis <mark>compte ses visites</mark>. Pas de publicité, et rien sur vos fichiers. Ceux qui font marcher la connexion et l'essai restent toujours actifs. <NuxtLink to="/confidentialite#cookies">En savoir plus</NuxtLink></p>
        <p v-if="choix" class="petit muet">Votre choix actuel : {{ choix === 'oui' ? 'accepté' : 'refusé' }}.</p>
      </div>
      <div class="reponses">
        <button class="btn" type="button" @click="choisir('non')">Refuser</button>
        <button class="btn" type="button" @click="choisir('oui')">Accepter</button>
      </div>
    </section>
  </Transition>
</template>

<style scoped>
.cookies { position: fixed; left: max(16px, env(safe-area-inset-left)); bottom: max(16px, env(safe-area-inset-bottom)); z-index: 12; display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 16px; width: min(440px, calc(100vw - 32px)); max-height: calc(100svh - 32px); overflow: auto; padding: 22px; border: 1px solid var(--champ); border-radius: 20px; background: var(--surface); color: var(--encre); }
.dessin-cookie { color: var(--action); }
.texte { display: grid; gap: 8px; justify-items: start; }
h2 { font-size: 21px; line-height: 1.2; outline: none; }
p { text-align: left; font-size: 16px; line-height: 1.5; }
a { white-space: nowrap; }
.reponses { grid-column: 1 / -1; display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.reponses .btn { background: var(--action); color: var(--sur-action); }
.reponses .btn:hover { background: color-mix(in oklab, var(--action) 86%, var(--encre)); }
.cookies-enter-active { transition: transform .5s var(--sortie), opacity .3s; }
.cookies-leave-active { transition: transform .25s, opacity .2s; }
.cookies-enter-from, .cookies-leave-to { opacity: 0; transform: translateY(40px); }
/* Grand écran : une bande basse, qui ne couvre ni le titre ni le bouton de la page. */
@media (min-width: 1000px) { .cookies { grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 22px; width: min(960px, calc(100vw - 240px)); padding: 18px 22px; } .reponses { grid-column: auto; } .texte { gap: 4px; } }
@media (max-width: 480px) { .cookies { padding: 18px; gap: 12px; } .dessin-cookie { display: none; } .texte { grid-column: 1 / -1; } }
@media print { .cookies { display: none; } }
</style>
