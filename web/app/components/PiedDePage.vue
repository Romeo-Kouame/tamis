<script setup lang="ts">
import { jumelle } from '~/langue/perimetre'

/* Le pied de page : les nouvelles, tout le site rangé par usage, et le nom de Tamis écrit en grains. */
const { ouvert: cookies } = useCookies(), compte = useCompte(), { actif: economie, basculer } = useEconomie(), { en } = useLangue(), route = useRoute()
</script>

<template>
  <footer>
    <div class="w">
      <section v-if="!compte" class="nouvelles" aria-labelledby="titre-nouvelles">
        <div>
          <h2 id="titre-nouvelles">Suivez l'avancée du projet</h2>
          <p>Un e-mail quand Tamis apprend quelque chose de nouveau, écrit par son auteur. Rien d'autre.</p>
        </div>
        <FormulaireNouvelles />
      </section>
      <div class="plan">
        <div class="marque">
          <LogoTamis />
          <p>Vous donnez un fichier et une question. Tamis le nettoie, l'analyse et vous rend des décisions, chacune avec sa preuve.</p>
        </div>
        <nav aria-labelledby="pied-decouvrir">
          <h2 id="pied-decouvrir">Découvrir</h2>
          <NuxtLink to="/demo">Démo</NuxtLink>
          <NuxtLink to="/etude-de-cas">Étude de cas</NuxtLink>
          <NuxtLink to="/essai">Essai en direct</NuxtLink>
        </nav>
        <nav aria-labelledby="pied-utiliser">
          <h2 id="pied-utiliser">Utiliser</h2>
          <NuxtLink to="/demander-une-cle">Demander une clé</NuxtLink>
          <NuxtLink to="/documentation">Documentation</NuxtLink>
          <button type="button" role="switch" :aria-checked="economie" @click="basculer">Économie de données<i aria-hidden="true" /></button>
          <BoutonInstaller />
        </nav>
        <nav aria-labelledby="pied-informations">
          <h2 id="pied-informations">Informations</h2>
          <NuxtLink to="/contact">Contact</NuxtLink>
          <NuxtLink to="/etat">État du service</NuxtLink>
          <NuxtLink to="/confidentialite">Confidentialité</NuxtLink>
          <NuxtLink to="/conditions">Conditions</NuxtLink>
          <NuxtLink to="/mentions-legales">Mentions légales</NuxtLink>
          <button type="button" @click="cookies = true">Cookies</button>
        </nav>
      </div>
      <p class="droits">© 2026 Romeo Kouame. <span v-if="en">La démo, l'application et les pages légales sont en français.</span> <NuxtLink :to="jumelle(route.path) ?? (en ? '/' : '/en')" :lang="en ? 'fr' : 'en'" :hreflang="en ? 'fr' : 'en'">{{ en ? 'Lire en français' : 'Read in English' }}</NuxtLink></p>
    </div>
    <div class="grains" aria-hidden="true">Tamis</div>
  </footer>
</template>

<style scoped>
footer { --encre: #fff; --gris: #c5caf0; --action: #aab1ff; --marque: #ffffff2b; position: relative; overflow: clip; background: radial-gradient(60vw 420px at 82% 100%, light-dark(#2f3aa8, #1d2580), transparent 76%), light-dark(#14173a, #080a1c); color: var(--gris); }
footer .w { position: relative; z-index: 1; }
.nouvelles { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 28px clamp(40px, 7vw, 128px); align-items: start; padding-block: clamp(40px, 4.4vw, 72px); border-bottom: 1px solid #ffffff2e; }
.nouvelles h2 { margin-bottom: 12px; color: #fff; font-size: clamp(26px, 2.6vw, 42px); }
.nouvelles p { max-width: 46ch; text-align: left; }
.plan { display: grid; grid-template-columns: minmax(0, 1.5fr) repeat(3, auto); gap: 32px clamp(32px, 5.5vw, 104px); padding-block: clamp(36px, 4vw, 64px) 28px; }
.marque { display: grid; align-content: start; gap: 14px; }
.marque p { max-width: 38ch; text-align: left; }
.marque :deep(.logo) { font-size: 25px; }
nav { display: grid; align-content: start; }
nav h2 { margin-bottom: 6px; color: var(--gris); font: 400 16px/1.4 var(--texte); letter-spacing: 0; }
nav a, nav :deep(button) { display: inline-flex; align-items: center; min-height: 44px; padding: 0 12px; margin-left: -12px; border: 0; border-radius: 10px; background: none; color: #fff; font-weight: 550; text-align: left; text-decoration: none; white-space: nowrap; cursor: pointer; transition: background .15s; }
nav a:hover, nav :deep(button):hover { background: #ffffff1a; }
nav i { position: relative; flex: none; width: 34px; height: 20px; margin-left: 12px; border-radius: 10px; background: #ffffff40; transition: background .2s; }
nav i::before { content: ""; position: absolute; inset: 3px auto auto 3px; width: 14px; height: 14px; border-radius: 50%; background: #fff; transition: translate .2s; }
[aria-checked="true"] i { background: var(--citron); }
[aria-checked="true"] i::before { background: #14173a; translate: 14px; }
.droits { padding-block: 18px 22px; font-size: 15px; text-align: left; }
footer :focus-visible { outline-color: #fff; }
/* Le nom, passé au tamis : des grains rangés, et le bas des lettres qui s'enfonce. */
.grains { height: .56em; margin-top: -.06em; font: 800 min(27vw, 460px)/.8 var(--titres); letter-spacing: -.045em; text-align: center; white-space: nowrap; user-select: none; color: transparent; background: radial-gradient(circle, #aab1ff 36%, transparent 40%) 50% 0 / clamp(6px, .72vw, 12px) clamp(6px, .72vw, 12px); -webkit-background-clip: text; background-clip: text; opacity: .5; }
@media (max-width: 1000px) { .plan { grid-template-columns: repeat(3, auto); justify-content: space-between; } .marque { grid-column: 1 / -1; } }
@media (max-width: 820px) { .nouvelles { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 560px) { .plan { grid-template-columns: repeat(2, minmax(0, 1fr)); justify-content: normal; } [role=switch] { white-space: normal; text-align: left; } }
@media print { .nouvelles, .grains { display: none; } }
@media (forced-colors: active) { .grains { display: none; } }
</style>
