<script setup lang="ts">
/* La barre latérale du propriétaire, sur ordinateur. Elle remplace l'en-tête dans ses pages privées ; ailleurs, le menu du site reste. */
import { BookOpen, FileSearch, Globe, KeyRound, LayoutGrid, LogOut, Mail, PanelLeftClose, PanelLeftOpen, Plus, Target, Users } from '@lucide/vue'

const route = useRoute(), { appeler } = useApi(), { sortie, souci, quitter } = useSortie()
const { reduite, forcee, etroit, basculer, lire } = useBarre()
const attente = useAttente()
/* Sur un petit écran, l'en-tête a déjà la cloche : une seule interroge le serveur. */
const etroite = ref(true)

const GROUPES = computed(() => [
  { nom: 'Votre travail', liens: [
    { nom: 'Tableau de bord', vers: '/tableau-de-bord', icone: LayoutGrid },
    { nom: 'Analyses', vers: '/analyses', icone: FileSearch },
    { nom: 'Suivi', vers: '/suivi', icone: Target },
  ] },
  { nom: 'Vos visiteurs', liens: [
    { nom: 'Comptes', vers: '/comptes', icone: Users },
    { nom: 'Clés API', vers: '/cles', icone: KeyRound, n: attente.value?.key_requests, quoi: 'à traiter' },
    { nom: 'Messages', vers: '/messages', icone: Mail, n: attente.value && attente.value.messages + attente.value.errors + attente.value.questions, quoi: 'à lire' },
  ] },
  { nom: 'Le site', liens: [
    { nom: 'Voir le site', vers: '/', icone: Globe },
    { nom: 'Documentation', vers: '/documentation', icone: BookOpen },
  ] },
])
/* On compare depuis ses analyses : la page n'a pas sa propre entrée. */
const ici = (vers: string) => vers !== '/' && ((vers === '/analyses' && route.path === '/comparer') || route.path === vers || route.path.startsWith(`${vers}/`))

/* Les pastilles se remettent à jour en changeant de page. Le tableau de bord, lui, les remplit avec ses propres chiffres. */
async function compter() {
  if (route.path === '/tableau-de-bord') return
  try {
    attente.value = (await appeler<VueEnsemble>('overview', { query: { days: '7' } })).todo
  }
  catch { /* sans pastille, le menu reste utilisable ; la page ouverte dira la panne */ }
}
let ecran: MediaQueryList
const mesurer = () => etroit.value = ecran.matches
onMounted(() => {
  lire()
  etroite.value = !matchMedia('(min-width: 1100px)').matches
  ecran = matchMedia('(max-width: 1239px)')
  mesurer()
  ecran.addEventListener('change', mesurer)
  void compter()
})
onBeforeUnmount(() => ecran.removeEventListener('change', mesurer))
watch(() => route.path, compter)
</script>

<template>
  <aside class="cote" aria-label="Espace du propriétaire" :class="{ reduite }">
    <div class="haut">
      <NuxtLink class="marque" to="/" aria-label="Tamis, accueil"><LogoTamis /></NuxtLink>
      <ClocheAvis v-if="!etroite" lateral />
      <button v-if="!forcee" type="button" :aria-expanded="!reduite" aria-controls="menu-proprio" :aria-label="reduite ? 'Ouvrir le menu en entier' : 'Réduire le menu'" :title="reduite ? 'Ouvrir le menu en entier' : 'Réduire le menu'" @click="basculer"><component :is="reduite ? PanelLeftOpen : PanelLeftClose" :size="22" :stroke-width="1.75" aria-hidden="true" /></button>
    </div>
    <nav id="menu-proprio" aria-label="Menu principal">
      <div v-for="g in GROUPES" :key="g.nom" class="groupe">
        <p class="nom">{{ g.nom }}</p>
        <NuxtLink v-for="l in g.liens" :key="l.vers" :to="l.vers" :class="{ ici: ici(l.vers) }" :title="reduite ? l.nom : undefined">
          <component :is="l.icone" :size="21" :stroke-width="1.75" aria-hidden="true" /><span class="mot">{{ l.nom }}</span>
          <b v-if="l.n" class="num">{{ nombre(l.n) }}<span class="cache"> {{ l.quoi }}</span></b>
        </NuxtLink>
      </div>
    </nav>
    <div class="bas">
      <NuxtLink class="btn citron" to="/analyses/nouvelle" :title="reduite ? 'Nouvelle analyse' : undefined"><Plus :size="20" :stroke-width="2.25" aria-hidden="true" /><span class="mot">Nouvelle analyse</span></NuxtLink>
      <div class="fin-menu">
        <button class="sortir" type="button" :disabled="sortie" :title="reduite ? 'Déconnexion' : undefined" @click="quitter"><LogOut :size="21" :stroke-width="1.75" aria-hidden="true" /><span class="mot">{{ sortie ? 'Déconnexion…' : 'Déconnexion' }}</span></button>
        <BoutonTheme />
      </div>
    </div>
    <AvisErreur v-model="souci" />
  </aside>
</template>

<style scoped>
.cote {
  --encre: #fff; --action: #d3d8ff; --brume: #ffffff1f;
  position: fixed; inset: 0 auto 0 0; z-index: 10; display: none; flex-direction: column; gap: 18px; width: var(--cote); padding: 16px 14px 14px;
  background: radial-gradient(130% 34% at 0 100%, var(--lueur), transparent 78%), var(--indigo); color: #fff; border-right: 1px solid #ffffff1f; transition: width .32s var(--sortie);
}
:root:not(.change-theme) .cote { view-transition-name: cote; }
@media (min-width: 1100px) { .cote { display: flex; } }
.haut { display: flex; align-items: center; justify-content: space-between; min-height: 52px; padding-left: 8px; }
.marque { margin-right: auto; display: flex; align-items: center; min-height: 44px; border-radius: 6px; color: #fff; text-decoration: none; }
.haut button { display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; color: #d3d8ff; cursor: pointer; }
/* Dans une fenêtre basse, le menu défile et le bouton d'action reste en vue. */
nav { flex: 1; display: grid; align-content: start; gap: 18px; min-height: 90px; overflow: hidden auto; scrollbar-width: thin; scrollbar-color: #ffffff4d transparent; }
@media (max-height: 780px) { .cote, nav { gap: 11px; } .cote nav a { min-height: 40px; } }
.groupe { display: grid; gap: 2px; }
.nom { padding: 0 12px 6px; color: #b9c0ff; font-size: 14px; text-align: left; white-space: nowrap; }
nav a, .sortir { position: relative; display: flex; align-items: center; gap: 13px; min-height: 44px; padding: 0 12px; border: 0; border-radius: 11px; background: none; color: #fff; font-size: 16px; font-weight: 500; text-decoration: none; white-space: nowrap; cursor: pointer; transition: background .15s; }
:is(nav a, .haut button, .sortir):hover { background: #ffffff1c; }
nav svg, .sortir svg { flex: none; }
nav .ici, nav .ici:hover { background: var(--citron); color: var(--sur-citron); font-weight: 700; }
nav b { margin-left: auto; min-width: 26px; padding: 2px 8px; border-radius: 13px; background: var(--citron); color: var(--sur-citron); font-size: 14px; text-align: center; }
nav .ici b { background: var(--sur-citron); color: var(--citron); }
@media (max-height: 700px) { .cote .nom { height: 1px; margin: 0 10px; padding: 0; overflow: hidden; background: #ffffff2e; color: transparent; } .groupe:first-child .nom { display: none; } }
.bas { display: grid; gap: 14px; padding-top: 2px; }
.fin-menu { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding-top: 10px; border-top: 1px solid #ffffff2e; }
.sortir { flex: 1; }
.cote :focus-visible { outline-color: #fff; outline-offset: -3px; }
.reduite { padding-inline: 12px; }
.reduite .marque { margin: 0; }
.reduite .haut { flex-direction: column; gap: 6px; padding: 0; }
.reduite .marque :deep(.logo) { width: 30px; overflow: hidden; gap: 14px; }
.marque :deep(svg) { flex: none; }
.reduite .mot { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
.reduite .nom { height: 1px; margin: 0 10px 8px; padding: 0; overflow: hidden; background: #ffffff2e; color: transparent; }
.reduite .groupe:first-child .nom { background: none; margin: 0; }
.reduite :is(nav a, .sortir) { justify-content: center; padding: 0; }
.reduite nav b { position: absolute; top: 2px; right: 2px; min-width: 20px; padding: 0 5px; font-size: 13px; line-height: 19px; box-shadow: 0 0 0 2px var(--indigo); }
.reduite .btn { padding: 0; }
.reduite .fin-menu { display: grid; justify-items: center; }
.reduite .sortir { width: 100%; }
</style>
