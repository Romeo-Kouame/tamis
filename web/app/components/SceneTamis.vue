<script setup lang="ts">
/* Le texte défile normalement ; la scène reste en place derrière et suit la lecture. */
const { cube, doublons } = defineProps<{ cube: Cube, doublons: number }>()

const racine = useTemplateRef('racine'), toile = useTemplateRef('toile'), etiquettes = useTemplateRef('etiquettes'), textes = useTemplateRef('textes')
/* Texte à côté de la scène : grand écran, ou téléphone couché. Même condition que dans le style. */
const COTE = '(min-width: 900px), (min-width: 600px) and (orientation: landscape)'
const etat = ref<'attente' | 'volume' | 'plat'>('attente')
const bulle = ref<{ x: number, y: number, titre: string, detail: string } | null>(null)
let scene: Awaited<ReturnType<typeof import('~/scene/tamis3d')['creerScene']>> | undefined
let taille: ResizeObserver | undefined
let parti = false
/* Avancement de la lecture, de 0 à 3 : il déplace le grain du repère en bas de l'écran. */
const { t } = useLangue()
const ETAPES = [t('Le fichier brut'), t('Le tri'), t('Par produit'), t('Par mois')]
const lecture = ref(0)
const course = () => racine.value!.getBoundingClientRect().height - innerHeight
const rejoindre = (i: number) => scrollTo({ top: scrollY + racine.value!.getBoundingClientRect().top + course() * i / 3, behavior: calme() ? 'auto' : 'smooth' })

const produits = cube.dimensions.find(d => d.label === 'Produit')!
const marge = cube.measures.find(m => m.label === 'Marge')!
/* Une somme de marge par produit et par mois, calculée une fois. */
const marges = produits.values.map((_, i) => regrouper(cube, marge.id, 't', { valeurs: { [produits.id]: [i] }, periode: null }))
const total = (p: number, m: number | null) => m === null
  ? [...marges[p]!.values()].reduce((s, g) => s + g.somme, 0)
  : marges[p]!.get(m)?.somme ?? 0
const pire = marges.map((_, i) => total(i, null)).reduce((min, v, i, t) => v < t[min]! ? i : min, 0)

const suivre = () => {
  if (!racine.value) return
  const part = -racine.value.getBoundingClientRect().top / course()
  lecture.value = Math.min(3, Math.max(0, part * 3))
  bulle.value = null
  scene?.aller(avancer(part, 4))
}
const pointer = (e: PointerEvent) => {
  if (!scene || !toile.value) return
  const r = toile.value.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top
  if (e.pointerType === 'mouse') scene.pencher(x / r.width * 2 - 1, y / r.height * 2 - 1)
  const g = scene.pointer(x, y)
  bulle.value = g && {
    x: Math.min(r.width - 130, Math.max(130, x)), y,
    titre: t(produits.values[g.produit]!.label) + (g.mois === null ? '' : `, ${periode(cube.periods[g.mois]!, cube.period)}`),
    detail: t('{n} ventes, marge {marge}', { n: nombre(g.lignes), marge: nombre(total(g.produit, g.mois), marge.unit) }),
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
  addEventListener('scroll', suivre, { passive: true })
  suivre()
  // Le texte d'abord : la scène se charge quand la page est posée.
  await new Promise(suite => 'requestIdleCallback' in window ? requestIdleCallback(suite, { timeout: 1500 }) : setTimeout(suite, 200))
  if (!await volumePossible()) {
    etat.value = 'plat'
    return
  }
  try {
    const { creerScene } = await import('~/scene/tamis3d')
    if (parti) return
    const prete = await creerScene({
      toile: toile.value!, etiquettes: etiquettes.value!, grains: grainsDe(cube), doublons, devant: pire,
      produits: produits.values.map(v => t(v.label)), mois: cube.periods.map(m => periode(m, cube.period, true)),
      negatif: (p, m) => total(p, m) < 0,
      calme: matchMedia('(prefers-reduced-motion: reduce)').matches,
      cote: () => matchMedia(COTE).matches,
      basTexte: () => [...textes.value!.children].map((bloc) => {
        const fin = bloc.lastElementChild ?? bloc
        return (fin.getBoundingClientRect().bottom - bloc.getBoundingClientRect().top) / (toile.value?.clientHeight || innerHeight)
      }),
      affichee: () => { etat.value = 'volume' },
      echec: abandonner,
    })
    if (parti) return prete.detruire()
    scene = prete
  }
  catch {
    abandonner()
    return
  }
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
  <section ref="racine" class="scene" :class="{ repli: etat === 'plat' }" @pointermove="pointer" @pointerdown="pointer" @pointerleave="bulle = null; scene?.pencher(0, 0); scene?.quitter()">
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
    <div ref="textes" class="textes"><slot /></div>
    <nav class="fil" aria-label="Étapes de la scène">
      <ol class="w" :style="{ '--p': lecture / 3 }">
        <li v-for="(e, i) in ETAPES" :key="e" :style="{ '--i': i / 3 }"><button type="button" :aria-current="Math.round(lecture) === i ? 'step' : undefined" @click="rejoindre(i)">{{ e }}</button></li>
      </ol>
    </nav>
  </section>
</template>

<style scoped>
.scene { position: relative; background: var(--indigo); color: #fff; }
/* Une lumière derrière le tamis donne la profondeur ; elle rejoint l'indigo des bords. */
.fond::before { content: ""; position: absolute; inset: 0; background: radial-gradient(48% 62% at 73% 50%, var(--lueur), transparent 78%), linear-gradient(transparent 62%, color-mix(in oklab, var(--indigo) 78%, #05082b)); }
.fond > * { position: relative; }
.fil { display: none; }
/* Sans 3D, seul le premier écran reste : la suite décrit une scène absente. */
.repli .textes :deep(> * + *), .repli .textes :deep(.note), .repli .fil { display: none; }
.fond { position: sticky; top: 0; height: 100svh; overflow: clip; }
.fond canvas { display: block; width: 100%; height: 100%; opacity: 0; transition: opacity .3s; }
.volume canvas, .plat canvas { opacity: 1; }
.etiquettes { position: absolute; inset: 0; pointer-events: none; }
.etiquettes :deep(span) { position: absolute; left: 0; top: 0; font-size: 15px; font-weight: 600; white-space: nowrap; pointer-events: none; opacity: 0; }
.etiquettes :deep(.fort) { color: #ffb48c; }
.fond .bulle { position: absolute; z-index: 2; display: grid; width: max-content; padding: 10px 14px; border-radius: 10px; background: #fff; color: #14173a; font-size: 14px; line-height: 1.4; transform: translate(-50%, calc(-100% - 16px)); pointer-events: none; font-variant-numeric: tabular-nums; }
.bulle strong { font-size: 15px; }
.bulle-enter-active, .bulle-leave-active { transition: opacity .12s; }
.bulle-enter-from, .bulle-leave-to { opacity: 0; }
.textes { position: relative; margin-top: -100svh; }
/* Le texte se centre entre le menu et le bas de l'écran ; trop haut, il pousse vers le bas, jamais sous le menu. */
.textes :deep(> *) { --pied: 0px; min-height: calc(100svh - var(--nav) - 12px - var(--pied)); padding-block: calc(var(--nav) + 12px) var(--pied); display: flex; flex-direction: column; justify-content: center; align-items: flex-start; }
@media (min-width: 900px), (min-width: 600px) and (orientation: landscape) {
  /* Plus de chemin entre deux textes : la scène a le temps de se transformer. */
  .textes :deep(> * + *) { margin-top: 55svh; }
  .textes :deep(> * > *) { max-width: min(46%, 780px); }
  .etiquettes :deep(span) { font-size: clamp(15px, 1vw, 18px); }
}
@media (min-width: 1000px) and (min-height: 620px) {
  .fil { display: block; position: sticky; bottom: 0; z-index: 3; height: 84px; margin-top: -84px; }
  /* Un voile, pour que les textes qui défilent ne croisent pas les étapes. */
  .fil::before { content: ""; position: absolute; inset: -56px 0 0; background: linear-gradient(transparent, color-mix(in oklab, var(--indigo) 82%, #05082b) 62%); pointer-events: none; }
  .fil ol { position: relative; max-width: var(--large); height: 100%; }
  /* Une ligne, et un grain qui avance avec la lecture. */
  .fil ol::before, .fil ol::after { content: ""; position: absolute; top: 10px; left: max(16px, 3vw); }
  .fil ol::before { right: max(16px, 3vw); height: 2px; background: #ffffff40; }
  .fil ol::after { width: 14px; height: 14px; margin-top: -6px; border-radius: 50%; background: #fff; left: calc(max(16px, 3vw) + (100% - 2 * max(16px, 3vw) - 14px) * var(--p)); }
  .textes :deep(> *) { --pied: 84px; }
  .fil li { white-space: nowrap; position: absolute; top: 18px; left: calc(max(16px, 3vw) + (100% - 2 * max(16px, 3vw)) * var(--i)); transform: translateX(calc(var(--i) * -100%)); }
  .fil button { min-height: 48px; padding: 0 4px; border: 0; border-radius: 6px; background: none; color: #dfe2ff; cursor: pointer; }
  .fil button:hover { color: #fff; background: #ffffff1f; }
  .fil [aria-current] { color: #fff; font-weight: 700; }
  .fil :focus-visible { outline-color: #fff; }
}
@media (max-width: 899px) and (orientation: portrait), (max-width: 599px) {
  .textes :deep(> *) { min-height: 100svh; justify-content: flex-start; padding-top: calc(var(--nav) + clamp(16px, 4svh, 36px)); }
}
@media (max-width: 899px) {
  .etiquettes :deep(span) { font-size: 13px; }
  .etiquettes :deep(.secondaire) { display: none; }
}
</style>
