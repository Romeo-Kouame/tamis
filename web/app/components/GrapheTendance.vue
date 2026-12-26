<script setup lang="ts">
/* Un chiffre du site, jour par jour, et en pointillés la période d'avant. Le jour sous la souris dit ses deux valeurs ; le tableau dit tout au clavier. */
interface Jour { jour: string, valeur: number }
const { jours, avant, nom, quoi } = defineProps<{ jours: Jour[], avant: Jour[], nom: string, quoi: [string, string] }>()
const zone = useTemplateRef('zone'), taille = useTaille(() => zone.value)
const G = 44, D = 14, HAUT = 34, BAS = 32
const H = computed(() => Math.max(120, taille.value.h - HAUT - BAS))
const crans = computed(() => {
  const plus = Math.max(1, ...jours.map(j => j.valeur), ...avant.map(j => j.valeur))
  // Des visites et des analyses se comptent en entiers.
  return graduer(0, plus, plus < 4 ? plus : 4).filter(Number.isInteger)
})
const haut = computed(() => crans.value.at(-1)!), pas = computed(() => Math.max(0, taille.value.l - G - D) / Math.max(1, jours.length - 1))
const x = (i: number) => G + i * pas.value, y = (v: number) => HAUT + (1 - v / haut.value) * H.value
const tracer = (l: Jour[]) => l.map((j, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(j.valeur).toFixed(1)}`).join('')
const ligne = computed(() => tracer(jours)), fantome = computed(() => tracer(avant))
const vise = ref<number | null>(null), tableau = ref(false)
const survoler = (e: PointerEvent) => {
  const i = Math.round((e.clientX - zone.value!.getBoundingClientRect().left - G) / (pas.value || 1))
  vise.value = i >= 0 && i < jours.length ? i : null
}
/* Une date tous les quelques jours : elles ne se touchent jamais, et la dernière est toujours écrite. */
const chaque = computed(() => Math.max(1, Math.ceil(68 / (pas.value || 68))))
const courte = (j: string) => new Date(`${j}T12:00:00Z`).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', timeZone: 'UTC' })
const dire = (v: number) => compter(v, quoi[0], quoi[1])
const dernier = computed(() => jours.at(-1)!)
/* L'étiquette du dernier jour passe au-dessus de tout ce que la courbe dessine sous elle. */
const hauteurFin = computed(() => Math.min(...jours.slice(-1 - Math.ceil(125 / (pas.value || 125))).map(j => y(j.valeur))) - 13)
</script>

<template>
  <div class="tendance">
    <p class="legende"><span><i />Ces {{ jours.length }} jours</span><span v-if="avant.length"><i class="avant" />Les {{ jours.length }} jours d'avant</span></p>
    <div v-if="!tableau" ref="zone" class="zone" @pointermove="survoler" @pointerdown="survoler" @pointerleave="vise = null">
      <svg v-if="taille.l" aria-hidden="true">
        <g v-for="c in crans" :key="c"><line :x1="G" :x2="taille.l - D" :y1="y(c)" :y2="y(c)" :class="{ sol: !c }" /><text :x="G - 10" :y="y(c)" dy=".35em" text-anchor="end">{{ court(c) }}</text></g>
        <template v-for="(j, i) in jours" :key="j.jour"><text v-if="(jours.length - 1 - i) % chaque === 0" :x="Math.min(taille.l - 20, x(i))" :y="HAUT + H + 25" text-anchor="middle">{{ courte(j.jour) }}</text></template>
        <path v-if="avant.length" class="fantome" :d="fantome" />
        <path class="aire" :d="`${ligne}L${x(jours.length - 1)} ${y(0)}L${G} ${y(0)}Z`" />
        <path class="ligne" :d="ligne" />
        <template v-if="vise !== null">
          <line class="fil" :x1="x(vise)" :x2="x(vise)" :y1="HAUT" :y2="y(0)" />
          <circle v-if="avant[vise]" class="petit-point" :cx="x(vise)" :cy="y(avant[vise]!.valeur)" r="4.5" />
          <circle class="point" :cx="x(vise)" :cy="y(jours[vise]!.valeur)" r="6" />
        </template>
        <template v-else>
          <circle class="point" :cx="x(jours.length - 1)" :cy="y(dernier.valeur)" r="6.5" />
          <text class="fin" :x="x(jours.length - 1) + 6" :y="hauteurFin" text-anchor="end">{{ nombre(dernier.valeur) }} aujourd'hui</text>
        </template>
      </svg>
      <p v-if="vise !== null && jours[vise]" class="bulle" aria-hidden="true" :style="{ left: `${Math.min(taille.l - 92, Math.max(92, x(vise)))}px`, top: `${Math.max(avant[vise] ? 88 : 62, y(jours[vise]!.valeur))}px` }">
        <span>{{ courte(jours[vise]!.jour) }}</span><strong>{{ dire(jours[vise]!.valeur) }}</strong><span v-if="avant[vise]">{{ nombre(avant[vise]!.valeur) }} le {{ courte(avant[vise]!.jour) }}</span>
      </p>
    </div>
    <CadreTableau v-else :nom="`${nom}, en tableau`" hauteur="280px">
      <table>
        <thead><tr><th scope="col">Jour</th><th scope="col" class="num">{{ nom }}</th><th v-if="avant.length" scope="col" class="num">{{ jours.length }} jours plus tôt</th></tr></thead>
        <tbody><tr v-for="(j, i) in jours.map((j, i) => ({ ...j, avant: avant[i]?.valeur })).toReversed()" :key="i"><th scope="row">{{ dateLongue(`${j.jour}T12:00:00Z`) }}</th><td class="num">{{ nombre(j.valeur) }}</td><td v-if="j.avant !== undefined" class="num">{{ nombre(j.avant) }}</td></tr></tbody>
      </table>
    </CadreTableau>
    <div class="sous"><button class="lien" type="button" :aria-pressed="tableau" @click="tableau = !tableau">{{ tableau ? 'Voir la courbe' : 'Voir en tableau' }}</button><slot /></div>
  </div>
</template>

<style scoped>
.tendance { flex: 1; display: grid; grid-template-rows: auto 1fr auto; gap: 10px; }
.sous { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 18px; }
.legende { display: flex; flex-wrap: wrap; gap: 4px 20px; color: var(--gris); font-size: 15px; text-align: left; }
.legende span { display: inline-flex; align-items: center; gap: 8px; }
.legende i { width: 20px; border-top: 3px solid var(--courbe); border-radius: 2px; }
.legende .avant { border-top: 2px dashed var(--fantome); border-radius: 0; }
.zone { position: relative; min-height: 240px; touch-action: pan-y; }
svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
line { stroke: var(--trait); }
.sol { stroke: var(--champ); }
text { fill: var(--gris); font-size: 14px; font-variant-numeric: tabular-nums; }
path { fill: none; stroke-linejoin: round; stroke-linecap: round; }
.ligne { stroke: var(--courbe); stroke-width: 2.5; }
.aire { fill: var(--courbe); opacity: .1; }
.fantome { stroke: var(--fantome); stroke-width: 2; stroke-dasharray: 5 6; }
.fil { stroke: var(--gris); }
.point { fill: var(--courbe); stroke: var(--fond-carte); stroke-width: 2.5; }
.petit-point { fill: var(--fantome); stroke: var(--fond-carte); stroke-width: 2; }
.fin { fill: var(--encre); font-size: 16px; font-weight: 700; }
.bulle { position: absolute; z-index: 2; display: grid; width: max-content; padding: 8px 14px; border-radius: 10px; background: #fff; color: #14173a; font-size: 14px; line-height: 1.4; text-align: center; transform: translate(-50%, calc(-100% - 12px)); pointer-events: none; }
.bulle strong { font-size: 17px; }
</style>
