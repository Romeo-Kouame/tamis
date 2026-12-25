<script setup lang="ts">
useSeoMeta({
  title: 'Démo : 1 234 ventes, du fichier aux décisions',
  description: 'Parcourez une analyse complète sur des données fictives : corrections à valider, décisions avec leurs preuves et tableau de bord interactif.',
})
const VUES = { fichier: 'Fichier', corrections: 'Corrections', decisions: 'Décisions', tableau: 'Tableau de bord', qualite: 'Qualité', exports: 'Exports' } as const
type Vue = keyof typeof VUES
const ETAPES = [{ nom: 'Vérifier le fichier', vue: 'fichier' }, { nom: 'Valider les corrections', vue: 'corrections' }, { nom: 'Lire le résultat', vue: 'decisions' }] as const
const ONGLETS = ['decisions', 'tableau', 'qualite', 'exports'] as const
const TYPES: Record<string, string> = { date: 'Date', category: 'Catégorie', number: 'Nombre', boolean: 'Oui ou non', identifier: 'Identifiant', text: 'Texte', empty: 'Vide' }
const FICHIERS = [
  { nom: 'rapport.pdf', titre: 'Rapport', quoi: 'Décisions, graphiques, qualité et corrections, prêts à partager.', format: 'PDF' },
  { nom: 'donnees-propres.csv', titre: 'Données propres', quoi: 'Le fichier nettoyé, à ouvrir dans Excel.', format: 'CSV' },
  { nom: 'journal.json', titre: 'Journal des corrections', quoi: 'Chaque correction proposée, appliquée ou refusée, avec sa raison.', format: 'JSON' },
]
const STATUTS = { applied: 'Appliquée', refused: 'Refusée', not_answered: 'Non appliquée' }

/* L'adresse garde la vue et les filtres. Elle n'est lue qu'une fois la page prête, car la page est préparée d'avance. */
const route = useRoute()
const router = useRouter()
const prete = ref(false)
onMounted(() => prete.value = true)
const q = computed(() => prete.value ? route.query : {})
const vue = computed<Vue>(() => typeof q.value.vue === 'string' && q.value.vue in VUES ? q.value.vue as Vue : 'fichier')
const etape = computed(() => vue.value === 'fichier' ? 0 : vue.value === 'corrections' ? 1 : 2)

const mesure = computed({
  get: () => typeof q.value.m === 'string' ? q.value.m : cube.measures[0]!.id,
  set: m => void router.replace({ query: { ...route.query, m } }),
})
const selection = computed<Choix>({
  get(): Choix {
    const valeurs: Record<string, number[]> = {}
    for (const d of cube.dimensions) {
      const t = q.value[d.id]
      if (typeof t === 'string') valeurs[d.id] = t.split('.').map(Number).filter(i => Number.isInteger(i) && i >= 0 && i <= d.empty)
    }
    const [de, a] = String(q.value.p ?? '').split('.').map(Number)
    const juste = Number.isInteger(de) && Number.isInteger(a) && de! >= 0 && de! <= a! && a! < cube.periods.length
    return { valeurs, periode: juste ? [de!, a!] : null }
  },
  set(s) {
    void router.replace({ query: { ...route.query, ...requete(s) } })
  },
})
const requete = (s: Choix) => ({
  ...Object.fromEntries(cube.dimensions.map(d => [d.id, s.valeurs[d.id]?.join('.') || undefined])),
  p: s.periode?.join('.'),
})

const haut = useTemplateRef('haut')
async function aller(v: Vue, suite: Record<string, string | undefined> = {}) {
  await router.push({ query: { ...route.query, ...suite, vue: v } })
  await nextTick()
  haut.value?.focus({ preventScroll: true })
  if (haut.value && haut.value.getBoundingClientRect().top < 0) haut.value.scrollIntoView({ block: 'start' })
}
async function prouver(d: Decision) {
  const dim = cube.dimensions.find(x => x.id === d.filter.dimension)
  const i = dim ? dim.values.findIndex(v => v.label === d.filter.value) : -1
  const bornes = d.filter.period?.map(p => cube.periods.indexOf(p)) as [number, number] | undefined
  const entiere = !bornes || bornes.includes(-1) || (bornes[0] === 0 && bornes[1] === cube.periods.length - 1)
  await aller('tableau', { m: d.filter.measure, ...requete({ valeurs: dim && i >= 0 ? { [dim.id]: [i] } : {}, periode: entiere ? null : bornes }) })
  if (d.finding.startsWith('correlation')) document.getElementById('nuage')?.scrollIntoView({ block: 'center' })
}
const refus = resultatDemo.corrections.journal.filter(j => j.status === 'refused').length
const tri = [...resultatDemo.corrections.journal].sort((a, b) => a.status.localeCompare(b.status) || 0)
</script>

<template>
  <div>
    <p class="bandeau"><span class="w">Données fictives, résultats calculés à l'avance par le vrai moteur.</span></p>
    <div class="w">
      <nav class="etapes" aria-label="Étapes de l'analyse">
        <ol>
          <li v-for="(e, i) in ETAPES" :key="e.vue">
            <button type="button" :aria-current="etape === i ? 'step' : undefined" :class="{ faite: i < etape }" @click="aller(e.vue)"><b class="num">{{ i + 1 }}</b> <span>{{ e.nom }}</span></button>
          </li>
        </ol>
      </nav>

      <div ref="haut" class="haut" tabindex="-1">
        <p class="muet">{{ resultatDemo.source.name }}, {{ nombre(etape < 2 ? apercu.rows : resultatDemo.rows) }} lignes{{ etape === 2 ? ' après nettoyage' : '' }}</p>
        <h1 v-if="vue === 'fichier'">Tamis a reconnu neuf colonnes</h1>
        <h1 v-else-if="vue === 'corrections'">Que faut-il corriger ?</h1>
        <h1 v-else>{{ resultatDemo.objective }}</h1>
      </div>

      <div v-if="etape === 2" class="onglets" role="group" aria-label="Parties du résultat">
        <button v-for="o in ONGLETS" :key="o" type="button" :aria-current="vue === o ? 'true' : undefined" @click="aller(o)">{{ VUES[o] }}</button>
      </div>

      <Transition name="vue" mode="out-in">
        <section v-if="vue === 'fichier'" key="fichier" class="contenu">
          <p class="intro">Un commerce fictif demande : «&nbsp;{{ resultatDemo.objective }}&nbsp;» Voici les vingt premières lignes de son fichier, telles qu'il les a envoyées.</p>
          <div class="defile" tabindex="0" role="region" aria-label="Aperçu du fichier">
            <table>
              <thead>
                <tr>
                  <th scope="col">Ligne</th>
                  <th v-for="c in apercu.columns" :key="c.name" scope="col">{{ c.name }}<span>{{ TYPES[c.type] }}{{ c.unit ? `, ${c.unit.toUpperCase()}` : '' }}</span></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="l in apercu.sample" :key="l.row">
                  <td class="muet">{{ l.row }}</td>
                  <td v-for="(c, i) in l.cells" :key="i"><span v-if="!c" class="muet">vide</span><template v-else>{{ c }}</template></td>
                </tr>
              </tbody>
            </table>
          </div>
          <button class="btn principal" type="button" @click="aller('corrections')">Voir les corrections proposées</button>
        </section>

        <section v-else-if="vue === 'corrections'" key="corrections" class="contenu">
          <ScoreQualite :qualite="corrections.quality" />
          <p class="note-demo">Dans cette démo, vos réponses s'affichent mais le résultat suivant a été calculé avec des choix déjà faits.</p>
          <ListeCorrections :corrections="corrections.corrections" @appliquer="aller('decisions')" />
          <button class="lien passer" type="button" @click="aller('decisions')">Passer directement au résultat</button>
        </section>

        <section v-else-if="vue === 'decisions'" key="decisions" class="contenu">
          <ListeDecisions :resultat="resultatDemo" :cube="cube" @prouver="prouver" />
        </section>

        <section v-else-if="vue === 'tableau'" key="tableau" class="contenu">
          <TableauDeBord v-model:mesure="mesure" v-model:selection="selection" :cube="cube" :resultat="resultatDemo" />
        </section>

        <section v-else-if="vue === 'qualite'" key="qualite" class="contenu">
          <ScoreQualite :qualite="resultatDemo.quality.after" :avant="resultatDemo.quality.before" />
          <p>{{ refus }} corrections ont été refusées, par exemple remplir les cases vides : la vraie valeur est inconnue, et une valeur inventée fausserait les totaux.</p>
          <div class="defile" tabindex="0" role="region" aria-label="Journal des corrections">
            <table class="journal">
              <thead><tr><th scope="col">Correction</th><th scope="col">Décision</th><th scope="col">Changements</th></tr></thead>
              <tbody>
                <tr v-for="j in tri" :key="j.id"><td>{{ j.title }}</td><td><span class="statut" :class="j.status">{{ STATUTS[j.status] }}</span></td><td class="num">{{ nombre(j.count) }}</td></tr>
              </tbody>
            </table>
          </div>
        </section>

        <section v-else key="exports" class="contenu">
          <ul class="exports">
            <li v-for="f in FICHIERS" :key="f.nom">
              <div><h2>{{ f.titre }}</h2><p class="muet">{{ f.quoi }}</p></div>
              <p class="num muet">{{ f.format }}, {{ poids(fichiers[f.nom]!) }}</p>
              <a class="btn" :href="`/demo/${f.nom}`" :download="`tamis-demo-${f.nom}`">Télécharger<span class="cache"> : {{ f.titre }}</span></a>
            </li>
          </ul>
        </section>
      </Transition>
    </div>
  </div>
</template>

<style scoped>
.bandeau { background: var(--att-f); color: var(--att); }
.bandeau span { display: block; padding-block: 8px; font-size: 14px; font-weight: 600; }
.etapes ol { display: flex; flex-wrap: wrap; gap: 4px 32px; padding-top: 20px; }
.etapes button { display: flex; align-items: center; gap: 10px; min-height: 44px; padding: 0; border: 0; background: none; color: var(--gris); cursor: pointer; border-radius: 8px; }
.etapes button:hover { color: var(--encre); }
.etapes b { display: grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; border: 1.5px solid var(--champ); font-size: 14px; transition: background .3s, color .3s, border-color .3s; }
.faite b { border-color: var(--action); color: var(--action); }
.etapes [aria-current] { color: var(--encre); font-weight: 600; }
.etapes [aria-current] b { background: var(--action); border-color: var(--action); color: var(--sur-action); }
.haut { display: grid; gap: 8px; padding-block: 28px 24px; outline: none; }
.onglets { display: flex; gap: 4px 28px; overflow-x: auto; border-bottom: 1px solid var(--trait); }
.onglets button { flex: none; min-height: 48px; padding: 0 2px; border: 0; background: none; color: var(--gris); cursor: pointer; box-shadow: inset 0 0 0 var(--action); transition: box-shadow .25s var(--sortie), color .15s; }
.onglets button:hover { color: var(--encre); }
.onglets button:focus-visible { outline-offset: -3px; }
.onglets [aria-current] { color: var(--encre); font-weight: 600; box-shadow: inset 0 -3px 0 var(--action); }
.contenu { display: grid; gap: 28px; justify-items: stretch; padding-block: 28px clamp(48px, 7vw, 88px); }
.contenu > .btn { justify-self: start; }
.intro { max-width: 68ch; font-size: 18px; }
.defile { overflow-x: auto; border: 1px solid var(--trait); border-radius: 14px; background: var(--surface); }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { padding: 10px 14px; text-align: left; white-space: nowrap; border-bottom: 1px solid var(--trait); }
tbody tr:last-child td { border-bottom: 0; }
th span { display: block; font-weight: 400; color: var(--gris); }
td { font-family: var(--mono); }
.journal { font-size: 16px; }
.journal td { font-family: inherit; }
.journal td:first-child { white-space: normal; min-width: 220px; }
.statut { font-weight: 600; }
.applied { color: var(--ok); }
.refused { color: var(--gris); }
.note-demo { padding: 14px 18px; border-radius: 10px; background: var(--brume); }
.passer { justify-self: start; margin-top: -16px; }
.exports { margin: 0; padding: 0; list-style: none; border-top: 1px solid var(--trait); }
.exports li { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 12px 32px; align-items: center; padding-block: 22px; border-bottom: 1px solid var(--trait); }
.exports h2 { font-size: 24px; line-height: 1.2; margin-bottom: 4px; }
.vue-enter-active { transition: opacity .28s, transform .28s var(--sortie); }
.vue-leave-active { transition: opacity .1s; }
.vue-enter-from { opacity: 0; transform: translateY(12px); }
.vue-leave-to { opacity: 0; }
@media (max-width: 600px) {
  .exports li { grid-template-columns: minmax(0, 1fr); }
  .etapes ol { gap: 0 12px; }
  .etapes button { min-width: 44px; }
  /* Seule l'étape en cours garde son nom visible ; les autres restent lues par les lecteurs d'écran. */
  .etapes button:not([aria-current]) span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .onglets { justify-content: space-between; gap: 4px 10px; font-size: 15px; }
  .journal td:first-child { min-width: 170px; }
}
</style>
