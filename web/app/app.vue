<script setup lang="ts">
const { ouvert: cookies } = useCookies()
/* Le cadre du clavier ne s'affiche pas après un clic, même quand la fenêtre revient au premier plan. */
onMounted(() => {
  const racine = document.documentElement
  addEventListener('pointerdown', () => racine.dataset.souris = '', { capture: true, passive: true })
  addEventListener('keydown', () => delete racine.dataset.souris, { capture: true, passive: true })
  animerBoutons()
})
const route = useRoute()
/* Après une déconnexion, aucun résultat ne reste dans la mémoire de la page. */
watch(useCompte(), (compte) => {
  if (!compte) useState<unknown>('derniere-analyse').value = null
})
/* Une visite par personne et par jour, comptée par le serveur sans rien garder sur l'appareil. Les pages privées et les robots n'en font pas partie. */
onMounted(() => setTimeout(async () => {
  if (navigator.webdriver || PRIVEES.test(route.path)) return
  const compter = () => $fetch('/api/v1/visits', { method: 'POST', body: {}, retry: 0 })
  await compter().catch(() => setTimeout(() => compter().catch(() => {}), 15_000))
}, 4000))
const adresse = computed(() => SITE + (route.path === '/' ? '/' : route.path.replace(/\/$/, '')))
useHead({ link: [{ rel: 'canonical', href: adresse }] })
useSeoMeta({
  ogUrl: adresse, ogType: 'website', ogLocale: 'fr_FR', ogSiteName: 'Tamis',
  ogImage: `${SITE}/partage-tamis.png`, ogImageWidth: 1200, ogImageHeight: 630,
  ogImageAlt: 'Tamis : des données brutes aux décisions justifiées. À droite, une décision de la démo : un savon qui fait perdre un million de FCFA.',
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <div>
    <a class="btn passer-au-contenu" href="#contenu">Aller au contenu</a>
    <EnTete />
    <main id="contenu" tabindex="-1">
      <NuxtLayout>
        <NuxtPage />
      </NuxtLayout>
    </main>
    <footer>
      <div class="w">
        <div class="marque">
          <LogoTamis />
          <p>Des données brutes aux décisions justifiées. Le <a :href="CODE">code est public</a>, sous licence MIT.</p>
        </div>
        <nav aria-label="Découvrir">
          <NuxtLink to="/demo">Démo</NuxtLink>
          <NuxtLink to="/etude-de-cas">Étude de cas</NuxtLink>
          <NuxtLink to="/documentation">Documentation</NuxtLink>
          <NuxtLink to="/essai">Essai en direct</NuxtLink>
          <NuxtLink to="/demander-une-cle">Demander une clé</NuxtLink>
        </nav>
        <nav aria-label="Informations">
          <NuxtLink to="/mentions-legales">Mentions légales</NuxtLink>
          <NuxtLink to="/confidentialite">Confidentialité</NuxtLink>
          <NuxtLink to="/conditions">Conditions</NuxtLink>
          <button type="button" @click="cookies = true">Cookies</button>
        </nav>
      </div>
    </footer>
    <RetourHaut />
    <AssistantTamis />
    <ChoixCookies />
  </div>
</template>

<style scoped>
main { outline: none; min-height: 70svh; }
footer { --encre: #fff; --gris: #c5caf0; --action: #aab1ff; border-top: 1px solid light-dark(transparent, #272d55); background: light-dark(#14173a, #080a1c); color: var(--gris); }
footer .w { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 28px clamp(40px, 7vw, 128px); padding-block: clamp(40px, 5vw, 80px); }
.marque { display: grid; align-content: start; gap: 14px; }
.marque p { max-width: 42ch; text-align: left; }
footer nav { display: grid; align-content: start; }
footer nav :is(a, button) { display: inline-flex; align-items: center; min-height: 44px; padding: 0 12px; margin-left: -12px; border: 0; border-radius: 10px; background: none; color: var(--encre); font-weight: 400; text-align: left; text-decoration: none; cursor: pointer; transition: background .15s; }
footer nav :is(a, button):hover { background: #ffffff1a; }
footer :focus-visible { outline-color: #fff; }
@media (max-width: 720px) { footer .w { grid-template-columns: repeat(2, minmax(0, 1fr)); } .marque { grid-column: 1 / -1; } }
</style>
