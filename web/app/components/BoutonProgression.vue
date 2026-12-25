<script setup lang="ts">
/* Un seul objet : le bouton s'étire et devient la barre, puis le résultat. L'avancement vient du serveur, jamais d'une minuterie. */
import { Check, RotateCcw } from '@lucide/vue'

export type EtatEnvoi = 'repos' | 'envoi' | 'traitement' | 'fini' | 'echec'
const { etat, fait = 0, total = 1, etape = '', echec = 'Relancer l\'analyse' } = defineProps<{ etat: EtatEnvoi, fait?: number, total?: number, etape?: string, echec?: string }>()
defineEmits<{ lancer: [], ouvrir: [] }>()
const part = computed(() => etat === 'envoi' || etat === 'traitement' ? fait / total : etat === 'fini' ? 1 : 0)
const actif = computed(() => etat === 'envoi' || etat === 'traitement')
</script>

<template>
  <div class="suivi" :class="etat">
    <div class="forme">
      <i class="jauge" :style="{ transform: `scaleX(${part})` }" />
      <button v-if="!actif" type="button" @click="etat === 'fini' ? $emit('ouvrir') : $emit('lancer')">
        <Check v-if="etat === 'fini'" :size="20" :stroke-width="2.25" aria-hidden="true" />
        <RotateCcw v-if="etat === 'echec'" :size="20" :stroke-width="1.75" aria-hidden="true" />
        {{ etat === 'fini' ? 'Ouvrir le résultat' : etat === 'echec' ? echec : 'Lancer l\'analyse' }}
      </button>
      <div v-else class="barre" role="progressbar" aria-label="Analyse" :aria-valuemin="0" :aria-valuemax="total" :aria-valuenow="fait" :aria-valuetext="etape" />
    </div>
    <p aria-live="polite">
      <template v-if="actif"><strong>{{ etape }}</strong><span class="num">{{ etat === 'traitement' ? `étape ${Math.min(total, fait + 1)} sur ${total}` : `${Math.round(part * 100)}\u00a0%` }}</span></template>
      <template v-else-if="etat === 'echec'">{{ etape }}</template>
    </p>
  </div>
</template>

<style scoped>
.suivi { display: grid; gap: 12px; min-height: 92px; align-content: start; }
.forme { position: relative; width: 210px; height: 52px; overflow: hidden; border-radius: 10px; background: var(--action); color: var(--sur-action); transition: width .5s var(--sortie), height .5s var(--sortie), border-radius .5s var(--sortie), background .3s; }
.envoi .forme, .traitement .forme { width: 100%; height: 14px; border-radius: 7px; background: var(--trait); }
.fini .forme { width: 230px; background: var(--ok); color: var(--fond); }
.echec .forme { width: 230px; background: var(--surface); color: var(--encre); box-shadow: inset 0 0 0 1px var(--champ); }
.jauge { position: absolute; inset: 0; background: var(--action); transform-origin: left; transition: transform .5s var(--sortie), opacity .3s; }
.repos .jauge, .fini .jauge, .echec .jauge { opacity: 0; }
button { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; border: 0; border-radius: inherit; background: none; font-weight: 600; cursor: pointer; white-space: nowrap; animation: vient .25s .12s both; }
button:focus-visible { outline-offset: -5px; outline-color: currentColor; }
.barre { position: absolute; inset: 0; }
p { display: flex; justify-content: space-between; gap: 16px; }
.echec p { color: var(--err); }
@keyframes vient { from { opacity: 0; } }
@media (max-width: 480px) { .suivi .forme { width: 100%; } }
</style>
