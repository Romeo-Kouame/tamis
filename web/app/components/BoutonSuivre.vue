<script setup lang="ts">
/* « Voici ce que j'ai décidé » : Tamis refera la même mesure dans les fichiers suivants. */
import { Check, Crosshair } from '@lucide/vue'

const { analyse, decision, discret = false } = defineProps<{ analyse: string, decision: Decision, discret?: boolean }>()
const { appeler } = useApi(), { suivis } = useSuivis()
const suivi = computed(() => suivis.value?.find(s => s.job_id === analyse && s.decision === decision.id))
const fenetre = useTemplateRef('fenetre')
const note = ref(''), depuis = ref(''), sens = ref(1), occupe = ref(false), souci = ref(''), fait = ref(false)
function ouvrir() {
  const j = new Date()
  depuis.value = `${j.getFullYear()}-${String(j.getMonth() + 1).padStart(2, '0')}-${String(j.getDate()).padStart(2, '0')}`
  sens.value = decision.follow!
  souci.value = ''
  fait.value = false
  fenetre.value?.ouvrir()
}
async function envoyer() {
  if (occupe.value) return
  occupe.value = true
  souci.value = ''
  try {
    const neuf = propre<Suivi>(await appeler('followups', { method: 'POST', body: { job_id: analyse, decision: decision.id, note: note.value, since: depuis.value, direction: sens.value } }))
    suivis.value = [neuf, ...suivis.value ?? []]
    fait.value = true
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
</script>

<template>
  <div class="suivre">
    <NuxtLink v-if="suivi && !fait" class="suivie" to="/suivi"><Check :size="20" :stroke-width="2.25" aria-hidden="true" />Décision suivie<span class="cache"> : {{ decision.title }}</span></NuxtLink>
    <button v-else :class="discret ? 'lien' : 'btn'" type="button" @click="ouvrir"><Crosshair :size="20" :stroke-width="1.75" aria-hidden="true" />Suivre cette décision<span class="cache"> : {{ decision.title }}</span></button>
    <Teleport to="body">
      <FenetreModale ref="fenetre" :titre="fait ? 'C\'est noté' : 'Suivre cette décision'" :verrou="occupe" @fermee="fait = false">
        <template v-if="fait">
          <p>Quand vous aurez un fichier plus récent, avec les mêmes colonnes, analysez-le comme d'habitude. Tamis refera la mesure pour «&nbsp;{{ decision.filter.value }}&nbsp;» et vous dira si le chiffre a bougé.</p>
          <div class="rang fin"><NuxtLink class="btn" to="/suivi">Voir mes décisions suivies</NuxtLink><button class="btn principal" type="button" @click="fenetre?.fermer()">Fermer</button></div>
        </template>
        <form v-else @submit.prevent="envoyer">
          <p>{{ decision.title }}</p>
          <label class="champ">Qu'avez-vous décidé ?<textarea v-model.trim="note" required maxlength="500" rows="3" placeholder="Prix relevé de 500 FCFA" /></label>
          <label class="champ">À partir de quel jour ?<input v-model="depuis" type="date" required min="2000-01-01" max="2100-01-01"><span class="aide">Seules les lignes de ce jour et d'après compteront.</span></label>
          <fieldset>
            <legend>Vous espérez que ce chiffre</legend>
            <label v-for="[v, nom] in [[1, 'monte'], [-1, 'baisse']] as const" :key="v" :class="{ pris: sens === v }"><input v-model="sens" type="radio" name="sens" :value="v">{{ nom }}</label>
          </fieldset>
          <p class="avis petit">Tamis garde votre note, le nom «&nbsp;{{ decision.filter.value }}&nbsp;» et ses moyennes, sans aucune ligne de votre fichier. Vous pouvez tout effacer à tout moment ; sinon, c'est fait un an après la dernière mesure.</p>
          <AvisErreur v-model="souci" />
          <div class="rang fin"><button class="btn" type="button" :disabled="occupe" @click="fenetre?.fermer()">Annuler</button><button class="btn principal" type="submit" :disabled="occupe || !note">{{ occupe ? 'Un instant…' : 'Commencer le suivi' }}</button></div>
        </form>
      </FenetreModale>
    </Teleport>
  </div>
</template>

<style scoped>
@media (max-width: 480px) { .suivre:has(> .btn) { width: 100%; } }
form { display: grid; gap: 20px; }
textarea { resize: vertical; }
.fin { justify-content: flex-end; }
.suivie { display: inline-flex; align-items: center; gap: 8px; min-height: 48px; color: inherit; font-weight: 650; }
fieldset { display: flex; flex-wrap: wrap; gap: 10px; margin: 0; padding: 0; border: 0; }
legend { margin-bottom: 8px; padding: 0; font-weight: 600; }
fieldset label { display: flex; align-items: center; gap: 10px; min-height: 48px; padding: 0 18px; border-radius: 12px; box-shadow: inset 0 0 0 1px var(--champ); cursor: pointer; }
.pris { background: var(--brume); box-shadow: inset 0 0 0 2px var(--action); }
fieldset input { width: 20px; height: 20px; margin: 0; accent-color: var(--action); }
</style>
