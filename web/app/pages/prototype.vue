<script setup lang="ts">
import { ArrowRight, FileUp } from '@lucide/vue'
import type { EtatEnvoi } from '~/components/BoutonProgression.vue'

useSeoMeta({
  title: 'Prototype visuel',
  description: 'Prototype de la nouvelle direction visuelle de Tamis.',
  robots: 'noindex, nofollow',
})

const doublons = corrections.corrections.find(c => c.id === 'duplicates')!.count
const gardees = resultatDemo.rows
const decision = resultatDemo.decisions[0]!

const ETATS: { id: string, nom: string, etat: EtatEnvoi, fait?: number, etape?: string }[] = [
  { id: 'repos', nom: 'Au repos', etat: 'repos' },
  { id: 'envoi', nom: 'Envoi', etat: 'envoi', etape: 'Envoi du fichier' },
  { id: 't1', nom: 'Nettoyage', etat: 'traitement', fait: 1, etape: 'Nettoyage des données' },
  { id: 't3', nom: 'Analyse', etat: 'traitement', fait: 3, etape: 'Recherche des écarts' },
  { id: 'fini', nom: 'Terminé', etat: 'fini' },
  { id: 'echec', nom: 'Échec', etat: 'echec', etape: 'Le serveur n\'a pas répondu. Votre fichier est intact, vous pouvez relancer.' },
]
const choisi = ref(ETATS[0]!)

const COULEURS = [
  { nom: 'Brut', usage: 'Pas encore vérifié', fond: '#8b91b8', texte: '#0b0d20' },
  { nom: 'Propre', usage: 'Vérifié et compté', fond: 'var(--indigo)', texte: '#fff' },
  { nom: 'Conclusion', usage: 'Une seule zone par écran', fond: 'var(--citron)', texte: '#14173a' },
  { nom: 'Écarté ou négatif', usage: 'Toujours avec un mot ou un signe', fond: '#ff8a4c', texte: '#14173a' },
]
</script>

<template>
  <div class="neuf">
    <SceneTamis :cube="cube" :doublons="doublons">
      <div class="w">
        <h1>Des données brutes aux décisions justifiées</h1>
        <p>Donnez un fichier et une question. Tamis nettoie, analyse et recommande, en montrant chaque correction et chaque preuve.</p>
        <div class="rang">
          <NuxtLink class="btn citron" to="/demo">Voir la démo</NuxtLink>
        </div>
        <p class="note">Chaque grain est une ligne de la démo : {{ nombre(gardees + doublons) }} ventes fictives.</p>
      </div>
      <div class="w">
        <h2>Les erreurs restent sur la maille</h2>
        <p>{{ doublons }} lignes étaient en double. Tamis les retient et vous les montre. Les {{ nombre(gardees) }} autres passent.</p>
      </div>
      <div class="w">
        <h2>Chaque vente trouve sa place</h2>
        <p>Une tour par produit, un grain par vente. Touchez une tour pour lire ses chiffres.</p>
      </div>
      <div class="w">
        <h2>Et le problème saute aux yeux</h2>
        <p>Les mêmes ventes, mois par mois. En orange, les groupes qui perdent de l'argent : toute la rangée du savon parfumé.</p>
      </div>
    </SceneTamis>

    <section class="bloc w">
      <div class="intro">
        <h2>La décision contient sa preuve</h2>
        <p>Ouvrez la carte : ses douze barres rejoignent celles des autres produits.</p>
      </div>
      <PreuveVivante :cube="cube" :decision="decision" />
    </section>

    <section class="bande">
      <div class="bloc w deux">
        <div class="intro">
          <h2>Le bouton devient la progression</h2>
          <p>Ce composant n'est pas encore relié au serveur. Choisissez un état pour voir la transformation.</p>
          <fieldset>
            <legend class="cache">État du composant</legend>
            <label v-for="e in ETATS" :key="e.id"><input v-model="choisi" type="radio" name="etat" :value="e">{{ e.nom }}</label>
          </fieldset>
        </div>
        <div class="essai">
          <p class="fichier"><FileUp :size="20" :stroke-width="1.75" aria-hidden="true" />ventes_2025.csv</p>
          <BoutonProgression :etat="choisi.etat" :fait="choisi.fait" :total="5" :etape="choisi.etape" @lancer="choisi = ETATS[1]!" @ouvrir="choisi = ETATS[0]!" />
        </div>
      </div>
    </section>

    <section class="bloc w">
      <h2>Le système de design</h2>
      <div class="couleurs">
        <div v-for="c in COULEURS" :key="c.nom" :style="{ background: c.fond, color: c.texte }"><strong>{{ c.nom }}</strong>{{ c.usage }}</div>
      </div>
      <div class="deux systeme">
        <div>
          <h3>Titres et grands chiffres</h3>
          <p class="chiffre num">{{ nombre(gardees) }}</p>
          <p>lignes gardées sur {{ nombre(gardees + doublons) }}</p>
          <p class="muet">Mona Sans, réduite aux caractères du français. Atkinson Hyperlegible reste pour le texte et les tableaux.</p>
        </div>
        <div>
          <h3>Actions et états</h3>
          <div class="rang">
            <button class="btn principal" type="button">Appliquer <ArrowRight :size="20" :stroke-width="1.75" aria-hidden="true" /></button>
            <button class="btn" type="button">Refuser</button>
            <button class="btn" type="button" disabled>Indisponible</button>
          </div>
          <label class="champ">Votre question<input type="text" placeholder="Quels produits arrêter ?"></label>
          <div class="rang"><NiveauConfiance niveau="high" /><NiveauConfiance niveau="medium" /><NiveauConfiance niveau="low" /></div>
          <div class="rang etats"><span class="ok">✓ Réussi</span><span class="att">! À vérifier</span><span class="err">× Échec</span></div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.neuf :deep(h1), .neuf :deep(h2), .neuf :deep(h3), .chiffre { font-family: var(--titres); font-weight: 800; }
.neuf h1 { font-size: clamp(36px, 5.4vw, 72px); letter-spacing: -.025em; line-height: 1.02; max-width: 12ch; }
.neuf h2 { font-size: clamp(30px, 4.2vw, 54px); letter-spacing: -.02em; line-height: 1.05; }
.neuf .systeme h3 { font-size: 20px; font-weight: 700; }
.scene h2 { max-width: 11ch; }
.scene p { max-width: 38ch; margin-top: 20px; font-size: 18px; color: #e6e8ff; }
.scene .note { font-size: 15px; }
.scene :focus-visible { outline-color: #fff; }
.rang { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
.scene .rang { margin-top: 28px; }
.citron { background: var(--citron); border-color: var(--citron); color: var(--sur-citron); }
.citron:hover { background: #e4f97a; }
.bloc { display: grid; gap: 32px; padding-block: clamp(64px, 9vw, 120px); }
.intro { display: grid; gap: 14px; align-content: start; }
.intro > p { font-size: 18px; color: var(--gris); max-width: 56ch; }
.bande { background: var(--brume); }
.deux { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 40px 72px; }
.bande h2 { font-size: clamp(28px, 3.4vw, 42px); }
fieldset { display: flex; flex-wrap: wrap; gap: 0 18px; margin: 0; padding: 0; border: 0; }
fieldset label { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; cursor: pointer; }
input[type="radio"] { width: 20px; height: 20px; accent-color: var(--action); }
.essai { align-self: center; padding: clamp(20px, 3vw, 36px); border-radius: 18px; background: var(--surface); }
.fichier { display: flex; align-items: center; gap: 10px; margin-bottom: 20px; font-weight: 600; }
.couleurs { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); overflow: hidden; border-radius: 18px; }
.couleurs div { display: grid; align-content: end; min-height: 170px; padding: 20px; }
.couleurs strong { font-size: 19px; }
.systeme > div { display: grid; align-content: start; justify-items: start; gap: 16px; }
.chiffre { font-size: clamp(64px, 9vw, 116px); line-height: .95; letter-spacing: -.03em; }
.champ { display: grid; gap: 6px; width: 100%; font-weight: 600; }
.champ input { min-height: 48px; padding: 0 14px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; font-weight: 400; }
.champ input::placeholder { color: var(--gris); }
.etats span { padding: 6px 12px; border-radius: 8px; font-weight: 600; }
.ok { background: var(--ok-f); color: var(--ok); }
.att { background: var(--att-f); color: var(--att); }
.err { background: var(--err-f); color: var(--err); }
.btn svg { margin-left: 8px; }
@media (max-width: 820px) {
  .deux { grid-template-columns: minmax(0, 1fr); }
  .couleurs { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
