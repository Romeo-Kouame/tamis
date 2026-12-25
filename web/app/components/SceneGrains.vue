<script setup lang="ts">
/* Trois mesures en volume, chargées seulement à la demande. Les vues à plat, le clavier et le tableau disent la même chose. */
import { RotateCcw, RotateCw } from '@lucide/vue'
import type { Axe, Point, VuePlate } from '~/scene/nuage3d'

const { points, axes, largeur, hauteur, grain, actif = null } = defineProps<{
  points: Point[], axes: Record<Axe, [nom: string, bas: string, haut: string]>, largeur: number, hauteur: number, grain: number, actif?: number | null
}>()
const emit = defineEmits<{ survol: [number | null], place: [{ x: number, y: number } | null], pret: [], echec: [] }>()
const VUES: [VuePlate, string][] = [['volume', 'En biais'], ['face', 'De face'], ['dessus', 'De dessus'], ['cote', 'De côté']]

const toile = useTemplateRef('toile'), racine = useTemplateRef('racine')
const vue = ref<VuePlate | null>(null), tire = ref(false)
let nuage: ReturnType<typeof import('~/scene/nuage3d')['creerNuage']> | undefined
let theme: MutationObserver | undefined
let parti = false, ouvert = false
/* Un choix fait pendant le chargement n'est pas perdu : le volume s'ouvre directement sur cette vue. */
let voulue: VuePlate = 'volume'
function orienter(id: VuePlate) {
  voulue = id
  if (ouvert) nuage?.orienter(id)
}
const recolorer = () => nuage?.recolorer()
const echouer = () => {
  if (!parti) emit('echec')
}

onMounted(async () => {
  try {
    const { creerNuage } = await import('~/scene/nuage3d')
    if (parti) return
    const noms = (axe: Axe) => [...racine.value!.querySelectorAll<HTMLElement>(`[data-axe=${axe}]`)]
    nuage = creerNuage({
      toile: toile.value!, noms: { x: noms('x'), y: noms('y'), z: noms('z') }, taille: grain, calme: calme(),
      image: (v, lu) => {
        vue.value = v
        emit('place', lu)
      },
    })
    nuage.dimensionner(largeur, hauteur)
    nuage.placer(points)
    toile.value!.addEventListener('webglcontextlost', echouer, { once: true })
    theme = new MutationObserver(recolorer)
    theme.observe(document.documentElement, { attributeFilter: ['data-theme'] })
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', recolorer)
    // Une image à plat d'abord, exactement sur le nuage précédent ; la profondeur s'ouvre ensuite.
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (parti) return
      emit('pret')
      ouvert = true
      nuage?.orienter(voulue)
    }))
  }
  catch {
    echouer()
  }
})
watch(() => points, p => nuage?.placer(p))
watch([() => largeur, () => hauteur], ([l, h]) => nuage?.dimensionner(l, h))
watch(() => actif, i => nuage?.survoler(i))
onBeforeUnmount(() => {
  parti = true
  theme?.disconnect()
  matchMedia('(prefers-color-scheme: dark)').removeEventListener('change', recolorer)
  nuage?.detruire()
})

let avant = { x: 0, y: 0 }
function appuyer(e: PointerEvent) {
  if (e.button) return
  avant = { x: e.clientX, y: e.clientY }
  tire.value = true
  if (e.pointerType !== 'touch') toile.value!.setPointerCapture(e.pointerId)
}
function bouger(e: PointerEvent) {
  if (!nuage) return
  if (tire.value) {
    // Au doigt, le geste vertical reste celui de la page.
    nuage.tourner((avant.x - e.clientX) * 0.008, e.pointerType === 'touch' ? 0 : (e.clientY - avant.y) * 0.006)
    avant = { x: e.clientX, y: e.clientY }
    return
  }
  const r = toile.value!.getBoundingClientRect()
  emit('survol', nuage.trouver(e.clientX - r.left, e.clientY - r.top, 16))
}
function toucher(e: MouseEvent) {
  const r = toile.value!.getBoundingClientRect()
  emit('survol', nuage?.trouver(e.clientX - r.left, e.clientY - r.top, 22) ?? null)
}
defineExpose({ fermer: async () => nuage?.fermer() })
</script>

<template>
  <div ref="racine" class="volume" :class="{ tire }">
    <canvas
      ref="toile" aria-hidden="true" @pointerdown="appuyer" @pointermove="bouger" @pointerup="tire = false" @pointercancel="tire = false"
      @pointerleave="tire = false; $event.pointerType === 'touch' || emit('survol', null)" @click="toucher"
    />
    <div class="noms" aria-hidden="true">
      <template v-for="(textes, axe) in axes" :key="axe"><span v-for="(t, i) in textes" :key="i" :data-axe="axe" :class="{ nom: !i }">{{ t }}</span></template>
    </div>
    <div class="vues" role="group" aria-label="Orientation du volume" @keydown.stop>
      <button v-for="[id, nom] in VUES" :key="id" type="button" :aria-pressed="vue === id" @click="orienter(id)">{{ nom }}</button>
      <button type="button" aria-label="Tourner vers la gauche" title="Tourner vers la gauche" @click="nuage?.pivoter(-Math.PI / 4)"><RotateCw :size="20" :stroke-width="1.75" aria-hidden="true" /></button>
      <button type="button" aria-label="Tourner vers la droite" title="Tourner vers la droite" @click="nuage?.pivoter(Math.PI / 4)"><RotateCcw :size="20" :stroke-width="1.75" aria-hidden="true" /></button>
    </div>
  </div>
</template>

<style scoped>
.volume { position: absolute; inset: 0; }
canvas { display: block; width: 100%; height: 100%; cursor: grab; touch-action: pan-y; }
.tire canvas { cursor: grabbing; }
.noms { position: absolute; inset: 0; pointer-events: none; }
.noms span { position: absolute; left: 0; top: 0; opacity: 0; white-space: nowrap; }
.noms .nom { color: var(--encre); font-size: 15px; font-weight: 600; }
.vues { position: absolute; inset: calc(100% + 14px) 0 auto; display: flex; flex-wrap: wrap; justify-content: center; gap: 4px; }
.vues button { display: grid; place-items: center; min-width: 44px; min-height: 44px; padding: 0 12px; border: 0; border-radius: 10px; background: none; color: var(--encre); font: inherit; font-size: 15px; cursor: pointer; transition: background .2s; }
.vues button:hover { background: var(--brume); }
.vues [aria-pressed="true"] { background: var(--brume); font-weight: 600; box-shadow: inset 0 0 0 1px var(--champ); }
@media (max-width: 560px) { .noms span:not(.nom) { display: none; } .noms .nom { font-size: 13px; } .vues button { padding: 0 8px; font-size: 14px; } }
</style>
