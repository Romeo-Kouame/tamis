<script setup lang="ts">
/* Courbe dans le temps. Glisser choisit une période ; au clavier, les flèches lisent les valeurs. */
const { valeurs, periodes, unite, role, choix, ecrire } = defineProps<{
  valeurs: (number | null)[], periodes: string[], unite: string | null, role: Role
  choix: [number, number] | null, ecrire: (v: number) => string
}>()
const emit = defineEmits<{ choisir: [[number, number] | null] }>()

const connues = computed(() => valeurs.filter(v => v !== null))
const graduations = computed(() => {
  const v = connues.value
  if (!v.length) return [0, 1]
  // Une moyenne peut varier loin de zéro ; un total ou une part se lit depuis zéro.
  return graduer(role === 'mean' ? Math.min(...v) : Math.min(0, ...v), role === 'mean' ? Math.max(...v) : Math.max(0, ...v))
})
/* Échelle et points glissent ensemble : bas, haut, puis une valeur par période. */
const vu = useGlisse(() => [graduations.value[0]!, graduations.value.at(-1)!, ...valeurs.map(v => v ?? 0)])
const n = computed(() => periodes.length)
const px = (i: number) => n.value > 1 ? i / (n.value - 1) * 100 : 50
const py = (v: number) => (1 - (v - vu.value[0]!) / ((vu.value[1]! - vu.value[0]!) || 1)) * 100
const trace = computed(() => {
  let d = ''
  valeurs.forEach((v, i) => {
    if (v !== null) d += `${i && valeurs[i - 1] !== null ? 'L' : 'M'}${px(i).toFixed(2)} ${py(vu.value[i + 2]!).toFixed(2)}`
  })
  return d
})
const axe = (v: number) => role === 'rate' ? `${nombre(v * 100)}\u00a0%` : court(v)
const reperes = computed(() => {
  const saut = Math.ceil(n.value / 6)
  return periodes.map((p, i) => ({ i, nom: periode(p, unite, true) })).filter(r => r.i % saut === 0)
})

const zone = useTemplateRef('zone')
const survol = ref<number | null>(null)
const ancre = ref<number | null>(null)
const brosse = computed<[number, number] | null>(() =>
  ancre.value !== null && survol.value !== null && ancre.value !== survol.value
    ? [Math.min(ancre.value, survol.value), Math.max(ancre.value, survol.value)] : choix)
const position = (e: PointerEvent) => {
  const r = zone.value!.getBoundingClientRect()
  return Math.min(n.value - 1, Math.max(0, Math.round((e.clientX - r.left) / r.width * (n.value - 1))))
}
function appuyer(e: PointerEvent) {
  if (e.button) return
  ancre.value = survol.value = position(e)
  if (e.pointerType !== 'touch') zone.value!.setPointerCapture(e.pointerId)
}
function relacher() {
  if (ancre.value !== null && survol.value !== null && ancre.value !== survol.value) emit('choisir', brosse.value)
  ancre.value = null
}
function annuler() {
  ancre.value = null
  survol.value = null
}
function touche(e: KeyboardEvent) {
  const i = survol.value
  if (e.key === 'ArrowRight') survol.value = i === null ? 0 : Math.min(n.value - 1, i + 1)
  else if (e.key === 'ArrowLeft') survol.value = i === null ? n.value - 1 : Math.max(0, i - 1)
  else if (e.key === 'Escape') survol.value = null
  else return
  e.preventDefault()
}
const lu = computed(() => {
  if (survol.value === null) return null
  const v = valeurs[survol.value]
  return { x: px(survol.value), y: v == null ? 100 : py(v), nom: periode(periodes[survol.value]!, unite), texte: v == null ? 'Aucune donnée' : ecrire(v), point: v != null }
})
</script>

<template>
  <div class="courbe">
    <div class="axe-y num" aria-hidden="true"><span v-for="g in graduations" :key="g" :style="{ top: `${py(g)}%` }">{{ axe(g) }}</span></div>
    <div
      ref="zone" class="zone" tabindex="0" role="group" aria-label="Courbe. Utilisez les flèches gauche et droite pour lire chaque valeur."
      @pointerdown="appuyer" @pointermove="survol = position($event)" @pointerup="relacher" @pointercancel="annuler"
      @pointerleave="ancre === null && (survol = null)" @keydown="touche" @blur="survol = null"
    >
      <i v-for="g in graduations" :key="g" class="grille" :class="{ zero: g === 0 }" :style="{ top: `${py(g)}%` }" />
      <i v-if="brosse" class="brosse" :style="{ left: `${px(brosse[0])}%`, width: `${px(brosse[1]) - px(brosse[0])}%` }" />
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <path :d="trace" :class="{ pale: brosse }" />
        <path v-if="brosse" :d="trace" :style="{ clipPath: `inset(-10% ${100 - px(brosse[1])}% -10% ${px(brosse[0])}%)` }" />
      </svg>
      <template v-if="lu">
        <i class="curseur" :style="{ left: `${lu.x}%` }" />
        <i v-if="lu.point" class="point" :style="{ left: `${lu.x}%`, top: `${lu.y}%` }" />
        <span class="bulle num" :style="{ left: `${lu.x}%`, transform: `translateX(${-lu.x}%)` }"><b>{{ lu.texte }}</b> {{ lu.nom }}</span>
      </template>
    </div>
    <div class="axe-x petit" aria-hidden="true"><span v-for="r in reperes" :key="r.i" :style="{ left: `${px(r.i)}%` }">{{ r.nom }}</span></div>
    <p class="cache" aria-live="polite">{{ lu ? `${lu.nom} : ${lu.texte}` : '' }}</p>
  </div>
</template>

<style scoped>
.courbe { display: grid; grid-template-columns: 58px minmax(0, 1fr); padding-top: 26px; }
.axe-y { position: relative; color: var(--gris); font-size: 13px; }
.axe-y span { position: absolute; right: 12px; transform: translateY(-50%); white-space: nowrap; }
.zone { position: relative; height: 240px; margin-right: 14px; cursor: crosshair; touch-action: pan-y; user-select: none; }
.grille { position: absolute; inset-inline: 0; height: 1px; background: var(--trait); }
.grille.zero { background: var(--champ); }
svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
path { fill: none; stroke: var(--s1); stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; vector-effect: non-scaling-stroke; transition: opacity .2s; }
.pale { opacity: .3; }
.brosse { position: absolute; inset-block: 0; background: color-mix(in oklab, var(--s1) 13%, transparent); }
.curseur { position: absolute; inset-block: 0; width: 1px; background: var(--champ); }
.point { position: absolute; width: 12px; height: 12px; margin: -6px; border-radius: 50%; background: var(--s1); border: 2px solid var(--surface); }
.bulle { position: absolute; bottom: calc(100% + 2px); padding: 2px 8px; border-radius: 6px; background: var(--encre); color: var(--fond); font-size: 14px; white-space: nowrap; pointer-events: none; }
.axe-x { position: relative; grid-column: 2; height: 24px; margin: 8px 14px 0 0; color: var(--gris); font-size: 13px; }
.axe-x span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
@media (max-width: 480px) { .courbe { grid-template-columns: 50px minmax(0, 1fr); } .zone { height: 200px; } }
</style>
