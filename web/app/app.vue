<script setup lang="ts">
const code = 'https://github.com/Romeo-Kouame/tamis'
</script>

<template>
  <div>
    <a class="btn passer-au-contenu" href="#contenu">Aller au contenu</a>
    <header>
      <div class="w">
        <NuxtLink class="accueil" to="/" aria-label="Tamis, accueil">
          <LogoTamis />
        </NuxtLink>
        <nav aria-label="Menu principal">
          <NuxtLink to="/#etapes">Les étapes</NuxtLink>
          <NuxtLink to="/essai">Essai en direct</NuxtLink>
          <a :href="code">Code source</a>
        </nav>
        <BoutonTheme />
      </div>
    </header>
    <main id="contenu" tabindex="-1">
      <NuxtPage />
    </main>
    <footer>
      <div class="w">
        <p><strong>Tamis</strong> est en construction. Le code est public, sous licence MIT.</p>
        <a :href="code">Voir le code sur GitHub</a>
      </div>
    </footer>
  </div>
</template>

<style scoped>
header { border-bottom: 1px solid var(--trait); background: var(--surface); }
header .w { display: flex; align-items: center; gap: 4px 24px; flex-wrap: wrap; min-height: 64px; padding-block: 8px; }
.accueil { display: flex; align-items: center; min-height: 44px; text-decoration: none; border-radius: 6px; }
nav { display: flex; gap: 4px; margin-left: auto; }
nav a { display: inline-flex; align-items: center; min-height: 44px; padding: 0 12px; border-radius: 10px; color: var(--encre); text-decoration: none; transition: background .15s; }
nav a:hover { background: var(--brume); }
nav a[href="/essai"].router-link-exact-active { font-weight: 600; box-shadow: inset 0 -3px 0 var(--action); border-radius: 0; }
main { outline: none; }
footer { border-top: 1px solid var(--trait); }
footer .w { display: flex; flex-wrap: wrap; gap: 8px 24px; justify-content: space-between; align-items: center; padding-block: 28px; color: var(--gris); }
footer a { display: inline-flex; align-items: center; min-height: 44px; }
@media (max-width: 720px) {
  header .w { justify-content: space-between; }
  nav { order: 3; width: 100%; margin: 0; justify-content: space-between; }
  nav a { padding: 0 6px; }
}
</style>
