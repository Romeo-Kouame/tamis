<script setup lang="ts">
/* Les réponses d'un fichier semblable, déjà placées. Rien ne part sans le visiteur. */
import { History } from '@lucide/vue'

const { modele, nombre: remplies, oublier } = defineProps<{ modele: Modele, nombre: number, oublier: () => Promise<void> }>()
const emit = defineEmits<{ effacer: [] }>()
const confirmation = useTemplateRef('confirmation')
</script>

<template>
  <aside class="rappel" aria-label="Choix retenus">
    <History :size="24" :stroke-width="1.75" aria-hidden="true" />
    <p>
      <strong>{{ remplies > 1 ? `${remplies} réponses reprises` : 'Une réponse reprise' }} de {{ lier(`« ${modele.file_name} »`) }}.</strong>
      {{ remplies > 1 ? 'Vérifiez-les' : 'Vérifiez-la' }} : rien n'est appliqué avant votre validation.
    </p>
    <div class="rang">
      <button class="lien" type="button" @click="emit('effacer')">Repartir de zéro</button>
      <button class="lien" type="button" @click="confirmation?.ouvrir()">Oublier ces choix</button>
    </div>
    <ConfirmerAction ref="confirmation" titre="Oublier ces choix ?" :texte="`Tamis ne proposera plus les réponses données pour « ${modele.file_name} ». Vos analyses ne changent pas.`" action="Oublier" :faire="oublier" />
  </aside>
</template>

<style scoped>
.rappel { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 6px 18px; padding: 14px 20px; border-radius: 14px; background: var(--brume); }
.rappel > svg { color: var(--action); }
.rappel p { max-width: 70ch; text-align: left; overflow-wrap: anywhere; }
.rang { gap: 8px 20px; }
@media (max-width: 900px) { .rappel { grid-template-columns: auto minmax(0, 1fr); } .rang { grid-column: 2; } }
</style>
