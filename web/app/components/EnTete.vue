<script setup lang="ts">
/* Un seul ordre pour tous : le logo, les pages, puis à droite l'action principale, le thème et, tout au bout, le compte.
   Les pages changent selon que l'on est visiteur, titulaire d'un compte ou propriétaire. Sur téléphone, elles s'ouvrent sous l'en-tête. */
import { Menu, Plus, X } from '@lucide/vue'
import { jumelle } from '~/langue/perimetre'

const compte = useCompte(), route = useRoute(), { sortie, souci, quitter } = useSortie(), { en } = useLangue()
const NOUVELLE = '/analyses/nouvelle'
const ouvert = ref(false)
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
</script>

<template>
  <header :class="{ accueil: route.path === '/' || route.path === '/en', defile, ouvert }" @keydown.esc="fermer">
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
            <NuxtLink to="/suivi">Suivi</NuxtLink>
            <NuxtLink to="/demo">Démo</NuxtLink>
          </template>
          <NuxtLink v-if="route.path !== NOUVELLE" class="btn citron tel" :to="NOUVELLE"><Plus :size="20" :stroke-width="2.25" aria-hidden="true" />Nouvelle analyse</NuxtLink>
        </template>
        <template v-else>
          <NuxtLink to="/demo">Démo</NuxtLink>
          <NuxtLink to="/etude-de-cas">Étude de cas</NuxtLink>
          <NuxtLink to="/documentation">Documentation</NuxtLink>
          <NuxtLink to="/contact" :class="{ ici: route.path.includes('/contact') }">Contact</NuxtLink>
          <NuxtLink class="entrer tel" to="/connexion">Connexion</NuxtLink>
        </template>
      </nav>
      <NuxtLink v-if="compte && route.path !== NOUVELLE" class="btn citron ordi" :to="NOUVELLE"><Plus :size="20" :stroke-width="2.25" aria-hidden="true" /><span>Nouvelle analyse</span></NuxtLink>
      <NuxtLink v-if="!compte" class="langue" :to="jumelle(route.path) ?? '/en'" :lang="en ? 'fr' : 'en'" :hreflang="en ? 'fr' : 'en'" :title="en ? 'Lire en français' : 'Read in English'">{{ en ? 'FR' : 'EN' }}</NuxtLink>
      <BoutonTheme />
      <NuxtLink v-if="!compte" class="entrer ordi" to="/connexion">Connexion</NuxtLink>
      <button ref="bouton" class="menu" type="button" :aria-expanded="ouvert" aria-controls="menu" :aria-label="ouvert ? $t('Fermer le menu') : $t('Ouvrir le menu')" @click="ouvert = !ouvert">
        <component :is="ouvert ? X : Menu" :size="24" :stroke-width="1.75" aria-hidden="true" />
      </button>
      <ClocheAvis v-if="compte" />
      <MenuCompte v-if="compte" :compte="compte" :sortie="sortie" @quitter="quitter" />
    </div>
    <AvisErreur v-model="souci" />
  </header>
</template>

<style scoped>
header { --encre: #fff; --action: #d3d8ff; --brume: #ffffff1f; position: sticky; top: 0; z-index: 10; border-bottom: 1px solid transparent; background: var(--indigo); color: #fff; transition: background .3s, border-color .3s; }
:root:not(.change-theme) header { view-transition-name: entete; }
.defile { border-color: #ffffff2e; }
.w { display: flex; align-items: center; gap: 4px 12px; min-height: calc(var(--nav) - 1px); }
.logo { display: flex; align-items: center; min-height: 44px; color: #fff; text-decoration: none; border-radius: 6px; }
nav { position: relative; display: flex; gap: 4px; margin: 0 auto 0 clamp(12px, 2.4vw, 44px); }
nav > :not(.pastille, .tel) { position: relative; display: inline-flex; align-items: center; min-height: 44px; padding: 0 16px; border: 0; border-radius: 12px; background: none; color: #fff; font-weight: 500; text-decoration: none; white-space: nowrap; cursor: pointer; transition: background .15s, color .15s; }
nav > :not(.pastille, .tel):hover { background: #ffffff17; }
nav > .router-link-exact-active, nav > .ici { font-weight: 650; }
.pastille { position: absolute; inset: 0 auto 0 0; border-radius: 12px; background: #ffffff2b; opacity: 0; transition: transform .5s var(--sortie), width .5s var(--sortie), opacity .2s; }
.pastille.vue { opacity: 1; }
/* La connexion est une action : elle a l'allure d'un bouton. */
.entrer { display: inline-flex; align-items: center; justify-content: center; flex: none; min-height: 46px; padding: 0 20px; border-radius: 12px; background: #fff; color: #1d2580; font-weight: 650; text-decoration: none; transition: background .15s; }
.entrer:hover { background: #dfe3ff; }
/* L'autre langue du site : discrète, mais toujours au même endroit. */
.langue { display: grid; place-items: center; flex: none; min-width: 44px; min-height: 44px; border-radius: 10px; color: #fff; font-weight: 650; font-size: 15px; text-decoration: none; transition: background .15s; }
.langue:hover { background: #ffffff17; }
.btn.ordi { flex: none; min-height: 44px; padding: 0 16px 0 13px; }
.tel { display: none; }
.menu { display: none; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; cursor: pointer; }
header :focus-visible { outline-color: #fff; }
/* L'accueil commence sous l'en-tête : la scène occupe tout l'écran. */
.accueil { margin-bottom: calc(var(--nav) * -1); }
.accueil:not(.defile, .ouvert) { background: transparent; }
/* Le propriétaire a deux pages de plus : sur un écran moyen, les onglets se serrent et le bouton se réduit à son signe. */
@media (max-width: 1080px) { .proprio { gap: 0; } nav.proprio > :not(.pastille, .tel) { padding: 0 9px; font-size: 15px; } .btn.ordi { padding: 0 12px; } .btn.ordi span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); } }
@media (max-height: 430px) { header { position: relative; } .w { min-height: 64px; } .accueil { margin-bottom: -65px; } }
@media (max-width: 860px) {
  .logo { margin-right: auto; }
  .entrer.ordi, .btn.ordi { display: none; }
  .w { gap: 4px; }
  .menu { display: grid; }
  .pastille { display: none; }
  nav { display: none; position: absolute; inset: 100% 0 auto; margin: 0; flex-direction: column; gap: 4px; padding: 8px max(16px, 3vw) 20px; border-bottom: 1px solid #ffffff2e; background: var(--indigo); }
  nav.ouvert { display: flex; animation: descend .22s var(--sortie); }
  nav > :not(.pastille, .tel), nav.proprio > :not(.pastille, .tel) { min-height: 52px; padding: 0 16px; font-size: 18px; }
  nav > .router-link-exact-active:not(.tel), nav > .ici { background: #ffffff2b; }
  .tel { display: inline-flex; min-height: 52px; margin-top: 8px; font-size: 18px; }
}
@keyframes descend { from { opacity: 0; transform: translateY(-8px); } }
</style>
