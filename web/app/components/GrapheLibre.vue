<script setup lang="ts">
/* Le dessin du créateur : colonnes, courbes, barres ou anneau, d'une à six séries. Un seul axe, toujours. */
const { trace: t, ecrire, cliquable = false } = defineProps<{ trace: TraceLibre, ecrire: (v: number) => string, cliquable?: boolean }>()
const emit = defineEmits<{ ouvrir: [k: number, s: number] }>()
const zone = useTemplateRef('zone'), taille = useTaille(() => zone.value)
const H = 330, PIED = 28, HAUT = 14
const S = computed(() => t.series.length), N = computed(() => t.noms.length)
const empile = computed(() => empilable(t)), temps = computed(() => t.axe.id === 't')
const couleur = (n: number) => n < 0 ? 'var(--champ)' : `var(--s${n % 6 + 1})`
const teinteDe = (k: number, s: number) => t.forme === 'parts' ? couleur(k) : S.value === 1 && (t.series[0]!.valeurs[k] ?? 0) < 0 ? 'var(--s2)' : couleur(t.series[s]!.teinte)

/* Chaque marque a un rang : place × séries + série. */
const { actif, touche } = useLecture(() => N.value * S.value, () => S.value, i => emit('ouvrir', Math.floor(i / S.value), i % S.value))
const lu = computed(() => {
  if (actif.value === null) return cliquable ? 'Passez sur le graphique pour lire un chiffre, cliquez pour voir ses lignes.' : 'Passez sur le graphique pour lire un chiffre.'
  const k = Math.floor(actif.value / S.value), s = actif.value % S.value, v = t.series[s]?.valeurs[k]
  return `${[t.noms[k], ...(t.serie ? [t.series[s]!.nom] : [])].join(', ')} : ${v == null ? 'aucune ligne' : ecrire(v)}${t.forme === 'parts' && v != null ? `, ${enPourcent(v / total.value)} du total` : ''}`
})
const total = computed(() => t.series[0]?.valeurs.reduce<number>((a, b) => a + (b ?? 0), 0) || 1)

const cumul = computed(() => t.noms.map((_, k) => t.series.reduce((s, x) => s + (x.valeurs[k] ?? 0), 0)))
const crans = computed(() => {
  const v = empile.value && t.forme !== 'courbe' ? cumul.value : t.series.flatMap(s => s.valeurs.filter(x => x !== null))
  return graduer(Math.min(0, ...v), Math.max(0, ...v))
})
const etendue = computed(() => (crans.value.at(-1)! - crans.value[0]!) || 1)
const ecrireCran = (c: number) => t.mesure.role === 'rate' ? enPourcentRond(c) : court(c)
const marge = computed(() => Math.max(...crans.value.map(c => ecrireCran(c).length)) * 8 + 12)
const large = computed(() => taille.value.l - marge.value - 8)
const y = (v: number) => H - PIED - (v - crans.value[0]!) / etendue.value * (H - PIED - HAUT)
const x = (k: number) => marge.value + (t.forme === 'courbe' ? k / Math.max(1, N.value - 1) : (k + 0.5) / N.value) * large.value
const saut = computed(() => Math.max(1, Math.ceil(N.value * (Math.max(...t.noms.map(n => n.length)) * 8 + 14) / large.value)))
/* Colonnes, en pixels. */
const colonnes = computed(() => {
  const pas = large.value / N.value, l = Math.min(64, pas * 0.76)
  return t.noms.flatMap((_, k) => {
    let pose = 0
    return t.series.flatMap((s, i) => {
      const v = s.valeurs[k]
      if (v == null) return []
      const de = empile.value ? pose : Math.min(0, v), a = empile.value ? pose += v : Math.max(0, v), bande = l / (empile.value ? 1 : S.value)
      return [{ k, i, x: x(k) - l / 2 + (empile.value ? 0 : i * bande), l: Math.max(1, bande - (empile.value || S.value === 1 ? 0 : 1)), y: y(a), h: Math.max(v ? 1 : 0, y(de) - y(a) - (empile.value && S.value > 1 ? 1.5 : 0)) }]
    })
  })
})
const courbes = computed(() => t.series.map(s => s.valeurs.map((v, k) => v === null ? '' : `${s.valeurs[k - 1] == null ? 'M' : 'L'}${x(k).toFixed(1)} ${y(v).toFixed(1)}`).join('')))
/* Barres couchées, en pour cent. */
const place = (v: number) => (v - crans.value[0]!) / etendue.value * 100
const morceaux = (k: number) => {
  let pose = 0
  return t.series.flatMap((s, i) => {
    const v = s.valeurs[k]
    if (v == null) return []
    const de = empile.value ? pose : Math.min(0, v), a = empile.value ? pose += v : Math.max(0, v)
    return [{ i, v, de: place(de), l: place(a) - place(de) }]
  })
}
/* Anneau. */
const arcs = computed(() => {
  let ici = 0
  return t.noms.map((_, k) => {
    const p = (t.series[0]!.valeurs[k] ?? 0) / total.value, debut = ici
    ici += p
    return { k, p, debut }
  })
})
const TOUR = 2 * Math.PI * 78

function viser(e: PointerEvent) {
  const cible = (e.target as HTMLElement).closest<HTMLElement>('[data-m]')
  if (cible) return void (actif.value = +cible.dataset.m!)
  if (t.forme !== 'courbe' || !taille.value.l) return
  // Sur une courbe, le point le plus proche.
  const r = zone.value!.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top
  const k = Math.min(N.value - 1, Math.max(0, Math.round((px - marge.value) / large.value * (N.value - 1))))
  const s = t.series.map((x, i) => ({ i, d: x.valeurs[k] == null ? Infinity : Math.abs(y(x.valeurs[k]!) - py) })).sort((a, b) => a.d - b.d)[0]!
  actif.value = s.d === Infinity ? null : k * S.value + s.i
}
const cliquer = (e: MouseEvent) => {
  viser(e as PointerEvent)
  if (actif.value !== null) emit('ouvrir', Math.floor(actif.value / S.value), actif.value % S.value)
}
const vise = (k: number, s: number) => actif.value === k * S.value + s
const pale = (k: number, s: number) => actif.value !== null && !vise(k, s)
</script>

<template>
  <div class="libre">
    <ul v-if="S > 1" class="legende" aria-label="Légende"><li v-for="s in t.series" :key="s.nom"><i :style="{ background: couleur(s.teinte) }" />{{ s.nom }}</li></ul>
    <p class="lu num" aria-live="polite">{{ lu }}</p>
    <div
      ref="zone" class="zone" :class="{ cliquable }" tabindex="0" role="group" aria-label="Graphique. Les flèches lisent chaque valeur, Entrée ouvre ses lignes." @keydown="touche" @blur="actif = null"
      @pointermove="viser" @pointerleave="$event.pointerType === 'touch' || (actif = null)" @click="cliquer"
    >
      <div v-if="t.forme === 'parts'" class="parts">
        <svg viewBox="0 0 200 200" aria-hidden="true"><circle v-for="a in arcs" :key="a.k" cx="100" cy="100" r="78" :data-m="a.k" :class="{ pale: pale(a.k, 0) }" :stroke="couleur(a.k)" :stroke-dasharray="`${Math.max(0.5, a.p * TOUR - 2)} ${TOUR}`" :stroke-dashoffset="-a.debut * TOUR" transform="rotate(-90 100 100)" /></svg>
        <ul>
          <li v-for="a in arcs" :key="a.k" :data-m="a.k" :class="{ vise: vise(a.k, 0) }"><i :style="{ background: couleur(a.k) }" /><span>{{ t.noms[a.k] }}</span><strong class="num">{{ enPourcent(a.p) }}</strong><span class="muet num">{{ ecrire(t.series[0]!.valeurs[a.k]!) }}</span></li>
        </ul>
      </div>
      <ul v-else-if="!temps" class="couchees">
        <li v-for="(nom, k) in t.noms" :key="nom">
          <span class="nom">{{ nom }}</span>
          <span class="piste" :class="{ empile: empile || S === 1 }" :style="empile || S === 1 ? undefined : { height: `${S * 9 + 6}px` }" aria-hidden="true">
            <i v-for="m in morceaux(k)" :key="m.i" :data-m="k * S + m.i" :class="{ pale: pale(k, m.i) }" :style="{ left: `${m.de}%`, width: `calc(${m.l}% - ${empile && S > 1 ? 2 : 0}px)`, background: teinteDe(k, m.i), ...(empile || S === 1 ? {} : { top: `${3 + m.i * 9}px`, height: '8px' }) }" />
            <b v-if="crans[0]! < 0" :style="{ left: `${place(0)}%` }" />
          </span>
          <strong v-if="S === 1 || empile" class="num">{{ cumul[k] === undefined ? '' : ecrire(cumul[k]!) }}</strong>
        </li>
      </ul>
      <svg v-else-if="taille.l" :width="taille.l" :height="H" aria-hidden="true">
        <g class="axe"><template v-for="c in crans" :key="c"><line :x1="marge" :x2="taille.l" :y1="y(c)" :y2="y(c)" :class="{ zero: c === 0 }" /><text :x="marge - 8" :y="y(c)" dy=".33em" text-anchor="end">{{ ecrireCran(c) }}</text></template></g>
        <template v-for="(nom, k) in t.noms" :key="k"><text v-if="k % saut === 0" :x="x(k)" :y="H - 6" :text-anchor="t.forme === 'courbe' && !k ? 'start' : t.forme === 'courbe' && k === N - 1 ? 'end' : 'middle'">{{ nom }}</text></template>
        <template v-if="t.forme === 'courbe'">
          <path v-for="(d, i) in courbes" :key="i" :d="d" :stroke="couleur(t.series[i]!.teinte)" />
          <template v-for="(s, i) in t.series" :key="s.nom"><template v-for="(v, k) in s.valeurs" :key="k"><circle v-if="v !== null && (vise(k, i) || (s.valeurs[k - 1] == null && s.valeurs[k + 1] == null))" :cx="x(k)" :cy="y(v)" :r="vise(k, i) ? 6 : 4" :fill="couleur(s.teinte)" /></template></template>
        </template>
        <rect v-for="c in colonnes" v-else :key="`${c.k}-${c.i}`" :data-m="c.k * S + c.i" :x="c.x" :y="c.y" :width="c.l" :height="c.h" :rx="Math.min(3, c.l / 3)" :fill="teinteDe(c.k, c.i)" :class="{ pale: pale(c.k, c.i) }" />
      </svg>
    </div>
  </div>
</template>

<style scoped>
ul { margin: 0; padding: 0; list-style: none; }
.legende { display: flex; flex-wrap: wrap; gap: 6px 20px; margin-bottom: 10px; }
.legende li { display: inline-flex; align-items: center; gap: 8px; text-align: left; }
.legende i, .parts li i { width: 14px; height: 14px; border-radius: 4px; }
.lu { min-height: 28px; margin-bottom: 10px; font-weight: 600; text-align: left; }
.zone { min-height: 60px; border-radius: 8px; }
.cliquable :is([data-m], path) { cursor: pointer; }
svg { display: block; overflow: visible; }
.axe line { stroke: var(--trait); }
.axe .zero { stroke: var(--champ); }
text { font-size: 14px; fill: var(--gris); font-variant-numeric: tabular-nums; }
path { fill: none; stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; }
svg > circle { stroke: var(--fond); stroke-width: 2; }
:is(rect, .piste i, .parts circle) { transition: opacity .15s; }
.pale { opacity: .45; }
.couchees li { display: grid; grid-template-columns: minmax(110px, 1fr) minmax(0, 3.4fr) minmax(110px, auto); align-items: center; gap: 4px 18px; min-height: 42px; padding: 2px 10px; border-radius: 10px; text-align: left; }
.couchees li:hover { background: var(--brume); }
.couchees strong { text-align: right; }
.piste { position: relative; height: 24px; }
.piste i { position: absolute; min-width: 2px; border-radius: 3px; }
.piste.empile i { inset-block: 0; }
.piste b { position: absolute; inset-block: -3px; border-left: 1.5px solid var(--champ); }
.parts { display: grid; grid-template-columns: minmax(180px, 300px) minmax(0, 520px); align-items: center; gap: 24px clamp(24px, 5vw, 72px); }
.parts circle { fill: none; stroke-width: 34; }
.parts li { display: grid; grid-template-columns: 14px minmax(0, 1fr) auto minmax(110px, auto); align-items: center; gap: 12px; min-height: 44px; padding: 0 10px; border-radius: 10px; text-align: left; }
.parts li > .muet { text-align: right; }
.parts li.vise { background: var(--brume); }
@media (max-width: 700px) {
  .couchees li { grid-template-columns: minmax(0, 1fr) auto; padding-block: 8px; }
  .piste { grid-area: 2 / 1 / auto / span 2; }
  .parts { grid-template-columns: minmax(0, 1fr); justify-items: center; }
  .parts svg { width: 220px; }
  .parts ul { width: 100%; }
}
</style>
