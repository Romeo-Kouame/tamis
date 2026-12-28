<script setup lang="ts">
import { Plus, Table2, Trash2 } from '@lucide/vue'

definePageMeta({ layout: 'prive' })
useSeoMeta({ title: 'Vos analyses', robots: 'noindex' })
interface Page { items: Tache[], next: string | null }
const { appeler } = useApi(), revisite = 'visite' in useRoute().query
const FORMATS = { csv: 'CSV', xlsx: 'Excel', ods: 'ODS', json: 'JSON' }
/* La ligne choisie devient le titre de la page suivante. « haut » : elle a été ouverte depuis la scène, pas depuis la liste. */
const haut = ref(false)
function ouvrir(t: Tache, scene: boolean) {
  ouverte.value = { id: t.id, titre: t.objective || t.file.name }
  haut.value = scene
}
const ouverte = useState<{ id: string, titre: string } | null>('analyse-ouverte', () => null)
ouverte.value = null
const taches = shallowRef<Tache[]>(), suite = ref<string | null>(null), souci = ref(''), plus = ref(false)
let minuteur: ReturnType<typeof setTimeout> | undefined
let parti = false

const active = (t: Tache) => t.status === 'queued' || t.status === 'running'
/* Tant qu'une analyse avance, la première page est relue toutes les 5 secondes. */
function planifier() {
  clearTimeout(minuteur)
  if (!parti && taches.value?.some(active)) minuteur = setTimeout(rafraichir, 5000)
}
async function charger() {
  souci.value = ''
  try {
    const p = await appeler<Page>('jobs')
    taches.value = p.items
    suite.value = p.next
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  planifier()
}
async function rafraichir() {
  if (!document.hidden) {
    try {
      const neuves = new Map((await appeler<Page>('jobs')).items.map(t => [t.id, t]))
      taches.value = taches.value?.map(t => neuves.get(t.id) ?? t)
    }
    catch { /* la liste affichée reste valable ; nouvel essai dans 5 secondes */ }
  }
  planifier()
}
async function suivantes() {
  if (plus.value || !suite.value) return
  plus.value = true
  souci.value = ''
  try {
    const p = await appeler<Page>('jobs', { query: { cursor: suite.value } })
    const connues = new Set(taches.value?.map(t => t.id))
    taches.value = [...taches.value ?? [], ...p.items.filter(t => !connues.has(t.id))]
    suite.value = p.next
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    plus.value = false
  }
}
onMounted(charger)
onBeforeUnmount(() => {
  parti = true
  clearTimeout(minuteur)
})

/* --- La scène : les lignes de la dernière analyse terminée, ou celles de la démo en attendant --- */
interface Vue { id: string, resultat: Resultat, cube: Cube }
const garde = useState<Vue | null>('derniere-analyse', () => shallowRef(null))
const derniere = computed(() => taches.value?.find(t => t.status === 'completed'))
const vue = shallowRef<Vue>()
const lue = computed(() => vue.value && vue.value.id === derniere.value?.id ? vue.value : undefined)
const decision = computed(() => lue.value?.resultat.decisions[0])
/* Sans décision, le moteur dit pourquoi : sa première phrase sert de titre. */
const reponse = computed(() => {
  if (decision.value) return [decision.value.title, decision.value.evidence]
  const m = lue.value?.resultat.message ?? 'Aucune décision assez sûre. Le tableau de bord montre ce que contient ce fichier.', fin = m.indexOf('. ') + 1
  return fin ? [m.slice(0, fin), m.slice(fin + 1)] : [m]
})
const exemple = computed(() => vue.value?.id === 'demo')
async function preparer() {
  const t = derniere.value
  if (t && garde.value?.id === t.id) return vue.value = garde.value
  if (t) {
    try {
      const [r, cube] = await Promise.all([appeler(`jobs/${t.id}/result`), appeler<Cube>(`jobs/${t.id}/dashboard`)])
      if (derniere.value?.id === t.id) vue.value = garde.value = { id: t.id, resultat: propre<Resultat>(r), cube }
      return
    }
    catch { /* analyse expirée entre-temps, ou réseau coupé : la liste reste utilisable, la scène montre l'exemple */ }
  }
  const demo = await import('~/utils/demo')
  if (!parti && derniere.value?.id === t?.id) vue.value = { id: 'demo', resultat: demo.resultatDemo, cube: demo.cubeDemo }
}
watch(() => taches.value && (derniere.value?.id ?? 'aucune'), v => v && preparer())
const visees = computed(() => {
  const d = vue.value?.resultat.decisions[0]
  return d ? { vise: { dimension: d.filter.dimension, valeur: d.filter.value }, depart: d.filter.dimension ?? (d.filter.period ? 't' : ''), sur: d.confidence === 'high' } : {}
})
const retirees = computed(() => vue.value?.resultat.cleaning?.flow.removed.reduce((a, r) => a + r.count, 0) ?? 0)

/* --- L'arrière-plan, qui se creuse sous le pointeur ou sous un fichier --- */
const scene = useTemplateRef('scene'), toile = useTemplateRef('toile')
const taille = useTaille(() => scene.value)
let etoffe: ReturnType<typeof creerEtoffe> | undefined
onMounted(() => etoffe = creerEtoffe(toile.value!))
onBeforeUnmount(() => etoffe?.detruire())
watch(taille, t => etoffe?.dimensionner(t.l, t.h))
function peser(e: PointerEvent | DragEvent, p?: number) {
  const r = scene.value!.getBoundingClientRect()
  etoffe?.creuser(e.clientX - r.left, e.clientY - r.top, p)
}

/* --- Un fichier lâché n'importe où sur la page ouvre le formulaire, déjà rempli --- */
const survol = ref(false), refus = ref('')
const porte = (e: DragEvent) => !!e.dataTransfer?.types.includes('Files')
function survoler(e: DragEvent) {
  if (!porte(e)) return
  e.preventDefault()
  survol.value = true
  peser(e, 0.8)
}
function quitter(e: DragEvent) {
  if (e.relatedTarget && (e.currentTarget as Node).contains(e.relatedTarget as Node)) return
  survol.value = false
  etoffe?.relacher()
}
function lacher(e: DragEvent) {
  if (!porte(e)) return
  e.preventDefault()
  survol.value = false
  etoffe?.relacher()
  const r = ajouterFichiers([], [...e.dataTransfer!.files])
  refus.value = r.refus
  if (r.refus || !r.fichiers.length) return
  depose.fichiers = r.fichiers
  void navigateTo('/analyses/nouvelle')
}

const visee = ref<Tache>()
const confirmation = useTemplateRef('confirmation')
async function demander(t: Tache) {
  visee.value = t
  await nextTick()
  confirmation.value?.ouvrir()
}
async function supprimer() {
  await appeler(`jobs/${visee.value!.id}`, { method: 'DELETE' })
  taches.value = taches.value?.filter(t => t.id !== visee.value!.id)
}
</script>

<template>
  <div class="page" @dragover="survoler" @dragleave="quitter" @drop="lacher">
    <section ref="scene" class="scene" :class="{ survol }" @pointermove="$event.pointerType === 'mouse' && peser($event)" @pointerleave="etoffe?.relacher()">
      <canvas ref="toile" class="etoffe" aria-hidden="true" />
      <div class="texte">
        <template v-if="taches && !taches.length">
          <h1>Tout commence par un fichier</h1>
          <p>Donnez un CSV ou un classeur Excel. Tamis le nettoie avec vous, puis en tire une décision et sa preuve. Pas de fichier ? Essayez avec des ventes fictives.</p>
          <div class="rang">
            <NuxtLink class="btn citron lancer depot" to="/analyses/nouvelle" data-visite="lancer"><Plus :size="24" :stroke-width="2.5" aria-hidden="true" />Lancer ma première analyse</NuxtLink>
            <NuxtLink class="btn exemple" to="/analyses/nouvelle?exemple=ventes" data-visite="exemple"><Table2 :size="20" :stroke-width="1.75" aria-hidden="true" />Essayer avec un exemple</NuxtLink>
          </div>
        </template>
        <template v-else>
          <h1>Vos analyses</h1>
          <NuxtLink v-if="taches" class="btn citron lancer depot" to="/analyses/nouvelle" data-visite="lancer"><Plus :size="24" :stroke-width="2.5" aria-hidden="true" />Nouvelle analyse</NuxtLink>
          <Transition name="reponse">
            <div v-if="lue && derniere" class="reponse">
              <TitreLie balise="h2" :texte="derniere.objective || derniere.file.name" :style="{ viewTransitionName: haut && ouverte?.id === derniere.id ? 'analyse' : undefined }" />
              <p class="titre">{{ reponse[0] }}</p>
              <p>{{ reponse[1] }}</p>
              <NiveauConfiance v-if="decision" :niveau="decision.confidence" />
            </div>
            <p v-else-if="exemple && taches">Aucune analyse terminée pour l'instant. En attendant, la scène montre l'exemple de la démo ; vos propres lignes prendront sa place dès qu'un résultat sera prêt.</p>
          </Transition>
          <div v-if="taches?.some(t => t.status === 'completed')" class="rang">
            <NuxtLink v-if="lue && derniere" class="btn" :to="`/analyses/${derniere.id}`" @click="ouvrir(derniere, true)">Lire cette analyse</NuxtLink>
            <NuxtLink v-if="taches.filter(t => t.status === 'completed').length > 1" class="btn" to="/comparer">Comparer deux analyses</NuxtLink>
            <NuxtLink class="btn" to="/suivi">Décisions suivies</NuxtLink>
          </div>
        </template>
        <div v-if="souci && !taches" class="refus" role="alert"><p>{{ souci }}</p><button class="lien" type="button" @click="charger">Réessayer</button></div>
        <AvisErreur v-model="refus" />
        <p v-if="taches" class="glisser">{{ survol ? 'Lâchez votre fichier : le formulaire s\'ouvre avec lui.' : 'Vous pouvez aussi glisser un fichier sur cette page.' }}</p>
      </div>
      <div class="illustration">
        <SceneAnalyse v-if="vue" :key="vue.id" v-bind="visees" :cube="vue.cube" :retirees="retirees" :exemple="exemple" />
      </div>
    </section>

    <!-- Première venue, ou visite redemandée depuis Mon compte. -->
    <LazyVisiteGuidee v-if="taches && (revisite || !taches.length)" />
    <div v-if="!taches && !souci" class="w suivies" role="status"><span class="cache">Chargement des analyses</span><div v-for="i in 3" :key="i" class="squelette ligne" /></div>
    <LazyTroisTemps v-else-if="taches && !taches.length" />
    <div v-else-if="taches" class="w suivies">
      <TransitionGroup name="ligne" tag="ul" class="liste">
        <li v-for="(t, i) in taches" :key="t.id" :class="{ attend: t.status === 'awaiting_review' }" :style="{ '--n': Math.min(i, 8) }">
          <span class="feuille" aria-hidden="true">{{ FORMATS[t.file.format] }}</span>
          <div class="nom">
            <h2 :style="{ viewTransitionName: !haut && ouverte?.id === t.id ? 'analyse' : undefined }">
              <NuxtLink v-if="t.status !== 'expired'" :to="`/analyses/${t.id}`" @click="ouvrir(t, false)"><TitreLie balise="span" :texte="t.objective || t.file.name" /></NuxtLink>
              <template v-else>{{ t.objective || t.file.name }}</template>
            </h2>
            <p class="muet petit">{{ t.objective ? `${t.file.name}, ` : '' }}{{ t.rows ? compter(t.rows, 'ligne') : poids(t.file.bytes) }}, le {{ dateHeure(t.created_at) }}</p>
          </div>
          <div class="avance"><EtatAnalyse :tache="t" /><BandeAnalyse :tache="t" /></div>
          <p v-if="t.quality.after !== null || t.quality.before !== null" class="note"><strong class="num">{{ t.quality.after ?? t.quality.before }}</strong><span class="muet petit">{{ t.quality.after === null ? 'avant nettoyage' : t.quality.after === t.quality.before ? 'qualité sur 100' : `qualité, ${t.quality.before} avant` }}</span></p>
          <span v-else class="note" />
          <button class="retirer" type="button" :aria-label="`Supprimer l'analyse « ${t.objective || t.file.name} »`" @click="demander(t)"><Trash2 :size="20" :stroke-width="1.75" aria-hidden="true" /></button>
        </li>
      </TransitionGroup>
      <AvisErreur v-model="souci" />
      <button v-if="suite" class="btn suite" type="button" :disabled="plus" @click="suivantes">{{ plus ? 'Chargement…' : 'Voir les analyses plus anciennes' }}</button>
    </div>
    <div v-if="taches" class="w planifications"><AnalysesPlanifiees /></div>
    <ConfirmerAction ref="confirmation" titre="Supprimer cette analyse ?" :texte="`« ${visee?.objective || visee?.file.name} » et tous ses fichiers seront effacés. Cette action est définitive.`" action="Supprimer" :faire="supprimer" />
  </div>
</template>

<style scoped>
.planifications { padding-bottom: 64px; }
/* --- La scène : un aplat de bord à bord, la toile du tamis derrière, les lignes à droite --- */
.scene {
  --encre: #fff; --gris: #d3d8ff; --action: #d3d8ff; --brume: #ffffff1f; --surface: transparent; --champ: #aab1ff;
  --bouton: #ffffff24; --sur-bouton: #fff;
  --bord: max(16px, 3vw, (100% - var(--large)) / 2);
  position: relative; display: grid; gap: 8px; padding: 40px var(--bord) 36px; overflow: clip; background: radial-gradient(46vw 66% at 70% 50%, var(--lueur), transparent 76%), var(--indigo); color: #fff;
}
:root:not(.change-theme) .scene { view-transition-name: scene; }
.scene :focus-visible { outline-color: #fff; }
.etoffe { position: absolute; inset: 0; width: 100%; height: 100%; -webkit-mask: linear-gradient(#0003, #000 60%); mask: linear-gradient(#0003, #000 60%); }
.texte, .illustration { position: relative; }
.texte { display: grid; align-content: start; justify-items: start; gap: 20px; }
.texte p { max-width: 46ch; color: #e6e8ff; }
.texte > p { font-size: clamp(17px, 1.1vw, 20px); }
.reponse { display: grid; justify-items: start; gap: 12px; }
.reponse h2 { font-size: clamp(21px, 1.7vw, 28px); font-weight: 700; line-height: 1.2; letter-spacing: -.01em; }
.reponse .titre { font-size: clamp(18px, 1.2vw, 21px); line-height: 1.4; text-align: left; color: #fff; }
.rang { margin-top: 6px; }
h1 { font-size: clamp(32px, 3.5vw, 60px); }
/* L'action de la page se voit d'abord : juste sous le titre, jamais sous la ligne de flottaison. */
.lancer { min-height: 60px; padding: 0 28px 0 22px; border-radius: 15px; font-size: 20px; font-weight: 700; }
:root:not(.change-theme) .depot { view-transition-name: depot; }
.texte .glisser { font-size: 15px; text-align: left; transition: color .2s; }
.survol .glisser { color: #fff; font-weight: 600; }
.texte .refus { padding: 12px 16px; border-radius: 10px; background: var(--err-f); color: var(--err); }
.refus :is(p, .lien) { color: inherit; }
.refus .lien { margin-top: 10px; background: color-mix(in oklab, var(--err) 14%, transparent); }
.scene:has(.refus .lien) { min-height: 0; }
.scene:has(.refus .lien) .illustration { min-height: 320px; }
.illustration { min-height: 470px; display: grid; }
.reponse-enter-active { transition: opacity .4s, transform .6s var(--sortie); }
.reponse-enter-from { opacity: 0; transform: translateY(14px); }
@media (min-width: 1000px) {
  .scene { grid-template-columns: minmax(0, 1fr) minmax(0, 1.55fr); gap: clamp(48px, 5vw, 96px); min-height: min(760px, 100svh - 130px); padding-block: 0 28px; }
  .texte { align-content: center; padding-block: 48px; }
  .etoffe { -webkit-mask: linear-gradient(90deg, #0002, #000 62%); mask: linear-gradient(90deg, #0002, #000 62%); }
  .illustration { min-height: 560px; }
}
@media (min-width: 1000px) and (max-height: 700px) { .texte { align-content: start; padding-block: 36px; gap: 16px; } }
.glisser { display: none; }
@media (hover: hover) and (pointer: fine) { .glisser { display: block; } }

/* --- La liste --- */
.suivies { padding-block: clamp(28px, 3.5vw, 56px) 96px; }
.ligne { height: 84px; margin-top: 12px; }
.liste { position: relative; margin: 0; padding: 0; list-style: none; }
.liste li { position: relative; display: grid; grid-template-columns: 58px minmax(0, 1fr) minmax(200px, 270px) 132px 44px; gap: 12px 28px; align-items: center; min-height: 112px; padding-block: 20px; border-bottom: 1px solid var(--trait); text-align: left; animation: arrive .5s var(--sortie) calc(var(--n) * 45ms) backwards; }
@keyframes arrive { from { opacity: 0; transform: translateY(18px); } }
.liste li::before { content: ""; position: absolute; inset: 0 -20px; z-index: -1; border-radius: 14px; background: var(--brume); opacity: 0; transition: opacity .2s; }
.liste li:hover::before { opacity: 1; }
.page { position: relative; z-index: 0; }
/* Une feuille au coin plié, avec son format. */
.feuille { display: grid; place-items: end center; height: 68px; padding-bottom: 9px; border-radius: 6px; background: linear-gradient(225deg, transparent 13px, var(--indigo) 13.5px); color: #fff; font-size: 14px; font-weight: 600; transition: transform .35s var(--sortie); }
.liste li:hover .feuille { transform: translateY(-4px) rotate(-3deg); }
.liste h2 { font-size: clamp(19px, 1.6vw, 25px); font-weight: 700; line-height: 1.25; letter-spacing: -.01em; overflow-wrap: anywhere; }
.nom { display: grid; gap: 4px; }
.nom p { text-align: left; }
.nom a { color: inherit; text-decoration: none; }
/* Toute la ligne ouvre l'analyse, sauf le bouton de suppression. */
.nom a::after { content: ""; position: absolute; inset: 0; }
.avance { display: grid; gap: 12px; }
.note { display: grid; gap: 4px; text-align: right; }
.note strong { font: 800 40px/1 var(--titres); letter-spacing: -.02em; }
.retirer { position: relative; z-index: 1; display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; color: var(--gris); cursor: pointer; }
.retirer:hover { background: var(--err-f); color: var(--err); }
.suite { display: flex; margin: 32px auto 0; }
.ligne-move, .ligne-leave-active { transition: transform .35s var(--sortie), opacity .2s; }
.ligne-leave-active { position: absolute !important; width: 100%; }
.ligne-leave-to { opacity: 0; }
@media (max-width: 1000px) {
  .liste li { grid-template-columns: 50px minmax(0, 1fr) auto 44px; gap: 14px 16px; }
  .liste li::before { inset-inline: -10px; }
  .feuille { height: 60px; font-size: 13px; }
  .nom { grid-column: 2 / -1; }
  .avance { grid-column: 1 / 3; }
  .note strong { font-size: 28px; }
}
</style>
