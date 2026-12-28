<script setup lang="ts">
/* L'essentiel en une image. Sur téléphone, elle part droit dans WhatsApp ; ailleurs, elle s'enregistre. */
import { Download, Image as Photo, Share2 } from '@lucide/vue'

const { resultat } = defineProps<{ resultat: Resultat }>()
const fenetre = useTemplateRef('fenetre'), image = shallowRef<File>(), adresse = ref(''), partageable = ref(false), souci = ref('')
async function ouvrir() {
  souci.value = ''
  fenetre.value?.ouvrir()
  if (image.value) return
  try {
    image.value = await creerResume(resultat)
    adresse.value = URL.createObjectURL(image.value)
    partageable.value = !!navigator.canShare?.({ files: [image.value] })
  }
  catch {
    souci.value = 'Votre navigateur n\'a pas pu dessiner l\'image. Essayez avec un autre.'
  }
}
async function partager() {
  try {
    await navigator.share({ files: [image.value!] })
  }
  catch (e) {
    // Fermer le menu du téléphone n'est pas une panne.
    if (!(e instanceof DOMException && e.name === 'AbortError')) souci.value = 'Le partage n\'a pas abouti. Enregistrez l\'image, puis envoyez-la.'
  }
}
onBeforeUnmount(() => URL.revokeObjectURL(adresse.value))
</script>

<template>
  <div class="resume">
    <button class="btn" type="button" @click="ouvrir"><Photo :size="20" :stroke-width="1.75" aria-hidden="true" />Image<span class="cache"> à partager, avec l'essentiel de l'analyse</span></button>
    <Teleport to="body">
      <FenetreModale ref="fenetre" titre="L'essentiel en une image">
        <p>À envoyer sur WhatsApp ou à poser dans un document. Elle montre la question, les premières décisions et le nom du fichier : vérifiez que rien n'y est privé.</p>
        <img v-if="adresse" :src="adresse" width="1080" height="1350" :alt="`Résumé : ${resultat.objective || 'ce que disent ces données'}. ${resultat.decisions.slice(0, 3).map(d => d.title).join(' ')}`">
        <div v-else class="squelette" />
        <AvisErreur v-model="souci" />
        <div class="rang fin">
          <button class="btn" type="button" @click="fenetre?.fermer()">Fermer</button>
          <a class="btn" :class="{ principal: !partageable }" :href="adresse || undefined" download="tamis-resume.png" :aria-disabled="!adresse"><Download :size="19" :stroke-width="1.75" aria-hidden="true" />Enregistrer</a>
          <button v-if="partageable" class="btn principal" type="button" @click="partager"><Share2 :size="19" :stroke-width="1.75" aria-hidden="true" />Partager</button>
        </div>
      </FenetreModale>
    </Teleport>
  </div>
</template>

<style scoped>
.resume { display: contents; }
p { text-align: left; }
img, .squelette { justify-self: center; width: auto; height: auto; max-width: 100%; max-height: min(52svh, 520px); aspect-ratio: 4 / 5; border-radius: 14px; }
.squelette { height: 52svh; }
.fin { justify-content: flex-end; }
</style>
