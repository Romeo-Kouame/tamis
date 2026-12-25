<script setup lang="ts">
/* Un seul menu, selon que le propriétaire est connecté ou non. Sur téléphone, il s'ouvre sous l'en-tête. */
import { Menu, X } from '@lucide/vue'

const compte = useCompte(), route = useRoute(), { appeler } = useApi()
const ouvert = ref(false), sortie = ref(false), souci = ref('')
const bouton = useTemplateRef('bouton')
watch(() => route.fullPath, () => {
  ouvert.value = false
  souci.value = ''
})
const fermer = () => {
  if (!ouvert.value) return
  ouvert.value = false
  bouton.value?.focus()
}
async function quitter() {
  if (sortie.value) return
  sortie.value = true
  souci.value = ''
  try {
    await appeler('session', { method: 'DELETE' })
    compte.value = null
    await navigateTo('/')
  }
  catch (e) {
    if (compte.value) souci.value = texteErreur(e)
  }
  finally {
    sortie.value = false
  }
}
</script>

<template>
  <header @keydown.esc="fermer">
    <div class="w">
      <NuxtLink class="accueil" to="/" aria-label="Tamis, accueil"><LogoTamis /></NuxtLink>
      <nav id="menu" :class="{ ouvert }" aria-label="Menu principal">
        <template v-if="compte">
          <NuxtLink to="/analyses" :class="{ ici: route.path.startsWith('/analyses') }">Analyses</NuxtLink>
          <NuxtLink to="/cles">Clés API</NuxtLink>
          <NuxtLink to="/documentation">Documentation</NuxtLink>
          <button type="button" :disabled="sortie" @click="quitter">{{ sortie ? 'Déconnexion…' : 'Déconnexion' }}</button>
        </template>
        <template v-else>
          <NuxtLink to="/demo">Démo</NuxtLink>
          <NuxtLink to="/documentation">Documentation</NuxtLink>
          <NuxtLink to="/connexion">Connexion</NuxtLink>
        </template>
      </nav>
      <BoutonTheme />
      <button ref="bouton" class="menu" type="button" :aria-expanded="ouvert" aria-controls="menu" :aria-label="ouvert ? 'Fermer le menu' : 'Ouvrir le menu'" @click="ouvert = !ouvert">
        <component :is="ouvert ? X : Menu" :size="24" :stroke-width="1.75" aria-hidden="true" />
      </button>
    </div>
    <p v-if="souci" class="w erreur" role="alert">{{ souci }}</p>
  </header>
</template>

<style scoped>
header { position: relative; z-index: 10; border-bottom: 1px solid var(--trait); background: var(--surface); }
.w { display: flex; align-items: center; gap: 4px 20px; min-height: 64px; }
.accueil { display: flex; align-items: center; min-height: 44px; text-decoration: none; border-radius: 6px; }
nav { display: flex; gap: 4px; margin-left: auto; }
nav > * { display: inline-flex; align-items: center; min-height: 44px; padding: 0 12px; border: 0; border-radius: 10px; background: none; color: var(--encre); text-decoration: none; cursor: pointer; transition: background .15s; }
nav > :hover { background: var(--brume); }
nav > .router-link-exact-active, nav > .ici { font-weight: 600; box-shadow: inset 0 -3px 0 var(--action); border-radius: 0; }
.menu { display: none; place-items: center; width: 44px; height: 44px; margin-right: -10px; border: 0; border-radius: 10px; background: none; cursor: pointer; }
@media (max-width: 720px) {
  .accueil { margin-right: auto; }
  .w { gap: 4px; }
  .menu { display: grid; }
  nav { display: none; position: absolute; inset: 100% 0 auto; flex-direction: column; gap: 0; padding: 8px max(16px, 3vw) 16px; border-block: 1px solid var(--trait); background: var(--surface); }
  nav.ouvert { display: flex; animation: descend .22s var(--sortie); }
  nav > * { min-height: 52px; padding: 0; font-size: 18px; border-radius: 0; }
  nav > .router-link-exact-active, nav > .ici { box-shadow: inset 3px 0 0 var(--action); padding-left: 14px; }
}
@keyframes descend { from { opacity: 0; transform: translateY(-8px); } }
</style>
