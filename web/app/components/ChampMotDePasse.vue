<script setup lang="ts">
/* Un mot de passe que l'on peut relire avant de l'envoyer : moins de fautes de frappe, surtout au téléphone. */
import { Eye, EyeOff } from '@lucide/vue'

const { nom = 'Mot de passe', neuf = false } = defineProps<{ nom?: string, neuf?: boolean }>()
const mot = defineModel<string>({ required: true })
const vu = ref(false), id = useId()
</script>

<template>
  <div class="champ">
    <label :for="id">{{ nom }}</label>
    <div class="saisie">
      <input :id="id" v-model="mot" :type="vu ? 'text' : 'password'" :name="neuf ? 'new-password' : 'password'" :autocomplete="neuf ? 'new-password' : 'current-password'" :minlength="neuf ? 10 : undefined" :aria-describedby="neuf ? `${id}-aide` : undefined" required maxlength="200" autocapitalize="off" spellcheck="false">
      <button type="button" :aria-pressed="vu" aria-label="Afficher le mot de passe" :title="vu ? 'Masquer' : 'Afficher'" @click="vu = !vu"><component :is="vu ? EyeOff : Eye" :size="21" :stroke-width="1.75" aria-hidden="true" /></button>
    </div>
    <p v-if="neuf" :id="`${id}-aide`" class="aide">10 caractères au moins. Une petite phrase est facile à retenir.</p>
  </div>
</template>

<style scoped>
.saisie { position: relative; }
.saisie input { width: 100%; padding-right: 54px; }
.saisie button { position: absolute; inset: 0 2px 0 auto; display: grid; place-items: center; width: 48px; border: 0; border-radius: 10px; background: none; color: inherit; cursor: pointer; }
.aide { font-size: 15px; font-weight: 400; text-align: left; }
</style>
