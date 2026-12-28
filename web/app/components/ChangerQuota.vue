<script setup lang="ts">
/* Le nombre d'analyses par jour d'un compte. Le message que la personne recevra est montré avant l'envoi. */
import { Minus, Plus } from '@lucide/vue'

const emit = defineEmits<{ change: [CompteVisiteur, number, 'parti' | 'rate' | 'inutile'] }>()
const { appeler } = useApi()
const fenetre = useTemplateRef('fenetre'), vise = ref<CompteVisiteur>(), n = ref<number | ''>(5), occupe = ref(false), souci = ref('')
const juste = computed(() => typeof n.value === 'number' && Number.isInteger(n.value) && n.value >= 1 && n.value <= 100)
const pas = (de: number) => n.value = Math.min(100, Math.max(1, (Number(n.value) || 0) + de))
async function enregistrer() {
  if (occupe.value || !juste.value || n.value === vise.value!.daily_quota) return
  occupe.value = true
  souci.value = ''
  try {
    const r = await appeler<{ after: number, envoi: 'parti' | 'rate' | 'inutile' }>(`accounts/${vise.value!.id}/quota`, { method: 'POST', body: { daily_quota: n.value } })
    fenetre.value?.fermer()
    emit('change', vise.value!, r.after, r.envoi)
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
defineExpose({
  async ouvrir(c: CompteVisiteur) {
    vise.value = c
    n.value = c.daily_quota
    souci.value = ''
    await nextTick()
    fenetre.value?.ouvrir()
  },
})
</script>

<template>
  <FenetreModale ref="fenetre" titre="Analyses par jour" :verrou="occupe">
    <form v-if="vise" @submit.prevent="enregistrer">
      <p>Pour <strong class="adresse">{{ vise.email }}</strong>. Aujourd'hui : {{ vise.used_today }} sur {{ vise.daily_quota }}.</p>
      <div class="champ">
        <label for="quota-compte">Nombre d'analyses par jour, de 1 à 100</label>
        <div class="pas">
          <button class="btn" type="button" aria-label="Une de moins" :disabled="Number(n) <= 1" @click="pas(-1)"><Minus :size="20" aria-hidden="true" /></button>
          <input id="quota-compte" v-model.number="n" class="num" type="number" inputmode="numeric" min="1" max="100" step="1" required>
          <button class="btn" type="button" aria-label="Une de plus" :disabled="Number(n) >= 100" @click="pas(1)"><Plus :size="20" aria-hidden="true" /></button>
        </div>
      </div>
      <div class="message">
        <p class="petit muet">Message envoyé dans son espace et par e‑mail</p>
        <p>{{ juste && n !== vise.daily_quota ? direAvis({ before: vise.daily_quota, after: Number(n) }) : 'Changez le nombre pour voir le message.' }}</p>
      </div>
      <AvisErreur v-model="souci" />
      <div class="rang fin">
        <button class="btn" type="button" :disabled="occupe" @click="fenetre?.fermer()">Annuler</button>
        <button class="btn principal" type="submit" :disabled="occupe || !juste || n === vise.daily_quota">{{ occupe ? 'Envoi…' : 'Enregistrer et prévenir' }}</button>
      </div>
    </form>
  </FenetreModale>
</template>

<style scoped>
form { display: grid; gap: 18px; }
p { text-align: left; }
.adresse { overflow-wrap: anywhere; }
.pas { display: grid; grid-template-columns: 52px 110px 52px; gap: 8px; }
.pas .btn { padding: 0; min-height: 52px; }
.pas input { font-size: 24px; font-weight: 700; text-align: center; appearance: textfield; }
.pas input::-webkit-inner-spin-button { display: none; }
.message { display: grid; gap: 4px; padding: 14px 16px; border-radius: 12px; background: var(--brume); }
.fin { justify-content: flex-end; }
</style>
