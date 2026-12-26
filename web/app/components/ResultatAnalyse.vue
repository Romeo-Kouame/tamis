<script setup lang="ts">
/* Le résultat d'une analyse, le même pour la démo et pour les vraies données. L'adresse garde l'onglet et les filtres. */
import { Download, Presentation } from '@lucide/vue'

export interface FichierProduit { id: string, titre: string, quoi: string, format: string, octets?: number, href?: string, nom?: string }
const { resultat: res, cube, fichiers, prete = true, enCours = '', questions = '', ia = true } = defineProps<{
  resultat: Resultat, cube: Cube, fichiers: FichierProduit[], prete?: boolean, enCours?: string
  /* L'adresse qui répond aux questions. Absente d'un résultat partagé. */
  questions?: string, ia?: boolean
}>()
const souci = defineModel<string>('souci', { default: '' })
const emit = defineEmits<{ telecharger: [FichierProduit] }>()

const TOUS = { decisions: 'Décisions', tableau: 'Tableau de bord', simulation: 'Et si ?', qualite: 'Qualité', exports: 'Exports' } as const
type Onglet = keyof typeof TOUS
const simulable = !!cube.dimensions.length && !!additives(cube).length
const ONGLETS = Object.fromEntries(Object.entries(TOUS).filter(([id]) => id === 'exports' ? fichiers.length : id !== 'simulation' || simulable)) as Partial<typeof TOUS>
const STATUTS = { applied: 'Appliquée', refused: 'Refusée', not_answered: 'Non appliquée' }

const route = useRoute(), router = useRouter()
/* L'adresse d'un résultat partagé porte sa clé après « # » : elle y reste. */
const partage = route.path.startsWith('/partage')
const avec = (query: Record<string, unknown>, partie?: Onglet) => ({ query: { ...route.query, ...query } as typeof route.query, hash: partie && !partage ? `#${ANCRES[partie]}` : route.hash })
const vers = (vue: Onglet, query: Record<string, unknown> = {}) => router.push(avec({ ...query, vue }, vue))
const q = computed(() => prete ? route.query : {})
const onglet = computed<Onglet>(() => typeof q.value.vue === 'string' && q.value.vue in ONGLETS ? q.value.vue as Onglet : (partage ? undefined : partieDe(prete ? route.hash : '')) ?? 'decisions')
const mesure = computed({
  get: () => typeof q.value.m === 'string' ? q.value.m : cube.measures[0]?.id ?? 'rows',
  set: m => void router.replace(avec({ m })),
})
const forme = computed({
  get: () => q.value.f as string | undefined ?? 'barres',
  set: f => void router.replace(avec({ f: f === 'barres' ? undefined : f })),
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
    void router.replace(avec(requete(s)))
  },
})
const lien = computed<[string, string] | null>({
  get: () => typeof q.value.l === 'string' && q.value.l.includes('.') ? q.value.l.split('.').slice(0, 2) as [string, string] : null,
  set: l => void router.replace(avec({ l: l?.join('.') })),
})
const scenario = computed({
  get: () => typeof q.value.si === 'string' ? q.value.si : undefined,
  set: si => void router.replace(avec({ si })),
})
const depart = ref<{ dimension: string, valeur: string } | null>(null)
async function essayer(d: Decision) {
  depart.value = { dimension: d.filter.dimension!, valeur: d.filter.value! }
  await vers('simulation', { si: undefined })
  await montrer()
}
const requete = (s: Choix) => ({
  ...Object.fromEntries(cube.dimensions.map(d => [d.id, s.valeurs[d.id]?.join('.') || undefined])),
  p: s.periode?.join('.'),
})

const zone = useTemplateRef('zone'), contenu = useTemplateRef('contenu'), barre = useTemplateRef('barre')
const pastille = usePastille(barre, '[aria-current]', () => onglet.value)
async function aller(vue: Onglet) {
  await vers(vue)
  await montrer()
}
async function prouver(d: Decision) {
  const dim = cube.dimensions.find(x => x.id === d.filter.dimension)
  const i = dim ? dim.values.findIndex(v => v.label === d.filter.value) : -1
  const bornes = d.filter.period?.map(p => cube.periods.indexOf(p)) as [number, number] | undefined
  const entiere = !bornes || bornes.includes(-1) || (bornes[0] === 0 && bornes[1] === cube.periods.length - 1)
  const paire = lienProuve(res, d)
  await vers('tableau', { m: d.filter.measure, l: paire?.join('.'), ...requete({ valeurs: dim && i >= 0 ? { [dim.id]: [i] } : {}, periode: entiere ? null : bornes }) })
  await montrer(!!paire)
}
async function voir(r: { mesure: string, choix: Choix }) {
  await vers('tableau', { m: r.mesure, ...requete(r.choix) })
  await montrer()
}
async function montrer(paire = false) {
  await nextTick()
  // Le changement d'onglet dure un court instant : la preuve n'existe qu'ensuite.
  setTimeout(() => {
    contenu.value?.focus({ preventScroll: true })
    const cible = (paire && document.getElementById('grains')) || zone.value
    // La partie se pose juste sous le menu et la frise, avec ses onglets et ses filtres en vue.
    if (cible) scrollTo({ top: cible.getBoundingClientRect().top + scrollY - (document.querySelector('.frise') ?? document.querySelector('header'))!.getBoundingClientRect().bottom - 16, behavior: calme() ? 'auto' : 'smooth' })
  }, 160)
}
/* Une adresse qui porte l'ancre d'une partie y mène dès l'ouverture. */
onMounted(() => {
  if (!partage && partieDe(route.hash)) void montrer()
})
defineExpose({ aller: (vue: string) => vue in ONGLETS ? aller(vue as Onglet) : undefined })
/* La présentation vit dans l'adresse : le bouton « retour » du téléphone la ferme. */
const diapo = computed({
  get: () => Math.max(0, Math.floor(Number(q.value.diapo)) || 0),
  set: n => void router.replace(avec({ diapo: n })),
})
let appelant: HTMLElement | null = null
let ouverteIci = false
function presenter() {
  appelant = document.activeElement as HTMLElement | null
  // Le plein écran n'est permis qu'au moment du clic.
  void document.documentElement.requestFullscreen?.().catch(() => {})
  ouverteIci = true
  void router.push(avec({ diapo: 1 }))
}
async function finPresentation() {
  if (!diapo.value) return
  if (ouverteIci) router.back()
  else await router.replace(avec({ diapo: undefined }))
  ouverteIci = false
  setTimeout(() => appelant?.focus({ preventScroll: true }), 60)
}
const refus = computed(() => res.corrections.journal.filter(j => j.status === 'refused').length)
const attente = computed(() => res.corrections.journal.filter(j => j.status === 'not_answered').length)
const tri = computed(() => [...res.corrections.journal].sort((a, b) => a.status.localeCompare(b.status)))
</script>

<template>
  <div class="resultat">
    <div class="ouverture" :class="{ seule: !questions }">
      <ResumeDonnees :cube="cube" :resultat="res" @presenter="presenter" />
      <QuestionResultat v-if="questions" :adresse="questions" :cube="cube" :ia="ia" @voir="voir" />
    </div>
    <div :id="ANCRES[onglet]" ref="zone" class="zone">
    <div class="tete">
    <nav ref="barre" class="onglets" aria-label="Parties du résultat">
      <i class="pastille" :class="{ vue: pastille }" :style="pastille" aria-hidden="true" />
      <button v-for="(nom, id) in ONGLETS" :key="id" type="button" :aria-current="onglet === id ? 'true' : undefined" @click="aller(id)">{{ id === 'tableau' ? 'Tableau' : nom }}<span v-if="id === 'tableau'" class="long">&nbsp;de bord</span></button>
    </nav>
    <button class="btn citron presenter" type="button" @click="presenter"><Presentation :size="22" :stroke-width="2" aria-hidden="true" />Présenter</button>
    </div>
    <LazyModePresentation v-if="diapo" v-model="diapo" :resultat="res" :cube="cube" :scenario="scenario" @fermer="finPresentation" />
    <p v-if="attente && onglet !== 'qualite'" class="avis attente bas">
      {{ attente > 1 ? `${attente} corrections attendaient votre accord et n'ont pas été appliquées.` : 'Une correction attendait votre accord et n\'a pas été appliquée.' }}
      <button class="lien" type="button" @click="aller('qualite')">Voir lesquelles</button>
    </p>

    <div ref="contenu" tabindex="-1" class="contenu">
      <Transition name="vue" mode="out-in">
        <section v-if="onglet === 'decisions'" key="decisions"><ListeDecisions :resultat="res" :cube="cube" @prouver="prouver" @simuler="essayer" /></section>
        <section v-else-if="onglet === 'tableau'" key="tableau"><TableauDeBord v-model:mesure="mesure" v-model:forme="forme" v-model:selection="selection" v-model:lien="lien" :cube="cube" :resultat="res" /></section>
        <section v-else-if="onglet === 'simulation'" key="simulation"><SimulateurEtSi v-model:scenario="scenario" :cube="cube" :depart="depart" /></section>
        <section v-else-if="onglet === 'qualite'" key="qualite" class="pile">
          <ScoreQualite :qualite="res.quality.after" :avant="res.quality.before" />
          <template v-if="res.cleaning">
            <CarteNettoyage :impact="res.cleaning" :colonnes="res.columns" />
            <FluxNettoyage :flux="res.cleaning.flow" />
          </template>
          <p v-if="refus" class="etroit">{{ refus > 1 ? `${refus} corrections ont été refusées` : 'Une correction a été refusée' }}. Une case laissée vide vaut mieux qu'une valeur inventée, qui fausserait les totaux.</p>
          <div v-if="tri.length" class="defile" tabindex="0" role="region" aria-label="Journal des corrections">
            <table>
              <thead><tr><th scope="col">Correction</th><th scope="col">Décision</th><th scope="col">Changements</th></tr></thead>
              <tbody>
                <tr v-for="j in tri" :key="j.id"><td><MotAide :mot="j.id.split('-')[0]!">{{ j.title }}</MotAide><span class="raison petit muet">{{ j.reason }}</span></td><td><strong :class="j.status">{{ STATUTS[j.status] }}</strong></td><td class="num">{{ nombre(j.count) }}</td></tr>
              </tbody>
            </table>
          </div>
          <p v-else class="avis">Aucune correction n'était nécessaire.</p>
        </section>
        <section v-else key="exports" class="pile">
          <AvisErreur v-model="souci" />
          <ul class="exports">
            <li v-for="f in fichiers" :key="f.id">
              <div><h2>{{ f.titre }}</h2><p class="muet">{{ f.quoi }}</p></div>
              <p class="num muet">{{ f.format }}{{ f.octets ? `, ${poids(f.octets)}` : '' }}</p>
              <a v-if="f.href" class="btn" :href="f.href" :download="f.nom"><Download :size="20" :stroke-width="1.75" aria-hidden="true" />Télécharger<span class="cache"> : {{ f.titre }}</span></a>
              <button v-else class="btn" type="button" :disabled="!!enCours" @click="emit('telecharger', f)"><Download :size="20" :stroke-width="1.75" aria-hidden="true" />{{ enCours === f.id ? 'Téléchargement…' : 'Télécharger' }}<span class="cache"> : {{ f.titre }}</span></button>
            </li>
          </ul>
        </section>
      </Transition>
    </div>
    </div>
  </div>
</template>

<style scoped>
.ouverture { display: grid; gap: 36px clamp(32px, 4vw, 72px); padding-top: 28px; }
@media (min-width: 1100px) { .ouverture:not(.seule) { grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr); align-items: start; } }
.zone { margin-top: clamp(32px, 4vw, 56px); }
.tete { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px; }
.onglets { position: relative; display: flex; gap: 4px; width: fit-content; max-width: 100%; padding: 5px; overflow-x: auto; border-radius: 16px; background: var(--brume); scrollbar-width: none; }
.onglets button { position: relative; flex: none; min-height: 46px; padding: 0 20px; border: 0; border-radius: 12px; background: none; color: var(--gris); font-size: 17px; font-weight: 600; cursor: pointer; transition: color .2s; }
.pastille { position: absolute; inset: 5px auto 5px 0; border-radius: 12px; background: var(--action); opacity: 0; transition: transform .5s var(--sortie), width .5s var(--sortie), opacity .2s; }
.pastille.vue { opacity: 1; }
.onglets button:hover { color: var(--encre); }
.onglets button:focus-visible { outline-offset: -3px; }
.onglets .vue ~ [aria-current] { color: var(--sur-action); }
.bas { display: flex; flex-wrap: wrap; align-items: center; gap: 0 20px; margin-top: 20px; }
.bas .lien { color: inherit; }
.contenu { outline: none; min-height: 60svh; padding-block: 28px clamp(56px, 8vw, 104px); }
.pile { display: grid; gap: 32px; }
.etroit { max-width: 68ch; }
.defile { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 12px 16px 12px 0; text-align: left; border-bottom: 1px solid var(--trait); }
th { color: var(--gris); font-weight: 400; }
td:first-child { min-width: 200px; }
td { vertical-align: top; }
th:last-child, td:last-child { padding-right: 0; text-align: right; }
.raison { display: block; max-width: 68ch; }
.applied { color: var(--ok); }
.not_answered { color: var(--att); }
.refused { color: var(--gris); }
.exports { margin: 0; padding: 0; list-style: none; }
.exports li { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 12px 32px; align-items: center; padding-block: 24px; border-bottom: 1px solid var(--trait); }
.exports h2 { font-size: 24px; margin-bottom: 6px; }
.vue-enter-active { transition: opacity .28s, transform .28s var(--sortie); }
.vue-leave-active { transition: opacity .1s; }
.vue-enter-from { opacity: 0; transform: translateY(12px); }
.vue-leave-to { opacity: 0; }
@media (max-width: 600px) {
  .onglets { width: auto; justify-content: space-between; }
  .onglets { gap: 0; padding: 4px; }
  .onglets button { padding: 0 7px; font-size: 14px; }
  .long { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .exports li { grid-template-columns: minmax(0, 1fr); }
  th, td { padding-right: 10px; }
  td:first-child { min-width: 150px; }
}
</style>
