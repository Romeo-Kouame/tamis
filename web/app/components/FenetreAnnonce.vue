<script setup lang="ts">
/* Écrire une annonce : son texte, sa page, sa durée, et l'aperçu de ce que verront les visiteurs. */
const emit = defineEmits<{ publiee: [] }>()
const { appeler } = useApi()
const fenetre = useTemplateRef('fenetre'), refus = ref(''), envoi = ref(false)
const texte = ref(''), lien = ref(''), debut = ref(''), pendant = ref(7)
defineExpose({ ouvrir: () => fenetre.value?.ouvrir() })
const aujourdhui = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
/* Les durées s'arrêtent à minuit chez le propriétaire : « pendant un jour » veut dire jusqu'à ce soir. */
function bornes() {
  const j = debut.value || aujourdhui(), de = new Date(`${j}T00:00:00`), fin = new Date(de)
  fin.setDate(fin.getDate() + pendant.value)
  return { starts_at: j > aujourdhui() ? de.toISOString() : null, ends_at: fin.toISOString() }
}
async function publier() {
  if (envoi.value) return
  envoi.value = true
  refus.value = ''
  try {
    await appeler('announcements', { method: 'POST', body: { text: texte.value.trim(), link: lien.value.trim() || null, ...bornes() } })
    texte.value = lien.value = debut.value = ''
    fenetre.value?.fermer()
    emit('publiee')
  }
  catch (e) {
    refus.value = texteErreur(e)
  }
  finally {
    envoi.value = false
  }
}
</script>

<template>
  <FenetreModale ref="fenetre" titre="Faire passer une annonce" :verrou="envoi">
    <p>Elle s'affiche en haut de toutes les pages du site. Un visiteur qui la ferme ne la revoit plus.</p>
    <form @submit.prevent="publier">
      <label class="champ">Votre annonce<input v-model="texte" type="text" required maxlength="160" autocomplete="off" placeholder="Nouveau : les présentations se téléchargent en PowerPoint."><span class="aide num">{{ 160 - texte.length }} signes restants</span></label>
      <label class="champ">Page à ouvrir, si besoin<input v-model="lien" type="text" maxlength="300" autocomplete="off" pattern="(\/([^\/\\\s]\S*)?|https:\/\/\S+)" title="Une page du site, comme /demo, ou une adresse qui commence par https://" placeholder="/demo"></label>
      <div class="deux">
        <label class="champ">À partir du<input v-model="debut" type="date" :min="aujourdhui()"><span class="aide">Vide : tout de suite.</span></label>
        <label class="champ">Pendant<select v-model.number="pendant"><option :value="1">1 jour</option><option :value="3">3 jours</option><option :value="7">1 semaine</option><option :value="30">1 mois</option></select></label>
      </div>
      <div v-if="texte.trim()" class="apercu"><p class="petit muet">Aperçu</p><BandeAnnonce :texte="texte" :lien="/^(\/([^/\\\s]\S*)?|https:\/\/\S+)$/.test(lien) ? lien : null" /></div>
      <AvisErreur v-model="refus" />
      <div class="rang"><button class="btn principal" type="submit" :disabled="envoi || !texte.trim()">{{ envoi ? 'Publication…' : 'Publier l\'annonce' }}</button><button class="btn" type="button" :disabled="envoi" @click="fenetre?.fermer()">Annuler</button></div>
    </form>
  </FenetreModale>
</template>

<style scoped>
form { display: grid; gap: 18px; }
p { text-align: left; }
.deux { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 18px; align-items: start; }
.apercu { display: grid; gap: 8px; }
.apercu .bande { border-radius: 12px; }
</style>
