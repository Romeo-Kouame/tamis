<script setup lang="ts">
/* Un seul menu, selon que l'on est visiteur, titulaire d'un compte ou propriétaire. Sur téléphone, il s'ouvre sous l'en-tête. */
import { LogOut, Menu, X } from '@lucide/vue'

const compte = useCompte(), route = useRoute(), { appeler } = useApi()
const ouvert = ref(false), sortie = ref(false), souci = ref('')
const bouton = useTemplateRef('bouton'), menu = useTemplateRef('menu')
/* La pastille glisse d'un onglet à l'autre. */
const pastille = usePastille(menu, '.ici, .router-link-exact-active', () => [route.path, compte.value])
const defile = ref(false)
const suivre = () => defile.value = scrollY > 12
onMounted(() => {
  addEventListener('scroll', suivre, { passive: true })
  suivre()
})
onBeforeUnmount(() => removeEventListener('scroll', suivre))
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
  <header :class="{ accueil: route.path === '/', defile, ouvert }" @keydown.esc="fermer">
    <div class="w">
      <NuxtLink class="logo" to="/" aria-label="Tamis, accueil"><LogoTamis /></NuxtLink>
      <nav id="menu" ref="menu" :class="{ ouvert, proprio: compte?.kind === 'owner' }" aria-label="Menu principal">
        <i class="pastille" :class="{ vue: pastille }" :style="pastille" aria-hidden="true" />
        <template v-if="compte">
          <NuxtLink v-if="compte.kind === 'owner'" to="/tableau-de-bord">Tableau de bord</NuxtLink>
          <NuxtLink to="/analyses" :class="{ ici: route.path.startsWith('/analyses') }">Analyses</NuxtLink>
          <template v-if="compte.kind === 'owner'">
            <NuxtLink to="/comptes">Comptes</NuxtLink>
            <NuxtLink to="/cles">Clés API</NuxtLink>
            <NuxtLink to="/messages">Messages</NuxtLink>
          </template>
          <template v-else>
            <NuxtLink to="/comparer">Comparer</NuxtLink>
            <NuxtLink to="/demo">Démo</NuxtLink>
            <NuxtLink to="/compte">Mon compte</NuxtLink>
          </template>
          <button class="sortir" type="button" :disabled="sortie" title="Déconnexion" @click="quitter"><LogOut :size="21" :stroke-width="1.9" aria-hidden="true" /><span>{{ sortie ? 'Déconnexion…' : 'Déconnexion' }}</span></button>
        </template>
        <template v-else>
          <NuxtLink to="/demo">Démo</NuxtLink>
          <NuxtLink to="/etude-de-cas">Étude de cas</NuxtLink>
          <NuxtLink to="/documentation">Documentation</NuxtLink>
          <NuxtLink to="/contact" :class="{ ici: route.path.startsWith('/contact') }">Contact</NuxtLink>
          <NuxtLink class="entrer" to="/connexion">Connexion</NuxtLink>
        </template>
      </nav>
      <BoutonTheme />
      <button ref="bouton" class="menu" type="button" :aria-expanded="ouvert" aria-controls="menu" :aria-label="ouvert ? 'Fermer le menu' : 'Ouvrir le menu'" @click="ouvert = !ouvert">
        <component :is="ouvert ? X : Menu" :size="24" :stroke-width="1.75" aria-hidden="true" />
      </button>
    </div>
    <AvisErreur v-model="souci" />
  </header>
</template>

<style scoped>
header { --encre: #fff; --action: #d3d8ff; --brume: #ffffff1f; position: sticky; top: 0; z-index: 10; border-bottom: 1px solid transparent; background: var(--indigo); color: #fff; transition: background .3s, border-color .3s; }
:root:not(.change-theme) header { view-transition-name: entete; }
.defile { border-color: #ffffff2e; }
.w { display: flex; align-items: center; gap: 4px 20px; min-height: calc(var(--nav) - 1px); }
.logo { display: flex; align-items: center; min-height: 44px; color: #fff; text-decoration: none; border-radius: 6px; }
nav { position: relative; display: flex; gap: 6px; margin-left: auto; }
nav > :not(.pastille) { position: relative; display: inline-flex; align-items: center; min-height: 44px; padding: 0 16px; border: 0; border-radius: 12px; background: none; color: #fff; font-weight: 500; text-decoration: none; cursor: pointer; transition: background .15s, color .15s; }
nav > :not(.pastille, .entrer):hover { background: #ffffff17; }
nav > .router-link-exact-active, nav > .ici { font-weight: 650; }
.pastille { position: absolute; inset: 0 auto 0 0; border-radius: 12px; background: #ffffff2b; opacity: 0; transition: transform .5s var(--sortie), width .5s var(--sortie), opacity .2s; }
.pastille.vue { opacity: 1; }
/* La connexion est une action : elle a l'allure d'un bouton. */
nav > .entrer { margin-left: 8px; background: #fff; color: #1d2580; font-weight: 650; }
nav > .entrer:hover { background: #dfe3ff; }
.menu { display: none; place-items: center; width: 44px; height: 44px; margin-right: -10px; border: 0; border-radius: 10px; background: none; cursor: pointer; }
header :focus-visible { outline-color: #fff; }
/* L'accueil commence sous l'en-tête : la scène occupe tout l'écran. */
.accueil { margin-bottom: calc(var(--nav) * -1); }
.accueil:not(.defile, .ouvert) { background: transparent; }
.sortir { gap: 9px; }
/* Le propriétaire a une page de plus : la déconnexion se réduit à son icône, et les onglets se serrent sur un petit écran. */
.proprio .sortir span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
@media (max-width: 1080px) { .proprio { gap: 0; } nav.proprio > :not(.pastille) { padding: 0 9px; font-size: 15px; } }
@media (max-height: 430px) { header { position: relative; } .w { min-height: 64px; } .accueil { margin-bottom: -65px; } }
@media (max-width: 720px) {
  .logo { margin-right: auto; }
  .w { gap: 4px; }
  .menu { display: grid; }
  .pastille { display: none; }
  nav { display: none; position: absolute; inset: 100% 0 auto; flex-direction: column; gap: 4px; padding: 8px max(16px, 3vw) 20px; border-bottom: 1px solid #ffffff2e; background: var(--indigo); }
  nav.ouvert { display: flex; animation: descend .22s var(--sortie); }
  nav > :not(.pastille), nav.proprio > :not(.pastille) { min-height: 52px; padding: 0 16px; font-size: 18px; }
  .proprio .sortir span { position: static; width: auto; height: auto; clip-path: none; }
  nav > .router-link-exact-active:not(.entrer), nav > .ici { background: #ffffff2b; }
  nav > .entrer { margin: 8px 0 0; justify-content: center; }
}
@keyframes descend { from { opacity: 0; transform: translateY(-8px); } }
</style>
