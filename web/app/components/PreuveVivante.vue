<script setup lang="ts">
/* La carte de décision s'ouvre et devient son graphique : les douze barres de la carte sont les mêmes que celles de la preuve. */
import type { Trace as FormeDessinee, Teinte } from '~/utils/toile'
import { ArrowLeft, BarChart3, Grid3x3, Sigma, SlidersHorizontal, Table2 } from '@lucide/vue'

type Vue = 'chaleur' | 'periodes' | 'total'
const { cube, decision, preuve, balise = 'h3', explorer = 'Explorer dans le tableau de bord' } = defineProps<{ cube: Cube, decision: Decision, preuve: Preuve, balise?: 'h2' | 'h3', explorer?: string }>()
const emit = defineEmits<{ prouver: [] }>()
const { t } = useLangue()

const { mesure, dimension, series, cachees } = preuve
const UNITE = ({ day: t('jour'), week: t('semaine'), month: t('mois'), year: t('année') } as Record<string, string>)[cube.period ?? ''] ?? t('période')
/* Des moyennes ou des parts ne s'additionnent pas : pas de total pour elles. */
const FORMES = [
  { id: 'chaleur' as const, nom: t('Chaleur'), icone: Grid3x3 },
  { id: 'periodes' as const, nom: t('Par {unite}', { unite: UNITE }), icone: BarChart3 },
  ...(mesure.role === 'sum' ? [{ id: 'total' as const, nom: t('Total'), icone: Sigma }] : []),
]
const ecrire = (v: number | null, unite = true) => v === null ? t('vide') : mesure.role === 'rate' ? `${nombre(Math.round(v * 1000) / 10)}\u00a0%` : nombre(v, unite ? mesure.unit : null)
const nomMesure = mesure.role === 'rate' ? lier(`Part « ${mesure.value ?? 'Oui'} »`) : t(mesure.label)

const N = cube.periods.length
const cases = series.flatMap((l, rang) => l.valeurs.map((v, m) => ({ rang, m, v, nom: t(l.nom), vise: l.vise })))
const toutes = cases.map(c => c.v ?? 0)
const plafond = Math.max(0, ...toutes), plancher = Math.min(0, ...toutes), force = Math.max(plafond, -plancher) || 1
const visee = series.find(l => l.vise)!
const negatifs = visee.valeurs.filter(v => v !== null && v < 0).length
const mois = cube.periods.map(p => periode(p, cube.period, true))
/* Échelle de la carte fermée, qui ne montre que la valeur visée. */
const haute = Math.max(0, ...visee.valeurs.map(v => v ?? 0)), etendue = haute - Math.min(0, ...visee.valeurs.map(v => v ?? 0)) || 1
const abreger = (t: string) => t.length > 17 ? `${t.slice(0, 16)}…` : t

const ouvert = ref(false)
const forme = ref<Vue>('chaleur')
const tableau = ref(false)
const actif = ref<number | null>(null)
const racine = useTemplateRef('racine'), contenu = useTemplateRef('contenu'), zone = useTemplateRef('zone')
const retour = useTemplateRef('retour'), ouvrir = useTemplateRef('ouvrir')

/* Place de la zone du graphique dans la carte, mesurée après chaque changement. */
const cadre = shallowRef({ x: 0, y: 0, l: 0, h: 0, carte: 0, large: 0, toile: 0 })
const mesurer = () => {
  if (!racine.value || !contenu.value || !zone.value) return
  const r = racine.value.getBoundingClientRect(), z = zone.value.getBoundingClientRect(), carte = contenu.value.offsetHeight
  // La toile couvre la plus grande des deux hauteurs, pour qu'aucune barre ne soit coupée en route.
  cadre.value = { x: z.left - r.left, y: z.top - r.top, l: z.width, h: z.height, carte, large: r.width, toile: Math.max(carte, cadre.value.carte) }
}

/* Les mêmes barres dans toutes les formes : seules leur place et leur couleur changent. */
const formes = computed(() => {
  const { x, y, l, h } = cadre.value, sortie: FormeDessinee[] = []
  const etroit = l < 560, marge = etroit ? 106 : 128, pied = 26
  const poser = (c: typeof cases[number], gauche: number, haut: number, large: number, haute: number, teinte: Teinte, force = 1, opacite = 1) =>
    sortie.push({ cle: `${c.rang}-${c.m}`, x: gauche, y: haut, l: large, h: haute, arrondi: 4, teinte, force, opacite: c.v === null ? 0 : opacite })
  if (!ouvert.value) {
    const pas = l / N, echelle = (h - pied) * 0.94 / etendue, zero = y + haute * echelle
    for (const c of cases) {
      const v = c.v ?? 0, taille = c.vise ? Math.max(2, Math.abs(v) * echelle) : 0
      poser(c, x + c.m * pas + pas * 0.12, c.vise ? (v < 0 ? zero : zero - taille) : y + (h - pied) / 2, pas * 0.76, taille, 'sur-citron', 1, c.vise ? 1 : 0)
    }
    return sortie
  }
  const large = l - marge, rang = (h - pied) / series.length, pas = large / N
  const teinte = (v: number): Teinte => v < 0 ? 's2' : 's1'
  if (forme.value === 'chaleur') {
    for (const c of cases) poser(c, x + marge + c.m * pas + 1.5, y + c.rang * rang + 1.5, pas - 3, rang - 3, teinte(c.v ?? 0), 0.18 + 0.82 * Math.sqrt(Math.abs(c.v ?? 0) / force))
  }
  else if (forme.value === 'periodes') {
    const echelle = rang * 0.92 / (plafond - plancher || 1), zero = rang * 0.04 + plafond * echelle
    for (const c of cases) {
      const v = c.v ?? 0, taille = Math.max(1, Math.abs(v) * echelle)
      poser(c, x + marge + c.m * pas + pas * 0.14, y + c.rang * rang + (v < 0 ? zero : zero - taille), pas * 0.72, taille, teinte(v))
    }
  }
  else {
    const bord = etroit ? 0 : 124
    const max = Math.max(0, ...series.map(r => r.total)), min = Math.min(0, ...series.map(r => r.total))
    const echelle = (large - bord) / (max - min || 1), zero = -min * echelle
    const cumul = series.map(() => 0)
    for (const c of cases) {
      const v = c.v ?? 0, debut = cumul[c.rang]!, fin = cumul[c.rang] = debut + v
      poser(c, x + marge + zero + Math.min(debut, fin) * echelle, y + c.rang * rang + rang * 0.2, Math.max(1, Math.abs(v) * echelle - 1.5), rang * 0.6, teinte(v))
    }
  }
  return sortie
})
const reperes = computed(() => {
  const { x, y, l, h } = cadre.value, marge = l < 560 ? 106 : 128, rang = (h - 26) / series.length
  return {
    noms: series.map((r, i) => ({ ...r, x: x + marge - 10, y: y + (i + 0.5) * rang })),
    totaux: series.map((r, i) => ({ texte: ecrire(r.total), y: y + (i + 0.5) * rang, x: x + l })),
    mois: mois.map((m, i) => ({ m, x: x + marge + (i + 0.5) * (l - marge) / N, y: y + h - 6 })),
    fermes: [0, N - 1].map(i => ({ m: mois[i]!, x: x + (i + 0.5) * l / N, y: y + h - 6 })),
    pas: (l - marge) / N,
    zeros: series.map((_, i) => ({ x1: x + marge, x2: x + l, y: y + i * rang + rang * 0.04 + plafond * rang * 0.92 / (plafond - plancher || 1) })),
  }
})

/* Le même titre reste à l'écran : il part de sa place précédente. */
const titre = useTemplateRef<HTMLElement>('titre')
const GLISSE = { duration: 620, easing: 'cubic-bezier(.2, .8, .2, 1)' }
/* La page prend sa place définitive d'un coup ; ce qui suit la carte glisse ensuite, sans recalcul à chaque image. */
function glisserLaSuite(ecart: number) {
  if (!ecart || !racine.value) return
  if (ecart > 0) racine.value.animate([{ clipPath: `inset(0 0 ${ecart}px 0 round 18px)` }, { clipPath: 'inset(0 round 18px)' }], GLISSE)
  for (let el: Element | null = racine.value; el && el !== document.body; el = el.parentElement) {
    for (let s = el.nextElementSibling; s; s = s.nextElementSibling) s.animate([{ transform: `translateY(${-ecart}px)` }, { transform: 'none' }], GLISSE)
  }
}

async function basculer(v: boolean) {
  const avant = titre.value?.getBoundingClientRect(), hauteur = cadre.value.carte
  ouvert.value = v
  tableau.value = false
  actif.value = null
  await nextTick()
  mesurer()
  const apres = titre.value?.getBoundingClientRect()
  if (avant && apres && !calme()) {
    glisserLaSuite(cadre.value.carte - hauteur)
    titre.value!.animate([{ transform: `translate(${avant.left - apres.left}px, ${avant.top - apres.top}px)` }, { transform: 'none' }], { ...GLISSE, duration: 500 })
  }
  const suite = v ? retour.value : ouvrir.value
  suite?.focus({ preventScroll: true })
}
watch(forme, () => tableau.value = false)
watch(tableau, async () => {
  await nextTick()
  mesurer()
})
const infos = computed(() => {
  if (actif.value === null || !ouvert.value) return null
  const c = cases[actif.value]!, f = formes.value[actif.value]!
  return { x: Math.min(cadre.value.large - 100, Math.max(100, f.x + f.l / 2)), y: f.y, titre: `${c.nom}, ${periode(cube.periods[c.m]!, cube.period)}`, valeur: ecrire(c.v) }
})
const phrase = computed(() => ({
  chaleur: `${negatifs ? `${t('{nom} : négatif {n} fois sur {total}.', { nom: t(visee.nom), n: negatifs, total: N })} ` : ''}${t('Une couleur plus forte indique une valeur plus grande.')}`,
  periodes: `${t('La même échelle pour toutes les lignes.')}${plancher < 0 ? ` ${t('Les barres sous la ligne sont négatives.')}` : ''}`,
  total: t('Toutes les périodes mises bout à bout : {nom} termine à {total}.', { nom: t(visee.nom), total: ecrire(visee.total) }),
})[forme.value] + (cachees ? ` ${t('{n} valeurs moins fréquentes ne sont pas dessinées.', { n: cachees })}` : ''))

let taille: ResizeObserver | undefined
onMounted(() => {
  mesurer()
  taille = new ResizeObserver(() => {
    mesurer()
    })
  taille.observe(contenu.value!)
})
onBeforeUnmount(() => taille?.disconnect())
</script>

<template>
  <article ref="racine" class="carte" :class="{ ouvert }" :style="{ height: cadre.carte ? `${cadre.carte}px` : undefined }" @keydown.esc="ouvert && basculer(false)">
    <ToileFormes v-if="cadre.l" class="toile" :formes="formes" :largeur="cadre.large" :hauteur="cadre.toile" :actif="ouvert ? actif : null" @survol="i => actif = ouvert ? i : null" />
    <div ref="contenu" class="contenu">
      <div class="texte">
        <component :is="balise" ref="titre" class="titre">{{ t(decision.title) }}</component>
        <template v-if="!ouvert">
          <p>{{ t(decision.explanation ?? decision.evidence) }}</p>
          <p class="action">{{ t(decision.action) }}</p>
          <NiveauConfiance :niveau="decision.confidence" />
          <div class="rang"><button ref="ouvrir" class="btn" type="button" @click="basculer(true)">Voir la preuve</button><slot /></div>
        </template>
        <button v-else ref="retour" class="lien" type="button" @click="basculer(false)"><ArrowLeft :size="20" :stroke-width="1.75" aria-hidden="true" />Revenir à la décision</button>
      </div>
      <div v-if="ouvert" class="outils">
        <ChoixForme v-model="forme" :options="FORMES" nom="Forme du graphique" />
        <p aria-live="polite"><strong>{{ nomMesure }}.</strong> {{ phrase }}</p>
      </div>
      <div ref="zone" class="zone" />
      <div v-if="ouvert" class="voir">
        <button class="lien" type="button" :aria-expanded="tableau" @click="tableau = !tableau"><Table2 :size="20" :stroke-width="1.75" aria-hidden="true" />{{ tableau ? t('Masquer le tableau') : t('Voir en tableau') }}</button>
        <button class="lien" type="button" @click="emit('prouver')"><SlidersHorizontal :size="20" :stroke-width="1.75" aria-hidden="true" />{{ explorer }}</button>
      </div>
      <p v-if="ouvert" class="muet petit">{{ t(decision.evidence) }}</p>
      <CadreTableau v-if="tableau" :nom="t('{mesure} par {dimension} et par {unite}', { mesure: nomMesure, dimension: t(dimension.label), unite: UNITE })">
        <table>
          <thead><tr><th scope="col">{{ t(dimension.label) }}</th><th v-for="m in mois" :key="m" scope="col" class="num">{{ m }}</th><th scope="col" class="num">{{ mesure.role === 'sum' ? t('Total') : t('Ensemble') }}</th></tr></thead>
          <tbody><tr v-for="l in series" :key="l.i"><th scope="row">{{ t(l.nom) }}</th><td v-for="(v, m) in l.valeurs" :key="m" class="num">{{ ecrire(v, false) }}</td><td class="num"><strong>{{ ecrire(l.total, false) }}</strong></td></tr></tbody>
        </table>
      </CadreTableau>
    </div>

    <svg v-if="cadre.l" class="dessin" :role="ouvert ? undefined : 'img'" :aria-hidden="ouvert" :aria-label="ouvert ? undefined : `${nomMesure}, ${t(visee.nom)}, ${t('Par {unite}', { unite: UNITE })}${negatifs ? `. ${t('{nom} : négatif {n} fois sur {total}.', { nom: t(visee.nom), n: negatifs, total: N })}` : ''}`">
      <g class="reperes" :class="{ vu: !ouvert }">
        <text v-for="m in reperes.fermes" :key="m.m" :x="m.x" :y="m.y" text-anchor="middle">{{ m.m }}</text>
      </g>
      <g class="reperes" :class="{ vu: ouvert }">
        <text v-for="n in reperes.noms" :key="n.i" :x="n.x" :y="n.y" dy=".35em" text-anchor="end" :class="{ vise: n.vise }">{{ abreger(t(n.nom)) }}</text>
      </g>
      <g class="reperes" :class="{ vu: ouvert && forme !== 'total' }">
        <text v-for="(m, i) in reperes.mois" v-show="reperes.pas > 44 || i % 3 === 0" :key="m.m" :x="m.x" :y="m.y" text-anchor="middle">{{ m.m }}</text>
      </g>
      <g class="reperes zero" :class="{ vu: ouvert && forme === 'periodes' }">
        <line v-for="z in reperes.zeros" :key="z.y" :x1="z.x1" :x2="z.x2" :y1="z.y" :y2="z.y" />
      </g>
      <g class="reperes totaux" :class="{ vu: ouvert && forme === 'total' && cadre.l >= 560 }">
        <text v-for="somme in reperes.totaux" :key="somme.y" :x="somme.x" :y="somme.y" dy=".35em" text-anchor="end">{{ somme.texte }}</text>
      </g>
    </svg>
    <p v-if="infos" class="bulle" aria-hidden="true" :style="{ left: `${infos.x}px`, top: `${infos.y}px` }"><strong>{{ infos.valeur }}</strong>{{ infos.titre }}</p>
  </article>
</template>

<style scoped>
.carte { position: relative; overflow: clip; border-radius: 18px; background: var(--citron); color: var(--sur-citron); box-shadow: inset 0 0 0 1px transparent; transition: background .45s, color .3s, box-shadow .45s; }
.carte.ouvert { background: var(--surface); color: var(--encre); box-shadow: inset 0 0 0 1px var(--trait); }
.toile { position: absolute; inset: 0 auto auto 0; }
/* Le texte passe au-dessus de la toile ; la zone du graphique, vide, laisse passer le pointeur. */
.contenu { position: relative; pointer-events: none; display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 24px 56px; padding: clamp(22px, 3.6vw, 44px); }
.contenu > :not(.zone) { pointer-events: auto; }
.ouvert .contenu { grid-template-columns: minmax(0, 1fr); gap: 20px; }
.texte { display: grid; align-content: center; justify-items: start; gap: 16px; }
.ouvert .texte { grid-template-columns: minmax(0, 1fr) auto; align-items: center; }
.titre { font-size: clamp(25px, 3vw, 36px); line-height: 1.12; text-wrap: balance; }
.texte > p { max-width: 46ch; font-size: 18px; }
.action { font-weight: 600; }
.carte:not(.ouvert) :focus-visible { outline-color: var(--sur-citron); }
.carte:not(.ouvert) .btn { --plein: var(--sur-citron); --socle: #6f7f1c; background: var(--sur-citron); border-color: var(--sur-citron); color: #fff; }
.carte:not(.ouvert) .btn:hover { background: #2a2f63; }
.zone { min-height: 250px; }
.ouvert .zone { height: clamp(360px, 44vw, 460px); }
.voir { display: flex; flex-wrap: wrap; gap: 0 20px; }
.outils { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 24px; }
.outils p { flex: 1 1 320px; color: var(--gris); }
.dessin { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; overflow: visible; }
.reperes { opacity: 0; transition: opacity .15s; font-size: 14px; fill: var(--gris); pointer-events: none; }
.reperes.vu { opacity: 1; transition: opacity .3s .25s; }
.carte:not(.ouvert) .reperes { fill: var(--sur-citron); }
.zero { stroke: var(--champ); }
.reperes .vise, .totaux { fill: var(--encre); font-weight: 600; font-variant-numeric: tabular-nums; }
.bulle { position: absolute; z-index: 2; display: grid; width: max-content; max-width: 220px; padding: 8px 12px; border-radius: 10px; background: var(--encre); color: var(--fond); font-size: 14px; line-height: 1.4; text-align: center; transform: translate(-50%, calc(-100% - 8px)); pointer-events: none; }
.bulle strong { font-size: 16px; font-variant-numeric: tabular-nums; }
@media (max-width: 820px) {
  .contenu { grid-template-columns: minmax(0, 1fr); }
  .zone { min-height: 190px; }
  .ouvert .texte { grid-template-columns: minmax(0, 1fr); }
}
</style>
