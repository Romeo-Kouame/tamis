<script setup lang="ts">
/* L'avancement vient du serveur : les grains tombent quand une étape est finie, jamais avant. */
import { Check } from '@lucide/vue'

const { tache: t } = defineProps<{ tache: Tache }>()
const emit = defineEmits<{ annuler: [] }>()
const ETAPES = Object.entries(ETAPES_TACHE) as [EtapeTache, string][]
/* En attente, « step » est la dernière étape faite ; au tout début, rien n'est fait. */
const rang = computed(() => {
  const i = ETAPES.findIndex(([id]) => id === t.step)
  return t.status === 'queued' && (t.rows !== null || i > 0) ? i + 1 : i
})
const phrase = computed(() => t.status === 'queued'
  ? t.position && t.position > 1 ? `En attente : ${compter(t.position - 1, 'analyse passe', 'analyses passent')} avant la vôtre.` : 'La vôtre est la prochaine.'
  : `${ETAPES_TACHE[t.step]}, étape ${rang.value + 1} sur ${ETAPES.length}.`)
</script>

<template>
  <div class="suivi">
    <div class="scene">
      <TamisAnime class="toile" mode="progres" :progres="rang / ETAPES.length" aria-hidden="true" />
      <p role="status">{{ phrase }}</p>
    </div>
    <div class="cote">
      <ol>
        <li v-for="([id, nom], i) in ETAPES" :key="id" :class="{ faite: i < rang, cours: i === rang && t.status === 'running' }" :aria-current="i === rang && t.status === 'running' ? 'step' : undefined">
          <span class="signe" aria-hidden="true"><Check v-if="i < rang" :size="16" :stroke-width="2.5" /></span>{{ nom }}<span v-if="i < rang" class="cache"> : faite</span>
        </li>
      </ol>
      <p class="muet">Vous pouvez fermer cette page : l'analyse continue sur le serveur.</p>
      <PrevenirAnalyse />
      <button class="btn" type="button" @click="emit('annuler')">Annuler l'analyse</button>
    </div>
  </div>
</template>

<style scoped>
.suivi { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr); gap: 32px 56px; align-items: center; }
.scene { overflow: clip; border-radius: 18px; border: 1px solid light-dark(transparent, #272d55); background: radial-gradient(70% 120% at 50% 40%, var(--lueur), transparent 75%), var(--indigo); color: #fff; }
.toile { display: block; width: 100%; height: clamp(260px, 36vw, 420px); }
.scene p { padding: 18px 24px; background: #14173a; font-size: 18px; font-weight: 600; }
.cote { display: grid; justify-items: start; gap: 24px; }
ol { display: grid; gap: 14px; }
li { display: flex; align-items: center; gap: 12px; color: var(--gris); font-size: 17px; }
.signe { display: grid; place-items: center; width: 26px; height: 26px; border: 2px solid var(--champ); border-radius: 50%; transition: background .3s, border-color .3s; }
.faite { color: var(--encre); }
.faite .signe { background: var(--ok-f); border-color: var(--ok); color: var(--ok); }
.cours { color: var(--encre); font-weight: 600; }
.cours .signe { border-color: var(--trait); border-top-color: var(--action); animation: tourne .9s linear infinite; }
@keyframes tourne { to { transform: rotate(1turn); } }
@media (max-width: 820px) { .suivi { grid-template-columns: minmax(0, 1fr); } }
</style>
