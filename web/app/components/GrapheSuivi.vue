<script setup lang="ts">
/* Le groupe suivi, en couleur, face au reste du fichier, en gris. Si les deux bougent ensemble, cela se voit d'un coup d'œil. */
const { points, segment } = defineProps<{ points: PointSuivi[], segment: string }>()
const boite = useTemplateRef('boite'), taille = useTaille(() => boite.value)
const H = 210, HAUT = 18, BAS = 176
const vue = computed(() => {
  const l = taille.value.l
  if (!l) return null
  const valeurs = points.flatMap(p => [p.groupe, p.reste]).filter(v => v !== null)
  const min = Math.min(...valeurs), etendue = Math.max(...valeurs) - min || 1
  const texte = Math.max(...points.flatMap(p => [p.texte.length, p.texteReste.length])) * 8.6 + 14
  const x = (i: number) => texte + i * (l - 2 * texte) / (points.length - 1), y = (v: number) => BAS - 14 - (v - min) / etendue * (BAS - HAUT - 28)
  const trace = (cle: 'groupe' | 'reste') => points.flatMap((p, i) => p[cle] === null ? [] : [{ x: x(i), y: y(p[cle]) }])
  const bouts = [0, points.length - 1].map((i, cote) => {
    const p = points[i]!, ecarts = p.groupe !== null && p.reste !== null ? ecarter(y(p.groupe), y(p.reste), 20, HAUT, BAS) : [p.groupe, p.reste].map(v => v === null ? 0 : y(v))
    return { p, x: x(i) + (cote ? 12 : -12), ancre: cote ? 'start' : 'end', groupe: ecarts[0]!, reste: ecarts[1]! }
  })
  // Un nom de mois sur trois quand la place manque ; le premier et le dernier restent toujours.
  const pas = Math.ceil(points.length * 96 / l)
  const noms = points.map((p, i) => ({ nom: p.nom, x: x(i), ancre: i === 0 ? 'start' : i === points.length - 1 ? 'end' : 'middle' })).filter((_, i) => i === 0 || i === points.length - 1 || (i % pas === 0 && points.length - 1 - i >= pas))
  return { l, groupe: trace('groupe'), reste: trace('reste'), bouts, noms: noms.map(n => ({ ...n, x: n.ancre === 'start' ? 0 : n.ancre === 'end' ? l : n.x })) }
})
const ligne = (t: { x: number, y: number }[]) => t.map(p => `${p.x},${p.y}`).join(' ')
const dit = computed(() => {
  const a = points[0]!, b = points.at(-1)!
  return `${segment} : de ${a.texte} à ${b.texte}.${a.texteReste && b.texteReste ? ` Le reste : de ${a.texteReste} à ${b.texteReste}.` : ''}`
})
</script>

<template>
  <figure>
    <figcaption class="petit"><span><i />{{ segment }}</span><span><i class="reste" />Le reste du fichier</span></figcaption>
    <div ref="boite" :style="{ height: `${H}px` }">
      <svg v-if="vue" :width="vue.l" :height="H" role="img" :aria-label="dit">
        <g class="reste">
          <polyline :points="ligne(vue.reste)" /><circle v-for="p in vue.reste" :key="p.x" :cx="p.x" :cy="p.y" r="4.5" />
          <template v-for="b in vue.bouts" :key="b.ancre"><text v-if="b.p.reste !== null" :x="b.x" :y="b.reste" dy=".35em" :text-anchor="b.ancre">{{ b.p.texteReste }}</text></template>
        </g>
        <g class="groupe">
          <polyline :points="ligne(vue.groupe)" pathLength="1" /><circle v-for="p in vue.groupe" :key="p.x" :cx="p.x" :cy="p.y" r="5.5" />
          <template v-for="b in vue.bouts" :key="b.ancre"><text v-if="b.p.groupe !== null" :x="b.x" :y="b.groupe" dy=".35em" :text-anchor="b.ancre">{{ b.p.texte }}</text></template>
        </g>
        <text v-for="n in vue.noms" :key="n.x" class="nom" :x="n.x" :y="H - 6" :text-anchor="n.ancre">{{ n.nom }}</text>
      </svg>
    </div>
  </figure>
</template>

<style scoped>
figure { display: grid; gap: 6px; min-width: 0; margin: 0; }
figcaption { display: flex; flex-wrap: wrap; gap: 4px 20px; }
figcaption span { display: inline-flex; align-items: center; gap: 8px; }
figcaption i { width: 18px; height: 4px; border-radius: 2px; background: var(--s1); }
figcaption .reste { background: var(--gris); }
svg { display: block; }
polyline { fill: none; stroke-width: 2.5; stroke-linecap: round; stroke-linejoin: round; }
.groupe polyline { stroke: var(--s1); stroke-dasharray: 1; animation: tracer .8s var(--sortie) both; }
.reste polyline { stroke: var(--gris); stroke-width: 2; }
circle { stroke: var(--surface); stroke-width: 2; }
.groupe circle { fill: var(--s1); }
.reste circle { fill: var(--gris); }
text { font-size: 14px; font-variant-numeric: tabular-nums; fill: var(--gris); }
.groupe text { fill: var(--encre); font-size: 15px; font-weight: 700; }
@keyframes tracer { from { stroke-dashoffset: 1; } to { stroke-dashoffset: 0; } }
</style>
