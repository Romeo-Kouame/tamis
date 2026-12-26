<script setup lang="ts">
const { qualite, avant = undefined } = defineProps<{ qualite: Qualite, avant?: Qualite }>()
const CRITERES = [['completeness', 'Complétude'], ['validity', 'Validité'], ['consistency', 'Cohérence'], ['uniqueness', 'Unicité']] as const
</script>

<template>
  <div class="score" :class="{ bilan: avant }">
    <div>
      <p class="note num"><strong>{{ qualite.score }}</strong> sur 100</p>
      <p class="muet"><MotAide mot="score">{{ avant ? 'Score après nettoyage' : 'Score de qualité du fichier' }}</MotAide>{{ avant ? `, ${avant.score} avant` : '' }}</p>
    </div>
    <dl>
      <div v-for="([cle, nom], i) in CRITERES" :key="cle">
        <dt><MotAide :mot="cle">{{ nom }}</MotAide></dt>
        <dd>
          <span class="barre" aria-hidden="true">
            <i :style="{ width: `${qualite[cle]}%`, '--n': i }" />
            <b v-if="avant && avant[cle] < qualite[cle]" :style="{ left: `${avant[cle]}%` }" />
          </span>
          <span class="num">{{ qualite[cle] }}<span v-if="avant" class="muet petit"> (avant : {{ avant[cle] }})</span></span>
        </dd>
      </div>
    </dl>
  </div>
</template>

<style scoped>
.score { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.9fr); gap: 24px 56px; align-items: center; }
.note { font-size: 20px; }
.note strong { font-family: var(--titres); font-weight: 800; font-size: clamp(72px, 9vw, 116px); line-height: .9; letter-spacing: -.03em; }
dl { display: grid; gap: 10px; }
dl div, dd { display: flex; align-items: center; gap: 16px; }
dt { width: 100px; flex: none; }
dd { flex: 1; }
dd > :last-child { width: 126px; flex: none; }
.barre { position: relative; flex: 1; height: 10px; border-radius: 5px; background: var(--trait); }
.barre i { position: absolute; inset: 0 auto 0 0; border-radius: 5px; background: var(--s1); transform-origin: left; animation: pousse .6s var(--sortie) calc(var(--n) * 60ms) both; }
.barre b { position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--encre); }
@keyframes pousse { from { transform: scaleX(0); } }
/* Sur ordinateur, le score final est déjà dans le bandeau : ici, ses quatre critères côte à côte. */
@media (min-width: 1000px) {
  .bilan { grid-template-columns: minmax(0, 1fr); }
  .bilan > :first-child { display: none; }
  .bilan dl { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 40px; }
  .bilan dl div { display: grid; gap: 14px; }
  .bilan dt { width: auto; font-weight: 600; }
  .bilan dd { display: flex; flex-direction: column-reverse; align-items: stretch; gap: 14px; }
  .bilan dd > :last-child { width: auto; font: 800 clamp(34px, 2.8vw, 50px)/1 var(--titres); letter-spacing: -.02em; }
  .bilan dd > :last-child span { font: 400 15px/1 "Atkinson Hyperlegible Next Variable", sans-serif; letter-spacing: 0; }
  .bilan .barre { flex: none; }
}
@media (max-width: 820px) { .score { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 480px) { dt { width: 88px; } dl div, dd { gap: 10px; } dd > :last-child { width: auto; } }
</style>
