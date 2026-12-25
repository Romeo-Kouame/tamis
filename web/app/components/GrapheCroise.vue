<script setup lang="ts">
/* Deux colonnes croisées. Les cases d'une carte de chaleur deviennent des surfaces : la même donnée, lue par sa couleur puis par sa taille. */
import { Grid3x3, LayoutDashboard } from '@lucide/vue'
import { hierarchy, treemap } from 'd3-hierarchy'
import type { Forme } from '~/utils/toile'

const { cube, mesure: demandee, selection, nom, detail, ecrire } = defineProps<{
  cube: Cube, mesure: Mesure, selection: Choix, nom: (m: Mesure) => string, detail: (m: Mesure) => string, ecrire: (m: Mesure, v: number, unite?: boolean) => string
}>()
const emit = defineEmits<{ choisir: [Choix] }>()

const FORMES = [{ id: 'chaleur' as const, nom: 'Chaleur', icone: Grid3x3 }, { id: 'surfaces' as const, nom: 'Surfaces', icone: LayoutDashboard }]
const forme = ref<'chaleur' | 'surfaces'>('chaleur')
const temps = cube.periods.length > 1 && cube.periods.length <= 24
const ligneId = ref(cube.dimensions[0]!.id)
const colonneId = ref(cube.dimensions[1]?.id ?? 't')
const colonnes = computed(() => [...cube.dimensions.filter(d => d.id !== ligneId.value).map(d => ({ id: d.id, nom: d.label })), ...(temps ? [{ id: 't', nom: cube.time_label ?? 'Période' }] : [])])
watch(ligneId, () => {
  if (!colonnes.value.some(c => c.id === colonneId.value)) colonneId.value = colonnes.value[0]!.id
})
const ligne = computed(() => cube.dimensions.find(d => d.id === ligneId.value)!)
const colonne = computed(() => cube.dimensions.find(d => d.id === colonneId.value))
const nomColonne = computed(() => colonne.value?.label ?? cube.time_label ?? 'Période')
/* La part de « En retard » croisée avec la livraison vaudrait toujours 0 ou 100 %. */
const mesure = computed(() => demandee.role === 'rate' && [ligne.value.label, colonne.value?.label].includes(demandee.label) ? EFFECTIF : demandee)

const nomDe = (d: Dimension | undefined, i: number, abrege = false) => d ? (i === d.empty ? 'Case vide' : d.values[i]!.label) : periode(cube.periods[i]!, cube.period, abrege)
const table = computed(() => croiser(cube, mesure.value, ligneId.value, colonneId.value, selection))
const rangs = computed(() => [...table.value.keys()].sort((a, b) => a - b))
const cols = computed(() => colonne.value ? [...new Set([...table.value.values()].flatMap(l => [...l.keys()]))].sort((a, b) => a - b) : cube.periods.map((_, i) => i))
const cases = computed(() => rangs.value.flatMap((a, r) => cols.value.map((b, c) => ({ a, b, r, c, v: table.value.get(a)!.get(b) ?? null }))))
const plus = computed(() => Math.max(0, ...cases.value.map(c => Math.abs(c.v ?? 0))) || 1)
/* Une surface ne sait montrer ni une valeur négative, ni une moyenne. */
const surfaces = computed(() => mesure.value.role === 'sum' && cases.value.every(c => (c.v ?? 0) >= 0) && cases.value.some(c => c.v))
const vue = computed(() => surfaces.value ? forme.value : 'chaleur')

const zone = useTemplateRef('zone')
const taille = useTaille(() => zone.value)
const marge = computed(() => taille.value.l < 560 ? 96 : 132)
const hauteur = computed(() => Math.max(300, rangs.value.length * 46 + 26))
const retenue = (c: { a: number, b: number }) => {
  const x = selection.valeurs[ligneId.value] ?? [], y = colonne.value ? selection.valeurs[colonneId.value] ?? [] : [], p = colonne.value ? null : selection.periode
  return (!x.length || x.includes(c.a)) && (!y.length || y.includes(c.b)) && (!p || (c.b >= p[0] && c.b <= p[1]))
}
const pave = computed(() => {
  if (vue.value !== 'surfaces' || !taille.value.l) return null
  interface Noeud { cle: string, v?: number, enfants?: Noeud[] }
  const racine = hierarchy<Noeud>({
    cle: '', enfants: rangs.value.map(a => ({ cle: `${a}`, enfants: cases.value.filter(c => c.a === a && c.v).map(c => ({ cle: `${c.a}-${c.b}`, v: c.v! })) })),
  }, n => n.enfants).sum(n => n.v ?? 0).sort((x, y) => y.value! - x.value!)
  return treemap<Noeud>().size([taille.value.l, hauteur.value]).paddingInner(3).paddingTop(n => n.depth === 1 ? 26 : 0).round(true)(racine)
})
const formes = computed(() => {
  const { l } = taille.value, pas = (l - marge.value) / cols.value.length, rang = (hauteur.value - 26) / rangs.value.length
  const places = new Map(pave.value?.leaves().map(n => [n.data.cle, n]))
  return cases.value.map((c): Forme => {
    const n = places.get(`${c.a}-${c.b}`), v = c.v ?? 0
    const place = vue.value === 'chaleur'
      ? { x: marge.value + c.c * pas + 1.5, y: c.r * rang + 1.5, l: pas - 3, h: rang - 3 }
      : n ? { x: n.x0, y: n.y0, l: n.x1 - n.x0, h: n.y1 - n.y0 } : { x: l / 2, y: hauteur.value / 2, l: 0, h: 0 }
    return { cle: `${c.a}-${c.b}`, ...place, arrondi: 5, teinte: v < 0 ? 's2' : 's1', force: 0.1 + 0.5 * Math.sqrt(Math.abs(v) / plus.value), opacite: c.v === null || (vue.value === 'surfaces' && !n) ? 0 : retenue(c) ? 1 : 0.3, retard: (c.r + c.c) * 12 }
  })
})
/* Les textes ne se montrent que là où ils tiennent. */
const enTexte = (v: number) => mesure.value.role === 'rate' ? ecrire(mesure.value, v, false) : court(v)
const largeur = (t: string) => t.length * 8
const lisible = computed(() => Math.max(0, ...cases.value.map(c => c.v === null ? 0 : largeur(enTexte(c.v)))) + 6 <= (taille.value.l - marge.value) / cols.value.length)
const textes = computed(() => cases.value.flatMap((c, i) => {
  const f = formes.value[i]!
  if (c.v === null || !f.opacite) return []
  const valeur = enTexte(c.v)
  const style = { left: `${f.x}px`, top: `${f.y}px`, width: `${f.l}px`, height: `${f.h}px`, opacity: retenue(c) ? 1 : 0.45 }
  if (vue.value === 'chaleur') return lisible.value ? [{ cle: f.cle, nom: '', valeur, style }] : []
  const tient = f.l >= largeur(valeur) + 18
  return tient && f.l > 74 && f.h > 44 ? [{ cle: f.cle, nom: nomDe(colonne.value, c.b, true), valeur, style }] : tient && f.h > 24 ? [{ cle: f.cle, nom: '', valeur, style }] : []
}))
const groupes = computed(() => pave.value?.children?.filter(n => n.x1 - n.x0 > 40).map(n => ({ cle: n.data.cle, nom: nomDe(ligne.value, +n.data.cle), style: { left: `${n.x0}px`, top: `${n.y0}px`, width: `${n.x1 - n.x0}px` } })) ?? [])

const actif = ref<number | null>(null)
/* Filtrer garde la case lue ; changer de colonnes la fait perdre. */
watch([ligneId, colonneId, () => cases.value.length], () => actif.value = null)
const lu = computed(() => {
  const c = actif.value === null ? undefined : cases.value[actif.value], f = c && formes.value[actif.value!]!
  if (!c || !f) return null
  return { x: Math.min(taille.value.l - 100, Math.max(100, f.x + f.l / 2)), y: f.y, titre: `${nomDe(ligne.value, c.a)}, ${nomDe(colonne.value, c.b)}`, valeur: c.v === null ? 'Aucune ligne' : ecrire(mesure.value, c.v) }
})
function choisir(i: number) {
  const c = cases.value[i]!
  if (c.v === null) return
  const x = selection.valeurs[ligneId.value] ?? [], y = colonne.value ? selection.valeurs[colonneId.value] ?? [] : selection.periode ?? []
  const deja = x.length === 1 && x[0] === c.a && new Set(y).size === 1 && y[0] === c.b
  emit('choisir', {
    valeurs: { ...selection.valeurs, [ligneId.value]: deja ? [] : [c.a], ...(colonne.value ? { [colonneId.value]: deja ? [] : [c.b] } : {}) },
    periode: colonne.value ? selection.periode : deja ? null : [c.b, c.b],
  })
}
function touche(e: KeyboardEvent) {
  const pas = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols.value.length, ArrowUp: -cols.value.length }[e.key]
  if (pas) {
    const suite = (actif.value ?? -pas) + pas
    if (suite >= 0 && suite < cases.value.length) actif.value = suite
  }
  else if ((e.key === 'Enter' || e.key === ' ') && actif.value !== null) choisir(actif.value)
  else if (e.key === 'Escape') actif.value = null
  else return
  e.preventDefault()
}
const phrase = computed(() => vue.value === 'surfaces' ? 'Une surface plus grande pèse plus dans le total.'
  : `Une couleur plus forte indique une valeur plus grande.${cases.value.some(c => (c.v ?? 0) < 0) ? ' L\'orange est négatif.' : ''}`)
</script>

<template>
  <CadreGraphique
    :titre="`${nom(mesure)} par ${ligne.label.toLowerCase()} et par ${colonne ? nomColonne.toLowerCase() : 'période'}`" :detail="`${detail(mesure)}. ${phrase}`"
    :entetes="[ligne.label, ...cols.map(b => nomDe(colonne, b, true))]" :lignes="() => rangs.map(a => [nomDe(ligne, a), ...cols.map(b => table.get(a)!.has(b) ? ecrire(mesure, table.get(a)!.get(b)!, false) : 'vide')])"
  >
    <div class="reglages">
      <ChoixForme v-if="surfaces" v-model="forme" :options="FORMES" nom="Forme du croisement" />
      <label>Lignes <select v-model="ligneId"><option v-for="d in cube.dimensions" :key="d.id" :value="d.id">{{ d.label }}</option></select></label>
      <label>Colonnes <select v-model="colonneId"><option v-for="c in colonnes" :key="c.id" :value="c.id">{{ c.nom }}</option></select></label>
    </div>
    <div
      ref="zone" class="zone" :style="{ height: `${hauteur}px` }" tabindex="0" role="group"
      aria-label="Croisement. Les flèches lisent chaque case, Entrée filtre le tableau de bord." @keydown="touche" @blur="actif = null"
    >
      <ToileFormes v-if="taille.l" class="toile" :formes="formes" :largeur="taille.l" :hauteur="hauteur" :actif="actif" @survol="i => actif = i" @choisir="choisir" />
      <Transition name="textes">
        <div :key="`${vue}-${ligneId}-${colonneId}`" class="textes num" aria-hidden="true">
          <template v-if="vue === 'chaleur' && taille.l">
            <span v-for="(a, r) in rangs" :key="a" class="lig" :style="{ width: `${marge - 10}px`, top: `${(r + 0.5) * (hauteur - 26) / rangs.length}px` }">{{ nomDe(ligne, a) }}</span>
            <span v-for="(b, c) in cols" v-show="(taille.l - marge) / cols.length > 40 || c % 3 === 0" :key="b" class="col" :style="{ left: `${marge + (c + 0.5) * (taille.l - marge) / cols.length}px`, maxWidth: `${Math.max(40, (taille.l - marge) / cols.length - 4)}px` }">{{ nomDe(colonne, b, true) }}</span>
          </template>
          <strong v-for="g in groupes" :key="g.cle" :style="g.style">{{ g.nom }}</strong>
          <span v-for="t in textes" :key="t.cle" class="case" :class="vue" :style="t.style"><em v-if="t.nom">{{ t.nom }}</em>{{ t.valeur }}</span>
        </div>
      </Transition>
      <p v-if="lu" class="bulle num" aria-hidden="true" :style="{ left: `${lu.x}px`, top: `${lu.y}px` }"><strong>{{ lu.valeur }}</strong>{{ lu.titre }}</p>
    </div>
    <p class="cache" aria-live="polite">{{ lu ? `${lu.titre} : ${lu.valeur}` : '' }}</p>
  </CadreGraphique>
</template>

<style scoped>
.reglages { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 20px; margin-bottom: 18px; }
label { display: inline-flex; align-items: center; gap: 8px; }
select { min-height: 44px; padding: 0 10px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; }
.zone { position: relative; }
.toile { position: absolute; inset: 0 auto auto 0; cursor: pointer; }
.textes { position: absolute; inset: 0; font-size: 14px; pointer-events: none; }
.textes > * { position: absolute; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lig { left: 0; transform: translateY(-50%); text-align: right; }
.col { bottom: 0; transform: translateX(-50%); color: var(--gris); }
.case.chaleur { display: grid; place-items: center; }
.case.surfaces { padding: 6px 8px; font-weight: 600; }
em { display: block; overflow: hidden; text-overflow: ellipsis; font-style: normal; font-weight: 400; }
.textes strong { line-height: 24px; }
.textes-enter-active { transition: opacity .25s .4s; }
.textes-leave-active { transition: opacity .1s; }
.textes-enter-from, .textes-leave-to { opacity: 0; }
.bulle { position: absolute; z-index: 2; display: grid; width: max-content; max-width: 220px; padding: 8px 12px; border-radius: 10px; background: var(--encre); color: var(--fond); font-size: 14px; line-height: 1.4; text-align: center; transform: translate(-50%, calc(-100% - 8px)); pointer-events: none; }
.bulle strong { font-size: 16px; }
@media (max-width: 560px) { .textes { font-size: 13px; } }
</style>
