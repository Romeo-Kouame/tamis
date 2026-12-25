<script setup lang="ts">
useSeoMeta({
  title: 'Des données brutes aux décisions justifiées',
  description: 'Donnez un fichier et une question. Tamis nettoie, analyse et recommande, en montrant chaque correction et chaque preuve.',
})
const tamis = useTemplateRef('tamis')
const valeurs = ref(false)
const REFERENCES = [
  { nom: 'r1', quoi: 'Marge du savon parfumé', valeur: '−1 000 FCFA' },
  { nom: 'r2', quoi: 'Ventes de savon parfumé', valeur: '2' },
  { nom: 'r3', quoi: 'Marge du riz', valeur: '15 250 FCFA' },
]
</script>

<template>
  <div>
    <section class="hero" @pointermove="tamis?.ecarter($event)">
      <div class="w">
        <h1>Des données brutes aux décisions justifiées</h1>
        <p>Donnez un fichier et une question. Tamis nettoie, analyse et recommande, en montrant chaque correction et chaque preuve.</p>
        <div class="rang">
          <NuxtLink class="btn citron" to="/demo">Voir la démo</NuxtLink>
          <a class="btn contour" href="#etapes">Suivre les étapes</a>
        </div>
        <p class="etat">En construction : l'analyse de vos propres fichiers n'est pas encore ouverte.</p>
      </div>
      <TamisAnime ref="tamis" class="toile" mode="accueil" role="img" aria-label="Des grains en désordre traversent un tamis et forment un graphique en colonnes" />
    </section>

    <SuiviVentes id="etapes" />

    <section class="principe">
      <div class="w">
        <div class="texte">
          <h2>Le code calcule, l'IA explique</h2>
          <p>Une IA peut se tromper en recopiant un chiffre. Dans Tamis, elle n'en écrit aucun : elle place des repères, et le code y met les valeurs qu'il a calculées.</p>
          <button class="btn" type="button" :aria-pressed="valeurs" @click="valeurs = !valeurs">
            {{ valeurs ? 'Revoir le texte de l\'IA' : 'Insérer les valeurs calculées' }}
          </button>
        </div>
        <div class="preuve">
          <p class="phrase" aria-live="polite">
            Le savon parfumé est vendu à perte :
            <span v-for="(r, i) in REFERENCES" :key="r.nom">
              <span class="repere" :class="{ rempli: valeurs }" :style="{ '--n': i }"><Transition name="valeur" mode="out-in"><span :key="String(valeurs)">{{ valeurs ? r.valeur : `\{\{${r.nom}\}\}` }}</span></Transition></span>{{ [' de marge sur ', ' ventes. Le riz rapporte ', '.'][i] }}
            </span>
          </p>
          <dl>
            <div v-for="r in REFERENCES" :key="r.nom">
              <dt><code>{{ r.nom }}</code> {{ r.quoi }}</dt>
              <dd class="num">{{ r.valeur }}</dd>
            </div>
          </dl>
        </div>
      </div>
    </section>

    <section class="appel w">
      <div>
        <h2>À vous de filtrer</h2>
        <p class="muet">La démo parcourt une analyse complète : 1 234 ventes fictives, dix corrections à valider, puis des décisions avec leurs preuves. Pour voir le serveur au travail, lancez plutôt l'<NuxtLink to="/essai">essai en direct</NuxtLink>.</p>
      </div>
      <NuxtLink class="btn principal" to="/demo">Voir la démo</NuxtLink>
    </section>
  </div>
</template>

<style scoped>
.hero { position: relative; background: var(--indigo); color: #fff; overflow: clip; }
.hero .w { position: relative; z-index: 1; padding-block: clamp(36px, 6vw, 80px) 0; pointer-events: none; }
.hero .w > * { pointer-events: auto; }
.hero h1 { font-size: clamp(34px, 5.6vw, 58px); max-width: 15ch; }
.hero p { max-width: 50ch; margin-block: 18px 26px; font-size: 18px; color: #dfe2ff; }
.hero .etat { max-width: none; margin-block: 14px 0; font-size: 14px; }
.rang { display: flex; gap: 12px; flex-wrap: wrap; }
.citron { background: var(--citron); border-color: var(--citron); color: var(--sur-citron); }
.citron:hover { background: #e4f97a; }
.contour { background: var(--indigo); border-color: #aab1ff; color: #fff; }
.contour:hover { background: color-mix(in oklab, var(--indigo) 85%, #fff); }
.hero :focus-visible { outline-color: #fff; }
.toile { display: block; width: 100%; height: clamp(280px, 70vw, 360px); margin-top: 20px; }
@media (min-width: 900px) {
  .hero { height: clamp(620px, calc(100svh - 65px), 860px); }
  .toile { position: absolute; inset: 0; height: 100%; margin: 0; }
}

.principe { background: var(--brume); }
.principe .w { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr); gap: 32px 64px; align-items: center; padding-block: clamp(56px, 8vw, 104px); }
.texte { display: grid; gap: 18px; justify-items: start; }
.texte p { max-width: 48ch; }
.preuve { background: var(--surface); border-radius: 18px; padding: clamp(20px, 3vw, 36px); }
.phrase { font-size: clamp(20px, 2.3vw, 26px); line-height: 1.6; min-height: 6.4em; }
.repere { display: inline-block; padding: 0 8px; border-radius: 7px; background: var(--brume); color: var(--action); font: 500 .82em/1.6 var(--mono); white-space: nowrap; transition: background .3s calc(var(--n) * 90ms), color .3s calc(var(--n) * 90ms); }
.repere.rempli { background: var(--ok-f); color: var(--ok); }
.repere span { display: inline-block; }
.valeur-enter-active, .valeur-leave-active { transition: transform .22s var(--sortie) calc(var(--n) * 90ms), opacity .18s calc(var(--n) * 90ms); }
.valeur-enter-from { transform: translateY(-.7em); opacity: 0; }
.valeur-leave-to { transform: translateY(.7em); opacity: 0; }
dl { margin-top: 20px; }
dl div { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 16px; padding-block: 10px; border-top: 1px solid var(--trait); }
dt { color: var(--gris); }
dd { font-weight: 600; }
code { font-family: var(--mono); color: var(--action); margin-right: 8px; }

.appel { display: flex; flex-wrap: wrap; gap: 24px 48px; justify-content: space-between; align-items: center; padding-block: clamp(56px, 8vw, 96px); }
.appel > div { display: grid; gap: 12px; max-width: 58ch; }
@media (max-width: 820px) { .principe .w { grid-template-columns: minmax(0, 1fr); } }
</style>
