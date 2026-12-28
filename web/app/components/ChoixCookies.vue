<script setup lang="ts">
/* « Accepter » est mis en avant ; « Refuser », plus petit, reste lisible, à côté et en un seul clic. La page reste utilisable sans répondre. */
import { Cookie } from '@lucide/vue'

const { ouvert, choix, demarrer, choisir } = useCookies()
const titre = useTemplateRef('titre')
const reponse = ref('')
function repondre(c: 'oui' | 'non') {
  reponse.value = c
  // La classe d'abord : le cookie s'anime pendant que la fenêtre s'en va.
  void nextTick(() => choisir(c))
}
let demande = false
onMounted(demarrer)
// Rouvert depuis le bas de page : le clavier va à la question.
watch(ouvert, async (o) => {
  if (o) reponse.value = ''
  if (o && demande) {
    await nextTick()
    titre.value?.focus()
  }
  demande = true
})
</script>

<template>
  <Transition name="cookies">
    <section v-if="ouvert" class="cookies" :class="reponse" aria-labelledby="titre-cookies">
      <Cookie class="dessin-cookie" :size="34" :stroke-width="1.5" aria-hidden="true" />
      <div class="texte">
        <h2 id="titre-cookies" ref="titre" tabindex="-1">Acceptez-vous les cookies ?</h2>
        <p>Avec votre accord, Tamis <mark>compte ses visites</mark>. Pas de publicité, et rien sur vos fichiers. Ceux qui font marcher la connexion et l'essai restent toujours actifs. <NuxtLink to="/confidentialite#cookies">En savoir plus</NuxtLink></p>
        <p v-if="choix" class="petit muet">Votre choix actuel : {{ choix === 'oui' ? $t('accepté') : $t('refusé') }}.</p>
      </div>
      <div class="reponses">
        <button class="btn non" type="button" @click="repondre('non')">Refuser</button>
        <button class="btn oui" type="button" @click="repondre('oui')">Accepter</button>
      </div>
    </section>
  </Transition>
</template>

<style scoped>
.cookies { position: fixed; left: calc(var(--cote, 0px) + max(16px, env(safe-area-inset-left))); bottom: max(16px, env(safe-area-inset-bottom)); z-index: 12; display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 16px; width: min(440px, calc(100vw - 32px)); max-height: calc(100svh - 32px); overflow: auto; padding: 22px; border: 1px solid var(--champ); border-radius: 20px; background: var(--surface); color: var(--encre); }
.dessin-cookie { color: var(--action); }
.texte { display: grid; gap: 8px; justify-items: start; }
h2 { font-size: 21px; line-height: 1.2; outline: none; }
p { text-align: left; font-size: 16px; line-height: 1.5; }
a { white-space: nowrap; }
.reponses { grid-column: 1 / -1; display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: 14px; }
.reponses .btn { width: auto; background: var(--plein); color: #fff; }
.reponses .btn:hover { background: color-mix(in oklab, var(--plein) 88%, #000); }
.reponses .non { --plein: #c02634; min-height: 44px; padding: 0 16px; font-size: 15px; }
.reponses .oui { --plein: #13753f; min-height: 56px; padding: 0 34px; font-size: 19px; }
.cookies-enter-active { transition: transform .5s var(--sortie), opacity .3s; }
.cookies-leave-active { transition: transform .25s, opacity .2s; }
.cookies-enter-from, .cookies-leave-to { opacity: 0; transform: translateY(40px); }
/* Accepté, le cookie est croqué en trois bouchées ; refusé, il s'en va en roulant. La même durée pour les deux. */
.cookies-leave-active { pointer-events: none; }
@media (min-width: 481px) {
  .cookies-leave-active { transition-delay: .55s; }
  .oui .dessin-cookie { animation: croquer .6s both; mask: radial-gradient(circle at 88% 12%, #0000 var(--a, 0px), #000 0), radial-gradient(circle at 88% 88%, #0000 var(--b, 0px), #000 0), radial-gradient(circle at 20% 50%, #0000 var(--c, 0px), #000 0); mask-composite: intersect; }
  .non .dessin-cookie { animation: rouler .6s cubic-bezier(.5, 0, .9, .6) both; }
}
@keyframes croquer { 0% { --a: 0px; } 20%, 100% { --a: 15px; } 0%, 35% { --b: 0px; } 50%, 100% { --b: 17px; } 0%, 65% { --c: 0px; } 80%, 100% { --c: 26px; } 15%, 45%, 75% { transform: scale(.9); } 25%, 55%, 85% { transform: scale(1.04); } }
@keyframes rouler { to { transform: translateX(-90px) rotate(-420deg); } }
/* Grand écran : une bande basse, qui ne couvre ni le titre ni le bouton de la page. */
@media (min-width: 1000px) { .cookies { grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 22px; width: min(960px, calc(100vw - 240px)); padding: 18px 22px; } .reponses { grid-column: auto; } .texte { gap: 4px; } }
@media (max-width: 480px) { .cookies { padding: 18px; gap: 12px; } .dessin-cookie { display: none; } .texte { grid-column: 1 / -1; } }
@media print { .cookies { display: none; } }
</style>
