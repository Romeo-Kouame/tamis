<script setup lang="ts">
/* « Me prévenir quand c'est prêt » : jamais coché d'avance. Le même choix se retrouve dans Mon compte. */
import { Mail } from '@lucide/vue'

const compte = useCompte(), { appeler } = useApi()
const actif = ref<boolean>(), occupe = ref(false), souci = ref('')
onMounted(async () => {
  if (compte.value?.email) actif.value = (await appeler<Acces>('entry').catch(() => null))?.mail_jobs
})
async function choisir(oui: boolean) {
  if (occupe.value) return
  occupe.value = true
  try {
    await appeler('notices/mail', { method: 'POST', body: { jobs: oui } })
    actif.value = oui
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
</script>

<template>
  <div v-if="actif !== undefined" class="prevenir">
    <button class="btn" type="button" role="switch" :aria-checked="actif" :disabled="occupe" @click="choisir(!actif)"><Mail :size="20" :stroke-width="1.75" aria-hidden="true" />{{ actif ? 'Vous serez prévenu par e-mail' : 'Me prévenir par e-mail' }}<i aria-hidden="true" /></button>
    <p class="petit muet" role="status">{{ actif ? `Le message part vers ${compte!.email} dès que l'analyse est finie. Le nom du fichier n'y est pas.` : 'Un message quand une analyse est finie, et un autre deux jours avant qu\'elle soit effacée.' }}</p>
    <AvisErreur v-model="souci" />
  </div>
</template>

<style scoped>
.prevenir { display: grid; justify-items: start; gap: 12px; }
p { text-align: left; overflow-wrap: anywhere; }
i { position: relative; width: 38px; height: 22px; margin-left: 6px; border: 2px solid currentColor; border-radius: 11px; }
i::after { content: ""; position: absolute; top: 2px; left: 2px; width: 14px; height: 14px; border-radius: 50%; background: currentColor; transition: transform .25s var(--sortie); }
[aria-checked="true"] i { background: var(--action); border-color: var(--action); }
[aria-checked="true"] i::after { background: var(--sur-action); transform: translateX(16px); }
</style>
