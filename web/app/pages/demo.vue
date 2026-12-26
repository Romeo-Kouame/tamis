<script setup lang="ts">
const VUES = {
  fichier: { titre: 'Tamis a reconnu neuf colonnes', page: 'Démo : 1 234 ventes, du fichier aux décisions' },
  corrections: { titre: 'Que faut-il corriger ?', page: 'Démo : les corrections à valider' },
  decisions: { titre: '', page: 'Démo : les décisions et leurs preuves' },
  tableau: { titre: '', page: 'Démo : le tableau de bord' },
  simulation: { titre: '', page: 'Démo : et si vous changiez un prix ?' },
  qualite: { titre: '', page: 'Démo : la qualité des données' },
  exports: { titre: '', page: 'Démo : les fichiers à télécharger' },
} as const
type Vue = keyof typeof VUES
const FORMES_VUES: Record<Vue, Forme> = { fichier: 'fichier', corrections: 'entonnoir', decisions: 'coche', tableau: 'barres', simulation: 'balance', qualite: 'bouclier', exports: 'depot' }
const ETAPES = [{ nom: 'Vérifier le fichier', vue: 'fichier' }, { nom: 'Valider les corrections', vue: 'corrections' }, { nom: 'Lire le résultat', vue: 'decisions' }] as const
const FICHIERS = [
  { id: 'rapport.pdf', titre: 'Rapport', quoi: 'Décisions, graphiques, qualité et corrections, prêts à partager.', format: 'PDF' },
  { id: 'donnees-propres.csv', titre: 'Données propres', quoi: 'Le fichier nettoyé, à ouvrir dans Excel.', format: 'CSV' },
  { id: 'journal.json', titre: 'Journal des corrections', quoi: 'Chaque correction proposée, appliquée ou refusée, avec sa raison.', format: 'JSON' },
].map(f => ({ ...f, octets: fichiersDemo[f.id], href: `/demo/${f.id}`, nom: `tamis-demo-${f.id}` }))

/* L'adresse n'est lue qu'une fois la page prête, car la page est préparée d'avance. */
const route = useRoute(), router = useRouter()
const prete = ref(false)
onMounted(() => prete.value = true)
const vue = computed<Vue>(() => prete.value && typeof route.query.vue === 'string' && route.query.vue in VUES ? route.query.vue as Vue : 'fichier')
const etape = computed(() => vue.value === 'fichier' ? 0 : vue.value === 'corrections' ? 1 : 2)
useSeoMeta({
  title: () => VUES[vue.value].page,
  description: 'Parcourez une analyse complète sur des données fictives : corrections à valider, décisions avec leurs preuves et tableau de bord interactif.',
})

const aValider = propositionsDemo.corrections.filter(c => !c.safe)
const faits = computed<Fait[]>(() => [
  [{ valeur: apercuDemo.rows, nom: 'lignes reçues' }, { valeur: apercuDemo.columns.length, nom: 'colonnes reconnues' }],
  [{ valeur: aValider.length, nom: 'corrections à valider' }, { valeur: propositionsDemo.corrections.length - aValider.length, nom: 'corrections sans risque', suite: 'déjà appliquées' }],
  faitsDe(resultatDemo),
][etape.value]!)

const haut = useTemplateRef('haut')
async function aller(v: Vue) {
  await router.push({ query: { ...route.query, vue: v } })
  await nextTick()
  haut.value?.focus({ preventScroll: true })
  if (haut.value && haut.value.getBoundingClientRect().top < 0) haut.value.scrollIntoView({ block: 'start' })
}
</script>

<template>
  <div>
    <p class="bandeau"><span class="w">Données fictives, résultats calculés à l'avance par le vrai moteur.</span></p>
    <div class="w">
      <div class="une">
      <nav class="etapes" aria-label="Étapes de l'analyse">
        <ol>
          <li v-for="(e, i) in ETAPES" :key="e.vue">
            <button type="button" :aria-current="etape === i ? 'step' : undefined" :class="{ faite: i < etape }" @click="aller(e.vue)"><b class="num">{{ i + 1 }}</b> <span>{{ e.nom }}</span></button>
          </li>
        </ol>
      </nav>

      <div ref="haut" class="haut" tabindex="-1">
        <TitreLie :texte="VUES[vue].titre || resultatDemo.objective" />
        <div class="cote"><div class="dessin"><SculptureGrains :forme="FORMES_VUES[vue]" /></div><FaitsPage :key="etape" :faits="faits" /></div>
        <p class="muet">{{ resultatDemo.source.name }}, {{ nombre(etape < 2 ? apercuDemo.rows : resultatDemo.rows) }} lignes{{ etape === 2 ? ' après nettoyage' : '' }}</p>
      </div>
      </div>

      <section v-if="vue === 'fichier'" class="contenu">
        <p class="intro">Un commerce fictif demande : «&nbsp;{{ resultatDemo.objective }}&nbsp;» Voici les vingt premières lignes de son fichier, telles qu'il les a envoyées.</p>
        <ApercuFichier :apercu="apercuDemo" />
        <button class="btn principal" type="button" @click="aller('corrections')">Voir les corrections proposées</button>
      </section>

      <section v-else-if="vue === 'corrections'" class="contenu">
        <ScoreQualite :qualite="propositionsDemo.quality" />
        <p class="avis">Dans cette démo, vos réponses s'affichent mais le résultat suivant a été calculé avec des choix déjà faits.</p>
        <ListeCorrections :corrections="propositionsDemo.corrections" :colonnes="apercuDemo.columns.map(c => c.name)" action="Voir le résultat" @appliquer="aller('decisions')" />
        <button class="lien passer" type="button" @click="aller('decisions')">Passer directement au résultat</button>
      </section>

      <ResultatAnalyse v-else :resultat="resultatDemo" :cube="cubeDemo" :fichiers="FICHIERS" :prete="prete" questions="demo/questions" />
    </div>
  </div>
</template>

<style scoped>
.bandeau { background: var(--att-f); color: var(--att); }
.bandeau { text-align: left; }
.bandeau span { display: block; padding-block: 8px; font-size: 14px; font-weight: 600; }
.etapes ol { display: flex; flex-wrap: wrap; gap: 4px 32px; padding-top: 20px; }
.etapes button { display: flex; align-items: center; gap: 10px; min-height: 44px; padding: 0; border: 0; background: none; color: var(--gris); cursor: pointer; border-radius: 8px; }
.etapes button:hover { color: var(--encre); }
.etapes b { display: grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; border: 1.5px solid var(--champ); font-size: 14px; transition: background .3s, color .3s, border-color .3s; }
.faite b { border-color: var(--action); color: var(--action); }
.etapes [aria-current] { color: var(--encre); font-weight: 600; }
.etapes [aria-current] b { background: var(--action); border-color: var(--action); color: var(--sur-action); }
.haut { display: grid; gap: 12px; padding-block: 32px 24px; outline: none; }
.haut h1 { max-width: 20ch; }
.contenu { display: grid; gap: 32px; padding-block: 12px clamp(56px, 8vw, 104px); }
.contenu > .btn { justify-self: start; }
.intro { max-width: 68ch; font-size: 18px; }
.passer { justify-self: start; margin-top: -16px; }
@media (min-width: 1000px) {
  .bandeau { margin-bottom: -1px; --att-f: var(--indigo); --att: #f6cf7a; }
  .bandeau span { font-size: 15px; }
  .etapes ol { padding-top: 12px; }
  .haut { grid-template-columns: minmax(0, 1fr) auto; gap: 18px 64px; align-items: center; align-content: center; padding-block: 8px 48px; }
  .cote { grid-area: 1 / 2 / span 2; display: grid; justify-items: center; gap: 12px; }
  .cote .dessin { width: min(38vw, 520px); height: clamp(230px, 19vw, 300px); }
  .haut h1 { max-width: 16ch; }
  .contenu { padding-top: 48px; }
}
@media (max-width: 600px) {
  .etapes ol { gap: 0 12px; }
  .etapes button { min-width: 44px; }
  /* Seule l'étape en cours garde son nom visible ; les autres restent lues par les lecteurs d'écran. */
  .etapes button:not([aria-current]) span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
}
</style>
