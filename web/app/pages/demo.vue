<script setup lang="ts">
import type { Etape } from '~/components/FriseEtapes.vue'

const VUES = {
  fichier: { titre: 'Tamis a reconnu neuf colonnes', page: 'Démo : 1 234 ventes, du fichier aux décisions' },
  corrections: { titre: 'Que faut-il corriger ?', page: 'Démo : les corrections à valider' },
  decisions: { titre: '', page: 'Démo : les décisions et leurs preuves' },
  tableau: { titre: '', page: 'Démo : le tableau de bord' },
  comprendre: { titre: '', page: 'Démo : comprendre ses chiffres en sept questions' },
  simulation: { titre: '', page: 'Démo : et si vous changiez un prix ?' },
  qualite: { titre: '', page: 'Démo : la qualité des données' },
  exports: { titre: '', page: 'Démo : les fichiers à télécharger' },
} as const
type Vue = keyof typeof VUES
const FORMES_VUES: Record<Vue, Forme> = { fichier: 'fichier', corrections: 'entonnoir', decisions: 'coche', tableau: 'barres', comprendre: 'question', simulation: 'balance', qualite: 'bouclier', exports: 'depot' }
/* Le parcours complet. Dans la démo, l'envoi et le calcul sont déjà faits : ces deux étapes se lisent, sans se cliquer. */
const FRISE: Etape[] = [
  { id: 'envoyer', nom: 'Envoyer' }, { id: 'verifier', nom: 'Vérifier', vue: 'fichier' }, { id: 'corriger', nom: 'Corriger', vue: 'corrections' }, { id: 'analyser', nom: 'Analyser' },
  { id: 'decider', nom: 'Décider', vue: 'decisions' }, { id: 'explorer', nom: 'Explorer', vue: 'tableau' }, { id: 'exporter', nom: 'Exporter', vue: 'exports' },
]
const RANGS: Record<Vue, number> = { fichier: 1, corrections: 2, decisions: 4, tableau: 5, comprendre: 5, simulation: 5, qualite: 5, exports: 6 }
const SUITE: Partial<Record<Vue, { vue: Vue, texte: string }>> = {
  decisions: { vue: 'tableau', texte: 'Explorer le tableau de bord' },
  tableau: { vue: 'comprendre', texte: 'Comprendre ces chiffres' },
  comprendre: { vue: 'simulation', texte: 'Tester un changement de prix' },
  simulation: { vue: 'exports', texte: 'Récupérer les fichiers' },
  qualite: { vue: 'exports', texte: 'Récupérer les fichiers' },
}
const FICHIERS = [
  { id: 'rapport.pdf', titre: 'Rapport', quoi: 'Décisions, graphiques, qualité et corrections, prêts à partager.', format: 'PDF' },
  { id: 'presentation.pptx', titre: 'Présentation', quoi: 'Une diapo par décision, avec sa preuve. Textes et graphiques se modifient dans PowerPoint.', format: 'PowerPoint' },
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

/* Les 1 200 lignes fictives ne se chargent qu'à la première demande ; le navigateur les cherche lui-même. */
let table: Promise<TableLignes> | undefined
async function lignes(q: QuestionLignes) {
  table ??= $fetch<TableLignes>('/demo/lignes.json').catch((e) => {
    table = undefined
    throw e
  })
  return chercherLignes(cubeDemo, await table, q)
}

const haut = useTemplateRef('haut'), resultat = useTemplateRef('resultat')
async function aller(v: string) {
  // Le résultat est déjà ouvert : la page glisse jusqu'à la partie demandée.
  if (resultat.value && partieDe(`#${ANCRES[v as Partie]}`)) return resultat.value.aller(v)
  const direct = etape.value < 2 && v !== 'decisions' ? ANCRES[v as Partie] : undefined
  await router.push({ query: { ...route.query, vue: v }, hash: direct && `#${direct}` })
  if (direct) return
  await nextTick()
  haut.value?.focus({ preventScroll: true })
  if (haut.value && haut.value.getBoundingClientRect().top < 0) haut.value.scrollIntoView({ block: 'start' })
}
</script>

<template>
  <div>
    <FriseEtapes :etapes="FRISE" :ici="RANGS[vue]" @aller="aller" />
    <p class="bandeau"><span class="w">Données fictives, résultats calculés à l'avance par le vrai moteur.</span></p>
    <div class="w">
      <div class="une">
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

      <template v-else>
        <ResultatAnalyse ref="resultat" :resultat="resultatDemo" :cube="cubeDemo" :fichiers="FICHIERS" :prete="prete" questions="demo/questions" :lignes="lignes" />
        <div class="suite">
          <p><strong>Étape {{ RANGS[vue] + 1 }} sur {{ FRISE.length }}</strong>{{ SUITE[vue] ? 'La suite du parcours vous attend.' : 'Vous avez vu tout le parcours. À votre tour, avec vos données ?' }}</p>
          <button v-if="SUITE[vue]" class="btn principal" type="button" @click="aller(SUITE[vue]!.vue)">{{ SUITE[vue]!.texte }}</button>
          <NuxtLink v-else class="btn principal" to="/demander-une-cle">Demander une clé gratuite</NuxtLink>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.bandeau { background: var(--att-f); color: var(--att); }
.bandeau { text-align: left; }
.bandeau span { display: block; padding-block: 8px; font-size: 14px; font-weight: 600; }
.haut { display: grid; gap: 12px; padding-block: 32px 24px; outline: none; }
.haut h1 { max-width: 20ch; }
.contenu { display: grid; gap: 32px; padding-block: 12px clamp(56px, 8vw, 104px); }
.contenu > .btn { justify-self: start; }
.intro { max-width: 68ch; font-size: 18px; }
.passer { justify-self: start; margin-top: -16px; }
@media (min-width: 1000px) {
  .bandeau { margin-bottom: -1px; --att-f: var(--indigo); --att: #f6cf7a; }
  .bandeau span { font-size: 15px; }
  .haut { grid-template-columns: minmax(0, 1fr) auto; gap: 18px 64px; align-items: center; align-content: center; padding-block: 8px 48px; }
  .cote { grid-area: 1 / 2 / span 2; display: grid; justify-items: center; gap: 12px; }
  .cote .dessin { width: min(38vw, 520px); height: clamp(230px, 19vw, 300px); }
  .haut h1 { max-width: 16ch; }
  .contenu { padding-top: 48px; }
}
.suite { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px 32px; margin-bottom: clamp(48px, 6vw, 88px); padding: clamp(20px, 2.4vw, 32px); border-radius: 18px; background: var(--brume); }
.suite p { text-align: left; }
.suite strong { display: block; }
</style>
