<script setup lang="ts">
/* Écrire aux personnes inscrites aux nouvelles. Un essai d'abord, puis l'envoi par petits lots : la page montre où il en est. */
import { Eye, Send } from '@lucide/vue'

interface Annonce { id: string, subject: string, body: string, created_at: string, sent: number, failed: number, finished_at: string | null, left: number }
interface Lot { sent: number, failed: number, left: number, tomorrow: boolean }
const { inscrits } = defineProps<{ inscrits: number }>()
const { appeler } = useApi()
const liste = ref<Annonce[]>(), objet = ref(''), texte = ref(''), occupe = ref(''), souci = ref(''), dit = ref(''), demain = ref(false)
const confirmation = useTemplateRef('confirmation'), arret = useTemplateRef('arret')
const ouverte = computed(() => liste.value?.find(a => !a.finished_at)), passees = computed(() => liste.value?.filter(a => a.finished_at) ?? [])
const pret = computed(() => objet.value.trim().length >= 3 && texte.value.trim().length >= 10)
const total = computed(() => ouverte.value ? ouverte.value.sent + ouverte.value.failed + ouverte.value.left : 0)
let parti = false
onMounted(async () => liste.value = await appeler<Annonce[]>('mailings').catch(() => undefined))
onBeforeUnmount(() => parti = true)
async function agir(quoi: string, action: () => Promise<unknown>) {
  if (occupe.value) return
  occupe.value = quoi
  souci.value = dit.value = ''
  try {
    await action()
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = ''
  }
}
const essayer = () => agir('essai', async () => {
  await appeler('mailings/essai', { method: 'POST', body: { subject: objet.value, body: texte.value } })
  dit.value = 'L\'essai est parti vers votre adresse. Relisez-le avant l\'envoi.'
})
/* Fermer la page met l'envoi en pause : rien n'est perdu, et personne n'est écrit deux fois. */
const envoyer = () => agir('envoi', async () => {
  demain.value = false
  for (;;) {
    const a = ouverte.value
    if (!a || parti) return
    const lot = await appeler<Lot>(`mailings/${a.id}/next`, { method: 'POST', body: {} })
    Object.assign(a, { sent: a.sent + lot.sent, failed: a.failed + lot.failed, left: lot.left })
    if (lot.tomorrow) return demain.value = true
    if (!lot.left) break
  }
  const { sent, failed } = ouverte.value!
  liste.value = await appeler<Annonce[]>('mailings')
  dit.value = `${compter(sent, 'e-mail parti', 'e-mails partis')}.${failed ? ` ${compter(failed, 'adresse n\'a pas pu être jointe', 'adresses n\'ont pas pu être jointes')}.` : ''}`
})
async function lancer() {
  const a = await appeler<Annonce>('mailings', { method: 'POST', body: { subject: objet.value.trim(), body: texte.value.trim() } })
  liste.value = [a, ...liste.value ?? []]
  objet.value = texte.value = ''
  void envoyer()
}
async function arreter() {
  await appeler(`mailings/${ouverte.value!.id}`, { method: 'DELETE' })
  liste.value = await appeler<Annonce[]>('mailings')
}
</script>

<template>
  <div v-if="liste" class="annonce">
    <div v-if="ouverte" class="cours">
      <h3>« {{ ouverte.subject }} »</h3>
      <div class="barre" role="progressbar" aria-label="E-mails traités" aria-valuemin="0" :aria-valuemax="total" :aria-valuenow="total - ouverte.left"><i :style="{ transform: `scaleX(${total ? 1 - ouverte.left / total : 0})` }" /></div>
      <p role="status">{{ nombre(total - ouverte.left) }} sur {{ nombre(total) }}. {{ demain ? 'La limite de 100 e-mails par jour est atteinte : revenez demain pour la suite.' : occupe ? 'Gardez cette page ouverte.' : 'L\'envoi est en pause.' }}</p>
      <div class="rang"><button v-if="!occupe" class="btn principal" type="button" @click="envoyer"><Send :size="19" aria-hidden="true" />Continuer l'envoi</button><button class="btn" type="button" :disabled="!!occupe" @click="arret?.ouvrir()">Arrêter là</button></div>
    </div>
    <form v-else @submit.prevent="confirmation?.ouvrir()">
      <label class="champ">Titre de l'e-mail<input v-model="objet" type="text" required minlength="3" maxlength="120" autocomplete="off" placeholder="Tamis sait maintenant…"></label>
      <label class="champ">Message<textarea v-model="texte" rows="7" required minlength="10" maxlength="5000" placeholder="Bonjour," /><span class="aide">Du texte simple. Laissez une ligne vide entre deux paragraphes ; une adresse https:// devient un lien. Le lien de désinscription est ajouté tout seul.</span></label>
      <div class="rang">
        <button class="btn" type="button" :disabled="!pret || !!occupe" @click="essayer"><Eye :size="19" :stroke-width="1.75" aria-hidden="true" />{{ occupe === 'essai' ? 'Envoi…' : 'M\'envoyer un essai' }}</button>
        <button class="btn principal envoi" type="submit" :disabled="!pret || !!occupe"><Send :size="19" :stroke-width="1.75" aria-hidden="true" />Envoyer à {{ compter(inscrits, 'personne') }}</button>
      </div>
    </form>
    <p v-if="dit" class="avis" role="status">{{ dit }}</p>
    <AvisErreur v-model="souci" />
    <details v-if="passees.length"><summary>Annonces déjà envoyées</summary><ul><li v-for="a in passees" :key="a.id"><strong>{{ a.subject }}</strong><span class="muet petit">le {{ dateLongue(a.created_at) }}, {{ compter(a.sent, 'e-mail parti', 'e-mails partis') }}{{ a.failed ? `, ${compter(a.failed, 'échec')}` : '' }}</span></li></ul></details>
    <ConfirmerAction ref="confirmation" :titre="`Écrire à ${compter(inscrits, 'personne')} ?`" :texte="`« ${objet} » part tout de suite. Un e-mail envoyé ne peut pas être repris.`" action="Envoyer" :faire="lancer" />
    <ConfirmerAction ref="arret" titre="Arrêter cet envoi ?" :texte="`${compter(ouverte?.left ?? 0, 'personne ne recevra', 'personnes ne recevront')} pas cette annonce. Ce qui est parti est parti.`" action="Arrêter" :faire="arreter" />
  </div>
</template>

<style scoped>
.annonce, form, .cours { display: grid; gap: 16px; max-width: 78ch; }
h3 { overflow-wrap: anywhere; }
.barre { height: 12px; overflow: hidden; border-radius: 6px; background: var(--trait); }
.barre i { display: block; height: 100%; background: var(--action); transform-origin: left; transition: transform .5s var(--sortie); }
.annonce .avis { background: var(--surface); }
summary { display: flex; align-items: center; min-height: 44px; cursor: pointer; }
ul { margin: 0; padding: 0; list-style: none; }
li { display: grid; gap: 2px; padding-block: 10px; border-top: 1px solid var(--trait); text-align: left; overflow-wrap: anywhere; }
</style>
