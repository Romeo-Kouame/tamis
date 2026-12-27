<script setup lang="ts">
/* Tous les graphiques partagent une sélection, gardée dans l'adresse de la page. */
import { ChartNoAxesColumn, ChartScatter, ChartSpline, Rows3 } from '@lucide/vue'

const { cube, resultat: res } = defineProps<{ cube: Cube, resultat: Resultat }>()
const mesureId = defineModel<string>('mesure', { required: true })
const selection = defineModel<Choix>('selection', { required: true })
const lien = defineModel<[string, string] | null>('lien', { default: null })
const { detaille } = useDetail()
const ouvrir = useLignes()
const formeVoulue = defineModel<string>('forme', { default: 'barres' })

const mesures = computed(() => [EFFECTIF, ...cube.measures])
const mesure = computed(() => mesures.value.find(m => m.id === mesureId.value) ?? cube.measures[0] ?? EFFECTIF)
const NBSP = '\u00a0'
const VIDE: Choix = { valeurs: {}, periode: null }

const nomMesure = (m: Mesure) => m.role === 'rate' ? lier(`Part « ${m.value ?? 'Oui'} »`) : m.label
const detailMesure = (m: Mesure) => [{ sum: 'Total', mean: 'Moyenne', rate: `Part des lignes, colonne ${m.label}` }[m.role], m.unit && m.role !== 'rate' && `en ${m.unit.toUpperCase()}`].filter(Boolean).join(', ')
const ecrire = (m: Mesure, v: number, unite = true) => m.role === 'rate' ? `${nombre(Math.round(v * 1000) / 10)}\u00a0%` : nombre(v, unite ? m.unit : null)

const filtre = computed(() => !!selection.value.periode || Object.values(selection.value.valeurs).some(v => v.length))
const tout = computed(() => mesures.value.map(m => regrouper(cube, m.id, null, VIDE).get(null)))
const totaux = computed(() => mesures.value.map(m => regrouper(cube, m.id, null, selection.value).get(null)))
const lignes = computed(() => totaux.value[0]?.lignes ?? 0)
/* Une période choisie se compare à la précédente, de même durée, avec les mêmes autres filtres. */
const avant = computed(() => {
  const p = periodeAvant(selection.value.periode)
  return p && mesures.value.map(m => valeurDe(m.role, regrouper(cube, m.id, null, { ...selection.value, periode: p }).get(null)))
})
const evolution = (m: Mesure, ici: number, passe: number) => {
  const signe = (v: number, suite: string) => v ? `${v > 0 ? '+' : '−'}${nombre(Math.abs(v))}${suite}` : 'stable'
  if (m.role === 'rate') return signe(Math.round((ici - passe) * 1000) / 10, `${NBSP}points`)
  // Un pourcentage n'a de sens que depuis une valeur positive.
  return passe > 0 ? signe(Math.round((ici / passe - 1) * 100), `${NBSP}%`) : signe(ici - passe, '')
}
const contexte = (m: Mesure, i: number) => {
  const total = valeurDe(m.role, tout.value[i]) ?? 0, ici = valeurDe(m.role, totaux.value[i])
  if (!filtre.value || ici === null) return { sum: 'Total', mean: 'Moyenne', rate: m.label }[m.role]
  const passe = avant.value?.[i]
  if (passe != null) return `${evolution(m, ici, passe)} sur la période d'avant`
  if (m.role !== 'sum') return `${ecrire(m, total)} sur l'ensemble`
  // La part n'a de sens que si les deux totaux sont positifs.
  return total > 0 && ici >= 0 ? `${nombre(Math.round(ici / total * 1000) / 10)}\u00a0% du total` : `sur ${ecrire(m, total)} au total`
}

const courbe = computed(() => {
  const g = regrouper(cube, mesure.value.id, 't', { ...selection.value, periode: null })
  return cube.periods.map((_, i) => valeurDe(mesure.value.role, g.get(i)) ?? (mesure.value.role === 'sum' ? 0 : null))
})
const nomValeur = (d: Dimension, i: number) => i === d.empty ? 'Case vide' : d.values[i]!.label
/* Un seul choix de forme pour toutes les comparaisons : les mêmes valeurs deviennent barres, courbes ou points. */
const FORMES = [
  { id: 'barres' as const, nom: 'Barres', icone: ChartNoAxesColumn },
  ...(cube.periods.length > 1 ? [{ id: 'courbes' as const, nom: 'Évolution', icone: ChartSpline }] : []),
  ...(cube.measures.length ? [{ id: 'nuage' as const, nom: 'Nuage', icone: ChartScatter }] : []),
]
const LECTURE: Record<FormeBarres, string> = {
  barres: 'Une barre plus longue vaut plus.',
  courbes: 'Chaque courbe part de zéro et a sa propre échelle : comparez les formes, pas les hauteurs.',
  nuage: 'À droite, plus de lignes. En haut, une valeur plus élevée pour chaque ligne.',
}
const forme = computed<FormeBarres>({
  get: () => detaille.value ? FORMES.find(f => f.id === formeVoulue.value)?.id ?? 'barres' : 'barres',
  set: f => formeVoulue.value = f,
})
const cartes = computed(() => cube.dimensions.map((d) => {
  // La part de « En retard » selon la livraison serait toujours 0 ou 100 % : on montre les effectifs.
  const m = mesure.value.role === 'rate' && mesure.value.label === d.label ? EFFECTIF : mesure.value
  const g = regrouper(cube, m.id, d.id, { ...selection.value, valeurs: { ...selection.value.valeurs, [d.id]: [] } })
  const barres = [...g].flatMap(([i, x]) => {
    const v = valeurDe(m.role, x)
    return v === null ? [] : [{ i: i!, nom: nomValeur(d, i!), valeur: v }]
  })
  return { d, m, barres, choix: selection.value.valeurs[d.id] ?? [], ...raconter(d, m, barres) }
}))
type Valeur = { i: number, nom: string, valeur: number }
/* Ce que montre une carte dans la forme choisie. Son titre ne change pas : seules les barres bougent. */
function raconter(d: Dimension, m: Mesure, barres: Valeur[]) {
  const nom = nomMesure(m), titre = `${nom} par ${d.label.toLowerCase()}`, triees = [...barres].sort((a, b) => b.valeur - a.valeur)
  if (forme.value === 'courbes') {
    const table = croiser(cube, m, d.id, 't', selection.value)
    const suites = new Map(barres.map(b => [b.i, cube.periods.map((_, t) => table.get(b.i)?.get(t) ?? (m.role === 'sum' ? 0 : null))]))
    return {
      titre, detail: detailMesure(m), suites,
      entetes: [d.label, ...cube.periods.map((_, t) => nomPeriode(t))], lignes: () => triees.map(b => [b.nom, ...suites.get(b.i)!.map(v => v === null ? 'vide' : ecrire(m, v, false))]),
    }
  }
  if (forme.value === 'nuage') {
    // Le total dépend du nombre de lignes : contre lui, seule une valeur par ligne apprend quelque chose.
    const y = m.id === EFFECTIF.id ? cube.measures[0]! : m, valeur = y.role === 'rate' ? nomMesure(y) : `${y.label} par ligne`
    const g = regrouper(cube, y.id, d.id, { ...selection.value, valeurs: { ...selection.value.valeurs, [d.id]: [] } })
    const points = new Map([...g].map(([i, x]) => [i!, { x: x.lignes, y: valeurDe('mean', x) }]))
    const dire = (v: number | null) => v === null ? 'vide' : ecrire(y, v)
    return {
      titre, detail: y.role === 'rate' ? 'Part et nombre de lignes' : 'Moyenne et nombre de lignes',
      points, axes: ['Nombre de lignes', valeur] as [string, string], role: y.role, dire,
      entetes: [d.label, 'Nombre de lignes', valeur], lignes: () => triees.map(b => [b.nom, nombre(points.get(b.i)!.x), dire(points.get(b.i)!.y)]),
    }
  }
  return { titre, detail: detailMesure(m), entetes: [d.label, nom], lignes: () => triees.map(b => [b.nom, ecrire(m, b.valeur)]) }
}
const histogramme = computed(() => res.dashboard.charts.find((c): c is Histogramme => c.type === 'histogram' && (c as Histogramme).measure === mesure.value.id))
/* Les grands graphiques du bas suivent deux images plus tard : le clic répond d'abord là où l'on regarde. */
const suite = shallowRef({ mesure: mesure.value, selection: selection.value })
watch([mesure, selection], ([m, s]) => requestAnimationFrame(() => requestAnimationFrame(() => {
  if (m === mesure.value && s === selection.value) suite.value = { mesure: m, selection: s }
})))
const matrice = computed(() => (res.dashboard.matrix?.measures.length ?? 0) > 3 ? res.dashboard.matrix! : null)
function ouvrirLien(l: [string, string]) {
  lien.value = l
  document.getElementById('grains')?.scrollIntoView({ block: 'start', behavior: calme() ? 'auto' : 'smooth' })
}

/* --- Sélection, avec retour en arrière --- */
const passe = ref<Choix[]>([])
function choisir(s: Choix) {
  passe.value.push(selection.value)
  selection.value = s
}
function basculer(id: string, i: number) {
  const avant = selection.value.valeurs[id] ?? []
  const apres = avant.includes(i) ? avant.filter(x => x !== i) : [...avant, i].sort((a, b) => a - b)
  choisir({ ...selection.value, valeurs: { ...selection.value.valeurs, [id]: apres } })
}
const annuler = () => {
  const s = passe.value.pop()
  if (s) selection.value = s
}
/* Toute la sélection, puis chaque chiffre d'un tableau : ses lignes sont à un clic. */
const direLignes = () => ouvrir?.({ titre: filtre.value ? puces.value.map(p => p.nom).join(', ') : 'Toutes les lignes', volets: [{ nom: 'Sélection', question: questionDe(cube, mesure.value, selection.value) }] })
const lignesPeriode = (i: number) => ouvrir?.({ titre: `${nomMesure(mesure.value)}, ${nomPeriode(i)}`, volets: [{ nom: nomPeriode(i), question: questionDe(cube, mesure.value, { ...selection.value, periode: [i, i] }) }] })
const lignesValeur = (c: { d: Dimension, m: Mesure, barres: Valeur[] }, rang: number) => {
  const b = [...c.barres].sort((x, y) => y.valeur - x.valeur)[rang]!
  ouvrir?.({ titre: `${c.d.label} : ${b.nom}`, volets: [{ nom: b.nom, question: questionDe(cube, c.m, { ...selection.value, valeurs: { ...selection.value.valeurs, [c.d.id]: [b.i] } }) }] })
}
const nomPeriode = (i: number) => periode(cube.periods[i]!, cube.period)
const puces = computed(() => [
  ...(selection.value.periode ? [{ cle: 'periode', nom: `De ${nomPeriode(selection.value.periode[0])} à ${nomPeriode(selection.value.periode[1])}`, retirer: () => choisir({ ...selection.value, periode: null }) }] : []),
  ...cube.dimensions.flatMap(d => (selection.value.valeurs[d.id] ?? []).map(i => ({ cle: `${d.id}-${i}`, nom: `${d.label} : ${nomValeur(d, i)}`, retirer: () => basculer(d.id, i) }))),
])
/* Une image quitte la page : elle dit de quel fichier et de quels filtres elle vient. */
const source = () => sourceDe(res.source.name, puces.value.map(p => p.nom), lignes.value)
const afficheCourbe = (): Affiche => ({
  forme: 'courbe', noms: periodesCourtes(cube.periods, cube.period), valeurs: courbe.value, depuisZero: mesure.value.role !== 'mean',
  ecrire: v => ecrire(mesure.value, v, false), source: sourceDe(res.source.name, puces.value.filter(p => p.cle !== 'periode').map(p => p.nom), regrouper(cube, EFFECTIF.id, null, { ...selection.value, periode: null }).get(null)?.lignes ?? 0),
})
const afficheBarres = (c: { m: Mesure, barres: Valeur[], choix: number[] }): Affiche => ({
  forme: 'barres', noms: c.barres.map(b => b.nom), valeurs: c.barres.map(b => b.valeur), vises: c.barres.flatMap((b, k) => c.choix.includes(b.i) ? [k] : []),
  ecrire: v => ecrire(c.m, v, false), source: source(),
})
const afficheTranches = (h: Histogramme): Affiche => ({
  forme: 'colonnes', noms: h.bins.map(b => nombre(b[0])), valeurs: h.bins.map(b => b[2]), ecrire: v => nombre(v), source: sourceDe(res.source.name, [], res.rows),
})
const dernier = computed(() => cube.periods.length - 1)
function borner(cote: 0 | 1, valeur: number) {
  const [de, a] = selection.value.periode ?? [0, dernier.value]
  const p: [number, number] = cote ? [Math.min(de, valeur), valeur] : [valeur, Math.max(a, valeur)]
  choisir({ ...selection.value, periode: p[0] === 0 && p[1] === dernier.value ? null : p })
}
const parPeriode = computed(() => ({ day: 'jour', week: 'semaine', month: 'mois', year: 'année' })[cube.period ?? ''] ?? '')
</script>

<template>
  <div class="tdb">
    <p class="muet">Choisissez une mesure, puis cliquez sur une barre ou glissez sur la courbe : tout le tableau de bord suit.</p>
    <div class="mesures" role="group" aria-label="Mesure affichée">
      <button v-for="(m, i) in mesures" :key="m.id" type="button" :aria-pressed="m.id === mesure.id" @click="mesureId = m.id">
        <span class="nom">{{ nomMesure(m) }}</span>
        <strong class="num"><NombreAnime v-if="valeurDe(m.role, totaux[i]) !== null" :valeur="valeurDe(m.role, totaux[i])!" :ecrire="v => ecrire(m, m.role === 'sum' ? Math.round(v) : v, false)" /><template v-else>vide</template></strong>
        <span class="muet petit num">{{ contexte(m, i) }}{{ m.unit && m.role !== 'rate' && !filtre ? `, en ${m.unit.toUpperCase()}` : '' }}</span>
      </button>
    </div>

    <div class="filtres">
      <template v-if="cube.period">
        <label>De
          <select :value="selection.periode?.[0] ?? 0" @change="borner(0, +($event.target as HTMLSelectElement).value)">
            <option v-for="(p, i) in cube.periods" :key="p" :value="i">{{ nomPeriode(i) }}</option>
          </select>
        </label>
        <label>à
          <select :value="selection.periode?.[1] ?? dernier" @change="borner(1, +($event.target as HTMLSelectElement).value)">
            <option v-for="(p, i) in cube.periods" :key="p" :value="i">{{ nomPeriode(i) }}</option>
          </select>
        </label>
      </template>
      <button v-for="p in puces" :key="p.cle" class="puce" type="button" :aria-label="`Retirer le filtre ${p.nom}`" @click="p.retirer()">{{ p.nom }} <span aria-hidden="true">×</span></button>
      <button v-if="passe.length" class="lien" type="button" @click="annuler">Annuler le dernier filtre</button>
      <button v-if="filtre" class="lien" type="button" @click="choisir(VIDE)">Tout effacer</button>
    </div>
    <p class="etat petit muet" role="status">{{ filtre ? `${nombre(lignes)} lignes sélectionnées. Les décisions, elles, portent sur toutes les données.` : `${nombre(lignes)} lignes, aucun filtre.` }}</p>
    <button v-if="ouvrir && lignes" class="lien voir" type="button" @click="direLignes"><Rows3 :size="18" :stroke-width="2" aria-hidden="true" />{{ filtre ? `Voir ces ${compter(lignes, 'ligne')}` : 'Voir les lignes' }}</button>

    <div v-if="!lignes" class="rien">
      <p>Aucune donnée pour cette sélection</p>
      <button class="btn" type="button" @click="choisir(VIDE)">Effacer les filtres</button>
    </div>
    <template v-else>
      <div v-if="detaille && FORMES.length > 1 && cartes.length" class="allure">
        <span>Comparer en</span>
        <ChoixForme v-model="forme" :options="FORMES" nom="Forme des comparaisons" />
        <p class="muet petit" role="status">{{ LECTURE[forme] }}</p>
      </div>
      <div class="planche" :class="`n${cube.period ? cartes.length : 0}`">
      <CadreGraphique
        v-if="cube.period" :titre="`${nomMesure(mesure)} par ${parPeriode}`" :detail="detailMesure(mesure)" :entetes="[cube.time_label ?? 'Période', nomMesure(mesure)]"
        :lignes="() => courbe.map((v, i) => [nomPeriode(i), v === null ? 'vide' : ecrire(mesure, v)])" :affiche="afficheCourbe" :ouvrir="ouvrir ? lignesPeriode : undefined"
      >
        <GrapheCourbe
          :valeurs="courbe" :periodes="cube.periods" :unite="cube.period" :role="mesure.role" :choix="selection.periode" :ecrire="v => ecrire(mesure, v)"
          @choisir="p => choisir({ ...selection, periode: p })"
        />
      </CadreGraphique>
        <CadreGraphique
          v-for="c in cartes" :key="c.d.id" :titre="c.titre" :detail="c.detail" :entetes="c.entetes" :lignes="c.lignes" :affiche="forme === 'barres' ? () => afficheBarres(c) : undefined" :ouvrir="ouvrir && forme === 'barres' ? i => lignesValeur(c, i) : undefined"
        >
          <GrapheFormes
            :forme="forme" :barres="c.barres" :choix="c.choix" :ecrire="v => ecrire(c.m, v, false)" :suites="c.suites" :periodes="cube.periods" :unite="cube.period" :bande="selection.periode"
            :points="c.points" :axes="c.axes" :role="c.role" :dire="c.dire" @basculer="i => basculer(c.d.id, i)"
          />
        </CadreGraphique>
      </div>
      <GrapheCroise v-if="detaille && (cube.dimensions.length > 1 || (cube.dimensions.length && cube.periods.length > 1 && cube.periods.length <= 24))" :cube="cube" :mesure="suite.mesure" :selection="suite.selection" :nom="nomMesure" :detail="detailMesure" :ecrire="ecrire" @choisir="choisir" />
      <GrapheGrains v-if="res.dashboard.sample && (detaille || lien)" id="grains" v-model:lien="lien" :cube="cube" :echantillon="res.dashboard.sample" :matrice="res.dashboard.matrix" :mesure="suite.mesure.id" :selection="suite.selection" />
    </template>

    <template v-if="detaille && (histogramme || matrice)">
      <h2 class="sous-titre">Sur toutes les lignes, sans filtre</h2>
      <div class="grille large">
        <CadreGraphique
          v-if="histogramme" balise="h3" :titre="lier(`Répartition de « ${histogramme.label} »`)" detail="Nombre de lignes par tranche" :entetes="['Tranche', 'Lignes']"
          :lignes="() => histogramme!.bins.map(b => [`${nombre(b[0], histogramme!.unit)} à ${nombre(b[1], histogramme!.unit)}`, nombre(b[2])])" :affiche="() => afficheTranches(histogramme!)"
        >
          <GrapheHistogramme :key="histogramme.measure" :tranches="histogramme.bins" :unite="histogramme.unit" />
        </CadreGraphique>
        <MatriceLiens v-if="matrice" :matrice="matrice" @ouvrir="ouvrirLien" />
      </div>
    </template>
    <SuiteDetaillee quoi="Les autres formes, le croisement de deux colonnes, les lignes une par une et la répartition sont rangés." />
  </div>
</template>

<style scoped>
.tdb { display: grid; gap: 20px; }
.tdb > .cadre { margin-top: 28px; scroll-margin-top: 16px; }
/* Une seule bande : la mesure choisie est pleine, les autres se lisent sur le fond. */
.mesures { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); overflow: hidden; border-radius: 18px; background: var(--brume); }
.mesures button { display: grid; align-content: start; gap: 4px; padding: 18px 20px; border: 0; background: none; text-align: left; cursor: pointer; transition: background .25s, color .25s; }
.mesures button:hover { background: color-mix(in oklab, var(--action) 12%, var(--brume)); }
.mesures button[aria-pressed="true"] { background: var(--action); color: var(--sur-action); }
.mesures button[aria-pressed="true"] .muet { color: inherit; }
.mesures button:focus-visible { outline-offset: -5px; outline-color: currentColor; }
.mesures strong { font-family: var(--titres); font-weight: 800; font-size: clamp(24px, 2.5vw, 34px); line-height: 1.1; letter-spacing: -.02em; white-space: nowrap; }
.nom { font-weight: 600; }
.filtres { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin-top: 8px; }
label { display: inline-flex; align-items: center; gap: 8px; }
select { min-height: 44px; padding: 0 10px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; }
.puce { min-height: 44px; padding: 0 14px; border: 1px solid var(--action); border-radius: 22px; background: var(--brume); cursor: pointer; animation: entre .25s var(--sortie); }
.puce span { margin-left: 4px; font-weight: 700; }
@keyframes entre { from { opacity: 0; transform: scale(.9); } }
.etat { margin-top: -8px; }
.voir { justify-self: start; margin-top: -8px; }
.allure { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; margin-top: 8px; }
.grille { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 40px 48px; align-items: start; }
.sous-titre { font-size: clamp(24px, 3vw, 32px); margin-top: 40px; }
.grille { margin-top: 24px; }
.planche { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 40px 48px; margin-top: 28px; align-items: start; }
.planche:not(.n0) > :first-child { grid-column: 1 / -1; }
/* Sur ordinateur, la courbe et la première comparaison se lisent côte à côte, et le choix de mesure reste en vue. */
@media (min-width: 1100px) {
  .planche:is(.n1, .n2, .n3, .n4) { grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 56px 40px; }
  .planche:not(.n0) > * { grid-column: span 4; }
  .planche:is(.n1, .n3) > :first-child { grid-column: span 8; }
  .planche:is(.n2) > :first-child { grid-column: span 6; }
  .planche.n2 > :not(:first-child) { grid-column: span 3; }
  .planche.n3 > :nth-child(n + 3) { grid-column: span 6; }
  .planche.n4 > :first-child { grid-column: 1 / -1; }
  .planche.n4 > :not(:first-child) { grid-column: span 3; }
  .tdb { gap: 24px; }
  .tdb > .cadre { margin-top: 48px; }
  .mesures button { padding: 22px 26px; }
}
@media (min-width: 1100px) and (min-height: 760px) {
  .mesures { position: sticky; top: calc(var(--nav) + var(--repere) + 10px); z-index: 5; box-shadow: 0 14px 34px -22px #0b0f3a99; }
}
.rien { display: grid; justify-items: center; gap: 16px; padding: 56px 16px; border-radius: 18px; background: var(--brume); font-size: 18px; }
@media (max-width: 480px) { .mesures { grid-template-columns: repeat(2, minmax(0, 1fr)); } .mesures button { padding: 14px 16px; } .mesures button:first-child:nth-last-child(odd) { grid-column: 1 / -1; } }
</style>
