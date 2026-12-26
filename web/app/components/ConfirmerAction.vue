<script setup lang="ts">
/* Action irréversible : la fenêtre nomme l'élément, et « Annuler » a le focus. Pour les plus graves, un mot à recopier évite le clic de trop. */
const { titre, texte, action, faire, mot = '' } = defineProps<{ titre: string, texte: string, action: string, faire: () => Promise<void>, mot?: string }>()
const fenetre = useTemplateRef('fenetre')
const occupe = ref(false), souci = ref(''), recopie = ref('')
const pret = computed(() => !mot || recopie.value.trim().toLowerCase() === mot)
async function confirmer() {
  if (occupe.value || !pret.value) return
  occupe.value = true
  souci.value = ''
  try {
    await faire()
    fenetre.value?.fermer()
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
defineExpose({
  ouvrir: () => {
    souci.value = recopie.value = ''
    fenetre.value?.ouvrir()
  },
})
</script>

<template>
  <FenetreModale ref="fenetre" :titre="titre" :verrou="occupe">
    <p>{{ texte }}</p>
    <label v-if="mot" class="champ">Pour confirmer, écrivez « {{ mot }} »<input v-model="recopie" type="text" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="40" @keydown.enter.prevent="confirmer"></label>
    <AvisErreur v-model="souci" />
    <div class="rang fin">
      <button class="btn" type="button" autofocus :disabled="occupe" @click="fenetre?.fermer()">Annuler</button>
      <button class="btn danger" type="button" :disabled="occupe || !pret" @click="confirmer">{{ occupe ? 'Un instant…' : action }}</button>
    </div>
  </FenetreModale>
</template>

<style scoped>
.fin { justify-content: flex-end; }
</style>
