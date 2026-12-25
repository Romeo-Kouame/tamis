<script setup lang="ts">
/* Action irréversible : la fenêtre nomme l'élément, et « Annuler » a le focus. */
const { titre, texte, action, faire } = defineProps<{ titre: string, texte: string, action: string, faire: () => Promise<void> }>()
const fenetre = useTemplateRef('fenetre')
const occupe = ref(false), souci = ref('')
async function confirmer() {
  if (occupe.value) return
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
    souci.value = ''
    fenetre.value?.ouvrir()
  },
})
</script>

<template>
  <FenetreModale ref="fenetre" :titre="titre" :verrou="occupe">
    <p>{{ texte }}</p>
    <p v-if="souci" class="avis erreur" role="alert">{{ souci }}</p>
    <div class="rang fin">
      <button class="btn" type="button" autofocus :disabled="occupe" @click="fenetre?.fermer()">Annuler</button>
      <button class="btn danger" type="button" :disabled="occupe" @click="confirmer">{{ occupe ? 'Un instant…' : action }}</button>
    </div>
  </FenetreModale>
</template>

<style scoped>
.fin { justify-content: flex-end; }
</style>
