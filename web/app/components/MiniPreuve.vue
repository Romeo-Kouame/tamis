<script setup lang="ts">
/* Un aperçu de la preuve à côté de chaque décision : tendance, comparaison ou lien, avec les vraies valeurs. Le texte et le tableau de bord disent la même chose. */
const { cube, resultat, decision } = defineProps<{ cube: Cube, resultat: Resultat, decision: Decision }>()
const L = 320, H = 132

const mesure = [EFFECTIF, ...cube.measures].find(m => m.id === decision.filter.measure)
const dimension = cube.dimensions.find(d => d.id === decision.filter.dimension)
const paire = lienProuve(resultat, decision)
const VIDE: Choix = { valeurs: {}, periode: null }
const place = (v: number[], avecZero: boolean) => {
  const bas = Math.min(...v, ...(avecZero ? [0] : [])), haut = Math.max(...v, ...(avecZero ? [0] : []))
  return (x: number) => (x - bas) / (haut - bas || 1)
}

const points = (() => {
  const e = resultat.dashboard.sample
  if (!paire || !e) return []
  const [x, y] = paire.map(id => e.v[e.measures.findIndex(m => m.id === id)]!) as [(number | null)[], (number | null)[]]
  const gardes = x.flatMap((v, i) => v === null || y[i] == null ? [] : [[v, y[i]!] as const])
  const px = place(gardes.map(g => g[0]), false), py = place(gardes.map(g => g[1]), false)
  return gardes.map(g => ({ x: 5 + px(g[0]) * (L - 10), y: H - 5 - py(g[1]) * (H - 10), perte: g[1] < 0 }))
})()

const barres = (() => {
  if (paire || !mesure || !dimension) return []
  const v = [...regrouper(cube, mesure.id, dimension.id, VIDE)].flatMap(([i, g]) => {
    const n = valeurDe(mesure.role, g)
    return n === null || i === dimension.empty ? [] : [{ nom: dimension.values[i!]!.label, n }]
  }).sort((a, b) => b.n - a.n).slice(0, 12)
  const p = place(v.map(b => b.n), true), zero = p(0), pas = L / v.length
  return v.map((b, k) => ({ ...b, vise: b.nom === decision.filter.value, x: k * pas + pas * 0.1, l: pas * 0.8, y: H - Math.max(p(b.n), zero) * H, h: Math.max(2, Math.abs(p(b.n) - zero) * H) }))
})()

const courbe = (() => {
  if (paire || dimension || !mesure || cube.periods.length < 3) return ''
  const g = regrouper(cube, mesure.id, 't', VIDE)
  const v = cube.periods.map((_, i) => valeurDe(mesure.role, g.get(i)) ?? (mesure.role === 'sum' ? 0 : null)).flatMap((n, i) => n === null ? [] : [[i, n] as const])
  const p = place(v.map(x => x[1]), mesure.role === 'sum')
  return v.map(([i, n], k) => `${k ? 'L' : 'M'}${(i / (cube.periods.length - 1) * L).toFixed(1)} ${(H - 4 - p(n) * (H - 10)).toFixed(1)}`).join('')
})()

const legende = paire
  ? 'Un point par ligne'
  : barres.length ? `Par ${dimension!.label.toLowerCase()}${barres.some(b => b.vise) ? `, ${decision.filter.value} en évidence` : ''}` : courbe ? `De ${periode(cube.periods[0]!, cube.period)} à ${periode(cube.periods.at(-1)!, cube.period)}` : ''
</script>

<template>
  <figure v-if="points.length || barres.length || courbe" class="mini" aria-hidden="true">
    <svg :viewBox="`0 0 ${L} ${H}`">
      <circle v-for="(p, i) in points" :key="i" :cx="p.x" :cy="p.y" r="2.6" :class="{ perte: p.perte }" />
      <rect v-for="(b, i) in barres" :key="b.nom" :x="b.x" :y="b.y" :width="b.l" :height="b.h" rx="3" :class="{ vise: b.vise }" :style="{ '--n': i }" />
      <template v-if="courbe"><path class="aire" :d="`${courbe}V${H}H0Z`" /><path class="trait" :d="courbe" pathLength="1" /></template>
    </svg>
    <figcaption class="muet petit">{{ legende }}</figcaption>
  </figure>
</template>

<style scoped>
.mini { margin: 0; display: grid; gap: 10px; }
svg { width: 100%; height: auto; overflow: visible; }
circle { fill: var(--s1); fill-opacity: .55; }
circle.perte { fill: var(--s2); }
rect { fill: color-mix(in oklab, var(--s1) 34%, var(--surface)); }
rect.vise { fill: var(--action); }
.aire { fill: color-mix(in oklab, var(--s1) 14%, transparent); }
.trait { fill: none; stroke: var(--s1); stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; }
</style>
