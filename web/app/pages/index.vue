<script setup lang="ts">
const { t, l, en } = useLangue()
useSeoMeta({
  title: t('Des données brutes aux décisions justifiées'),
  description: t('Donnez un fichier et une question. Tamis nettoie, analyse et recommande, en montrant chaque correction et chaque preuve.'),
})
useHead({
  script: [{
    type: 'application/ld+json',
    innerHTML: JSON.stringify({
      '@context': 'https://schema.org', '@type': 'SoftwareApplication', 'name': 'Tamis', 'url': SITE + l('/').replace(/^\/$/, ''), 'inLanguage': en.value ? 'en' : 'fr',
      'applicationCategory': 'BusinessApplication', 'operatingSystem': 'Web', 'isAccessibleForFree': true,
      'description': t('Nettoie un fichier de données, l\'analyse et recommande des décisions avec leurs preuves.'),
      'author': { '@type': 'Person', 'name': 'Romeo Kouame' },
    }),
  }],
})
const ouverts = useOuverts()
const doublons = propositionsDemo.corrections.find(c => c.id === 'duplicates')!.count
const decision = resultatDemo.decisions[0]!, preuve = preuveDe(cubeDemo, decision)!
const prouver = () => navigateTo({ path: '/demo', query: { vue: 'tableau', m: decision.filter.measure } })

/* Le code met ces valeurs à la place des repères de l'IA. Elles viennent du résultat de la démo. */
const constat = resultatDemo.findings.find(f => f.id === decision.finding)!
const REFERENCES = constat.figures.slice(0, 3).map((f, i) => ({ nom: `r${i + 1}`, quoi: t(f.label), valeur: t(f.text) }))
const valeurs = ref(false)
const APPEL = `curl ${API}/v1/jobs \\
  -H "Authorization: Bearer $TAMIS_CLE" \\
  -F file=@ventes.csv \\
  -F objective="Quels produits dois-je arrêter ?"`
</script>

<template>
  <div>
    <SceneTamis :cube="cubeDemo" :doublons="doublons">
      <div class="w">
        <h1>Des données brutes aux décisions justifiées</h1>
        <p>Donnez un fichier et une question. Tamis nettoie, analyse et recommande, en montrant chaque correction et chaque preuve.</p>
        <div class="rang"><NuxtLink class="btn citron" to="/demo">Voir la démo</NuxtLink><NuxtLink v-if="ouverts" class="btn" to="/connexion?suite=/analyses/nouvelle">Analyser mon fichier</NuxtLink></div>
        <p class="note">Chaque grain est une ligne de la démo : {{ nombre(resultatDemo.rows + doublons) }} ventes fictives.</p>
        <CompteurVisites />
      </div>
      <div class="w">
        <h2>Les erreurs restent sur la maille</h2>
        <p>{{ doublons }} lignes étaient en double. Tamis les retient et vous les montre. Les {{ nombre(resultatDemo.rows) }} autres passent.</p>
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

    <section class="bloc w film s-monte">
      <div class="intro">
        <h2>Soixante secondes pour comprendre</h2>
        <p>D'un fichier de ventes mal tenu à une décision vérifiable, sans une seule formule.</p>
      </div>
      <VideoTamis />
    </section>

    <section class="bloc w s-monte">
      <div class="intro">
        <h2>La décision contient sa preuve</h2>
        <p>Ouvrez la carte : <mark>ses douze barres</mark> rejoignent celles des autres produits.</p>
      </div>
      <PreuveVivante :cube="cubeDemo" :decision="decision" :preuve="preuve" explorer="Explorer dans la démo" @prouver="prouver" />
    </section>

    <section class="principe s-ouvre">
      <div class="w">
        <div class="texte">
          <h2>Le code calcule, l'IA explique</h2>
          <p>Une IA peut se tromper en recopiant un chiffre. Dans Tamis, <mark>elle n'en écrit aucun</mark> : elle place des repères, et le code y met les valeurs qu'il a calculées.</p>
          <button class="btn" type="button" :aria-pressed="valeurs" @click="valeurs = !valeurs">
            {{ valeurs ? t('Revoir le texte de l\'IA') : t('Insérer les valeurs calculées') }}
          </button>
        </div>
        <div class="preuve">
          <p class="phrase" aria-live="polite">
            Le savon parfumé se vend à perte :
            <span v-for="(r, i) in REFERENCES" :key="r.nom">
              <span class="repere" :class="{ rempli: valeurs }" :style="{ '--n': i }"><Transition name="valeur" mode="out-in"><span :key="String(valeurs)">{{ valeurs ? r.valeur : `\{\{${r.nom}\}\}` }}</span></Transition></span>{{ [t(' de marge par vente en moyenne, contre '), t(' pour les autres produits. Ce constat porte sur '), t(' ventes.')][i] }}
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

    <section class="bloc w api s-monte">
      <div class="intro">
        <h2>Le même tamis dans vos programmes</h2>
        <p><mark>Une requête</mark> envoie le fichier, une autre lit les décisions. L'accès se fait avec une <mark>clé personnelle</mark>, donnée par l'auteur.</p>
        <div class="rang"><NuxtLink class="btn" to="/demander-une-cle">Demander une clé gratuite</NuxtLink><NuxtLink class="btn" to="/documentation">Lire la documentation</NuxtLink></div>
      </div>
      <BlocCode titre="Envoyer un fichier" :code="APPEL" />
    </section>

    <section class="appel s-ouvre">
      <div class="w">
        <h2>À vous de tamiser</h2>
        <p>La démo parcourt une analyse complète : {{ nombre(resultatDemo.rows + doublons) }} ventes fictives, des corrections à valider, puis <mark>des décisions que vous pouvez vérifier</mark>.</p>
        <NuxtLink class="btn citron" to="/demo">Voir la démo</NuxtLink>
        <FaitsPage :faits="faitsDe(resultatDemo)" />
      </div>
    </section>
  </div>
</template>

<style scoped>
.scene h1 { font-size: clamp(36px, 5.2vw, 100px); letter-spacing: -.025em; line-height: 1.02; max-width: 12ch; }
.scene h2 { font-size: clamp(30px, 4.2vw, 80px); max-width: 11ch; }
.scene p { max-width: 38ch; margin-top: 20px; font-size: clamp(18px, 1.15vw, 22px); color: #e6e8ff; }
.scene .note { max-width: none; font-size: 15px; text-align: left; }
.scene .rang { margin-top: 28px; }
/* Téléphone court ou couché : le texte se resserre pour laisser voir la scène. */
@media (max-width: 599px) and (max-height: 700px) {
  .scene h1 { font-size: 33px; }
  .scene p { margin-top: 14px; font-size: 16px; }
  .scene .note { font-size: 14px; }
  .scene .rang { margin-top: 18px; }
}
@media (min-width: 600px) and (max-width: 899px) and (orientation: landscape) {
  .scene h1 { font-size: 32px; }
  .scene h2 { font-size: 28px; }
  .scene p, .scene .note { max-width: 40%; margin-top: 12px; font-size: 16px; }
  .scene .rang { margin-top: 16px; }
}
/* Ordinateur à fenêtre basse, ou agrandie à 150 % : le titre tient sous le menu et le bouton reste visible. */
@media (min-width: 900px) and (max-height: 700px) {
  .scene h1 { font-size: clamp(32px, min(3.9vw, 9svh), 64px); max-width: 46%; }
  .scene h2 { font-size: clamp(30px, min(3.6vw, 8.4svh), 58px); max-width: 46%; }
  .scene p { margin-top: 14px; }
  .scene .rang { margin-top: 18px; }
}
.scene { --marque: #ffffff2b; --bouton: #ffffff24; --sur-bouton: #fff; }
.scene :focus-visible, .appel :focus-visible { outline-color: #fff; }
.bloc { display: grid; gap: 32px; padding-block: clamp(64px, 9vw, 120px); }
.intro { display: grid; gap: 16px; align-content: center; justify-items: start; }
.intro > p { font-size: 18px; color: var(--gris); max-width: 56ch; }
.api { grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr); gap: 32px 64px; align-items: center; }

.principe { background: var(--brume); }
.principe .w { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr); gap: 32px 64px; align-items: center; padding-block: clamp(56px, 8vw, 104px); }
.texte { display: grid; gap: 18px; justify-items: start; }
.texte p { max-width: 48ch; }
.preuve { background: var(--surface); border-radius: 18px; padding: clamp(20px, 3vw, 36px); }
.phrase { text-align: left; hyphens: manual; font-size: clamp(20px, 2.3vw, 26px); line-height: 1.6; min-height: 6.4em; }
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

.appel { --marque: #ffffff2b; background: radial-gradient(56% 66% at 78% 50%, var(--lueur), transparent 76%), var(--indigo); color: #fff; }
.appel .w { display: grid; justify-items: start; gap: 20px; padding-block: clamp(64px, 9vw, 120px); }
.appel h2 { font-size: clamp(36px, 6vw, 80px); }
.appel .btn { align-self: start; }
.appel p { max-width: 52ch; font-size: 18px; color: #dfe2ff; }
/* Sur ordinateur : titres à gauche, texte à droite, et le bilan de la démo à côté du dernier appel. */
@media (min-width: 1000px) {
  .btn { min-height: 56px; padding-inline: 28px; }
  .bloc:not(.api) .intro { grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr); gap: 72px; align-items: end; margin-bottom: 16px; }
  .intro > p, .texte p, .appel p { font-size: clamp(18px, 1.1vw, 21px); }
  .preuve { padding: clamp(36px, 3.4vw, 60px); border-radius: 24px; }
  .appel .w { grid-template-columns: minmax(0, 1fr) auto; column-gap: 96px; }
  .appel :deep(.faits) { --gris: #d3d8ff; grid-area: 1 / 2 / span 3; align-self: center; flex-direction: column; gap: 36px; }
  .appel :deep(.faits dt) { max-width: none; }
  .appel h2 { font-size: clamp(56px, 6.4vw, 116px); }
}
@media (max-width: 820px) { .principe .w, .api { grid-template-columns: minmax(0, 1fr); } }
</style>
