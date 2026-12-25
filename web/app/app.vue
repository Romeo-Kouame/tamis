<script setup lang="ts">
const route = useRoute()
const adresse = computed(() => SITE + (route.path === '/' ? '/' : route.path.replace(/\/$/, '')))
useHead({ link: [{ rel: 'canonical', href: adresse }] })
useSeoMeta({
  ogUrl: adresse, ogType: 'website', ogLocale: 'fr_FR', ogSiteName: 'Tamis',
  ogImage: `${SITE}/partage.png`, ogImageWidth: 1200, ogImageHeight: 630,
  ogImageAlt: 'Tamis : des données brutes aux décisions justifiées',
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
        <p>Le <a :href="CODE">code de Tamis</a> est public, sous licence MIT.</p>
        <nav aria-label="Informations">
          <NuxtLink to="/essai">Essai en direct</NuxtLink>
          <NuxtLink to="/mentions-legales">Mentions légales</NuxtLink>
          <NuxtLink to="/confidentialite">Confidentialité</NuxtLink>
          <NuxtLink to="/conditions">Conditions</NuxtLink>
        </nav>
      </div>
    </footer>
  </div>
</template>

<style scoped>
main { outline: none; min-height: 70svh; }
footer { border-top: 1px solid var(--trait); }
footer .w { display: flex; flex-wrap: wrap; gap: 8px 24px; justify-content: space-between; align-items: center; padding-block: 28px; color: var(--gris); }
footer nav { display: flex; flex-wrap: wrap; gap: 0 20px; }
footer a { display: inline-flex; align-items: center; min-height: 44px; }
</style>
