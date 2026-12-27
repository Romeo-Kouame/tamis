<script setup lang="ts">
/* « analyse » : son numéro, sur les pages privées. Absent, rien ne se suit. */
const { resultat: res, cube, analyse = '' } = defineProps<{ resultat: Resultat, cube: Cube, analyse?: string }>()
const emit = defineEmits<{ prouver: [Decision], simuler: [Decision] }>()
const { detaille } = useDetail()
const ouvrir = useLignes()
const lignesDe = (d: Decision) => ouvrir ? lignesDecision(cube, d) : null

const phare = computed(() => res.decisions[0]?.confidence === 'high' ? res.decisions[0] : undefined)
const autres = computed(() => phare.value ? res.decisions.slice(1) : res.decisions)
const chiffres = (d: Decision) => res.findings.find(f => f.id === d.finding)?.figures ?? []
/* Un lien entre deux colonnes se voit ligne par ligne ; le reste, si la mesure est dans le tableau de bord. */
const visible = (d: Decision) => d.finding.startsWith('correlation')
  ? !!lienProuve(res, d)
  : d.filter.measure === 'rows' || cube.measures.some(m => m.id === d.filter.measure)

/* Une décision sur une somme (marge, ventes…) peut s'essayer dans « Et si ? ». */
const essayable = computed(() => {
  const f = phare.value?.filter, r = devinerRoles(cube)
  return !!f?.value && cube.dimensions.some(d => d.id === f.dimension) && [r.ventes, r.marge, r.cout].includes(f.measure)
})
/* La carte principale contient sa preuve quand la mesure se découpe dans le temps ; sinon, un graphique simple. */
const vivante = computed(() => phare.value && preuveDe(cube, phare.value))
const preuve = computed(() => {
  if (vivante.value) return null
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
    <div v-if="res.answer" class="reponse">
      <p>{{ res.answer }}</p>
      <p class="petit muet">Réponse rédigée par une IA à partir des constats ci-dessous. Les chiffres viennent du calcul.</p>
    </div>
    <div v-if="!res.decisions.length" class="rien">
      <h2>Rien d'assez solide pour décider</h2>
      <p>{{ res.message }}</p>
      <p>Tamis préfère se taire plutôt que conclure au hasard. Plus de lignes, ou des corrections acceptées, peuvent changer ce résultat. Le tableau de bord reste utilisable.</p>
    </div>
    <p v-else-if="res.message" class="avis">{{ res.message }}</p>

    <PreuveVivante v-if="phare && vivante" :key="phare.id" balise="h2" :cube="cube" :decision="phare" :preuve="vivante" @prouver="emit('prouver', phare)"><button v-if="lignesDe(phare)" class="btn" type="button" @click="ouvrir!(lignesDe(phare)!)">Voir les lignes</button><BoutonSuivre v-if="analyse && phare.follow" :analyse="analyse" :decision="phare" /></PreuveVivante>
    <article v-else-if="phare" class="phare" :class="{ seul: !preuve }">
      <div class="texte">
        <h2>{{ phare.title }}</h2>
        <p v-if="phare.explanation">{{ phare.explanation }}</p>
        <p v-if="detaille || !phare.explanation"><TexteExplique :texte="phare.evidence" /></p>
        <p class="action"><TexteExplique :texte="phare.action" /></p>
        <NiveauConfiance :niveau="phare.confidence" />
        <div class="rang">
          <button v-if="visible(phare)" class="btn plein" type="button" @click="emit('prouver', phare)">Voir la preuve</button>
          <button v-if="lignesDe(phare)" class="btn plein" type="button" @click="ouvrir!(lignesDe(phare)!)">Voir les lignes</button>
          <BoutonSuivre v-if="analyse && phare.follow" :analyse="analyse" :decision="phare" />
        </div>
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

    <div v-if="phare && essayable" class="essayer">
      <p><strong>Et si vous agissiez sur «&nbsp;{{ phare.filter.value }}&nbsp;» ?</strong> Changez un prix, un coût ou des quantités, et voyez l'effet sur le total.</p>
      <button class="btn" type="button" @click="emit('simuler', phare)">Faire un essai</button>
    </div>

    <ol v-if="autres.length" class="autres">
      <li v-for="d in autres" :key="d.id">
        <div>
          <h2>{{ d.title }}</h2>
          <NiveauConfiance :niveau="d.confidence" />
        </div>
        <div class="suite">
          <p v-if="d.explanation">{{ d.explanation }}</p>
          <p v-if="detaille || !d.explanation"><TexteExplique :texte="d.evidence" /></p>
          <p class="action"><TexteExplique :texte="d.action" /></p>
          <details v-if="detaille">
            <summary>Pourquoi ce niveau de confiance</summary>
            <ul class="raisons"><li v-for="r in d.reasons" :key="r">{{ r }}</li></ul>
            <dl><div v-for="c in chiffres(d)" :key="c.id"><dt>{{ c.label }}</dt><dd class="num">{{ c.text }}</dd></div></dl>
          </details>
          <div class="rang">
            <button v-if="visible(d)" class="lien" type="button" :aria-label="`Voir la preuve : ${d.title}`" @click="emit('prouver', d)">Voir la preuve</button>
            <button v-if="lignesDe(d)" class="lien" type="button" :aria-label="`Voir les lignes : ${d.title}`" @click="ouvrir!(lignesDe(d)!)">Voir les lignes</button>
            <BoutonSuivre v-if="analyse && d.follow" discret :analyse="analyse" :decision="d" />
          </div>
        </div>
        <MiniPreuve class="apercu" :cube="cube" :resultat="res" :decision="d" />
      </li>
    </ol>
    <p class="muet petit">{{ res.texts === 'ai' ? 'Explications rédigées par une IA, chiffres calculés par le code.' : 'Textes standards, sans IA.' }}<template v-if="res.decisions.length && detaille">{{ ' ' }}{{ compter(res.tests, 'test') }} sur les écarts, les liens et les tendances : seuls ceux qui se distinguent du hasard sont présentés.</template></p>
    <details v-if="res.skipped.length && (detaille || !res.decisions.length)" class="ecarte" :open="!res.decisions.length">
      <summary><span>Ce que Tamis a volontairement laissé de côté</span></summary>
      <dl><div v-for="s in res.skipped" :key="s.subject"><dt>{{ s.subject }}</dt><dd>{{ s.reason }}</dd></div></dl>
    </details>
    <SuiteDetaillee v-if="res.decisions.length" quoi="Les tests, les raisons de chaque niveau de confiance et ce que Tamis a laissé de côté sont rangés." />
  </div>
</template>

<style scoped>
.decisions { display: grid; gap: 28px; }
.rien { display: grid; gap: 14px; padding: clamp(24px, 4vw, 48px); border-radius: 18px; background: var(--brume); }
.rien p { max-width: 64ch; font-size: 18px; }
.reponse { display: grid; gap: 8px; max-width: 70ch; font-size: 20px; line-height: 1.5; }
.phare { display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr); gap: 32px 56px; padding: clamp(20px, 3.4vw, 40px); border-radius: 18px; background: var(--citron); color: var(--sur-citron); }
.phare.seul { grid-template-columns: minmax(0, 1fr); }
.phare :focus-visible { outline-color: var(--sur-citron); }
.texte { display: grid; align-content: center; justify-items: start; gap: 14px; }
.phare h2 { font-size: clamp(25px, 3vw, 36px); line-height: 1.12; }
.phare .btn { --plein: var(--sur-citron); --socle: #6f7f1c; background: var(--sur-citron); border-color: var(--sur-citron); color: #fff; margin-top: 6px; }
.phare .btn:hover { background: #2a2f63; }
.action { font-weight: 600; }
.essayer { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px 32px; padding: 18px clamp(20px, 3.4vw, 40px); border-radius: 18px; background: var(--brume); }
.essayer p { flex: 1 1 320px; max-width: 70ch; text-align: left; }
.preuve ul { margin: 14px 0 0; padding: 0; list-style: none; display: grid; gap: 10px; }
.preuve li { display: grid; grid-template-columns: 1fr auto; gap: 3px 12px; }
.vise { font-weight: 700; }
.piste { grid-column: 1 / -1; position: relative; height: 12px; }
.piste i { position: absolute; inset-block: 0; min-width: 2px; border-radius: 3px; background: color-mix(in oklab, var(--sur-citron) 38%, var(--citron)); transform-origin: left; animation: pousse .55s var(--sortie) calc(.12s + var(--n) * 45ms) both; }
.vise .piste i { background: var(--sur-citron); }
.autres > li { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr); gap: 16px 56px; padding-block: 28px; border-top: 1px solid var(--trait); }
.autres > li > div { display: grid; align-content: start; justify-items: start; gap: 10px; }
.autres h2 { font-size: clamp(20px, 2vw, 25px); font-weight: 700; line-height: 1.2; letter-spacing: -.01em; }
.suite > p { max-width: 62ch; }
details { width: 100%; }
summary { min-height: 44px; display: flex; align-items: center; color: var(--gris); cursor: pointer; }
summary::before { content: "+"; width: 20px; font-weight: 700; }
[open] > summary::before { content: "−"; }
.raisons { margin: 0 0 12px; padding-left: 20px; }
dl div { display: flex; justify-content: space-between; gap: 16px; padding-block: 6px; border-top: 1px solid var(--trait); }
dt { color: var(--gris); }
dd { text-align: right; }
@keyframes pousse { from { transform: scaleX(0); } }
.apercu { display: none; }
/* Sur ordinateur, chaque décision montre un aperçu de sa preuve. */
@media (min-width: 1100px) {
  .decisions { gap: 40px; }
  .autres > li { grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr) clamp(240px, 20vw, 330px); gap: 16px clamp(40px, 4vw, 72px); padding-block: 40px; }
  .autres h2 { font-size: clamp(22px, 1.7vw, 30px); }
  .apercu { display: grid; align-content: start; }
}
@media (max-width: 820px) { .phare, .autres > li { grid-template-columns: minmax(0, 1fr); } }
</style>
