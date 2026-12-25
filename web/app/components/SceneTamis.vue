<script setup lang="ts">
/* Le texte défile normalement ; la scène reste en place derrière et suit la lecture. */
const { cube, doublons } = defineProps<{ cube: Cube, doublons: number }>()

const racine = useTemplateRef('racine'), toile = useTemplateRef('toile'), etiquettes = useTemplateRef('etiquettes')
const etat = ref<'attente' | 'volume' | 'plat'>('attente')
const bulle = ref<{ x: number, y: number, titre: string, detail: string } | null>(null)
let scene: ReturnType<typeof import('~/scene/tamis3d')['creerScene']> | undefined
let taille: ResizeObserver | undefined
let parti = false

const produits = cube.dimensions.find(d => d.label === 'Produit')!
const marge = cube.measures.find(m => m.label === 'Marge')!
/* Une somme de marge par produit et par mois, calculée une fois. */
const marges = produits.values.map((_, i) => regrouper(cube, marge.id, 't', { valeurs: { [produits.id]: [i] }, periode: null }))
const total = (p: number, m: number | null) => m === null
  ? [...marges[p]!.values()].reduce((s, g) => s + g.somme, 0)
  : marges[p]!.get(m)?.somme ?? 0
const pire = marges.map((_, i) => total(i, null)).reduce((min, v, i, t) => v < t[min]! ? i : min, 0)

const suivre = () => {
  if (!scene || !racine.value) return
  const r = racine.value.getBoundingClientRect(), course = r.height - innerHeight
  bulle.value = null
  scene.aller(avancer(-r.top / course, 4))
}
const pointer = (e: PointerEvent) => {
  if (!scene || !toile.value) return
  const r = toile.value.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top
  if (e.pointerType === 'mouse') scene.pencher(x / r.width * 2 - 1, y / r.height * 2 - 1)
  const g = scene.pointer(x, y)
  bulle.value = g && {
    x: Math.min(r.width - 130, Math.max(130, x)), y,
    titre: produits.values[g.produit]!.label + (g.mois === null ? '' : `, ${periode(cube.periods[g.mois]!, cube.period)}`),
    detail: `${nombre(g.lignes)} ventes, marge ${nombre(total(g.produit, g.mois), marge.unit)}`,
  }
}

/** Sans 3D possible, le tamis à plat prend le relais. */
const abandonner = () => {
  if (parti) return
  scene?.detruire()
  scene = undefined
  etat.value = 'plat'
}

onMounted(async () => {
  const essai = document.createElement('canvas')
  if (!essai.getContext('webgl2')) {
    etat.value = 'plat'
    return
  }
  // Le texte d'abord : la scène se charge quand la page est posée.
  await new Promise(suite => 'requestIdleCallback' in window ? requestIdleCallback(suite, { timeout: 1500 }) : setTimeout(suite, 200))
  try {
    const { creerScene } = await import('~/scene/tamis3d')
    if (parti) return
    scene = creerScene({
      toile: toile.value!, etiquettes: etiquettes.value!, grains: grainsDe(cube), doublons, devant: pire,
      produits: produits.values.map(v => v.label), mois: cube.periods.map(m => periode(m, cube.period, true)),
      negatif: (p, m) => total(p, m) < 0,
      calme: matchMedia('(prefers-reduced-motion: reduce)').matches,
      affichee: () => { etat.value = 'volume' },
      echec: abandonner,
    })
  }
  catch {
    abandonner()
    return
  }
  addEventListener('scroll', suivre, { passive: true })
  taille = new ResizeObserver(() => {
    scene?.recaler()
    suivre()
  })
  taille.observe(toile.value!)
  toile.value!.addEventListener('webglcontextlost', abandonner, { once: true })
  suivre()
})
onBeforeUnmount(() => {
  parti = true
  removeEventListener('scroll', suivre)
  taille?.disconnect()
  scene?.detruire()
  scene = undefined
})
</script>

<template>
  <section ref="racine" class="scene" @pointermove="pointer" @pointerdown="pointer" @pointerleave="bulle = null; scene?.pencher(0, 0)">
    <div class="fond" :class="etat" aria-hidden="true">
      <TamisAnime v-if="etat === 'plat'" mode="accueil" />
      <template v-else>
        <canvas ref="toile" />
        <div ref="etiquettes" class="etiquettes" />
        <Transition name="bulle">
          <p v-if="bulle" class="bulle" :style="{ left: `${bulle.x}px`, top: `${bulle.y}px` }"><strong>{{ bulle.titre }}</strong>{{ bulle.detail }}</p>
        </Transition>
      </template>
    </div>
    <div class="textes"><slot /></div>
  </section>
</template>

<style scoped>
.scene { position: relative; background: var(--indigo); color: #fff; }
.fond { position: sticky; top: 0; height: 100svh; overflow: clip; }
.fond canvas { display: block; width: 100%; height: 100%; opacity: 0; transition: opacity .3s; }
.volume canvas, .plat canvas { opacity: 1; }
.etiquettes :deep(span) { position: absolute; left: 0; top: 0; font-size: 15px; font-weight: 600; white-space: nowrap; pointer-events: none; opacity: 0; }
.etiquettes :deep(.fort) { color: #ffb48c; }
.bulle { position: absolute; z-index: 2; display: grid; width: max-content; padding: 10px 14px; border-radius: 10px; background: #fff; color: #14173a; font-size: 14px; line-height: 1.4; transform: translate(-50%, calc(-100% - 16px)); pointer-events: none; font-variant-numeric: tabular-nums; }
.bulle strong { font-size: 15px; }
.bulle-enter-active, .bulle-leave-active { transition: opacity .12s; }
.bulle-enter-from, .bulle-leave-to { opacity: 0; }
.textes { position: relative; margin-top: -100svh; }
.textes :deep(> *) { min-height: 100svh; display: flex; flex-direction: column; justify-content: center; align-items: flex-start; }
@media (max-width: 899px) {
  .textes :deep(> *) { justify-content: flex-start; padding-top: 40px; }
  .etiquettes :deep(span) { font-size: 13px; }
  .etiquettes :deep(.secondaire) { display: none; }
}
</style>
