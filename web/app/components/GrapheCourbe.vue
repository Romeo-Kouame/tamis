<script setup lang="ts">
/* Courbe dans le temps. Glisser choisit une période ; agrandie, elle se compare à la précédente. Au clavier, les flèches lisent les valeurs. */
import { ZoomIn, ZoomOut } from '@lucide/vue'

const { valeurs, periodes, unite, role, choix, ecrire } = defineProps<{
  valeurs: (number | null)[], periodes: string[], unite: string | null, role: Role
  choix: [number, number] | null, ecrire: (v: number) => string
}>()
const emit = defineEmits<{ choisir: [[number, number] | null] }>()

const n = computed(() => periodes.length)
const demande = ref(false)
const zoomable = computed(() => !!choix && choix[1] - choix[0] > 0 && choix[1] - choix[0] < n.value - 1)
const agrandi = computed(() => demande.value && zoomable.value)
const fenetre = computed<[number, number]>(() => agrandi.value ? choix! : [0, Math.max(1, n.value - 1)])
/* La période juste avant, de même durée, si le fichier remonte assez loin. */
const avant = computed(() => agrandi.value ? periodeAvant(choix) : null)

const graduations = computed(() => {
  const [de, a] = fenetre.value
  const v = [...valeurs.slice(de, a + 1), ...(avant.value ? valeurs.slice(avant.value[0], avant.value[1] + 1) : [])].filter(x => x !== null)
  if (!v.length) return [0, 1]
  // Une moyenne peut varier loin de zéro ; un total ou une part se lit depuis zéro.
  return graduer(role === 'mean' ? Math.min(...v) : Math.min(0, ...v), role === 'mean' ? Math.max(...v) : Math.max(0, ...v))
})
/* Échelles et points glissent ensemble : bas, haut, début, fin, puis une valeur par période. */
const vu = useGlisse(() => [graduations.value[0]!, graduations.value.at(-1)!, ...fenetre.value, ...valeurs.map(v => v ?? 0)])
const px = (i: number) => (i - vu.value[2]!) / ((vu.value[3]! - vu.value[2]!) || 1) * 100
const py = (v: number) => (1 - (v - vu.value[0]!) / ((vu.value[1]! - vu.value[0]!) || 1)) * 100
/* Une période sans valeur coupe la courbe. */
const morceaux = computed(() => {
  const sortie: number[][] = []
  valeurs.forEach((v, i) => v !== null && (i && valeurs[i - 1] !== null ? sortie.at(-1)!.push(i) : sortie.push([i])))
  return sortie
})
const ligne = (m: number[], saut = 0) => m.map((i, k) => `${k ? 'L' : 'M'}${px(i + saut).toFixed(2)} ${py(vu.value[i + 4]!).toFixed(2)}`).join('')
const trace = computed(() => morceaux.value.map(m => ligne(m)).join(''))
const zero = computed(() => Math.min(100, Math.max(0, py(0))).toFixed(2))
const aire = computed(() => role === 'mean' ? '' : morceaux.value.map(m => `${ligne(m)}V${zero.value}H${px(m[0]!).toFixed(2)}Z`).join(''))
const fantome = computed(() => avant.value ? ligne(periodes.map((_, i) => i).filter(i => i >= avant.value![0] && i <= avant.value![1] && valeurs[i] !== null), choix![0] - avant.value[0]) : '')
const axe = (v: number) => role === 'rate' ? `${nombre(v * 100)}\u00a0%` : court(v)
const reperes = computed(() => {
  const [de, a] = fenetre.value, saut = Math.ceil((a - de + 1) / 6)
  return periodes.map((p, i) => ({ i, nom: periode(p, unite, true) })).filter(r => r.i >= de && r.i <= a && (r.i - de) % saut === 0)
})
const degrade = useId()

const zone = useTemplateRef('zone')
const survol = ref<number | null>(null)
const ancre = ref<number | null>(null)
const brosse = computed<[number, number] | null>(() =>
  ancre.value !== null && survol.value !== null && ancre.value !== survol.value
    ? [Math.min(ancre.value, survol.value), Math.max(ancre.value, survol.value)] : agrandi.value ? null : choix)
const position = (e: PointerEvent) => {
  const r = zone.value!.getBoundingClientRect(), [de, a] = fenetre.value
  return Math.min(a, Math.max(de, Math.round(de + (e.clientX - r.left) / r.width * (a - de))))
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
  const i = survol.value, [de, a] = fenetre.value
  if (e.key === 'ArrowRight') survol.value = i === null ? de : Math.min(a, i + 1)
  else if (e.key === 'ArrowLeft') survol.value = i === null ? a : Math.max(de, i - 1)
  else if (e.key === 'Escape') survol.value = null
  else return
  e.preventDefault()
}
const lu = computed(() => {
  const i = survol.value
  if (i === null) return null
  const v = valeurs[i], passe = avant.value ? i - choix![0] + avant.value[0] : null
  return {
    x: px(i), y: v == null ? 100 : py(v), nom: periode(periodes[i]!, unite), texte: v == null ? 'Aucune donnée' : ecrire(v), point: v != null,
    passe: passe === null || valeurs[passe] == null ? '' : `${ecrire(valeurs[passe]!)} ${periode(periodes[passe]!, unite)}`,
  }
})
const nomDe = (p: [number, number]) => `${periode(periodes[p[0]]!, unite)} à ${periode(periodes[p[1]]!, unite)}`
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
        <linearGradient :id="degrade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" /><stop offset="1" class="bas" /></linearGradient>
        <path class="aire" :d="aire" :fill="`url(#${degrade})`" />
        <path class="passe" fill="none" :d="fantome" />
        <path fill="none" :d="trace" :class="{ pale: brosse }" />
        <path v-if="brosse" fill="none" :d="trace" :style="{ clipPath: `inset(-10% ${100 - px(brosse[1])}% -10% ${px(brosse[0])}%)` }" />
      </svg>
      <template v-if="lu">
        <i class="curseur" :style="{ left: `${lu.x}%` }" />
        <i v-if="lu.point" class="point" :style="{ left: `${lu.x}%`, top: `${lu.y}%` }" />
        <span class="bulle num" :style="{ left: `${lu.x}%`, transform: `translateX(${-lu.x}%)` }"><b>{{ lu.texte }}</b> {{ lu.nom }}<template v-if="lu.passe"><br>{{ lu.passe }}</template></span>
      </template>
    </div>
    <div class="axe-x petit" aria-hidden="true"><span v-for="r in reperes" :key="r.i" :style="{ left: `${px(r.i)}%` }">{{ r.nom }}</span></div>
    <div v-if="zoomable" class="suite">
      <button class="lien" type="button" :aria-pressed="demande" @click="demande = !demande">
        <component :is="agrandi ? ZoomOut : ZoomIn" :size="20" :stroke-width="1.75" aria-hidden="true" />{{ agrandi ? 'Revoir toute la durée' : periodeAvant(choix) ? 'Agrandir et comparer à la période précédente' : 'Agrandir cette période' }}
      </button>
      <p v-if="agrandi" class="legende petit"><span><i />{{ nomDe(choix!) }}</span><span v-if="avant"><i class="pointille" />{{ nomDe(avant) }}</span><span v-else class="muet">Le fichier ne remonte pas assez loin pour comparer.</span></p>
    </div>
    <p class="cache" aria-live="polite">{{ lu ? `${lu.nom} : ${lu.texte}${lu.passe ? `, contre ${lu.passe}` : ''}` : '' }}</p>
  </div>
</template>

<style scoped>
.courbe { display: grid; grid-template-columns: 58px minmax(0, 1fr); padding-top: 30px; }
.axe-y { position: relative; color: var(--gris); font-size: 13px; }
.axe-y span { position: absolute; right: 12px; transform: translateY(-50%); white-space: nowrap; }
.zone { position: relative; height: clamp(230px, 27vw, 320px); margin-right: 14px; cursor: crosshair; touch-action: pan-y; user-select: none; }
.grille { position: absolute; inset-inline: 0; height: 1px; background: var(--trait); }
.grille.zero { background: var(--champ); }
/* La courbe se trace de gauche à droite, une fois. Le cadre coupe ce qui sort pendant l'agrandissement. */
.zone svg { position: absolute; inset: 0; width: 100%; height: 100%; clip-path: inset(-6px -6px -6px -6px); animation: tracer .9s var(--sortie); }
@keyframes tracer { from { clip-path: inset(-6px 100% -6px -6px); } }
.zone path { stroke: var(--s1); stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; vector-effect: non-scaling-stroke; transition: opacity .2s; }
.zone .aire { stroke: none; }
stop { stop-color: var(--s1); stop-opacity: .26; }
stop.bas { stop-opacity: .02; }
.zone .passe { stroke: var(--gris); stroke-width: 2; stroke-dasharray: 5 5; }
.pale { opacity: .3; }
.brosse { position: absolute; inset-block: 0; background: color-mix(in oklab, var(--s1) 13%, transparent); }
.curseur { position: absolute; inset-block: 0; width: 1px; background: var(--champ); }
.point { position: absolute; width: 12px; height: 12px; margin: -6px; border-radius: 50%; background: var(--s1); border: 2px solid var(--surface); }
.bulle { position: absolute; z-index: 1; bottom: calc(100% + 2px); padding: 2px 8px; border-radius: 6px; background: var(--encre); color: var(--fond); font-size: 14px; white-space: nowrap; pointer-events: none; }
.axe-x { position: relative; grid-column: 2; height: 24px; margin: 8px 14px 0 0; color: var(--gris); font-size: 13px; }
.axe-x span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
.suite { grid-column: 1 / -1; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 24px; margin-top: 10px; }
.suite .lien { margin: 0; }
.legende { display: flex; flex-wrap: wrap; gap: 2px 20px; }
.legende span { display: inline-flex; align-items: center; gap: 8px; }
.legende i { width: 24px; border-top: 3px solid var(--s1); }
.legende .pointille { border-top: 2px dashed var(--gris); }
@media (max-width: 480px) { .courbe { grid-template-columns: 50px minmax(0, 1fr); } }
</style>
