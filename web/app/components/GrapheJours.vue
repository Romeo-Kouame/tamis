<script setup lang="ts">
/* Un chiffre du site, jour par jour. La barre sous la souris dit sa date et sa valeur ; le tableau dit tout au clavier. */
const { jours, nom, quoi } = defineProps<{ jours: { jour: string, valeur: number }[], nom: string, quoi: [string, string] }>()
const zone = useTemplateRef('zone'), taille = useTaille(() => zone.value)
const H = 220, G = 46
const crans = computed(() => {
  const plus = Math.max(1, ...jours.map(j => j.valeur))
  // Des visites et des analyses se comptent en entiers.
  return graduer(0, plus, plus < 4 ? plus : 4).filter(Number.isInteger)
})
const haut = computed(() => crans.value.at(-1)!), pas = computed(() => Math.max(0, taille.value.l - G) / jours.length)
const y = (v: number) => H - v / haut.value * H
const vise = ref<number | null>(null), tableau = ref(false)
const survoler = (e: PointerEvent) => {
  const i = Math.floor((e.clientX - zone.value!.getBoundingClientRect().left - G) / pas.value)
  vise.value = i >= 0 && i < jours.length ? i : null
}
/* Une date tous les quelques jours : elles ne se touchent jamais, et la dernière est toujours écrite. */
const chaque = computed(() => Math.max(1, Math.ceil(68 / (pas.value || 68))))
const courte = (j: string) => new Date(`${j}T12:00:00Z`).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', timeZone: 'UTC' })
const dire = (v: number) => compter(v, quoi[0], quoi[1])
</script>

<template>
  <div class="jours">
    <div v-if="!tableau" ref="zone" class="zone" :style="{ height: `${H + 34}px` }" @pointermove="survoler" @pointerdown="survoler" @pointerleave="vise = null">
      <svg v-if="taille.l" aria-hidden="true">
        <g v-for="c in crans" :key="c"><line :x1="G" :x2="taille.l" :y1="y(c)" :y2="y(c)" :class="{ sol: !c }" /><text :x="G - 10" :y="y(c)" dy=".35em" text-anchor="end">{{ court(c) }}</text></g>
        <g v-for="(j, i) in jours" :key="j.jour">
          <rect class="barre" :class="{ vise: vise === i }" :x="G + i * pas + pas * 0.14" :width="Math.max(1, pas * 0.72)" :y="H - Math.max(j.valeur ? 3 : 0, H - y(j.valeur))" :height="Math.max(j.valeur ? 3 : 0, H - y(j.valeur))" :rx="Math.min(5, pas * 0.2)" />
          <text v-if="(jours.length - 1 - i) % chaque === 0" :x="Math.min(taille.l - 22, G + (i + 0.5) * pas)" :y="H + 24" text-anchor="middle">{{ courte(j.jour) }}</text>
        </g>
      </svg>
      <p v-if="vise !== null && jours[vise]" class="bulle" aria-hidden="true" :style="{ left: `${Math.min(taille.l - 70, Math.max(70, G + (vise + 0.5) * pas))}px`, top: `${Math.max(48, y(jours[vise]!.valeur))}px` }"><strong>{{ dire(jours[vise]!.valeur) }}</strong>{{ courte(jours[vise]!.jour) }}</p>
    </div>
    <CadreTableau v-else :nom="`${nom}, jour par jour`" hauteur="360px">
      <table><thead><tr><th scope="col">Jour</th><th scope="col" class="num">{{ nom }}</th></tr></thead><tbody><tr v-for="j in jours.toReversed()" :key="j.jour"><th scope="row">{{ dateLongue(`${j.jour}T12:00:00Z`) }}</th><td class="num">{{ nombre(j.valeur) }}</td></tr></tbody></table>
    </CadreTableau>
    <button class="lien" type="button" :aria-pressed="tableau" @click="tableau = !tableau">{{ tableau ? 'Voir le graphique' : 'Voir en tableau' }}</button>
  </div>
</template>

<style scoped>
.jours { display: grid; gap: 14px; justify-items: start; }
.jours > :not(.lien) { width: 100%; }
.zone { position: relative; touch-action: pan-y; }
svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
line { stroke: var(--trait); }
.sol { stroke: var(--champ); stroke-width: 1.5; }
text { fill: var(--gris); font-size: 14px; font-variant-numeric: tabular-nums; }
.barre { fill: var(--s1); transform-origin: 0 220px; transition: y .5s var(--sortie), height .5s var(--sortie), opacity .15s; }
.zone:hover .barre:not(.vise) { opacity: .45; }
.bulle { position: absolute; z-index: 2; display: grid; width: max-content; padding: 8px 14px; border-radius: 10px; background: var(--encre); color: var(--fond); font-size: 14px; text-align: center; transform: translate(-50%, calc(-100% - 8px)); pointer-events: none; }
.bulle strong { font-size: 17px; }
</style>
