<script setup lang="ts">
import { jumelle } from '~/langue/perimetre'

/* Le cadre du clavier ne s'affiche pas après un clic, même quand la fenêtre revient au premier plan. */
onMounted(() => {
  const racine = document.documentElement
  addEventListener('pointerdown', () => racine.dataset.souris = '', { capture: true, passive: true })
  addEventListener('keydown', () => delete racine.dataset.souris, { capture: true, passive: true })
  animerBoutons()
})
const route = useRoute(), router = useRouter(), { choix } = useCookies()
useReconnaissance()
const { t, en } = useLangue()
/* La connexion n'a ni pied de page ni bouton flottant : elle tient dans l'écran. */
const nue = computed(() => !!route.meta.nu)
/* Les pages privées du propriétaire ont leur menu sur le côté, et pas le pied de page des visiteurs. */
const espace = useEspace(), { reduite } = useBarre()
/* Après une déconnexion, aucun résultat ne reste dans la mémoire de la page. */
watch(useCompte(), (compte) => {
  if (!compte) useState<unknown>('derniere-analyse').value = useAttente().value = null
})
/* Une visite par personne et par jour, comptée par le serveur sans rien garder sur l'appareil. Les pages privées et les robots n'en font pas partie.
   Avec elle part la famille de sites d'où l'on vient, sauf si les cookies ont été refusés. */
onMounted(() => {
  // Au démarrage, Nuxt retire un instant les paramètres de la barre d'adresse : la route, elle, les garde.
  const source = origineDe(location.origin + route.fullPath, document.referrer)
  // La marque du lien a servi : sans elle, l'adresse recopiée ailleurs ne ment pas.
  if ('de' in route.query) void router.replace({ query: { ...route.query, de: undefined }, hash: route.hash })
  setTimeout(async () => {
    if (navigator.webdriver || PRIVEES.test(route.path)) return
    const compter = () => $fetch('/api/v1/visits', { method: 'POST', body: choix.value === 'non' ? {} : { source }, retry: 0 })
    await compter().catch(() => setTimeout(() => compter().catch(() => {}), 15_000))
  }, 4000)
})
const adresse = computed(() => SITE + (route.path === '/' ? '/' : route.path.replace(/\/$/, '')))
/* Les deux langues d'une même page se citent l'une l'autre. */
const langues = computed(() => {
  const autre = jumelle(route.path)
  if (!autre) return []
  const fr = SITE + (en.value ? autre : route.path), anglais = SITE + (en.value ? route.path : autre)
  return [['fr', fr], ['en', anglais], ['x-default', fr]].map(([hreflang, href]) => ({ rel: 'alternate' as const, hreflang, href: href!.replace(/(.\w)\/$/, '$1') }))
})
useHead({ htmlAttrs: { lang: () => en.value ? 'en' : 'fr' }, link: () => [{ rel: 'canonical', href: adresse.value }, ...langues.value] })
useSeoMeta({
  ogUrl: adresse, ogType: 'website', ogLocale: () => en.value ? 'en_GB' : 'fr_FR', ogSiteName: 'Tamis',
  ogImage: `${SITE}/partage-tamis.png`, ogImageWidth: 1200, ogImageHeight: 630,
  ogImageAlt: () => t('Tamis : des données brutes aux décisions justifiées. À droite, une décision de la démo : un savon qui fait perdre un million de FCFA.'),
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <div :class="{ espace, reduit: espace && reduite }">
    <a class="btn passer-au-contenu" href="#contenu">Aller au contenu</a>
    <BandeauSite v-if="!nue && !en" />
    <EnTete />
    <BarreProprio v-if="espace" />
    <main id="contenu" tabindex="-1">
      <NuxtLayout>
        <NuxtPage />
      </NuxtLayout>
    </main>
    <template v-if="!nue">
      <PiedDePage v-if="!espace" />
      <RetourHaut />
      <!-- L'assistant ne connaît que le français. -->
      <AssistantTamis v-if="!en" />
      <ChoixCookies />
    </template>
    <BulleAide />
  </div>
</template>

<style scoped>
main { outline: none; min-height: 70svh; }
</style>
