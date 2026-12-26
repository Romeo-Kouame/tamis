<script setup lang="ts">
/* Un message d'erreur qui s'efface seul après cinq secondes. La barre montre le temps qui reste ;
   il s'arrête tant que la souris ou le clavier est dessus, pour laisser finir la lecture. */
import { X } from '@lucide/vue'

const DUREE = 5000
const texte = defineModel<string>({ required: true })
const survol = ref(false), vise = ref(false), tour = ref(0)
const tenu = computed(() => survol.value || vise.value)
let reste = DUREE, depuis = 0, minuteur: ReturnType<typeof setTimeout> | undefined
const effacer = () => {
  survol.value = vise.value = false
  texte.value = ''
}
function partir() {
  depuis = performance.now()
  minuteur = setTimeout(effacer, reste)
}
onMounted(() => watch(texte, (t) => {
  clearTimeout(minuteur)
  reste = DUREE
  tour.value++
  if (t && !tenu.value) partir()
}, { immediate: true }))
watch(tenu, (t) => {
  if (!texte.value) return
  clearTimeout(minuteur)
  if (t) reste -= performance.now() - depuis
  else partir()
})
onBeforeUnmount(() => clearTimeout(minuteur))
</script>

<template>
  <Transition name="avis">
    <div
      v-if="texte" class="message" role="alert"
      @pointerenter="survol = true" @pointerleave="survol = false" @focusin="vise = true" @focusout="vise = false"
    >
      <p>{{ texte }}</p>
      <button type="button" aria-label="Fermer ce message" @click="effacer"><X :size="20" :stroke-width="2" aria-hidden="true" /></button>
      <i :key="tour" :class="{ tenu }" :style="{ animationDuration: `${DUREE}ms` }" aria-hidden="true" />
    </div>
  </Transition>
</template>

<style scoped>
.message { position: relative; display: flex; align-items: center; gap: 8px; width: 100%; overflow: clip; padding: 6px 6px 9px 18px; border-radius: 12px; background: var(--err-f); color: var(--err); font-weight: 500; }
p { flex: 1; padding-block: 6px; text-align: left; overflow-wrap: anywhere; }
button { display: grid; place-items: center; flex: none; width: 44px; height: 44px; border: 0; border-radius: 8px; background: none; color: inherit; cursor: pointer; }
button:hover { background: color-mix(in oklab, var(--err) 14%, transparent); }
button:focus-visible { outline-color: currentColor; outline-offset: -3px; }
i { position: absolute; inset: auto 0 0; height: 4px; background: var(--err); transform-origin: left; animation: decompte linear both; }
.tenu { animation-play-state: paused; }
@keyframes decompte { to { transform: scaleX(0); } }
.avis-enter-active { transition: opacity .2s, transform .35s var(--sortie); }
.avis-leave-active { transition: opacity .25s, transform .25s; }
.avis-enter-from { opacity: 0; transform: translateY(-8px); }
.avis-leave-to { opacity: 0; transform: scale(.98); }
</style>
