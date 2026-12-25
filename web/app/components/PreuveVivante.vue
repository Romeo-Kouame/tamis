<script setup lang="ts">
/* La carte de décision s'ouvre et devient son graphique : les douze barres de la carte sont les mêmes que celles de la preuve. */
import { ArrowLeft, BarChart3, Grid3x3, Sigma, SlidersHorizontal, Table2 } from '@lucide/vue'

type Forme = 'chaleur' | 'periodes' | 'total'
const { cube, decision, preuve, balise = 'h3', explorer = 'Explorer dans le tableau de bord' } = defineProps<{ cube: Cube, decision: Decision, preuve: Preuve, balise?: 'h2' | 'h3', explorer?: string }>()
const emit = defineEmits<{ prouver: [] }>()

const { mesure, dimension, series, cachees } = preuve
const UNITE = ({ day: 'jour', week: 'semaine', month: 'mois', year: 'année' } as Record<string, string>)[cube.period ?? ''] ?? 'période'
/* Des moyennes ou des parts ne s'additionnent pas : pas de total pour elles. */
const FORMES = [
  { id: 'chaleur' as const, nom: 'Chaleur', icone: Grid3x3 },
  { id: 'periodes' as const, nom: `Par ${UNITE}`, icone: BarChart3 },
  ...(mesure.role === 'sum' ? [{ id: 'total' as const, nom: 'Total', icone: Sigma }] : []),
]
const ecrire = (v: number | null, unite = true) => v === null ? 'vide' : mesure.role === 'rate' ? `${nombre(Math.round(v * 1000) / 10)}\u00a0%` : nombre(v, unite ? mesure.unit : null)
const nomMesure = mesure.role === 'rate' ? lier(`Part « ${mesure.value ?? 'Oui'} »`) : mesure.label

const N = cube.periods.length
const cases = series.flatMap((l, rang) => l.valeurs.map((v, m) => ({ rang, m, v, nom: l.nom, vise: l.vise })))
const toutes = cases.map(c => c.v ?? 0)
const plafond = Math.max(0, ...toutes), plancher = Math.min(0, ...toutes), force = Math.max(plafond, -plancher) || 1
const visee = series.find(l => l.vise)!
const negatifs = visee.valeurs.filter(v => v !== null && v < 0).length
const mois = cube.periods.map(p => periode(p, cube.period, true))
/* Échelle de la carte fermée, qui ne montre que la valeur visée. */
const haute = Math.max(0, ...visee.valeurs.map(v => v ?? 0)), etendue = haute - Math.min(0, ...visee.valeurs.map(v => v ?? 0)) || 1
const abreger = (t: string) => t.length > 17 ? `${t.slice(0, 16)}…` : t

const ouvert = ref(false)
const forme = ref<Forme>('chaleur')
const tableau = ref(false)
const actif = ref<number | null>(null)
const racine = useTemplateRef('racine'), contenu = useTemplateRef('contenu'), zone = useTemplateRef('zone')
const retour = useTemplateRef('retour'), ouvrir = useTemplateRef('ouvrir')

/* Place de la zone du graphique dans la carte, mesurée après chaque changement. */
const cadre = shallowRef({ x: 0, y: 0, l: 0, h: 0, carte: 0 })
const mesurer = () => {
  if (!racine.value || !contenu.value || !zone.value) return
  const r = racine.value.getBoundingClientRect(), z = zone.value.getBoundingClientRect()
  cadre.value = { x: z.left - r.left, y: z.top - r.top, l: z.width, h: z.height, carte: contenu.value.offsetHeight }
}

/** Cinq nombres par case : gauche, haut, largeur, hauteur, opacité. La hauteur de la carte vient en dernier. */
const geometrie = computed(() => {
  const { x, y, l, h, carte } = cadre.value, sortie: number[] = []
  const etroit = l < 560, marge = etroit ? 106 : 128, pied = 26
  if (!ouvert.value) {
    const pas = l / N, echelle = (h - pied) * 0.94 / etendue, zero = y + haute * echelle
    for (const c of cases) {
      const v = c.v ?? 0, taille = c.vise ? Math.max(2, Math.abs(v) * echelle) : 0
      sortie.push(x + c.m * pas + pas * 0.12, c.vise ? (v < 0 ? zero : zero - taille) : y + (h - pied) / 2, pas * 0.76, taille, c.vise && c.v !== null ? 1 : 0)
    }
  }
  else {
    const large = l - marge, rang = (h - pied) / series.length, pas = large / N
    if (forme.value === 'chaleur') {
      for (const c of cases) sortie.push(x + marge + c.m * pas + 1.5, y + c.rang * rang + 1.5, pas - 3, rang - 3, c.v === null ? 0 : 1)
    }
    else if (forme.value === 'periodes') {
      const echelle = rang * 0.92 / (plafond - plancher || 1), zero = rang * 0.04 + plafond * echelle
      for (const c of cases) {
        const v = c.v ?? 0, taille = Math.max(1, Math.abs(v) * echelle)
        sortie.push(x + marge + c.m * pas + pas * 0.14, y + c.rang * rang + (v < 0 ? zero : zero - taille), pas * 0.72, taille, c.v === null ? 0 : 1)
      }
    }
    else {
      const bord = etroit ? 0 : 124
      const max = Math.max(0, ...series.map(r => r.total)), min = Math.min(0, ...series.map(r => r.total))
      const echelle = (large - bord) / (max - min || 1), zero = -min * echelle
      const cumul = series.map(() => 0)
      for (const c of cases) {
        const v = c.v ?? 0, debut = cumul[c.rang]!, fin = cumul[c.rang] = debut + v
        sortie.push(x + marge + zero + Math.min(debut, fin) * echelle, y + c.rang * rang + rang * 0.2, Math.max(1, Math.abs(v) * echelle - 1.5), rang * 0.6, 1)
      }
    }
  }
  return [...sortie, carte]
})
/* Les barres sont déplacées directement dans la page : repasser par Vue à chaque image coûte trop cher sur un petit téléphone. */
const barres = useTemplateRef<SVGRectElement[]>('barres')
const vu = useGlisse(() => geometrie.value, 620)
const poser = () => {
  const v = vu.value
  if (!barres.value?.length || !racine.value) return
  barres.value.forEach((el, k) => {
    const j = k * 5, l = Math.max(0, v[j + 2]!), h = Math.max(0, v[j + 3]!)
    el.setAttribute('x', v[j]!.toFixed(1))
    el.setAttribute('y', v[j + 1]!.toFixed(1))
    el.setAttribute('width', l.toFixed(1))
    el.setAttribute('height', h.toFixed(1))
    el.setAttribute('rx', Math.min(4, l / 2, h / 2).toFixed(1))
    el.style.opacity = v[j + 4]!.toFixed(2)
  })
  racine.value.style.height = `${v[cases.length * 5]!}px`
}
watch(vu, poser, { flush: 'post' })

const couleur = (c: typeof cases[number]) => {
  if (!ouvert.value) return 'var(--sur-citron)'
  const v = c.v ?? 0, teinte = v < 0 ? 'var(--s2)' : 'var(--s1)'
  if (forme.value !== 'chaleur') return teinte
  return `color-mix(in oklab, ${teinte} ${Math.round(18 + 82 * Math.sqrt(Math.abs(v) / force))}%, var(--surface))`
}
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
const formes = useTemplateRef('formes')
const pastille = ref({ x: 0, l: 0 })
const marquer = () => {
  const bouton = formes.value?.querySelector<HTMLElement>('[aria-pressed=true]')
  if (bouton) pastille.value = { x: bouton.offsetLeft, l: bouton.offsetWidth }
}
watch(forme, () => nextTick(marquer))

async function basculer(v: boolean) {
  const avant = titre.value?.getBoundingClientRect()
  ouvert.value = v
  tableau.value = false
  actif.value = null
  await nextTick()
  mesurer()
  marquer()
  const apres = titre.value?.getBoundingClientRect()
  if (avant && apres && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    titre.value!.animate([{ transform: `translate(${avant.left - apres.left}px, ${avant.top - apres.top}px)` }, { transform: 'none' }], { duration: 500, easing: 'cubic-bezier(.2, .8, .2, 1)' })
  }
  const suite = v ? retour.value : ouvrir.value
  suite?.focus({ preventScroll: true })
}
watch(tableau, async () => {
  await nextTick()
  mesurer()
})
const infos = computed(() => {
  if (actif.value === null || !ouvert.value) return null
  const c = cases[actif.value]!, [x, y, large] = geometrie.value.slice(actif.value * 5) as [number, number, number], l = racine.value?.clientWidth ?? 0
  return { x: Math.min(l - 100, Math.max(100, x + large / 2)), y, titre: `${c.nom}, ${periode(cube.periods[c.m]!, cube.period)}`, valeur: ecrire(c.v) }
})
const phrase = computed(() => ({
  chaleur: `${negatifs ? `${visee.nom} : négatif ${negatifs} fois sur ${N}. ` : ''}Une couleur plus forte indique une valeur plus grande.`,
  periodes: `La même échelle pour toutes les lignes.${plancher < 0 ? ' Les barres sous la ligne sont négatives.' : ''}`,
  total: `Toutes les périodes mises bout à bout : ${visee.nom} termine à ${ecrire(visee.total)}.`,
})[forme.value] + (cachees ? ` ${cachees} valeurs moins fréquentes ne sont pas dessinées.` : ''))

let taille: ResizeObserver | undefined
onMounted(() => {
  mesurer()
  taille = new ResizeObserver(() => {
    mesurer()
    marquer()
  })
  taille.observe(contenu.value!)
})
onBeforeUnmount(() => taille?.disconnect())
</script>

<template>
  <article ref="racine" class="carte" :class="{ ouvert }" @keydown.esc="ouvert && basculer(false)">
    <div ref="contenu" class="contenu">
      <div class="texte">
        <component :is="balise" ref="titre" class="titre">{{ decision.title }}</component>
        <template v-if="!ouvert">
          <p>{{ decision.explanation ?? decision.evidence }}</p>
          <p class="action">{{ decision.action }}</p>
          <NiveauConfiance :niveau="decision.confidence" />
          <button ref="ouvrir" class="btn" type="button" @click="basculer(true)">Voir la preuve</button>
        </template>
        <button v-else ref="retour" class="lien" type="button" @click="basculer(false)"><ArrowLeft :size="20" :stroke-width="1.75" aria-hidden="true" />Revenir à la décision</button>
      </div>
      <div v-if="ouvert" class="outils">
        <div ref="formes" class="formes" role="group" aria-label="Forme du graphique">
          <i class="choisi" :style="{ transform: `translateX(${pastille.x}px)`, width: `${pastille.l}px` }" />
          <button v-for="f in FORMES" :key="f.id" type="button" :aria-pressed="forme === f.id" @click="forme = f.id; tableau = false">
            <component :is="f.icone" :size="20" :stroke-width="1.75" aria-hidden="true" /><span>{{ f.nom }}</span>
          </button>
        </div>
        <p aria-live="polite"><strong>{{ nomMesure }}.</strong> {{ phrase }}</p>
      </div>
      <div ref="zone" class="zone" :class="{ masque: tableau }" />
      <div v-if="ouvert" class="voir">
        <button class="lien" type="button" :aria-expanded="tableau" @click="tableau = !tableau"><Table2 :size="20" :stroke-width="1.75" aria-hidden="true" />{{ tableau ? 'Masquer le tableau' : 'Voir en tableau' }}</button>
        <button class="lien" type="button" @click="emit('prouver')"><SlidersHorizontal :size="20" :stroke-width="1.75" aria-hidden="true" />{{ explorer }}</button>
      </div>
      <p v-if="ouvert" class="muet petit">{{ decision.evidence }}</p>
      <div v-if="tableau" class="defile" tabindex="0" role="region" :aria-label="`${nomMesure} par ${dimension.label} et par ${UNITE}`">
        <table>
          <thead><tr><th scope="col">{{ dimension.label }}</th><th v-for="m in mois" :key="m" scope="col">{{ m }}</th><th scope="col">{{ mesure.role === 'sum' ? 'Total' : 'Ensemble' }}</th></tr></thead>
          <tbody><tr v-for="l in series" :key="l.i"><th scope="row">{{ l.nom }}</th><td v-for="(v, m) in l.valeurs" :key="m" class="num">{{ ecrire(v, false) }}</td><td class="num"><strong>{{ ecrire(l.total, false) }}</strong></td></tr></tbody>
        </table>
      </div>
    </div>

    <svg v-if="cadre.l" class="dessin" :role="ouvert ? undefined : 'img'" :aria-hidden="ouvert" :aria-label="ouvert ? undefined : `${nomMesure}, ${visee.nom}, par ${UNITE}${negatifs ? ` : négatif ${negatifs} fois sur ${N}` : ''}`" @pointerleave="actif = null">
      <g class="reperes" :class="{ vu: !ouvert }">
        <text v-for="m in reperes.fermes" :key="m.m" :x="m.x" :y="m.y" text-anchor="middle">{{ m.m }}</text>
      </g>
      <g class="reperes" :class="{ vu: ouvert }">
        <text v-for="n in reperes.noms" :key="n.i" :x="n.x" :y="n.y" dy=".35em" text-anchor="end" :class="{ vise: n.vise }">{{ abreger(n.nom) }}</text>
      </g>
      <g class="reperes" :class="{ vu: ouvert && forme !== 'total' }">
        <text v-for="(m, i) in reperes.mois" v-show="reperes.pas > 44 || i % 3 === 0" :key="m.m" :x="m.x" :y="m.y" text-anchor="middle">{{ m.m }}</text>
      </g>
      <g class="reperes zero" :class="{ vu: ouvert && forme === 'periodes' }">
        <line v-for="z in reperes.zeros" :key="z.y" :x1="z.x1" :x2="z.x2" :y1="z.y" :y2="z.y" />
      </g>
      <rect
        v-for="(c, k) in cases" ref="barres" :key="k" class="case" :class="{ survol: actif === k }"
        :style="{ fill: couleur(c) }" @pointerenter="actif = k" @pointerdown="actif = k"
      />
      <g class="reperes totaux" :class="{ vu: ouvert && forme === 'total' && cadre.l >= 560 }">
        <text v-for="t in reperes.totaux" :key="t.y" :x="t.x" :y="t.y" dy=".35em" text-anchor="end">{{ t.texte }}</text>
      </g>
    </svg>
    <p v-if="infos" class="bulle" aria-hidden="true" :style="{ left: `${infos.x}px`, top: `${infos.y}px` }"><strong>{{ infos.valeur }}</strong>{{ infos.titre }}</p>
  </article>
</template>

<style scoped>
.carte { position: relative; overflow: clip; border-radius: 18px; background: var(--citron); color: var(--sur-citron); box-shadow: inset 0 0 0 1px transparent; transition: background .45s, color .3s, box-shadow .45s; }
.carte.ouvert { background: var(--surface); color: var(--encre); box-shadow: inset 0 0 0 1px var(--trait); }
.contenu { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 24px 56px; padding: clamp(22px, 3.6vw, 44px); }
.ouvert .contenu { grid-template-columns: minmax(0, 1fr); gap: 20px; }
.texte { display: grid; align-content: center; justify-items: start; gap: 16px; }
.ouvert .texte { grid-template-columns: minmax(0, 1fr) auto; align-items: center; }
.titre { font-size: clamp(25px, 3vw, 36px); line-height: 1.12; text-wrap: balance; }
.texte > p { max-width: 46ch; font-size: 18px; }
.action { font-weight: 600; }
.carte:not(.ouvert) :focus-visible { outline-color: var(--sur-citron); }
.carte:not(.ouvert) .btn { background: var(--sur-citron); border-color: var(--sur-citron); color: #fff; }
.carte:not(.ouvert) .btn:hover { background: #2a2f63; }
.zone { min-height: 250px; }
.ouvert .zone { height: clamp(360px, 44vw, 460px); }
.lien { gap: 8px; margin: 0; }
.voir { position: relative; z-index: 1; display: flex; flex-wrap: wrap; gap: 0 20px; margin-left: -8px; }
.outils { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 24px; }
.outils p { flex: 1 1 320px; color: var(--gris); }
.formes { position: relative; display: flex; padding: 4px; border-radius: 12px; background: var(--brume); }
.formes button { position: relative; display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 14px; border: 0; border-radius: 9px; background: none; font-weight: 600; cursor: pointer; }
.choisi { position: absolute; inset: 4px auto 4px 0; border-radius: 9px; transition: transform .32s var(--sortie), width .32s var(--sortie); background: var(--surface); box-shadow: inset 0 0 0 1px var(--champ); }
.dessin { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; overflow: visible; }
.ouvert .case { pointer-events: auto; }
.case { transition: fill .45s; }
.survol { stroke: var(--encre); stroke-width: 2; }
.reperes { opacity: 0; transition: opacity .15s; font-size: 14px; fill: var(--gris); pointer-events: none; }
.reperes.vu { opacity: 1; transition: opacity .3s .25s; }
.carte:not(.ouvert) .reperes { fill: var(--sur-citron); }
.zero { stroke: var(--champ); }
.reperes .vise, .totaux { fill: var(--encre); font-weight: 600; font-variant-numeric: tabular-nums; }
.bulle { position: absolute; z-index: 2; display: grid; width: max-content; max-width: 220px; padding: 8px 12px; border-radius: 10px; background: var(--encre); color: var(--fond); font-size: 14px; line-height: 1.4; text-align: center; transform: translate(-50%, calc(-100% - 8px)); pointer-events: none; }
.bulle strong { font-size: 16px; font-variant-numeric: tabular-nums; }
.defile { position: relative; z-index: 1; overflow-x: auto; background: var(--surface); }
table { border-collapse: collapse; font-size: 14px; white-space: nowrap; }
th, td { padding: 8px 12px; border-top: 1px solid var(--trait); text-align: right; }
th:first-child { text-align: left; }
@media (max-width: 820px) {
  .contenu { grid-template-columns: minmax(0, 1fr); }
  .zone { min-height: 190px; }
  .ouvert .texte { grid-template-columns: minmax(0, 1fr); }
  .formes { width: 100%; }
  .formes button { flex: 1 1 0; justify-content: center; padding: 0 6px; font-size: 14px; }
}
@media (max-width: 480px) { .formes svg { display: none; } }
</style>
