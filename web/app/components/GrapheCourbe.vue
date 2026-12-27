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
/* L'aire hachurée est découpée dans un bloc de la page : dans le dessin, étiré à la largeur, les hachures se déformeraient. */
const aires = computed(() => role === 'mean' ? [] : morceaux.value.filter(m => m.length > 1).map(m =>
  `polygon(${[...m.map(i => `${px(i).toFixed(2)}% ${py(vu.value[i + 4]!).toFixed(2)}%`), `${px(m.at(-1)!).toFixed(2)}% ${zero.value}%`, `${px(m[0]!).toFixed(2)}% ${zero.value}%`].join(',')})`))
const fantome = computed(() => avant.value ? ligne(periodes.map((_, i) => i).filter(i => i >= avant.value![0] && i <= avant.value![1] && valeurs[i] !== null), choix![0] - avant.value[0]) : '')
const axe = (v: number) => role === 'rate' ? `${nombre(v * 100)}\u00a0%` : court(v)
const reperes = computed(() => {
  const [de, a] = fenetre.value, noms = periodesCourtes(periodes, unite)
  const saut = Math.ceil((a - de + 1) / (noms[0]!.length > 6 ? 4 : 6))
  return noms.map((nom, i) => ({ i, nom })).filter(r => r.i >= de && r.i <= a && (r.i - de) % saut === 0)
})
const zone = useTemplateRef('zone')
const survol = ref<number | null>(null)
const ancre = ref<number | null>(null)
const brosse = computed<[number, number] | null>(() =>
  ancre.value !== null && survol.value !== null && ancre.value !== survol.value
    ? [Math.min(ancre.value, survol.value), Math.max(ancre.value, survol.value)] : agrandi.value ? null : choix)
/* Le morceau lu ou choisi reste vif, le reste de la courbe pâlit. */
const foyer = computed<[number, number] | null>(() => {
  if (brosse.value || survol.value === null) return brosse.value
  const large = Math.max(1, (fenetre.value[1] - fenetre.value[0]) / 14)
  return [survol.value - large, survol.value + large]
})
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
      <div class="aires" aria-hidden="true"><i v-for="(a, i) in aires" :key="i" :style="{ clipPath: a }" /></div>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <path class="passe" fill="none" :d="fantome" />
        <path fill="none" :d="trace" :class="{ pale: foyer }" />
        <path v-if="foyer" class="vif" fill="none" :d="trace" :style="{ clipPath: `inset(-10% ${100 - px(foyer[1])}% -10% ${px(foyer[0])}%)` }" />
      </svg>
      <template v-if="lu">
        <i class="curseur" :style="{ left: `${lu.x}%` }" />
        <i v-if="lu.point" class="point" :style="{ left: `${lu.x}%`, top: `${lu.y}%` }" />
        <span class="bulle num" :style="{ left: `${lu.x}%`, transform: `translateX(${-lu.x}%)` }"><b>{{ lu.texte }}</b><template v-if="lu.passe"><br>{{ lu.passe }}</template></span>
        <span class="date" :style="{ left: `${lu.x}%`, transform: `translateX(${-lu.x}%)` }"><Transition name="roule"><span :key="n > 60 ? '' : lu.nom">{{ lu.nom }}</span></Transition></span>
      </template>
    </div>
    <div class="axe-x petit" aria-hidden="true"><span v-for="r in reperes" :key="r.i" :class="{ couvert: lu && Math.abs(px(r.i) - lu.x) < 13 }" :style="{ left: `${px(r.i)}%` }">{{ r.nom }}</span></div>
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
/* Fond en points, fondu vers les quatre bords. */
.zone::before { content: ''; position: absolute; inset: 0; background: radial-gradient(circle, var(--champ) 1px, transparent 1.4px) 0 0 / 16px 16px; opacity: .45; mask: linear-gradient(90deg, transparent, #000 18% 82%, transparent), linear-gradient(transparent, #000 22% 78%, transparent); mask-composite: intersect; }
.zone { position: relative; height: clamp(230px, 27vw, 320px); margin-right: 14px; cursor: crosshair; touch-action: pan-y; user-select: none; }
.grille { position: absolute; inset-inline: 0; height: 1px; background: var(--trait); }
.grille.zero { background: var(--champ); }
/* La courbe se trace de gauche à droite, une fois. Le cadre coupe ce qui sort pendant l'agrandissement. */
.zone svg { position: absolute; inset: 0; width: 100%; height: 100%; clip-path: inset(-6px -6px -6px -6px); }
.zone svg, .aires { animation: tracer 1.1s var(--revele); }
@keyframes tracer { from { clip-path: inset(-6px 100% -6px -6px); } }
.zone path { stroke: var(--s1); stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; vector-effect: non-scaling-stroke; transition: opacity .2s; }
.aires, .aires i { position: absolute; inset: 0; }
.aires i { color: var(--s1); background: var(--hachures); opacity: .5; mask: linear-gradient(#000, #0000004d); }
.zone .passe { stroke: var(--gris); stroke-width: 2; stroke-dasharray: 5 5; }
.pale { opacity: .3; }
.brosse { position: absolute; inset-block: 0; background: color-mix(in oklab, var(--s1) 13%, transparent); }
/* Le viseur glisse d'une valeur à l'autre et se fond à ses deux bouts. */
.curseur, .point, .bulle, .date { transition: left .16s var(--sortie), top .16s var(--sortie), transform .16s var(--sortie); animation: poindre .16s; }
.zone .vif { transition: clip-path .16s var(--sortie); }
@keyframes poindre { from { opacity: 0; } }
.curseur { position: absolute; inset-block: 0; width: 2px; margin-left: -1px; background: linear-gradient(transparent, var(--s1) 14% 86%, transparent); }
.point { position: absolute; width: 12px; height: 12px; margin: -6px; border-radius: 50%; background: var(--s1); border: 2px solid var(--surface); box-shadow: 0 0 0 6px color-mix(in oklab, var(--s1) 24%, transparent); }
.bulle { position: absolute; z-index: 1; bottom: calc(100% + 2px); padding: 2px 8px; border-radius: 6px; background: var(--encre); color: var(--fond); font-size: 14px; white-space: nowrap; pointer-events: none; }
.date { position: absolute; z-index: 1; top: calc(100% + 6px); display: grid; overflow: hidden; padding: 2px 10px; border-radius: 99px; background: var(--s1); color: var(--fond); font-size: 13px; font-weight: 600; white-space: nowrap; pointer-events: none; }
.date > * { grid-area: 1 / 1; }
.roule-enter-active, .roule-leave-active { transition: transform .2s var(--sortie), opacity .2s; }
.roule-enter-from { opacity: 0; transform: translateY(100%); }
.roule-leave-to { opacity: 0; transform: translateY(-100%); }
.axe-x { position: relative; grid-column: 2; height: 24px; margin: 8px 14px 0 0; color: var(--gris); font-size: 13px; }
.axe-x span { position: absolute; transform: translateX(-50%); white-space: nowrap; transition: opacity .15s; }
.axe-x .couvert { opacity: 0; }
.suite { grid-column: 1 / -1; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 24px; margin-top: 10px; }
.legende { display: flex; flex-wrap: wrap; gap: 2px 20px; }
.legende span { display: inline-flex; align-items: center; gap: 8px; }
.legende i { width: 24px; border-top: 3px solid var(--s1); }
.legende .pointille { border-top: 2px dashed var(--gris); }
@media (max-width: 480px) { .courbe { grid-template-columns: 50px minmax(0, 1fr); } }
</style>
