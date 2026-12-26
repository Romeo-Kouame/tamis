<script setup lang="ts">
/* Sept barres, une par jour de la semaine. La plus haute est la seule en pleine couleur. */
import { TrendingUp } from '@lucide/vue'

const { jours, depuis } = defineProps<{ jours: JourCompte[], depuis: string }>()
const barres = computed(() => parSemaine(jours, depuis))
const semaines = computed(() => jours.filter(j => j.day >= depuis).length / 7)
const lu = computed(() => direSemaine(barres.value, semaines.value))
const plus = computed(() => Math.max(1, ...barres.value.map(b => b.moyenne ?? 0)))
const dire = (v: number | null) => v === null ? '–' : nombre(v >= 10 ? Math.round(v) : Math.round(v * 10) / 10)
</script>

<template>
  <div class="semaine">
    <ol>
      <li v-for="(b, i) in barres" :key="b.nom" :class="{ meilleur: i === lu.meilleur }"><div><b class="num">{{ dire(b.moyenne) }}</b><i aria-hidden="true" :style="{ '--part': (b.moyenne ?? 0) / plus }" /></div><span class="jour" aria-hidden="true">{{ b.nom.slice(0, 3) }}.</span><span class="cache">{{ b.nom }}</span></li>
    </ol>
    <p><TrendingUp :size="21" :stroke-width="2" aria-hidden="true" />{{ lu.phrase }}</p>
  </div>
</template>

<style scoped>
.semaine { flex: 1; display: grid; grid-template-rows: 1fr auto; gap: 18px; }
ol { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); min-height: 220px; }
li { display: grid; grid-template-rows: 1fr auto; gap: 8px; text-align: center; color: var(--gris); font-size: 14px; }
li > div { display: flex; flex-direction: column; justify-content: flex-end; align-items: center; border-bottom: 1px solid var(--champ); }
/* La place du chiffre est retirée de la hauteur : les barres gardent leurs proportions. */
li i { flex: none; width: min(30px, 78%); height: max(2px, calc((100% - 32px) * var(--part))); border-radius: 5px 5px 0 0; background: color-mix(in oklab, var(--s1) 50%, var(--surface)); transition: height .6s var(--sortie); }
li b { margin-bottom: 5px; line-height: 22px; color: var(--encre); font-size: 14px; font-weight: 600; }
/* Le nom peut dépasser un peu de sa colonne : il reste centré sous sa barre. */
.jour { justify-self: center; min-width: max-content; }
.meilleur { color: var(--encre); font-weight: 650; }
.meilleur i { background: var(--s1); }
.meilleur b { font-size: 16px; font-weight: 800; }
p { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 12px; background: var(--brume); font-size: 15px; line-height: 1.4; text-align: left; }
p svg { flex: none; color: var(--action); }
</style>
