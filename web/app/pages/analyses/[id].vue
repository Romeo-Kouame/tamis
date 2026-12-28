<script setup lang="ts">
import type { Commentaire } from '~/components/CommentairesAnalyse.vue'
/* Une seule adresse par analyse : son contenu suit l'état donné par le serveur. */
import { Rows3, RotateCcw, Scale } from '@lucide/vue'

definePageMeta({ layout: 'prive', validate: r => /^[0-9a-f-]{36}$/.test(String(r.params.id)) })
const { appeler, patienter } = useApi()
const { public: { analyseUrl } } = useRuntimeConfig()
const route = useRoute(), id = String(route.params.id)

/* Venue de la liste, la page connaît déjà son titre : il se déplace au lieu de disparaître. */
const ouverte = useState<{ id: string, titre: string } | null>('analyse-ouverte', () => null)
const connu = ouverte.value?.id === id ? ouverte.value.titre : ''
const relie = ref(!!connu)
if (connu) setTimeout(() => relie.value = false, 900)

const tache = ref<Tache>(), souci = ref(''), occupe = ref(false), dort = ref(false)
const feuilles = ref<string[]>(), feuille = ref(''), plan = shallowRef<Plan>()
/* Douze tableaux au plus se réunissent, comme pour les fichiers. */
const TOUTES = '\n'
const apercu = shallowRef<Apercu>(), propositions = shallowRef<Propositions>()
/* Les choix d'un fichier semblable. Sans réponse, on s'en passe : ils ne font que préremplir. */
const modele = shallowRef<Modele | null>(null)
const chercherModele = () => appeler<Modele | null>(`jobs/${id}/recipe`).catch(() => null)
async function oublier() {
  await appeler(`recipes/${modele.value!.id}`, { method: 'DELETE' })
  modele.value = null
  await nextTick()
  haut.value?.focus({ preventScroll: true })
}
const resultat = shallowRef<Resultat>(), cube = shallowRef<Cube>(), commentaires = ref<Commentaire[]>([])
useSeoMeta({ title: () => tache.value ? tache.value.objective || tache.value.file.name : connu || 'Analyse', robots: 'noindex' })

let minuteur: ReturnType<typeof setTimeout> | undefined
let parti = false
const haut = useTemplateRef('haut')
const moment = (t: Tache) => `${t.status === 'queued' ? 'running' : t.status} ${t.waiting_for}`

/** Charge ce que l'état demande, puis seulement après change l'écran : jamais de page à moitié vide. */
async function montrer(t: Tache) {
  const change = !tache.value || moment(t) !== moment(tache.value)
  if (change) {
    if (t.waiting_for === 'sheet') {
      feuilles.value = (await appeler<{ sheets: string[] }>(`jobs/${id}/preview`)).sheets
      feuille.value = ''
    }
    else if (t.waiting_for === 'assembly') plan.value = (await appeler<{ assembly: Plan }>(`jobs/${id}/preview`)).assembly
    else if (t.waiting_for === 'types') [apercu.value, modele.value] = await Promise.all([appeler<Apercu>(`jobs/${id}/preview`), chercherModele()])
    else if (t.waiting_for === 'corrections') {
      const [a, p, m] = await Promise.all([appeler<Apercu>(`jobs/${id}/preview`), appeler(`jobs/${id}/corrections`), chercherModele()])
      modele.value = m
      apercu.value = a
      propositions.value = propre<Propositions>(p)
    }
    else if (t.status === 'completed') {
      const [r, c] = await Promise.all([appeler(`jobs/${id}/result`), appeler<Cube>(`jobs/${id}/dashboard`)])
      resultat.value = propre<Resultat>(r)
      cube.value = c
      fermerRefaire()
      // Sans eux, le résultat reste entier : leur absence ne le retarde pas et ne le cache pas.
      void appeler<Commentaire[]>(`jobs/${id}/comments`).then(async (l) => {
        commentaires.value = l
        await nextTick()
        if (route.hash === '#commentaires') setTimeout(() => document.getElementById('commentaires')?.scrollIntoView({ block: 'start' }), 400)
      }).catch(() => {})
    }
  }
  const suite = change && !!tache.value
  tache.value = t
  if (!suite) return
  await nextTick()
  haut.value?.focus({ preventScroll: true })
  if (haut.value && haut.value.getBoundingClientRect().top < 0) haut.value.scrollIntoView({ block: 'start' })
}
async function suivre() {
  clearTimeout(minuteur)
  try {
    await montrer(await patienter(() => appeler<Tache>(`jobs/${id}`), oui => dort.value = oui))
    souci.value = ''
  }
  catch (e) {
    souci.value = texteErreur(e)
    return
  }
  if (!parti && (tache.value!.status === 'queued' || tache.value!.status === 'running')) minuteur = setTimeout(suivre, 2000)
}
onMounted(suivre)
onBeforeUnmount(() => {
  parti = true
  clearTimeout(minuteur)
})

/* --- Réponses --- */
const refus = ref('')
async function repondre(reponse: object) {
  if (occupe.value) return
  occupe.value = true
  refus.value = ''
  try {
    await montrer(await appeler<Tache>(`jobs/${id}/decisions`, { method: 'POST', body: reponse }))
    minuteur = setTimeout(suivre, 1000)
  }
  catch (e) {
    // Réponse déjà reçue, par exemple depuis un autre onglet : l'état du serveur fait foi.
    if (e instanceof ErreurApi && e.status === 409) await suivre()
    else refus.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
const essayer = (computed: Formule[], columns: Record<string, TypeColonne> = {}) => patienter(() => appeler<FormuleEssayee[]>(`jobs/${id}/formulas`, { method: 'POST', body: { computed, columns } }), () => {})

/* --- Changer d'avis --- */
const reprise = shallowRef<{ apercu: Apercu, corrections: Correction[] }>(), ouvre = ref(false)
function fermerRefaire() {
  reprise.value = undefined
}
async function changer() {
  if (ouvre.value) return
  ouvre.value = true
  refus.value = ''
  try {
    const [a, p] = await patienter(() => Promise.all([appeler<Apercu>(`jobs/${id}/preview`), appeler(`jobs/${id}/corrections`)]), () => {})
    reprise.value = { apercu: a, corrections: propre<Propositions>(p).corrections }
    await nextTick()
    document.getElementById('titre-refaire')?.closest('section')?.scrollIntoView({ block: 'start', behavior: calme() ? 'auto' : 'smooth' })
  }
  catch (e) {
    refus.value = texteErreur(e)
  }
  finally {
    ouvre.value = false
  }
}
async function relancer(reponse: object) {
  if (occupe.value) return
  occupe.value = true
  refus.value = ''
  try {
    await montrer(await appeler<Tache>(`jobs/${id}/rerun`, { method: 'POST', body: reponse }))
    minuteur = setTimeout(suivre, 1000)
  }
  catch (e) {
    refus.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
const liste = useTemplateRef('liste'), colonnes = useTemplateRef('colonnes')
const enSuspens = () => tache.value?.status === 'awaiting_review' && !!(liste.value?.commence || colonnes.value?.commence)
const retenir = (e: BeforeUnloadEvent) => {
  if (enSuspens()) e.preventDefault()
}
onMounted(() => addEventListener('beforeunload', retenir))
onBeforeUnmount(() => removeEventListener('beforeunload', retenir))
onBeforeRouteLeave(to => to.path === '/connexion' || !enSuspens() || confirm('Vos réponses n\'ont pas été envoyées. Quitter la page les efface.'))

/* --- Fichiers et suppression --- */
const FICHIERS = [
  { id: 'pdf', titre: 'Rapport', quoi: 'Décisions, graphiques, qualité et corrections, prêts à partager.', format: 'PDF', nom: 'rapport.pdf' },
  { id: 'pptx', titre: 'Présentation', quoi: 'Une diapo par décision, avec sa preuve. Textes et graphiques se modifient dans PowerPoint.', format: 'PowerPoint', nom: 'presentation.pptx' },
  { id: 'csv', titre: 'Données propres', quoi: 'Le fichier nettoyé, à ouvrir dans Excel.', format: 'CSV', nom: 'donnees-propres.csv' },
  { id: 'parquet', titre: 'Données propres, pour un programme', quoi: 'Les mêmes lignes avec leurs types, pour Python, R ou DuckDB.', format: 'Parquet', nom: 'donnees-propres.parquet' },
  { id: 'journal', titre: 'Journal des corrections', quoi: 'Chaque correction proposée, appliquée ou refusée, avec sa raison.', format: 'JSON', nom: 'journal.json' },
]
const fichiers = computed(() => FICHIERS.map(f => ({ ...f, nom: `tamis-${tache.value!.file.name.replace(/\.[^.]+$/, '')}-${f.nom}` })))
/* Une adresse à usage court, pour ce fichier seulement. */
async function chercher(f: { id: string }, dire: (texte: string) => void) {
  const { token } = await patienter(() => appeler<{ token: string }>('file-tokens', { method: 'POST', body: { job_id: id, type: f.id } }), oui => dire(oui ? 'Démarrage du serveur…' : 'Préparation du fichier…'))
  return `${analyseUrl}/v1/jobs/${id}/files/${f.id}?token=${encodeURIComponent(token)}`
}
const lignes = (q: QuestionLignes) => patienter(() => appeler<PageLignes>(`jobs/${id}/rows`, { method: 'POST', body: q }), () => {})
const confirmation = useTemplateRef('confirmation')
const avance = computed(() => tache.value?.status === 'queued' || tache.value?.status === 'running')
async function supprimer() {
  parti = true
  clearTimeout(minuteur)
  try {
    await appeler(`jobs/${id}`, { method: 'DELETE' })
  }
  catch (e) {
    parti = false
    if (avance.value) minuteur = setTimeout(suivre, 2000)
    throw e
  }
  tache.value = { ...tache.value!, status: 'expired', waiting_for: null }
  await navigateTo('/analyses')
}
const forme = computed<Forme>(() => {
  const t = tache.value
  if (avance.value) return 'chrono'
  if (t?.waiting_for === 'corrections' || t?.waiting_for === 'assembly') return 'entonnoir'
  if (t?.status === 'failed' || t?.status === 'expired') return 'question'
  if (t?.status !== 'completed') return 'fichier'
  return ({ tableau: 'barres', comprendre: 'question', simulation: 'balance', qualite: 'bouclier', exports: 'depot' } as Record<string, Forme>)[String(route.query.vue)] ?? 'coche'
})
const titre = computed(() => {
  const t = tache.value
  if (!t) return ''
  if (t.status === 'failed') return 'L\'analyse n\'a pas abouti'
  if (t.status === 'expired') return 'Cette analyse a expiré'
  if (t.waiting_for === 'sheet') return 'Quelle feuille analyser ?'
  if (t.waiting_for === 'assembly') return 'Comment réunir vos tableaux ?'
  if (t.waiting_for === 'types') return 'Vérifiez la lecture des colonnes'
  if (t.waiting_for === 'corrections') return 'Que faut-il corriger ?'
  if (t.status === 'completed') return resultat.value?.objective || 'Ce que disent vos données'
  return t.objective || 'Analyse en cours'
})
</script>

<template>
  <div class="w page">
    <div v-if="souci" class="panne" role="alert">
      <h1>{{ tache ? 'Le suivi est interrompu' : 'Analyse impossible à ouvrir' }}</h1>
      <p>{{ souci }}</p>
      <div class="rang"><button class="btn principal" type="button" @click="suivre">Réessayer</button><NuxtLink class="btn" to="/analyses">Revenir aux analyses</NuxtLink></div>
    </div>
    <div v-else-if="!tache" class="chargement" role="status">
      <p>{{ dort ? 'Démarrage du serveur…' : 'Ouverture de l\'analyse…' }}</p>
      <h1 v-if="connu" :style="{ viewTransitionName: relie ? 'analyse' : undefined }">{{ connu }}</h1>
      <div v-else class="squelette" style="height: 54px; width: min(560px, 90%)" /><div class="squelette" style="height: 320px" />
    </div>
    <template v-else>
      <div class="une">
      <nav aria-label="Fil d'Ariane"><NuxtLink to="/analyses">Analyses</NuxtLink><span aria-hidden="true">/</span><span class="muet">{{ tache.file.name }}</span></nav>
      <div ref="haut" class="haut" tabindex="-1">
        <TitreLie :texte="titre" :style="{ viewTransitionName: relie ? 'analyse' : undefined }" />
        <div class="cote"><div class="dessin"><SculptureGrains :forme="forme" /></div><FaitsPage v-if="resultat && tache.status === 'completed'" :faits="faitsDe(resultat)" /></div>
        <p class="muet">
          {{ tache.objective && tache.status !== 'completed' && titre !== tache.objective ? `${lier(`« ${tache.objective} »`)} ` : '' }}{{ poids(tache.file.bytes) }}{{ resultat ? `, ${nombre(resultat.rows)} lignes après nettoyage` : tache.rows ? `, ${nombre(tache.rows)} lignes` : '' }}.
          {{ lier(direAssemblage(resultat?.source.assembled ?? apercu?.assembled)) }}
          <template v-if="tache.expires_at && tache.status !== 'expired'">Résultats accessibles jusqu'au {{ dateLongue(tache.expires_at) }}.</template>
        </p>
        <div v-if="resultat && tache.status === 'completed'" class="rang gestes">
          <PartagerAnalyse :id="id" :expire="tache.expires_at" :colonnes="cube?.dimensions.map(d => d.label) ?? []" />
          <NuxtLink class="btn" :to="{ path: '/comparer', query: { apres: id } }"><Scale :size="20" :stroke-width="1.75" aria-hidden="true" />Comparer</NuxtLink>
          <button v-if="!reprise" class="btn" type="button" :disabled="ouvre" @click="changer"><RotateCcw :size="20" :stroke-width="1.75" aria-hidden="true" />{{ ouvre ? 'Ouverture…' : 'Modifier' }}<span class="cache"> mes réponses et refaire l'analyse</span></button>
        </div>
      </div>
      </div>
      <AvisErreur v-model="refus" />

      <SuiviAnalyse v-if="avance" :tache="tache" @annuler="confirmation?.ouvrir()" />

      <form v-else-if="tache.waiting_for === 'sheet'" class="feuilles" @submit.prevent="repondre(feuille === TOUTES ? { kind: 'sheet', all: true } : { kind: 'sheet', sheet: feuille })">
        <fieldset>
          <legend>Ce classeur en contient {{ feuilles?.length }}. Choisissez-en une, ou réunissez-les.</legend>
          <label v-for="f in feuilles" :key="f" :class="{ pris: feuille === f }"><input v-model="feuille" type="radio" name="feuille" :value="f">{{ f }}</label>
          <label v-if="feuilles && feuilles.length <= 12" class="toutes" :class="{ pris: feuille === TOUTES }"><input v-model="feuille" type="radio" name="feuille" :value="TOUTES"><Rows3 :size="24" :stroke-width="1.75" aria-hidden="true" /><span><strong>Réunir les {{ feuilles.length }} feuilles</strong><span class="muet petit">Un mois par feuille, ou des ventes et une liste de produits.</span></span></label>
        </fieldset>
        <button class="btn principal" type="submit" :disabled="!feuille || occupe">{{ occupe ? 'Envoi…' : 'Continuer' }}</button>
      </form>

      <ReunirFichiers v-else-if="tache.waiting_for === 'assembly' && plan" :plan="plan" :occupe="occupe" @choisir="r => repondre({ kind: 'assembly', ...r })" />

      <div v-else-if="tache.waiting_for === 'types' && apercu" class="pile">
        <VerifierColonnes ref="colonnes" :apercu="apercu" :occupe="occupe" :modele="modele" :oublier="oublier" :essayer="essayer" @continuer="r => repondre({ kind: 'types', ...r })" />
        <section><h2>Les premières lignes</h2><ApercuFichier :apercu="apercu" /></section>
      </div>

      <div v-else-if="tache.waiting_for === 'corrections' && propositions" class="pile">
        <ScoreQualite :qualite="propositions.quality" />
        <ListeCorrections ref="liste" :corrections="propositions.corrections" :colonnes="apercu?.columns.map(c => c.name) ?? []" :occupe="occupe" :modele="modele" :oublier="oublier" @appliquer="(r, remember) => repondre({ kind: 'corrections', corrections: r, remember })" />
      </div>

      <RefaireAnalyse v-else-if="reprise && resultat && tache.status === 'completed'" :resultat="resultat" :apercu="reprise.apercu" :corrections="reprise.corrections" :occupe="occupe" :faites="tache.reruns ?? 0" :essayer="f => essayer(f)" @refaire="relancer" @fermer="fermerRefaire" />

      <template v-else-if="resultat && cube && tache.status === 'completed'">
        <p v-if="tache.error" class="avis attente" role="status">La dernière relance n'a pas abouti : {{ tache.error.message }} Vous voyez le résultat d'avant.</p>
        <ResultatAnalyse :resultat="resultat" :cube="cube" :fichiers="fichiers" :chercher="chercher" :questions="`jobs/${id}/questions`" :ia="tache.ai" :analyse="id" :lignes="lignes" :refaire="changer" />
        <CommentairesAnalyse v-if="commentaires.length" v-model="commentaires" :analyse="id" />
      </template>

      <div v-else-if="tache.status === 'failed'" class="panne">
        <p>{{ tache.error?.message }}</p>
        <p class="muet">Étape concernée : {{ ETAPES_TACHE[tache.step].toLowerCase() }}. Code à transmettre : <code>{{ tache.error?.code }}</code>.</p>
        <NuxtLink class="btn principal" to="/analyses/nouvelle">Nouvelle analyse</NuxtLink>
      </div>
      <div v-else class="panne">
        <p>Ses fichiers ne sont plus accessibles. Renvoyez le fichier pour refaire l'analyse.</p>
        <NuxtLink class="btn principal" to="/analyses/nouvelle">Nouvelle analyse</NuxtLink>
      </div>

      <p v-if="!avance" class="pied"><button class="lien" type="button" @click="confirmation?.ouvrir()">Supprimer cette analyse</button></p>
      <ConfirmerAction
        ref="confirmation" :titre="avance ? 'Annuler cette analyse ?' : 'Supprimer cette analyse ?'" :texte="`« ${tache.objective || tache.file.name} » et tous ses fichiers seront effacés. Cette action est définitive.`"
        :action="avance ? 'Arrêter et supprimer' : 'Supprimer'" :faire="supprimer"
      />
    </template>
  </div>
</template>

<style scoped>
.page { display: grid; gap: 28px; padding-block: 20px 72px; }
nav { display: flex; align-items: center; gap: 10px; }
.une { display: grid; gap: 12px; }
nav a { display: inline-flex; align-items: center; min-height: 44px; }
nav .muet { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.haut { display: grid; gap: 12px; outline: none; }
.haut h1 { max-width: 22ch; overflow-wrap: anywhere; }
.haut > .muet { text-align: left; }
.gestes { margin-top: 6px; }
.pile { display: grid; gap: 56px; }
.pile section { display: grid; gap: 20px; }
.pile section h2 { font-size: clamp(24px, 3vw, 32px); }
.chargement, .panne { display: grid; justify-items: start; gap: 20px; padding-block: 24px; }
.chargement .squelette { width: 100%; }
.panne p { max-width: 62ch; font-size: 18px; }
code { font-family: var(--mono); }
.feuilles { display: grid; justify-items: start; gap: 28px; }
fieldset { display: grid; gap: 10px; width: min(560px, 100%); margin: 0; padding: 0; border: 0; }
legend { margin-bottom: 14px; padding: 0; }
fieldset label { display: flex; align-items: center; gap: 14px; min-height: 60px; padding: 10px 18px; border-radius: 12px; box-shadow: inset 0 0 0 1px var(--champ); font-size: 18px; cursor: pointer; transition: box-shadow .2s, background .2s; overflow-wrap: anywhere; }
.pris { background: var(--brume); box-shadow: inset 0 0 0 2px var(--action); }
.toutes > span { display: grid; }
.toutes svg { flex: none; color: var(--action); }
fieldset input { flex: none; width: 20px; height: 20px; margin: 0; accent-color: var(--action); }
@media (min-width: 1000px) {
  .page { padding-top: 0; }
  .une { padding-block: 12px 48px; }
  .haut { grid-template-columns: minmax(0, 1fr) auto; gap: 18px 64px; align-items: center; align-content: center; }
  .cote { grid-area: 1 / 2 / span 3; display: grid; justify-items: center; gap: 12px; }
  .cote .dessin { width: min(38vw, 520px); height: clamp(230px, 19vw, 300px); }
  .haut h1 { max-width: 16ch; }
}
.pied { margin-top: 24px; padding-top: 16px; border-top: 1px solid var(--trait); }
.pied .lien { color: var(--gris); }
</style>
