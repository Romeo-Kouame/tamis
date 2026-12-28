<script setup lang="ts">
/* Choisir ou changer son mot de passe. L'ancien est demandé ; les autres appareils sont déconnectés. */
const { existe } = defineProps<{ existe: boolean }>()
const emit = defineEmits<{ fait: [] }>()
const { appeler } = useApi(), compte = useCompte()
const fenetre = useTemplateRef('fenetre'), actuel = ref(''), neuf = ref(''), occupe = ref(false), souci = ref('')
async function enregistrer() {
  if (occupe.value) return
  occupe.value = true
  souci.value = ''
  try {
    await appeler('password', { method: 'POST', body: { password: neuf.value, ...(existe && { current: actuel.value }) } })
    const connu = lireConnu()
    if (connu) retenir({ ...connu, par: 'motdepasse' })
    fenetre.value?.fermer()
    emit('fait')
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
    actuel.value = neuf.value = souci.value = ''
    fenetre.value?.ouvrir()
  },
})
</script>

<template>
  <FenetreModale ref="fenetre" :titre="existe ? 'Changer mon mot de passe' : 'Choisir un mot de passe'" :verrou="occupe">
    <form @submit.prevent="enregistrer">
      <input class="cache" type="email" name="email" :value="compte?.email" autocomplete="username" readonly tabindex="-1" aria-hidden="true">
      <ChampMotDePasse v-if="existe" v-model="actuel" nom="Mot de passe actuel" />
      <ChampMotDePasse v-model="neuf" nom="Nouveau mot de passe" neuf />
      <p class="petit muet">Vos autres appareils seront déconnectés.</p>
      <AvisErreur v-model="souci" />
      <div class="rang fin">
        <button class="btn" type="button" :disabled="occupe" @click="fenetre?.fermer()">Annuler</button>
        <button class="btn principal" type="submit" :disabled="occupe">{{ occupe ? 'Enregistrement…' : 'Enregistrer' }}</button>
      </div>
    </form>
  </FenetreModale>
</template>

<style scoped>
form { display: grid; gap: 18px; }
.fin { justify-content: flex-end; }
</style>
