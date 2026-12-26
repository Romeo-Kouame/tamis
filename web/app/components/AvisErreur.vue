<script setup lang="ts">
/* Un message d'erreur posé juste sous le menu, visible même en bas de page ou par-dessus une fenêtre. Il s'efface seul après
   cinq secondes : la barre montre le temps qui reste, et s'arrête tant que la souris ou le clavier est dessus. */
import { CircleAlert, X } from '@lucide/vue'

const DUREE = 5000
const texte = defineModel<string>({ required: true })
const boite = useTemplateRef('boite')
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
onMounted(() => watch(texte, async (t) => {
  clearTimeout(minuteur)
  reste = DUREE
  tour.value++
  if (!t) return
  if (!tenu.value) partir()
  await nextTick()
  // Au-dessus de tout : la fenêtre ouverte ne le cache pas.
  if (boite.value && !boite.value.matches(':popover-open')) boite.value.showPopover()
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
      v-if="texte" ref="boite" popover="manual" class="message" role="alert"
      @pointerenter="survol = true" @pointerleave="survol = false" @focusin="vise = true" @focusout="vise = false"
    >
      <CircleAlert :size="22" :stroke-width="2" aria-hidden="true" />
      <p>{{ texte }}</p>
      <button type="button" aria-label="Fermer ce message" @click="effacer"><X :size="20" :stroke-width="2" aria-hidden="true" /></button>
      <i :key="tour" :class="{ tenu }" :style="{ animationDuration: `${DUREE}ms` }" aria-hidden="true" />
    </div>
  </Transition>
</template>

<style scoped>
.message { position: fixed; inset: calc(var(--nav) + 12px) 0 auto; align-items: center; gap: 12px; width: min(620px, calc(100vw - 24px)); max-height: 50dvh; margin: 0 auto; padding: 8px 8px 12px 18px; overflow: auto; border: 1.5px solid var(--err); border-radius: 14px; background: var(--err-f); box-shadow: 0 18px 50px -12px #0b0d2080; color: var(--err); font-size: 17px; font-weight: 550; }
.message:popover-open { display: flex; }
.message > svg { flex: none; }
p { flex: 1; padding-block: 6px; text-align: left; overflow-wrap: anywhere; }
button { display: grid; place-items: center; flex: none; width: 44px; height: 44px; border: 0; border-radius: 8px; background: none; color: inherit; cursor: pointer; }
button:hover { background: color-mix(in oklab, var(--err) 14%, transparent); }
button:focus-visible { outline-color: currentColor; outline-offset: -3px; }
i { position: absolute; inset: auto 0 0; height: 4px; background: var(--err); transform-origin: left; animation: decompte linear both; }
.tenu { animation-play-state: paused; }
@keyframes decompte { to { transform: scaleX(0); } }
.avis-enter-active { transition: opacity .2s, transform .35s var(--sortie); }
.avis-leave-active { transition: opacity .25s, transform .25s; }
.avis-enter-from { opacity: 0; transform: translateY(-24px); }
.avis-leave-to { opacity: 0; transform: scale(.98); }
</style>
