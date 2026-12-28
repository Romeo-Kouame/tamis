<script setup lang="ts">
/* Le résultat d'une analyse, le même pour la démo et pour les vraies données. L'adresse garde l'onglet et les filtres. */
import { AlignLeft, Check, Download, Presentation, RotateCcw, Rows3 } from '@lucide/vue'
import { isNavigationFailure, NavigationFailureType } from 'vue-router'

export interface FichierProduit { id: string, titre: string, quoi: string, format: string, octets?: number, href?: string, nom?: string }
const { resultat: res, cube, fichiers, prete = true, chercher = undefined, questions = '', ia = true, analyse = '', lignes = undefined, refaire = undefined } = defineProps<{
  resultat: Resultat, cube: Cube, fichiers: FichierProduit[], prete?: boolean
  /** Prépare un fichier et rend son adresse. Inutile quand le fichier a déjà la sienne. */
  chercher?: (f: FichierProduit, dire: (texte: string) => void) => Promise<string>
  /* L'adresse qui répond aux questions. Absente d'un résultat partagé. */
  questions?: string, ia?: boolean
  /* Son numéro, sur les pages privées : ses décisions peuvent être suivies. */
  analyse?: string
  /* Trouve les lignes derrière un chiffre. Absent d'un résultat partagé. */
  lignes?: (q: QuestionLignes) => Promise<PageLignes>
  /* Ouvre de quoi changer ses réponses. Sur les pages privées seulement. */
  refaire?: () => void
}>()

/* --- La preuve partout --- */
const preuves = useTemplateRef('preuves')
fournirLignes(lignes && cube.rows ? d => void preuves.value?.ouvrir(d) : null)
const { niveau, detaille } = useDetail()
const NIVEAUX = [{ id: 'simple' as const, nom: 'Simple', icone: AlignLeft }, { id: 'detaille' as const, nom: 'Détaillé', icone: Rows3 }]

/* --- Téléchargements : chacun sa barre, du clic jusqu'au fichier enregistré --- */
const souci = ref(''), avances = reactive<Record<string, Avancement>>({})
const enCours = (f: FichierProduit) => !!avances[f.id] && avances[f.id]!.etat !== 'fait'
const part = (a: Avancement) => a.etat === 'fait' ? 1 : a.total ? a.recu / a.total : 0
async function telecharger(f: FichierProduit) {
  if (enCours(f)) return
  const a = avances[f.id] = reactive<Avancement>({ etat: 'prepare', recu: 0, total: 0 })
  try {
    const adresse = f.href ?? await chercher!(f, t => a.texte = t)
    await telechargerFichier(adresse, f.nom ?? f.id, f.octets ?? 0, (recu, total) => Object.assign(a, { etat: 'arrive', recu, total }))
    a.etat = 'fait'
    setTimeout(() => {
      if (avances[f.id] === a) Reflect.deleteProperty(avances, f.id)
    }, 6000)
  }
  catch (e) {
    Reflect.deleteProperty(avances, f.id)
    souci.value = `${f.titre} : ${e instanceof ErreurApi ? texteErreur(e) : (e as Error).message}`
  }
}

const TOUS = { decisions: 'Décisions', tableau: 'Tableau de bord', comprendre: 'Comprendre', simulation: 'Et si ?', qualite: 'Qualité', exports: 'Exports' } as const
type Onglet = keyof typeof TOUS
const simulable = !!cube.dimensions.length && !!additives(cube).length
const ONGLETS = Object.fromEntries(Object.entries(TOUS).filter(([id]) => id === 'exports' ? fichiers.length : id !== 'simulation' || simulable)) as Partial<typeof TOUS>
const STATUTS = { applied: 'Appliquée', refused: 'Refusée', not_answered: 'Non appliquée' }

const route = useRoute(), router = useRouter()
/* L'adresse d'un résultat partagé porte sa clé après « # » : elle y reste. */
const partage = route.path.startsWith('/partage')
/* Une adresse met un instant à changer. Un second réglage fait entre-temps part donc de celle qui arrive, sinon il effacerait le premier. */
let enRoute: Pick<typeof route, 'query' | 'hash'> | null = null
onBeforeUnmount(router.afterEach((_vers, _de, echec) => {
  if (!isNavigationFailure(echec, NavigationFailureType.cancelled)) enRoute = null
}))
const avec = (query: Record<string, unknown>, partie?: Onglet) => {
  const { query: deja, hash } = enRoute ?? router.currentRoute.value
  return enRoute = { query: { ...deja, ...query } as typeof route.query, hash: partie && !partage ? `#${ANCRES[partie]}` : hash }
}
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
const CLES = ['c', 'par', 'entre', 'g', 'gt'] as const
const etat = computed<EtatComprendre>(() => ({ m: mesure.value, ...Object.fromEntries(CLES.map(k => [k, typeof q.value[k] === 'string' ? q.value[k] : undefined])) }))
const changerEtat = (e: Partial<EtatComprendre>) => void router.replace(avec(e))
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
/* Au doigt, on tourne les parties comme des pages. */
const rangs = Object.keys(ONGLETS) as Onglet[], sens = ref(0), aide = ref(false)
watch(onglet, (v, avant) => sens.value = Math.sign(rangs.indexOf(v) - rangs.indexOf(avant)), { flush: 'sync' })
useBalayage(() => contenu.value, (s) => {
  const suivant = rangs[rangs.indexOf(onglet.value) + s]
  if (!suivant) return
  aide.value = false
  void aller(suivant)
})
onMounted(() => aide.value = matchMedia('(pointer: coarse)').matches)
const refus = computed(() => res.corrections.journal.filter(j => j.status === 'refused').length)
const attente = computed(() => res.corrections.journal.filter(j => j.status === 'not_answered').length)
const tri = computed(() => [...res.corrections.journal].sort((a, b) => a.status.localeCompare(b.status)))
</script>

<template>
  <div class="resultat">
    <SuivisDuFichier v-if="analyse" :analyse="analyse" />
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
    <div class="outils">
      <ChoixForme v-model="niveau" class="niveau" :options="NIVEAUX" nom="Niveau de lecture" />
      <ImageResume :resultat="res" />
      <button class="btn citron presenter" type="button" @click="presenter"><Presentation :size="22" :stroke-width="2" aria-hidden="true" />Présenter</button>
    </div>
    </div>
    <LignesPreuve v-if="lignes && cube.rows" ref="preuves" :cube="cube" :lire="lignes" />
    <LazyModePresentation v-if="diapo" v-model="diapo" :resultat="res" :cube="cube" :scenario="scenario" @fermer="finPresentation" />
    <p v-if="attente && onglet !== 'qualite'" class="avis attente bas">
      {{ attente > 1 ? `${attente} corrections attendaient votre accord et n'ont pas été appliquées.` : 'Une correction attendait votre accord et n\'a pas été appliquée.' }}
      <button class="lien" type="button" @click="niveau = 'detaille'; aller('qualite')">Voir lesquelles</button>
    </p>

    <p v-if="aide" class="petit muet geste">Glissez vers la gauche ou la droite pour changer de partie.</p>
    <div ref="contenu" tabindex="-1" class="contenu" :style="{ '--sens': sens }">
      <Transition name="vue" mode="out-in">
        <section v-if="onglet === 'decisions'" key="decisions"><ListeDecisions :resultat="res" :cube="cube" :analyse="analyse" @prouver="prouver" @simuler="essayer" /></section>
        <section v-else-if="onglet === 'tableau'" key="tableau"><ObjectifsFichier v-if="questions" :cube="cube" :garder="!!analyse" /><TableauDeBord v-model:mesure="mesure" v-model:forme="forme" v-model:selection="selection" v-model:lien="lien" :cube="cube" :resultat="res" /></section>
        <section v-else-if="onglet === 'comprendre'" key="comprendre"><ComprendreDonnees :cube="cube" :etat="etat" :selection="selection" :fichier="res.source.name" :lignes="res.rows" @changer="changerEtat" @vider="selection = { valeurs: {}, periode: null }" /></section>
        <section v-else-if="onglet === 'simulation'" key="simulation"><SimulateurEtSi v-model:scenario="scenario" :cube="cube" :depart="depart" /></section>
        <section v-else-if="onglet === 'qualite'" key="qualite" class="pile">
          <ScoreQualite :qualite="res.quality.after" :avant="res.quality.before" />
          <template v-if="res.cleaning && detaille">
            <CarteNettoyage :impact="res.cleaning" :colonnes="res.columns" />
            <FluxNettoyage :flux="res.cleaning.flow" :journal="res.corrections.journal" />
          </template>
          <p v-if="refus" class="etroit">{{ refus > 1 ? `${refus} corrections ont été refusées` : 'Une correction a été refusée' }}. Une case laissée vide vaut mieux qu'une valeur inventée, qui fausserait les totaux.</p>
          <div v-if="refaire" class="revoir"><p><strong>Vous avez changé d'avis&nbsp;?</strong> Revenez sur une correction ou ajoutez une colonne calculée, sans renvoyer votre fichier.</p><button class="btn" type="button" @click="refaire()"><RotateCcw :size="19" :stroke-width="2" aria-hidden="true" />Changer mes réponses</button></div>
          <SuiteDetaillee v-if="tri.length" :quoi="`Le détail des ${tri.length} corrections, une par une, est rangé.`" />
          <CadreTableau v-if="tri.length && detaille" nom="Journal des corrections" hauteur="640px" class="journal">
            <table>
              <thead><tr><th scope="col">Correction</th><th scope="col">Pourquoi</th><th scope="col">Décision</th><th scope="col" class="num">Changements</th></tr></thead>
              <tbody>
                <tr v-for="j in tri" :key="j.id"><td><MotAide :mot="j.id.split('-')[0]!">{{ j.title }}</MotAide></td><td class="raison">{{ j.reason }}</td><td><strong :class="j.status">{{ STATUTS[j.status] }}</strong></td><td class="num">{{ nombre(j.count) }}</td></tr>
              </tbody>
            </table>
          </CadreTableau>
          <p v-if="!tri.length" class="avis">Aucune correction n'était nécessaire.</p>
        </section>
        <section v-else key="exports" class="pile">
          <AvisErreur v-model="souci" />
          <ul class="exports">
            <li v-for="f in fichiers" :key="f.id">
              <div><h2>{{ f.titre }}</h2><p class="muet">{{ f.quoi }}</p></div>
              <p class="num muet">{{ f.format }}{{ f.octets ? `, ${poids(f.octets)}` : '' }}</p>
              <a v-if="f.href" class="btn" :href="f.href" :download="f.nom" @click.prevent="telecharger(f)"><Download :size="20" :stroke-width="1.75" aria-hidden="true" />Télécharger<span class="cache"> : {{ f.titre }}</span></a>
              <button v-else class="btn" type="button" :disabled="enCours(f)" @click="telecharger(f)"><Download :size="20" :stroke-width="1.75" aria-hidden="true" />Télécharger<span class="cache"> : {{ f.titre }}</span></button>
              <Transition name="avance">
                <div v-if="avances[f.id]" class="avance" :class="avances[f.id]!.etat">
                  <div class="barre" role="progressbar" :aria-label="`Téléchargement : ${f.titre}`" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="avances[f.id]!.total || avances[f.id]!.etat === 'fait' ? Math.round(part(avances[f.id]!) * 100) : undefined"><i :class="{ court: avances[f.id]!.etat !== 'fait' && !avances[f.id]!.total }" :style="avances[f.id]!.total || avances[f.id]!.etat === 'fait' ? { transform: `scaleX(${part(avances[f.id]!)})` } : undefined" /></div>
                  <p>
                    <strong aria-live="polite"><Check v-if="avances[f.id]!.etat === 'fait'" :size="18" :stroke-width="2.5" aria-hidden="true" />{{ avances[f.id]!.etat === 'fait' ? 'Enregistré dans vos téléchargements' : avances[f.id]!.etat === 'arrive' ? 'Téléchargement…' : avances[f.id]!.texte ?? 'Préparation du fichier…' }}</strong>
                    <span v-if="avances[f.id]!.etat === 'arrive'" class="num">{{ avances[f.id]!.total ? `${Math.round(part(avances[f.id]!) * 100)}\u00a0%, ${poids(avances[f.id]!.recu)} sur ${poids(avances[f.id]!.total)}` : poids(avances[f.id]!.recu) }}</span>
                  </p>
                </div>
              </Transition>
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
.tete { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 16px; }
.outils { display: flex; align-items: center; gap: 12px; }
.onglets { position: relative; display: flex; gap: 4px; width: fit-content; max-width: 100%; padding: 5px; overflow-x: auto; border-radius: 16px; background: var(--brume); scrollbar-width: none; }
.onglets button { position: relative; flex: none; min-height: 46px; padding: 0 clamp(12px, 1.25vw, 20px); border: 0; border-radius: 12px; background: none; color: var(--gris); font-size: 17px; font-weight: 600; cursor: pointer; transition: color .2s; }
.pastille { position: absolute; inset: 0 auto auto 0; border-radius: 12px; background: var(--action); opacity: 0; transition: transform .5s var(--sortie), width .5s var(--sortie), opacity .2s; }
.pastille.vue { opacity: 1; }
.onglets button:hover { color: var(--encre); }
.onglets button:focus-visible { outline-offset: -3px; }
.onglets .vue ~ [aria-current] { color: var(--sur-action); }
.bas { display: flex; flex-wrap: wrap; align-items: center; gap: 0 20px; margin-top: 20px; }
.bas .lien { color: inherit; }
.contenu { outline: none; min-height: 60svh; padding-block: 28px clamp(56px, 8vw, 104px); }
.pile { display: grid; gap: 32px; }
.etroit { max-width: 68ch; }
/* Changer d'avis se propose là où l'on voit ce qui a été corrigé. */
.revoir { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 28px; padding: 18px 22px; border-radius: 16px; background: var(--brume); }
.revoir p { flex: 1 1 340px; text-align: left; }
.journal td { min-width: 150px; white-space: normal; }
.journal td:first-child { min-width: 260px; }
.journal .raison { min-width: 340px; max-width: 68ch; color: var(--gris); }
.applied { color: var(--ok); }
.not_answered { color: var(--att); }
.refused { color: var(--gris); }
.exports { margin: 0; padding: 0; list-style: none; }
.exports li { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 12px 32px; align-items: center; padding-block: 24px; border-bottom: 1px solid var(--trait); }
.avance { grid-column: 1 / -1; display: grid; gap: 8px; }
.avance p { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 20px; }
.avance strong { display: inline-flex; align-items: center; gap: 7px; }
.avance .barre { height: 10px; border-radius: 5px; background: var(--trait); overflow: hidden; }
.avance i { display: block; height: 100%; border-radius: 5px; background: var(--action); transform-origin: left; transition: transform .3s var(--sortie), background .3s; }
/* Tant que la taille est inconnue, la barre va et vient au lieu d'inventer un chiffre. */
.avance .court { width: 32%; animation: aller 1.1s ease-in-out infinite alternate; }
@keyframes aller { to { transform: translateX(212%); } }
.avance.fait i { background: var(--ok); }
.avance.fait strong { color: var(--ok); }
.avance-leave-active { transition: opacity .3s; }
.avance-leave-to { opacity: 0; }
.exports h2 { font-size: 24px; margin-bottom: 6px; }
.vue-enter-active { transition: opacity .28s, transform .28s var(--sortie); }
.vue-leave-active { transition: opacity .1s; }
.vue-enter-from { opacity: 0; transform: translateX(calc(var(--sens) * 28px)); }
.geste { margin-top: 12px; text-align: left; }
.vue-leave-to { opacity: 0; }
@media (max-width: 600px) {
  /* Six parties sur deux rangées : toutes se voient, sans rien faire défiler. */
  .onglets { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); width: 100%; gap: 2px; padding: 4px; }
  .onglets button { padding: 0 4px; font-size: 15px; }
  .long { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .outils { width: 100%; }
  .outils > * { flex: 1 1 0; width: auto; }
  .exports li { grid-template-columns: minmax(0, 1fr); }
  .journal td:first-child { min-width: 170px; }
  .journal .raison { min-width: 260px; }
}
</style>
