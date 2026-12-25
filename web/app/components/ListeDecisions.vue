<script setup lang="ts">
const { resultat: res, cube } = defineProps<{ resultat: Resultat, cube: Cube }>()
const emit = defineEmits<{ prouver: [Decision] }>()

const phare = computed(() => res.decisions[0]?.confidence === 'high' ? res.decisions[0] : undefined)
const autres = computed(() => phare.value ? res.decisions.slice(1) : res.decisions)
const chiffres = (d: Decision) => res.findings.find(f => f.id === d.finding)?.figures ?? []
/* Un lien entre deux colonnes se voit dans le nuage ; le reste, si la mesure est dans le tableau de bord. */
const visible = (d: Decision) => d.finding.startsWith('correlation')
  ? res.dashboard.charts.some(c => c.type === 'scatter' && (c as Nuage).finding === d.finding)
  : d.filter.measure === 'rows' || cube.measures.some(m => m.id === d.filter.measure)

/* Preuve dessinée dans la carte principale : la mesure, pour chaque valeur de la catégorie. */
const preuve = computed(() => {
  const f = phare.value?.filter
  const m = cube.measures.find(x => x.id === f?.measure), d = cube.dimensions.find(x => x.id === f?.dimension)
  if (!m || !d) return null
  const barres = [...regrouper(cube, m.id, d.id, { valeurs: {}, periode: null })].flatMap(([i, g]) => {
    const v = valeurDe(m.role, g)
    return v === null || i === d.empty ? [] : [{ nom: d.values[i!]!.label, v }]
  }).sort((a, b) => b.v - a.v)
  const bas = Math.min(0, ...barres.map(b => b.v)), etendue = Math.max(0, ...barres.map(b => b.v)) - bas || 1
  const titre = m.role === 'rate' ? lier(`Part « ${m.value ?? 'Oui'} » par ${d.label.toLowerCase()}`) : `${m.label}, ${m.role === 'sum' ? 'total' : 'moyenne'} par ${d.label.toLowerCase()}`
  return {
    titre, vise: f!.value,
    barres: barres.map(b => ({ ...b, texte: m.role === 'rate' ? `${nombre(Math.round(b.v * 1000) / 10)}\u00a0%` : nombre(b.v, m.unit), gauche: (Math.min(0, b.v) - bas) / etendue * 100, taille: Math.abs(b.v) / etendue * 100 })),
  }
})
</script>

<template>
  <div class="decisions">
    <div v-if="res.message" class="message">
      <p>{{ res.message }}</p>
    </div>
    <article v-if="phare" class="phare" :class="{ seul: !preuve }">
      <div class="texte">
        <NiveauConfiance :niveau="phare.confidence" />
        <h2>{{ phare.title }}</h2>
        <p>{{ phare.evidence }}</p>
        <p class="action">{{ phare.action }}</p>
        <button v-if="visible(phare)" class="btn" type="button" @click="emit('prouver', phare)">Voir la preuve</button>
      </div>
      <div v-if="preuve" class="preuve">
        <p><strong>{{ preuve.titre }}</strong></p>
        <ul>
          <li v-for="(b, i) in preuve.barres" :key="b.nom" :class="{ vise: b.nom === preuve.vise }">
            <span>{{ b.nom }}</span><span class="num">{{ b.texte }}</span>
            <span class="piste" aria-hidden="true"><i :style="{ '--n': i, left: `${b.gauche}%`, width: `${b.taille}%` }" /></span>
          </li>
        </ul>
      </div>
    </article>

    <div class="autres">
      <article v-for="(d, i) in autres" :key="d.id" :style="{ '--n': i }">
        <NiveauConfiance :niveau="d.confidence" />
        <h3>{{ d.title }}</h3>
        <p>{{ d.evidence }}</p>
        <p class="action">{{ d.action }}</p>
        <details>
          <summary>Pourquoi ce niveau de confiance</summary>
          <ul class="raisons"><li v-for="r in d.reasons" :key="r">{{ r }}</li></ul>
          <dl><div v-for="c in chiffres(d)" :key="c.id"><dt>{{ c.label }}</dt><dd class="num">{{ c.text }}</dd></div></dl>
        </details>
        <button v-if="visible(d)" class="lien" type="button" :aria-label="`Voir la preuve : ${d.title}`" @click="emit('prouver', d)">Voir la preuve</button>
      </article>
    </div>
    <p class="muet petit">Textes standards, sans IA. {{ nombre(res.tests) }} comparaisons, liens et tendances ont été testés ; seuls ceux qui se distinguent du hasard sont présentés.</p>
    <details v-if="res.skipped.length" class="ecarte">
      <summary>Ce que Tamis a volontairement laissé de côté</summary>
      <dl><div v-for="s in res.skipped" :key="s.subject"><dt>{{ s.subject }}</dt><dd>{{ s.reason }}</dd></div></dl>
    </details>
  </div>
</template>

<style scoped>
.decisions { display: grid; gap: 20px; }
.message { padding: 24px; border-radius: 18px; background: var(--brume); font-size: 18px; }
.phare { display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr); gap: 32px 56px; padding: clamp(20px, 3.4vw, 40px); border-radius: 18px; background: var(--citron); color: var(--sur-citron); animation: monte .5s var(--sortie) both; }
.phare.seul { grid-template-columns: minmax(0, 1fr); }
.phare :focus-visible { outline-color: var(--sur-citron); }
.texte { display: grid; align-content: center; justify-items: start; gap: 14px; }
.phare h2 { font-size: clamp(24px, 2.7vw, 32px); line-height: 1.15; }
.phare .btn { background: var(--sur-citron); border-color: var(--sur-citron); color: #fff; margin-top: 6px; }
.phare .btn:hover { background: #2a2f63; }
.action { font-weight: 600; }
.preuve ul { margin: 14px 0 0; padding: 0; list-style: none; display: grid; gap: 10px; }
.preuve li { display: grid; grid-template-columns: 1fr auto; gap: 3px 12px; }
.vise { font-weight: 700; }
.piste { grid-column: 1 / -1; position: relative; height: 12px; }
.piste i { position: absolute; inset-block: 0; min-width: 2px; border-radius: 3px; background: color-mix(in oklab, var(--sur-citron) 38%, var(--citron)); transform-origin: left; animation: pousse .55s var(--sortie) calc(.12s + var(--n) * 45ms) both; }
.vise .piste i { background: var(--sur-citron); }
.autres { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 16px; }
.autres article { display: flex; flex-direction: column; align-items: start; gap: 10px; padding: 22px; border: 1px solid var(--trait); border-radius: 14px; background: var(--surface); animation: monte .5s var(--sortie) calc(.15s + var(--n) * 50ms) both; }
.autres h3 { font-size: 18px; line-height: 1.3; }
.autres .lien { margin: auto 0 -8px -8px; }
details { width: 100%; }
summary { min-height: 44px; display: flex; align-items: center; color: var(--gris); cursor: pointer; }
summary::before { content: "+"; width: 20px; font-weight: 700; }
[open] > summary::before { content: "−"; }
.raisons { margin: 0 0 12px; padding-left: 20px; }
dl div { display: flex; justify-content: space-between; gap: 16px; padding-block: 6px; border-top: 1px solid var(--trait); }
dt { color: var(--gris); }
dd { text-align: right; }
@keyframes monte { from { opacity: 0; transform: translateY(16px); } }
@keyframes pousse { from { transform: scaleX(0); } }
@media (max-width: 820px) { .phare { grid-template-columns: minmax(0, 1fr); } }
</style>
