<script setup lang="ts">
/* La même page pour toutes les questions : les réglages, la réponse en une phrase, le graphique, et sur quelles lignes elle porte. */
const { phrase, detail = '', filtres = [], entier = false } = defineProps<{ phrase: string, detail?: string, filtres?: string[], /** Le calcul ignore les filtres. */ entier?: boolean }>()
const emit = defineEmits<{ vider: [] }>()
</script>

<template>
  <div class="reponse">
    <div v-if="$slots.choix" class="choix"><slot name="choix" /></div>
    <div class="dite" role="status"><h2>{{ phrase }}</h2><p v-if="detail"><TexteTamis :texte="detail" /></p></div>
    <slot />
    <p v-if="filtres.length" class="portee petit">{{ entier ? 'Calculé sur toutes les lignes : les filtres du tableau de bord ne jouent pas ici.' : `Filtres du tableau de bord : ${filtres.join(' ; ')}.` }} <button v-if="!entier" class="lien" type="button" @click="emit('vider')">Les retirer</button></p>
  </div>
</template>

<style scoped>
.reponse { display: grid; gap: 22px; align-content: start; }
.choix { display: flex; flex-wrap: wrap; align-items: end; gap: 10px 14px; }
.choix :slotted(label) { display: grid; gap: 4px; font-size: 15px; font-weight: 600; }
.choix :slotted(label) :deep(:is(select, input)) { font-weight: 400; }
.choix :deep(:is(select, input)) { width: 100%; max-width: 280px; min-height: 44px; padding: 0 10px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; font-size: 16px; font-weight: 400; }
h2 { max-width: 32ch; font-size: clamp(23px, 2.5vw, 38px); line-height: 1.16; hyphens: none; }
.dite { display: grid; gap: 10px; }
.dite p { max-width: 66ch; font-size: 18px; text-align: left; }
.portee { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; color: var(--gris); text-align: left; }
@media (max-width: 600px) { .choix :slotted(label) { flex: 1 1 140px; } .choix :deep(:is(select, input)) { max-width: none; } }
</style>
