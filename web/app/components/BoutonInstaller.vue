<script setup lang="ts">
/* Visible seulement quand l'appareil sait installer Tamis. « reglage » : une ligne de Mon compte ; sinon, un mot du pied de page. */
import { ChevronRight, MonitorDown } from '@lucide/vue'

defineProps<{ reglage?: boolean }>()
const { etat, installer } = useInstaller(), fenetre = useTemplateRef('fenetre')
const agir = () => etat.value === 'iphone' ? fenetre.value?.ouvrir() : void installer()
</script>

<template>
  <button v-if="etat !== 'non'" :class="{ reglage }" type="button" @click="agir">
    <template v-if="reglage"><MonitorDown :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Installer l'application</strong><span>Une icône sur votre écran d'accueil, qui ouvre <b>Tamis</b> en plein écran</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></template>
    <template v-else>Installer l'application</template>
  </button>
  <Teleport to="body">
    <FenetreModale ref="fenetre" titre="Installer sur iPhone ou iPad">
      <ol class="pas"><li>Dans Safari, touchez le bouton Partager, un carré avec une flèche vers le haut.</li><li>Choisissez « Sur l'écran d'accueil ».</li><li>Touchez « Ajouter ». L'icône de Tamis apparaît avec vos autres applications.</li></ol>
      <div class="rang"><button class="btn principal" type="button" @click="fenetre?.fermer()">J'ai compris</button></div>
    </FenetreModale>
  </Teleport>
</template>

<style scoped>
.pas { display: grid; gap: 12px; padding-left: 24px; list-style: decimal; }
li { text-align: left; }
</style>
