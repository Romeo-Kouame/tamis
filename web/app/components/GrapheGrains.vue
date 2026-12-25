<script setup lang="ts">
/* Un grain est une vraie ligne du fichier. Il garde sa place dans l'échantillon et change seulement de rangement. */
import { AlignEndHorizontal, ChartScatter, Shapes } from '@lucide/vue'
import type { Forme } from '~/utils/toile'

const { cube, echantillon: e, matrice = null, mesure, selection } = defineProps<{
  cube: Cube, echantillon: Echantillon, matrice?: Matrice | null, mesure: string, selection: Choix
}>()
/** Les deux mesures à croiser, quand une décision ou la matrice le demande. */
const lien = defineModel<[string, string] | null>('lien', { default: null })

type Vue = 'lien' | 'groupes' | 'tranches'
const FORMES = [
  ...(e.measures.length > 1 ? [{ id: 'lien' as const, nom: 'Lien', icone: ChartScatter }] : []),
  ...(cube.dimensions.length ? [{ id: 'groupes' as const, nom: 'Par catégorie', icone: Shapes }] : []),
  { id: 'tranches' as const, nom: 'Répartition', icone: AlignEndHorizontal },
]
const vue = ref<Vue>(cube.dimensions.length ? 'groupes' : FORMES[0]!.id)
const connue = (id: string | undefined) => e.measures.some(m => m.id === id)
const y = ref(connue(mesure) ? mesure : e.measures[0]!.id)
const x = ref(e.measures.find(m => m.id !== y.value)?.id ?? y.value)
const d = ref(cube.dimensions[0]?.id ?? '')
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
const formes = computed(() => {
  const { l, h } = taille.value, r = l < 560 ? 6 : 8, vy = colonne(y.value), vx = colonne(x.value)
  const places = vue.value === 'tranches' ? empilerGrains(vy, ey.value, l, h, r)
    : vue.value === 'groupes' ? essaimer(vy, groupes.value, ordre.value, ey.value, l, h, r)
      : vy.map((v, i) => v === null || vx[i] == null ? null : { x: part(vx[i]!, ex.value) * l, y: part(v, ey.value) * h })
  return places.map((p, i): Forme => ({
    cle: `${i}`, x: (p?.x ?? l / 2) - r / 2, y: h - (p?.y ?? 0) - r / 2, l: r, h: r, arrondi: r / 2,
    teinte: (vy[i] ?? 0) < 0 ? 's2' : 's1', opacite: !p ? 0 : garde.value[i] ? 0.78 : 0.1, retard: (i % 24) * 9,
  }))
})
const axeY = computed(() => vue.value === 'tranches' ? [] : ey.value.g.map(v => ({ v, part: part(v, ey.value) * 100 })))
const axeX = computed(() => vue.value === 'groupes'
  ? ordre.value.map((i, k) => ({ nom: nomDe(dim.value!, i), part: (k + 0.5) / ordre.value.length * 100 }))
  : (vue.value === 'lien' ? ex.value : ey.value).g.map((v, _, g) => ({ nom: court(v), part: part(v, { bas: g[0]!, haut: g.at(-1)! }) * 100 })))

const actif = ref<number | null>(null)
watch(vue, () => actif.value = null)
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
  const f = actif.value === null ? undefined : formes.value[actif.value]
  return f && { x: Math.min(taille.value.l - 130, Math.max(110, f.x)), y: f.y, sous: f.y < 190, lignes: decrire(actif.value!) }
})
const dedans = computed(() => garde.value.filter(Boolean).length)
const phrase = computed(() => {
  if (vue.value === 'groupes') return `Chaque grain est posé à sa valeur : ${de(y.value).label.toLowerCase()} en hauteur.`
  if (vue.value === 'tranches') return 'Une pile haute regroupe beaucoup de lignes de valeur proche.'
  const l = matrice?.links.find(k => [k.a, k.b].includes(x.value) && [k.a, k.b].includes(y.value))
  if (!l) return 'Un lien n\'est pas une cause.'
  if (l.state === 'computed') return 'L\'une de ces mesures se calcule à partir de l\'autre : le lien est attendu.'
  if (l.state === 'same') return 'Ces deux colonnes disent la même chose.'
  const faible = Math.abs(l.pearson) < Math.abs(l.spearman) ? l.pearson : l.spearman
  return l.state === 'linked' ? `Lien de ${nombre(faible)} sur ${nombre(l.rows)} lignes, sans filtre (de −1 à 1). Un lien n'est pas une cause.` : `Aucun lien sûr entre ces deux mesures sur ${nombre(l.rows)} lignes.`
})
</script>

<template>
  <CadreGraphique
    titre="Ligne par ligne" :detail="`Un grain est une vraie ligne de votre fichier. ${e.t.length < e.rows ? `${nombre(e.t.length)} lignes tirées au hasard sur ${nombre(e.rows)}` : 'Toutes les lignes sont là'}${dedans < e.t.length ? `, dont ${nombre(dedans)} dans votre sélection` : ''}.`"
    :entetes="decrire(0).map(c => c[0])" :lignes="() => e.t.map((_, i) => decrire(i).map(c => c[1])).filter((_, i) => garde[i])"
  >
    <div class="reglages">
      <ChoixForme v-model="vue" :options="FORMES" nom="Rangement des grains" />
      <label v-if="vue === 'lien'">Horizontal <select v-model="x"><option v-for="m in e.measures" :key="m.id" :value="m.id">{{ m.label }}</option></select></label>
      <label>{{ vue === 'lien' ? 'Vertical' : 'Mesure' }} <select v-model="y"><option v-for="m in e.measures" :key="m.id" :value="m.id">{{ m.label }}</option></select></label>
      <label v-if="vue === 'groupes'">Par <select v-model="d"><option v-for="c in cube.dimensions" :key="c.id" :value="c.id">{{ c.label }}</option></select></label>
    </div>
    <p class="petit muet" aria-live="polite">{{ phrase }}</p>
    <div class="corps num">
      <div class="axe-y" aria-hidden="true"><span v-for="g in axeY" :key="g.v" :style="{ bottom: `${g.part}%` }">{{ court(g.v) }}</span></div>
      <div ref="zone" class="zone" tabindex="0" role="group" aria-label="Lignes du fichier. Les flèches gauche et droite lisent chaque grain." @keydown="touche" @blur="actif = null">
        <i v-for="g in axeY" :key="g.v" class="grille" :class="{ zero: !g.v }" :style="{ bottom: `${g.part}%` }" />
        <ToileFormes v-if="taille.l" class="toile" :formes="formes" :largeur="taille.l" :hauteur="taille.h" :actif="actif" :duree="760" :marge="14" @survol="i => actif = i" />
        <dl v-if="lu" class="bulle" :class="{ sous: lu.sous }" aria-hidden="true" :style="{ left: `${lu.x}px`, top: `${lu.y}px` }"><div v-for="c in lu.lignes" :key="c[0]"><dt>{{ c[0] }}</dt><dd>{{ c[1] }}</dd></div></dl>
      </div>
      <div class="axe-x" :class="{ noms: vue === 'groupes' }" aria-hidden="true"><span v-for="g in axeX" :key="g.nom" :style="{ left: `${g.part}%`, width: vue === 'groupes' ? `${100 / axeX.length}%` : undefined }">{{ g.nom }}</span></div>
    </div>
    <p class="cache" aria-live="polite">{{ lu ? lu.lignes.map(c => c.join(' : ')).join(', ') : '' }}</p>
  </CadreGraphique>
</template>

<style scoped>
.reglages { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 20px; margin-bottom: 12px; }
label { display: inline-flex; align-items: center; gap: 8px; }
select { min-height: 44px; padding: 0 10px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; }
.corps { display: grid; grid-template-columns: 56px minmax(0, 1fr); margin-top: 24px; font-size: 13px; color: var(--gris); }
.axe-y { position: relative; }
.axe-y span { position: absolute; right: 12px; transform: translateY(50%); white-space: nowrap; }
.zone { position: relative; height: clamp(280px, 34vw, 380px); margin-right: 14px; }
.grille { position: absolute; inset-inline: 0; height: 1px; background: var(--trait); }
.zero { background: var(--champ); }
.toile { position: absolute; inset: 0; overflow: visible; }
.axe-x { position: relative; grid-column: 2; height: 40px; margin: 10px 14px 0 0; }
.axe-x span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
.noms span { padding-inline: 2px; color: var(--encre); font-size: 14px; line-height: 1.25; text-align: center; white-space: normal; overflow-wrap: anywhere; }
.bulle { position: absolute; z-index: 2; width: max-content; max-width: 260px; padding: 10px 14px; border-radius: 10px; background: var(--encre); color: var(--fond); font-size: 14px; line-height: 1.5; transform: translate(-50%, calc(-100% - 10px)); pointer-events: none; }
.bulle.sous { transform: translate(-50%, 18px); }
.bulle div { display: flex; justify-content: space-between; gap: 18px; }
.bulle dd { font-weight: 600; }
@media (max-width: 560px) { .noms span { font-size: 12px; } .corps { grid-template-columns: 48px minmax(0, 1fr); } }
</style>
