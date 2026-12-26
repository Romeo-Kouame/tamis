<script setup lang="ts">
/* Un grain est une vraie ligne du fichier. Il garde sa place dans l'échantillon et change seulement de rangement. */
import { AlignEndHorizontal, Box, ChartScatter, Shapes } from '@lucide/vue'
import type { Point } from '~/scene/nuage3d'
import type { Trace } from '~/utils/toile'

const { cube, echantillon: e, matrice = null, mesure, selection } = defineProps<{
  cube: Cube, echantillon: Echantillon, matrice?: Matrice | null, mesure: string, selection: Choix
}>()
/** Les deux mesures à croiser, quand une décision ou la matrice le demande. */
const lien = defineModel<[string, string] | null>('lien', { default: null })

type Vue = 'lien' | 'groupes' | 'tranches' | 'volume'
/* Le volume est facultatif : proposé dès trois mesures, si l'appareil sait l'afficher. */
const profond = ref(false)
onMounted(async () => profond.value = e.measures.length > 2 && await volumePossible())
const FORMES = computed(() => [
  ...(e.measures.length > 1 ? [{ id: 'lien' as const, nom: 'Lien', icone: ChartScatter }] : []),
  ...(cube.dimensions.length ? [{ id: 'groupes' as const, nom: 'Par catégorie', icone: Shapes }] : []),
  { id: 'tranches' as const, nom: 'Répartition', icone: AlignEndHorizontal },
  ...(profond.value ? [{ id: 'volume' as const, nom: 'Volume', icone: Box }] : []),
])
const vue = ref<Vue>(cube.dimensions.length ? 'groupes' : e.measures.length > 1 ? 'lien' : 'tranches')
const connue = (id: string | undefined) => e.measures.some(m => m.id === id)
const y = ref(connue(mesure) ? mesure : e.measures[0]!.id)
const x = ref(e.measures.find(m => m.id !== y.value)?.id ?? y.value)
const d = ref(cube.dimensions[0]?.id ?? '')
const zVoulu = ref('')
const z = computed({
  get: () => [zVoulu.value, ...e.measures.map(m => m.id)].find(id => connue(id) && id !== x.value && id !== y.value) ?? x.value,
  set: id => zVoulu.value = id,
})

/* Le volume part du nuage à plat et y revient : les mêmes grains, sans coupure. */
const volume = useTemplateRef('volume')
const pret = ref(false), panne = ref(false)
const choix = computed({
  get: () => demandee.value ?? vue.value,
  set: v => void changer(v),
})
const demandee = ref<Vue | null>(null)
async function changer(v: Vue) {
  if (demandee.value || v === vue.value) return
  demandee.value = v
  panne.value = false
  if (vue.value === 'volume') {
    await volume.value?.fermer()
    vue.value = 'lien'
    pret.value = false
    await nextTick()
  }
  else if (v === 'volume' && vue.value !== 'lien') {
    vue.value = 'lien'
    await new Promise(suite => setTimeout(suite, calme() ? 0 : 1000))
  }
  vue.value = v
  demandee.value = null
}
const renoncer = () => {
  vue.value = 'lien'
  pret.value = false
  panne.value = true
}
watch(() => mesure, m => connue(m) && (y.value = m))
watch(y, (n, avant) => n === x.value && (x.value = avant))
watch(x, (n, avant) => n === y.value && (y.value = avant))
watch(lien, (l) => {
  if (!l || !connue(l[0]) || !connue(l[1])) return
  vue.value = 'lien'
  ;[x.value, y.value] = l
}, { immediate: true })

const colonne = (id: string) => e.v[e.measures.findIndex(m => m.id === id)]!
const de = (id: string) => e.measures.find(m => m.id === id)!
const dim = computed(() => cube.dimensions.find(c => c.id === d.value))
const groupes = computed(() => e.d[cube.dimensions.findIndex(c => c.id === d.value)] ?? [])
const ordre = computed(() => [...new Set(groupes.value)].sort((a, b) => a - b))
const nomDe = (c: Dimension, i: number) => i === c.empty ? 'Case vide' : c.values[i]!.label

const zone = useTemplateRef('zone')
const taille = useTaille(() => zone.value)
const echelle = (id: string) => {
  const v = colonne(id).filter(n => n !== null), g = graduer(Math.min(...v), Math.max(...v))
  return { bas: g[0]!, haut: g.at(-1)!, g }
}
const ex = computed(() => echelle(x.value)), ey = computed(() => echelle(y.value))
const garde = computed(() => e.t.map((t, i) => (!selection.periode || (t !== null && t >= selection.periode[0] && t <= selection.periode[1]))
  && cube.dimensions.every((c, j) => !selection.valeurs[c.id]?.length || selection.valeurs[c.id]!.includes(e.d[j]![i]!))))
const points = computed((): Point[] => {
  const [vx, vy, vz] = [colonne(x.value), colonne(y.value), colonne(z.value)], ez = echelle(z.value)
  const lire = (v: number | null | undefined, ech: typeof ez) => v == null ? 0.5 : part(v, ech)
  return vy.map((v, i) => ({
    x: lire(vx[i], ex.value), y: lire(v, ey.value), z: lire(vz[i], ez),
    perte: (v ?? 0) < 0, garde: garde.value[i]!, vide: v === null || vx[i] == null || vz[i] == null,
  }))
})
const axes = computed(() => {
  const nommer = (id: string, ech: typeof ex.value): [string, string, string] => [de(id).label, court(ech.bas), court(ech.haut)]
  return { x: nommer(x.value, ex.value), y: nommer(y.value, ey.value), z: nommer(z.value, echelle(z.value)) }
})
const lieu = ref<{ x: number, y: number } | null>(null)
/* Les valeurs dessinées et gardées par la sélection : le commentaire décrit ce que l'on voit. */
const vus = (id: string) => colonne(id).filter((v, i): v is number => v !== null && garde.value[i]!)
const tas = computed(() => vue.value === 'groupes' ? grouper(colonne(y.value), groupes.value, garde.value, i => nomDe(dim.value!, i)) : [])
/* Le trait du milieu : la moitié des lignes sont au-dessus, l'autre en dessous. */
const milieux = computed(() => tas.value.filter(g => g.n >= 5).map(g => ({ ...g, x: (ordre.value.indexOf(g.i) + 0.5) / ordre.value.length * 100, y: part(g.milieu, ey.value) * 100 })))
const milieu = computed(() => {
  const v = vue.value === 'tranches' ? vus(y.value).sort((a, b) => a - b) : []
  return v.length < 5 ? null : { v: quantile(v, 0.5), part: part(quantile(v, 0.5), ey.value) * 100 }
})
const negatifs = computed(() => vus(y.value).some(v => v < 0))
const titreAxe = (id: string) => `${de(id).label}${de(id).unit ? `, en ${de(id).unit!.toUpperCase()}` : ''}`
const formes = computed(() => {
  const { l, h } = taille.value, r = l < 560 ? 6 : 8, vy = colonne(y.value), vx = colonne(x.value)
  const places = vue.value === 'tranches' ? empilerGrains(vy, ey.value, l, h, r)
    : vue.value === 'groupes' ? essaimer(vy, groupes.value, ordre.value, ey.value, l, h, r)
      : vy.map((v, i) => v === null || vx[i] == null ? null : { x: part(vx[i]!, ex.value) * l, y: part(v, ey.value) * h })
  return places.map((p, i): Trace => ({
    cle: `${i}`, x: (p?.x ?? l / 2) - r / 2, y: h - (p?.y ?? 0) - r / 2, l: r, h: r, arrondi: r / 2,
    teinte: (vy[i] ?? 0) < 0 ? 's2' : 's1', opacite: !p ? 0 : garde.value[i] ? 0.78 : 0.1, retard: (i % 24) * 9,
  }))
})
const axeY = computed(() => vue.value === 'tranches' ? [] : ey.value.g.map(v => ({ v, part: part(v, ey.value) * 100 })))
const axeX = computed(() => vue.value === 'groupes'
  ? ordre.value.map((i, k) => ({ nom: nomDe(dim.value!, i), part: (k + 0.5) / ordre.value.length * 100 }))
  : (vue.value === 'tranches' ? ey.value : ex.value).g.map((v, _, g) => ({ nom: court(v), part: part(v, { bas: g[0]!, haut: g.at(-1)! }) * 100 })))

const actif = ref<number | null>(null)
watch(vue, (v) => {
  actif.value = null
  if (v !== 'volume') pret.value = false
})
const ordreX = computed(() => formes.value.map((f, i) => [f.x, i] as const).filter(([, i]) => formes.value[i]!.opacite! > 0.3).sort((a, b) => a[0] - b[0]).map(([, i]) => i))
function touche(ev: KeyboardEvent) {
  const pas = ev.key === 'ArrowRight' ? 1 : ev.key === 'ArrowLeft' ? -1 : 0, n = ordreX.value.length
  if (pas && n) actif.value = ordreX.value[((actif.value === null ? (pas > 0 ? -1 : 0) : ordreX.value.indexOf(actif.value)) + pas + n) % n]!
  else if (ev.key === 'Escape') actif.value = null
  else return
  ev.preventDefault()
}
const decrire = (i: number) => [
  ...e.measures.map((m, k) => [m.label, e.v[k]![i] == null ? 'vide' : nombre(e.v[k]![i]!, m.unit)]),
  ...cube.dimensions.map((c, k) => [c.label, nomDe(c, e.d[k]![i]!)]),
  ...(cube.period ? [[cube.time_label ?? 'Période', e.t[i] === null ? 'vide' : periode(cube.periods[e.t[i]!]!, cube.period)]] : []),
] as [string, string][]
const lu = computed(() => {
  const f = actif.value === null ? undefined : vue.value === 'volume' && pret.value ? lieu.value : formes.value[actif.value]
  if (!f) return
  const r = formes.value[actif.value!]!.l / 2, v = colonne(y.value)[actif.value!]
  return {
    x: Math.min(taille.value.l - 140, Math.max(120, f.x)), y: f.y, sous: f.y < 230, lignes: decrire(actif.value!),
    // Du grain jusqu'aux deux axes, comme sur un repère tracé à la règle.
    vise: vue.value === 'volume' ? null : { x: f.x + r, y: f.y + r }, situe: v == null ? '' : lier(situer(v, vus(y.value), de(y.value))),
  }
})
const survole = ref<number | null>(null)
const commente = computed(() => {
  const g = tas.value.find(t => t.i === survole.value)
  return g && direGroupe(g, de(y.value))
})
const dedans = computed(() => garde.value.filter(Boolean).length)
/* D'abord comment lire, ensuite ce que l'on voit. */
const guide = computed(() => lier({
  groupes: `Chaque point est une ligne du fichier. Plus il est haut, plus « ${de(y.value).label} » est grand. Un amas large veut dire beaucoup de lignes à cette valeur.`,
  tranches: `Chaque point est une ligne du fichier. Plus il est à droite, plus « ${de(y.value).label} » est grand. Une pile haute veut dire beaucoup de lignes à cette valeur.`,
  lien: `Chaque point est une ligne du fichier. Plus il est à droite, plus « ${de(x.value).label} » est grand ; plus il est haut, plus « ${de(y.value).label} » est grand. Si les points forment une pente, les deux bougent ensemble.`,
  volume: 'Chaque point est une ligne du fichier, placée selon trois mesures à la fois.',
}[vue.value]))
const phrase = computed(() => {
  if (vue.value === 'groupes') return commente.value ?? lireGroupes(tas.value, de(y.value))
  if (panne.value) return 'Le volume n\'a pas pu s\'ouvrir sur cet appareil. Le nuage à plat donne les mêmes valeurs.'
  if (vue.value === 'volume') return pret.value ? 'Faites glisser pour tourner. De face, de dessus et de côté, les distances sont exactes.' : 'Ouverture du volume…'
  if (vue.value === 'tranches') return lireRepartition(vus(y.value), de(y.value))
  const l = matrice?.links.find(k => [k.a, k.b].includes(x.value) && [k.a, k.b].includes(y.value))
  if (!l) return 'Un lien n\'est pas une cause.'
  if (l.state === 'computed') return 'L\'une de ces mesures se calcule à partir de l\'autre : le lien est attendu.'
  if (l.state === 'same') return 'Ces deux colonnes disent la même chose.'
  const faible = Math.abs(l.pearson) < Math.abs(l.spearman) ? l.pearson : l.spearman
  return l.state === 'linked'
    ? `${lireLien(faible, de(x.value), de(y.value))} Force mesurée : ${nombre(Math.round(faible * 100) / 100)}, où 0 veut dire aucun lien et 1 un lien parfait (${nombre(l.rows)} lignes, sans filtre). Un lien n'est pas une cause.`
    : `Aucun lien sûr : connaître l'une de ces mesures n'aide pas à deviner l'autre (${nombre(l.rows)} lignes, sans filtre).`
})
</script>

<template>
  <CadreGraphique
    titre="Ligne par ligne" :detail="`Un grain est une vraie ligne de votre fichier. ${e.t.length < e.rows ? `${nombre(e.t.length)} lignes tirées au hasard sur ${nombre(e.rows)}` : 'Toutes les lignes sont là'}${dedans < e.t.length ? `, dont ${nombre(dedans)} dans votre sélection` : ''}.`"
    :entetes="decrire(0).map(c => c[0])" :lignes="() => e.t.map((_, i) => decrire(i).map(c => c[1])).filter((_, i) => garde[i])"
  >
    <div class="reglages">
      <ChoixForme v-model="choix" :options="FORMES" nom="Rangement des grains" />
      <label v-if="vue === 'lien' || vue === 'volume'">Horizontal <select v-model="x"><option v-for="m in e.measures" :key="m.id" :value="m.id">{{ m.label }}</option></select></label>
      <label>{{ vue === 'lien' || vue === 'volume' ? 'Vertical' : 'Mesure' }} <select v-model="y"><option v-for="m in e.measures" :key="m.id" :value="m.id">{{ m.label }}</option></select></label>
      <label v-if="vue === 'volume'">Profondeur <select v-model="z"><option v-for="m in e.measures.filter(k => k.id !== x && k.id !== y)" :key="m.id" :value="m.id">{{ m.label }}</option></select></label>
      <label v-if="vue === 'groupes'">Par <select v-model="d"><option v-for="c in cube.dimensions" :key="c.id" :value="c.id">{{ c.label }}</option></select></label>
    </div>
    <div class="lecture">
      <p><strong>Comment lire</strong>{{ guide }}</p>
      <p aria-live="polite"><strong>Ce que l'on voit</strong>{{ phrase }}</p>
    </div>
    <p v-if="vue !== 'volume'" class="legende petit muet">
      <span><i class="s1" />{{ negatifs ? 'zéro ou plus' : 'une ligne' }}</span><span v-if="negatifs"><i class="s2" />en dessous de zéro</span>
      <span v-if="milieux.length || milieu"><i class="trait" /><MotAide mot="median">le milieu</MotAide></span>
      <span>Survolez un point pour lire sa ligne<template v-if="vue === 'groupes'">, ou un nom pour comprendre son groupe</template>.</span>
    </p>
    <div class="corps num" :class="{ profond: vue === 'volume' && pret }">
      <p v-if="vue !== 'tranches'" class="nom-y" aria-hidden="true">{{ titreAxe(y) }}</p>
      <div class="axe-y" :class="{ sans: vue === 'tranches' }" aria-hidden="true"><span v-for="g in axeY" :key="g.v" :style="{ bottom: `${g.part}%` }">{{ court(g.v) }}</span></div>
      <div ref="zone" class="zone" tabindex="0" role="group" aria-label="Lignes du fichier. Les flèches gauche et droite lisent chaque grain." @keydown="touche" @blur="actif = null">
        <i v-for="g in axeY" :key="g.v" class="grille" :class="{ zero: !g.v }" :style="{ bottom: `${g.part}%` }" />
        <template v-if="vue === 'lien' || vue === 'tranches'"><i v-for="g in axeX" :key="g.nom" class="grille droite" :class="{ zero: g.nom === '0' }" :style="{ left: `${g.part}%` }" /></template>
        <i v-if="vue !== 'tranches'" class="fleche haut" /><i v-if="vue !== 'groupes'" class="fleche bas" />
        <ToileFormes v-if="taille.l" class="toile" :formes="formes" :largeur="taille.l" :hauteur="taille.h" :actif="actif" :duree="760" :marge="14" @survol="i => actif = i" />
        <SceneGrains
          v-if="vue === 'volume'" ref="volume" :points="points" :axes="axes" :largeur="taille.l" :hauteur="taille.h" :grain="taille.l < 560 ? 6 : 9" :actif="actif"
          @survol="i => actif = i" @place="p => lieu = p" @pret="pret = true" @echec="renoncer"
        />
        <i v-for="g in milieux" :key="g.i" class="milieu" aria-hidden="true" :style="{ left: `${g.x}%`, bottom: `${g.y}%`, width: `${Math.min(16, 70 / ordre.length)}%` }"><span>{{ court(g.milieu) }}</span></i>
        <i v-if="milieu" class="milieu debout" aria-hidden="true" :style="{ left: `${milieu.part}%` }"><span>{{ court(milieu.v) }}</span></i>
        <template v-if="lu?.vise"><i v-if="vue !== 'tranches'" class="vise" :style="{ left: 0, top: `${lu.vise.y}px`, width: `${lu.vise.x}px`, height: 0 }" /><i class="vise" :style="{ left: `${lu.vise.x}px`, top: `${lu.vise.y}px`, width: 0, bottom: 0 }" /></template>
        <dl v-if="lu" class="bulle" :class="{ sous: lu.sous }" aria-hidden="true" :style="{ left: `${lu.x}px`, top: `${lu.y}px` }"><div v-if="lu.situe" class="situe">{{ lu.situe }}</div><div v-for="c in lu.lignes" :key="c[0]"><dt>{{ c[0] }}</dt><dd>{{ c[1] }}</dd></div></dl>
      </div>
      <div class="axe-x" :class="{ noms: vue === 'groupes' }" aria-hidden="true"><span v-for="(g, k) in axeX" :key="g.nom" :class="{ vu: vue === 'groupes' && survole === ordre[k] }" :style="{ left: `${g.part}%`, width: vue === 'groupes' ? `${100 / axeX.length}%` : undefined }" @pointerenter="survole = vue === 'groupes' ? ordre[k]! : null" @pointerleave="survole = null">{{ g.nom }}</span></div>
      <p v-if="vue !== 'groupes'" class="nom-x" aria-hidden="true">{{ titreAxe(vue === 'tranches' ? y : x) }}</p>
    </div>
    <p class="cache" aria-live="polite">{{ lu ? [lu.situe, ...lu.lignes.map(c => c.join(' : '))].filter(Boolean).join(', ') : '' }}</p>
  </CadreGraphique>
</template>

<style scoped>
.reglages { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 20px; margin-bottom: 12px; }
label { display: inline-flex; align-items: center; gap: 8px; }
select { min-height: 44px; padding: 0 10px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; }
.corps { display: grid; grid-template-columns: 56px minmax(0, 1fr); margin-top: 24px; font-size: 13px; color: var(--gris); }
.axe-y { position: relative; }
.axe-y span { position: absolute; right: 12px; transform: translateY(50%); white-space: nowrap; }
.zone { position: relative; height: clamp(280px, 30vw, 540px); margin-right: 14px; }
.grille { position: absolute; inset-inline: 0; height: 1px; background: var(--trait); }
.grille.droite { inset: 0 auto 0 0; width: 1px; height: auto; }
.zero { background: var(--champ); }
/* Le repère : deux axes fléchés, chacun avec le nom de sa mesure. */
.fleche { position: absolute; background: var(--encre); }
.haut { left: 0; bottom: 0; top: -14px; width: 1.5px; }
.bas { left: 0; right: -10px; bottom: 0; height: 1.5px; }
.fleche::after { content: ""; position: absolute; width: 7px; height: 7px; border: solid var(--encre); border-width: 1.5px 1.5px 0 0; }
.haut::after { top: 0; left: -3px; transform: rotate(-45deg); }
.bas::after { right: 0; top: -3px; transform: rotate(45deg); }
.nom-y, .nom-x { color: var(--encre); font-size: 14px; font-weight: 600; }
.nom-y { grid-column: 1 / -1; margin-bottom: 22px; }
.nom-x { grid-column: 2; margin-top: -6px; text-align: right; }
.milieu { position: absolute; z-index: 1; height: 0; border-top: 3px solid var(--encre); border-radius: 2px; transform: translate(-50%, 50%); pointer-events: none; }
.milieu span { position: absolute; left: 100%; top: -1.5px; margin-left: 6px; padding: 0 5px; border-radius: 5px; background: var(--fond); color: var(--encre); font-size: 13px; font-weight: 700; white-space: nowrap; transform: translateY(-50%); }
.debout { inset-block: 0; height: auto; border-top: 0; border-left: 3px solid var(--encre); transform: translateX(-50%); }
.debout span { top: 10px; }
.vise { position: absolute; z-index: 1; border: 0 dashed var(--encre); pointer-events: none; opacity: .7; }
.vise[style*="height: 0"] { border-top-width: 1.5px; }
.vise[style*="width: 0"] { border-left-width: 1.5px; }
.lecture { display: grid; gap: 10px 40px; max-width: 1100px; margin-top: 18px; }
.lecture p { text-align: left; }
.lecture strong { display: block; }
@media (min-width: 900px) { .lecture { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.legende { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 20px; margin-top: 16px; }
.legende span { display: inline-flex; align-items: center; gap: 7px; }
.legende i { width: 10px; height: 10px; border-radius: 50%; }
.legende .s1 { background: var(--s1); }
.legende .s2 { background: var(--s2); }
.legende .trait { width: 16px; height: 3px; border-radius: 2px; background: var(--encre); }
.toile { position: absolute; inset: 0; overflow: visible; }
/* En volume, les axes à plat laissent leur place à ceux de la scène. */
.axe-y, .axe-x, .nom-x, .nom-y, .grille, .fleche { transition: opacity .4s; }
.profond :is(.axe-y, .axe-x, .nom-x, .nom-y, .grille, .fleche, .toile) { opacity: 0; }
.profond .toile { visibility: hidden; }
.profond .axe-x { height: 56px; }
.axe-x { position: relative; grid-column: 2; height: 40px; margin: 10px 14px 0 0; }
.axe-x span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
.noms span { cursor: help; border-radius: 6px; transition: background .15s; }
.noms .vu { background: var(--brume); }
.noms span { padding-inline: 2px; color: var(--encre); font-size: 14px; line-height: 1.25; text-align: center; white-space: normal; overflow-wrap: anywhere; }
.bulle { position: absolute; z-index: 2; width: max-content; max-width: 260px; padding: 10px 14px; border-radius: 10px; background: var(--encre); color: var(--fond); font-size: 14px; line-height: 1.5; transform: translate(-50%, calc(-100% - 10px)); pointer-events: none; }
.bulle.sous { transform: translate(-50%, 18px); }
.bulle div { display: flex; justify-content: space-between; gap: 18px; }
.bulle dd { font-weight: 600; }
.bulle .situe { display: block; margin-bottom: 4px; padding-bottom: 6px; border-bottom: 1px solid color-mix(in oklab, currentColor 35%, transparent); font-weight: 650; }
@media (max-width: 560px) { .profond .axe-x { height: 104px; } .noms span { font-size: 12px; } .corps { grid-template-columns: 48px minmax(0, 1fr); } }
</style>
