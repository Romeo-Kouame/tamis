<script setup lang="ts">
/* Apparaît après un écran de défilement. L'anneau montre où l'on en est dans la page. */
import { ArrowUp } from '@lucide/vue'

const visible = ref(false), part = ref(0)
let demande = 0
const suivre = () => demande ||= requestAnimationFrame(() => {
  demande = 0
  const reste = document.documentElement.scrollHeight - innerHeight
  visible.value = scrollY > innerHeight * 0.8
  part.value = reste > 0 ? Math.min(1, scrollY / reste) : 0
})
function monter() {
  scrollTo({ top: 0, behavior: calme() ? 'auto' : 'smooth' })
  document.getElementById('contenu')?.focus({ preventScroll: true })
}
onMounted(() => {
  addEventListener('scroll', suivre, { passive: true })
  addEventListener('resize', suivre)
  suivre()
})
onBeforeUnmount(() => {
  cancelAnimationFrame(demande)
  removeEventListener('scroll', suivre)
  removeEventListener('resize', suivre)
})
</script>

<template>
  <Transition name="haut">
    <button v-if="visible" class="haut" type="button" aria-label="Revenir en haut de la page" title="Revenir en haut" @click="monter">
      <svg viewBox="0 0 52 52" aria-hidden="true"><circle cx="26" cy="26" r="24" pathLength="1" :style="{ strokeDashoffset: 1 - part }" /></svg>
      <ArrowUp :size="22" :stroke-width="2" aria-hidden="true" />
    </button>
  </Transition>
</template>

<style scoped>
.haut { position: fixed; right: max(16px, env(safe-area-inset-right)); bottom: calc(var(--libre, 0px) + 80px + env(safe-area-inset-bottom)); z-index: 7; display: grid; place-items: center; width: 52px; height: 52px; padding: 0; border: 0; border-radius: 50%; background: var(--action); color: var(--sur-action); cursor: pointer; box-shadow: 0 0 0 2px var(--fond); transition: transform .2s var(--sortie), opacity .2s; }
.haut:hover { transform: translateY(-3px); }
.haut > * { grid-area: 1 / 1; }
svg:first-child { width: 100%; height: 100%; transform: rotate(-90deg); }
circle { fill: none; stroke: var(--citron); stroke-width: 3; stroke-dasharray: 1; }
.haut-enter-from, .haut-leave-to { opacity: 0; transform: translateY(16px) scale(.8); }
@media print { .haut { display: none; } }
</style>
