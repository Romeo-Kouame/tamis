<script setup lang="ts">
/* Ce qui ouvre ce compte : les clés d'accès, les autres appareils connectés, et la session d'ici. */
import { ChevronRight, Fingerprint, LogOut, MonitorSmartphone } from '@lucide/vue'

defineProps<{ sortie: boolean }>()
const emit = defineEmits<{ quitter: [], souci: [string] }>()
const compte = useCompte(), { appeler } = useApi(), cles = useCles()
const possible = ref(false), occupe = ref(false), dit = ref(''), chargee = ref(false)
const liste = ref<CleAcces[]>([]), autres = ref(0)
onMounted(async () => {
  possible.value = clePossible()
  try {
    const r = await appeler<{ passkeys: CleAcces[], other_sessions: number }>('entry')
    liste.value = r.passkeys
    autres.value = r.other_sessions
    chargee.value = true
  }
  catch (e) {
    emit('souci', texteErreur(e))
  }
})
async function agir(action: () => Promise<void>) {
  if (occupe.value) return
  occupe.value = true
  dit.value = ''
  try {
    await action()
  }
  catch (e) {
    if (!cleAnnulee(e)) emit('souci', texteCle(e))
  }
  finally {
    occupe.value = false
  }
}
/** Cet appareil proposera la clé à la prochaine connexion, ou l'oubliera. */
const noter = (cle: boolean) => {
  const connu = lireConnu()
  if (cle || connu) retenir({ email: compte.value!.email!, par: connu?.par ?? (compte.value!.kind === 'owner' ? 'motdepasse' : 'code'), cle })
}
const ajouter = () => agir(async () => {
  liste.value.unshift(await cles.creer())
  noter(true)
  dit.value = 'Clé ajoutée. À la prochaine connexion, un geste suffira.'
})
const retirer = (cle: CleAcces) => agir(async () => {
  await appeler(`passkeys/${cle.id}`, { method: 'DELETE' })
  liste.value = liste.value.filter(c => c !== cle)
  if (!liste.value.length) noter(false)
  dit.value = 'Clé retirée : elle n\'ouvre plus votre compte. Vous pouvez aussi l\'effacer dans les réglages de votre appareil.'
})
const deconnecter = () => agir(async () => {
  await appeler('sessions', { method: 'DELETE' })
  autres.value = 0
  dit.value = 'Vos autres appareils sont déconnectés.'
})
</script>

<template>
  <div class="reglages">
    <div class="reglage">
      <Fingerprint :size="22" :stroke-width="1.75" aria-hidden="true" />
      <p><strong>Empreinte, visage ou code de l'appareil</strong><span>{{ possible ? 'Une clé d\'accès remplace le code par e-mail. Votre empreinte ne quitte jamais l\'appareil.' : 'Ce navigateur ne sait pas créer de clé d\'accès.' }}</span></p>
      <button v-if="possible" class="btn" type="button" :disabled="occupe || !chargee" @click="ajouter">Ajouter une clé</button>
    </div>
    <div v-for="c in liste" :key="c.id" class="reglage cle">
      <p><strong>{{ c.name }}</strong><span>Ajoutée le {{ dateLongue(c.created_at) }}{{ c.last_used_at ? `, utilisée le ${dateLongue(c.last_used_at)}` : '' }}</span></p>
      <button class="btn" type="button" :disabled="occupe" :aria-label="`Retirer la clé ${c.name}, ajoutée le ${dateLongue(c.created_at)}`" @click="retirer(c)">Retirer</button>
    </div>
    <div class="reglage">
      <MonitorSmartphone :size="22" :stroke-width="1.75" aria-hidden="true" />
      <p><strong>Autres appareils</strong><span>{{ !chargee ? 'Lecture…' : autres ? `${compter(autres, 'autre session ouverte', 'autres sessions ouvertes')}. Un doute ? Fermez-les.` : 'Aucune autre session ouverte.' }}</span></p>
      <button v-if="autres" class="btn" type="button" :disabled="occupe" @click="deconnecter">Déconnecter</button>
    </div>
    <button class="reglage" type="button" :disabled="sortie" @click="emit('quitter')"><LogOut :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>{{ sortie ? 'Fermeture…' : 'Fermer ma session' }}</strong><span>Sur cet appareil seulement</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></button>
    <p class="dit" role="status">{{ dit }}</p>
  </div>
</template>

<style scoped>
.cle { grid-template-columns: minmax(0, 1fr) auto; padding-left: 62px; }
.dit { padding: 0 20px 0 62px; color: var(--gris); font-size: 15px; text-align: left; }
.dit:not(:empty) { padding-bottom: 16px; }
@media (max-width: 600px) {
  .reglage:has(.btn) { grid-template-columns: 24px minmax(0, 1fr); }
  .reglage > .btn { grid-column: 2; justify-self: start; }
  .reglage.cle { grid-template-columns: minmax(0, 1fr); padding-left: 54px; }
  .cle > .btn { grid-column: 1; }
  .dit { padding-left: 54px; }
}
</style>
