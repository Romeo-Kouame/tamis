<script setup lang="ts">
/* L'assistant : questions fréquentes sans IA, questions libres par l'API. La conversation reste dans cette page. */
import { ArrowUp, CircleCheck, ThumbsDown, ThumbsUp, X } from '@lucide/vue'

interface Source { id: string, title: string, place: string, url: string, text: string }
/** Un passage trouvé par la recherche. Il garde son numéro : ceux que l'IA n'utilise pas tombent, les autres deviennent des sources. */
interface Lu { n: number, titre: string, source?: Source }
interface Tour { question: string, reponse: string, page?: string, lus: Lu[], etat: 'attente' | 'redige' | 'ia' | 'ecrite' | 'passages' | 'inconnue' | 'panne', suites?: string[], vote?: boolean, transmise?: 'envoi' | 'oui', souci?: string }
type Etape = { type: 'found', titles: string[] } | { type: 'kept', numbers: number[], sources: Source[] } | { type: 'text', text: string }
  | { type: 'done', status: 'answered' | 'unknown' | 'passages', answer: string | null, page: string | null, sources: Source[], next: string[] }
const { suivre, appeler, patienter } = useApi(), route = useRoute(), ouverts = useOuverts()
const boite = useTemplateRef('boite'), bouton = useTemplateRef('bouton'), champ = useTemplateRef('champ'), fil = useTemplateRef('fil'), corps = useTemplateRef('corps'), micro = useTemplateRef('micro')
const id = useId()
const ouvert = ref(false), dort = ref(false), texte = ref(''), tours = ref<Tour[]>([])
const occupe = computed(() => ['attente', 'redige'].includes(tours.value.at(-1)?.etat ?? ''))
/* Les questions de suite remplacent les questions fréquentes : elles sont plus proches de ce qu'on vient de lire. */
const restantes = computed(() => tours.value.at(-1)?.suites?.length ? [] : FREQUENTES.filter(f => !tours.value.some(t => t.question === f.question)))
const petit = () => matchMedia('(max-width: 720px)').matches

async function ouvrir() {
  if (ouvert.value) return fermer()
  // Sur téléphone, le panneau couvre la page : le clavier reste à l'intérieur.
  boite.value?.[petit() ? 'showModal' : 'show']()
  ouvert.value = true
  await nextTick()
  // Sur téléphone, le clavier ne doit pas s'ouvrir avant qu'on ait lu les questions proposées.
  if (!petit()) champ.value?.focus()
}
const fermer = () => boite.value?.close()
function fermee() {
  micro.value?.couper()
  ouvert.value = false
  bouton.value?.focus({ preventScroll: true })
}
/* Après une déconnexion, la personne suivante sur cet ordinateur ne doit rien relire. */
watch(useCompte(), (compte, avant) => {
  if (avant && !compte) tours.value = []
})
watch(() => route.path, () => ouvert.value && petit() && fermer())

async function montrer() {
  // La dernière question en haut du panneau : on lit la réponse depuis son début.
  await nextTick()
  const dernier = fil.value?.lastElementChild as HTMLElement | null | undefined
  if (dernier) corps.value?.scrollTo({ top: dernier.offsetTop - 18, behavior: calme() ? 'auto' : 'smooth' })
}
function frequente(f: typeof FREQUENTES[number]) {
  if (occupe.value) return
  const { reponse, page } = (ouverts.value && f.compte) || f
  tours.value.push({ question: f.question, reponse, page, lus: [], etat: 'ecrite' })
  void montrer()
}
const source = (s: Source, i: number, numeros?: number[]): Lu => ({ n: numeros?.[i] ?? i + 1, titre: s.title, source: s })
function avancer(tour: Tour, e: Etape) {
  if (e.type === 'found') Object.assign(tour, { reponse: '', lus: e.titles.map((titre, i) => ({ n: i + 1, titre })), etat: 'attente' })
  else if (e.type === 'kept') tour.lus = e.sources.map((s, i) => source(s, i, e.numbers))
  else if (e.type === 'text') Object.assign(tour, { reponse: tour.reponse + e.text, etat: 'redige' })
  // Le serveur a le dernier mot : un texte commencé mais refusé à la vérification disparaît.
  else if (e.status === 'answered') Object.assign(tour, { reponse: e.answer, page: e.page ?? undefined, suites: e.next, etat: 'ia' })
  else Object.assign(tour, { reponse: '', lus: e.sources.map((s, i) => source(s, i)), etat: e.status === 'passages' ? 'passages' : 'inconnue' })
  if (e.type === 'found') void montrer()
}
function envoyer() {
  const question = texte.value.trim()
  if (question.length < 2 || occupe.value) return
  micro.value?.couper()
  texte.value = ''
  void poser(question)
}
async function poser(question: string) {
  if (occupe.value) return
  const previous = tours.value.filter(t => t.reponse && t.etat !== 'panne').slice(-3).map(t => ({ question: t.question, answer: t.reponse }))
  tours.value.push({ question, reponse: '', lus: [], etat: 'attente' })
  void montrer()
  const tour = tours.value.at(-1)!
  try {
    await patienter(() => suivre<Etape>('questions', { question, previous }, e => avancer(tour, e)), oui => dort.value = oui)
    if (occupe.value) throw new Error('réponse sans fin')
  }
  catch (e) {
    Object.assign(tour, {
      etat: 'panne', lus: [],
      reponse: e instanceof ErreurApi && e.status === 429 ? 'Vous avez posé beaucoup de questions. Réessayez dans une heure.' : texteErreur(e),
    })
  }
  void montrer()
}
/* Le vote porte sur le passage qui a servi. La question ne part que si la personne la transmet elle-même. */
async function voter(t: Tour, utile: boolean) {
  const passage = t.lus[0]?.source?.id
  if (t.vote !== undefined || !passage) return
  Object.assign(t, { vote: utile, souci: '' })
  await appeler('votes', { method: 'POST', body: { useful: utile, passage } }).catch(e => Object.assign(t, { vote: undefined, souci: texteErreur(e) }))
}
async function transmettre(t: Tour) {
  if (t.transmise) return
  Object.assign(t, { transmise: 'envoi', souci: '' })
  try {
    await appeler('open-questions', { method: 'POST', body: { question: t.question, reason: t.etat === 'inconnue' ? 'unknown' : 'useless' } })
    t.transmise = 'oui'
  }
  catch (e) {
    Object.assign(t, { transmise: undefined, souci: texteErreur(e) })
  }
}
</script>

<template>
  <div class="assistant">
    <button ref="bouton" class="bulle" data-visite="aide" :class="{ ouvert }" type="button" :aria-expanded="ouvert" :aria-controls="id" :aria-label="ouvert ? 'Fermer l\'aide' : 'Aide'" title="Une question ?" @click="ouvrir">
      <X v-if="ouvert" :size="24" :stroke-width="2" aria-hidden="true" />
      <span v-else class="points" aria-hidden="true"><i /><b>?</b><i /></span>
    </button>
    <dialog :id="id" ref="boite" :aria-labelledby="`${id}-titre`" @close="fermee" @keydown.esc.stop="fermer">
      <div class="tete">
        <h2 :id="`${id}-titre`">Une question sur Tamis ?</h2>
        <button type="button" class="croix" aria-label="Fermer l'assistant" @click="fermer"><X :size="24" :stroke-width="1.75" aria-hidden="true" /></button>
      </div>
      <div ref="corps" class="corps">
        <p class="muet petit">Une IA répond aux questions libres et peut se tromper. Votre question est envoyée à Groq : n'écrivez rien de personnel.</p>
        <div role="log" aria-label="Conversation"><ol ref="fil">
          <li v-for="(t, i) in tours" :key="i" :aria-busy="t.etat === 'redige'">
            <p class="question"><span class="cache">Vous : </span>{{ t.question.replace(/ (?=[?!:;])/g, '\u00a0') }}</p>
            <div class="reponse">
              <p v-if="t.etat === 'attente'" class="attente"><i /><i /><i /><span>{{ dort ? 'Le serveur se réveille…' : t.lus.length ? `L'IA lit les ${t.lus.length} passages trouvés…` : 'Tamis cherche…' }}</span></p>
              <p v-else-if="t.etat === 'inconnue'">Je n'ai pas la réponse à cette question. Je connais seulement Tamis : son fonctionnement, ses limites et vos données. Pour le reste, écrivez à <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a>.</p>
              <p v-else-if="t.etat === 'panne'">{{ t.reponse || 'L\'assistant ne peut pas répondre pour le moment.' }} Les questions proposées marchent toujours, et vous pouvez écrire à <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a>.</p>
              <p v-else-if="t.etat === 'passages'">L'IA ne répond pas pour le moment. Voici ce que la documentation dit de plus proche :</p>
              <p v-else :class="{ passe: t.etat !== 'ecrite' }"><TexteTamis :texte="t.reponse ?? ''" /></p>
              <p v-if="['redige', 'ia'].includes(t.etat)" class="muet petit">Réponse rédigée par une IA à partir de {{ t.lus.length > 1 ? 'ces passages' : 'ce passage' }} :</p>
              <TransitionGroup tag="div" name="crible" class="sources">
                <template v-for="(l, j) in t.lus" :key="l.source ? l.n : `lu${l.n}`">
                  <details v-if="l.source" :open="t.etat === 'passages' && !j">
                    <summary><strong>{{ l.titre }}</strong><span>{{ l.source.place }}</span></summary>
                    <p class="extrait">{{ l.source.text }}</p>
                    <NuxtLink v-if="l.source.url" :to="l.source.url">Ouvrir la page</NuxtLink>
                  </details>
                  <p v-else class="lu petit" :style="{ '--i': j }">{{ l.titre }}</p>
                </template>
              </TransitionGroup>
              <NuxtLink v-if="t.page && t.page !== route.path" class="lien" :to="t.page">{{ PAGES_AIDE[t.page] }}</NuxtLink>
              <div v-if="t.etat === 'ia' && t.vote === undefined" class="retour" role="group" aria-label="Votre avis sur cette réponse">
                <button type="button" @click="voter(t, true)"><ThumbsUp :size="18" :stroke-width="1.9" aria-hidden="true" />Utile</button>
                <button type="button" @click="voter(t, false)"><ThumbsDown :size="18" :stroke-width="1.9" aria-hidden="true" />Pas utile</button>
              </div>
              <div role="status" class="suite-avis">
                <p v-if="t.transmise === 'oui'"><CircleCheck :size="19" aria-hidden="true" />Question transmise à l'auteur.</p>
                <p v-else-if="t.vote !== undefined"><CircleCheck :size="19" aria-hidden="true" />{{ t.vote ? 'Merci !' : 'Merci. Ce texte sera relu.' }}</p>
                <p v-if="t.souci">{{ t.souci }}</p>
              </div>
              <template v-if="(t.etat === 'inconnue' || t.vote === false) && t.transmise !== 'oui'">
                <button class="lien" type="button" :disabled="!!t.transmise" @click="transmettre(t)">{{ t.transmise ? 'Envoi…' : 'Transmettre ma question à l\'auteur' }}</button>
                <p class="muet petit">Seule la question part, sans votre nom ni votre adresse. Vous n'aurez pas de réponse personnelle.</p>
              </template>
              <div v-if="t.suites?.length && i === tours.length - 1" class="proches">
                <p class="muet petit">Pour continuer :</p>
                <button v-for="s in t.suites" :key="s" type="button" :disabled="occupe" @click="poser(s)">{{ s.replace(/ (?=[?!:;])/g, '\u00a0') }}</button>
              </div>
            </div>
          </li>
        </ol></div>
        <ul v-if="restantes.length" aria-label="Questions fréquentes">
          <li v-for="f in restantes" :key="f.question"><button type="button" :disabled="occupe" @click="frequente(f)">{{ f.question }}</button></li>
        </ul>
      </div>
      <form @submit.prevent="envoyer">
        <label class="cache" :for="`${id}-champ`">Votre question</label>
        <input :id="`${id}-champ`" ref="champ" v-model="texte" type="text" maxlength="300" autocomplete="off" enterkeyhint="send" placeholder="Posez votre question">
        <BoutonMicro ref="micro" v-model="texte" :disabled="occupe" @fini="champ?.focus()" />
        <button class="partir" type="submit" :disabled="occupe || texte.trim().length < 2" aria-label="Envoyer la question"><ArrowUp :size="22" :stroke-width="2" aria-hidden="true" /></button>
      </form>
    </dialog>
  </div>
</template>

<style scoped>
.bulle { position: fixed; right: max(16px, env(safe-area-inset-right)); bottom: calc(var(--libre, 0px) + max(16px, env(safe-area-inset-bottom))); z-index: 8; display: grid; place-items: center; width: 60px; height: 52px; padding: 0; border: 0; border-radius: 26px 26px 6px; background: var(--action); color: var(--sur-action); box-shadow: 0 0 0 2px var(--fond), 0 12px 26px -12px #05071acc; cursor: pointer; transition: background .15s, transform .15s; }
.bulle:hover { background: color-mix(in oklab, var(--action) 88%, var(--encre)); }
/* Une bulle de discussion : un point, la question, un point. Ils se lèvent l'un après l'autre sous la souris. */
.points { display: flex; align-items: center; gap: 4px; }
.points i { width: 5px; height: 5px; margin-top: 11px; border-radius: 50%; background: currentColor; }
.points b { font: 800 27px/1 var(--titres); }
@media (hover: hover) { .bulle:hover .points > * { animation: saute .5s var(--sortie); } .points :nth-child(2) { animation-delay: .07s !important; } .points :nth-child(3) { animation-delay: .14s !important; } }
@keyframes saute { 40% { transform: translateY(-5px); } }
.bulle:active { transform: scale(.97); }
/* Le panneau sort du bouton et y retourne. */
dialog { position: fixed; inset: auto max(16px, env(safe-area-inset-right)) calc(var(--libre, 0px) + 80px) auto; z-index: 9; width: 410px; height: min(620px, calc(100svh - 96px - var(--nav) - var(--libre, 0px))); max-width: none; max-height: none; margin: 0; padding: 0; overflow: clip; border: 1px solid var(--champ); border-radius: 18px 18px 4px; background: var(--surface); color: var(--encre); opacity: 0; clip-path: inset(88% 0 0 62% round 14px); transition: clip-path .38s var(--sortie), opacity .2s, display .38s allow-discrete, overlay .38s allow-discrete; }
:root:not(.change-theme) dialog[open] { view-transition-name: panneau; }
dialog[open] { display: grid; grid-template-rows: auto minmax(0, 1fr) auto; opacity: 1; clip-path: inset(0 0 0 0 round 18px 18px 4px); }
@starting-style { dialog[open] { opacity: 0; clip-path: inset(88% 0 0 62% round 14px); } }
dialog::backdrop { background: var(--fond); }
.tete { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 64px; padding: 8px 10px 8px 20px; background: var(--indigo); color: #fff; }
h2 { font-size: 20px; line-height: 1.2; }
.croix { display: grid; place-items: center; flex: none; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; cursor: pointer; }
.croix:hover { background: #ffffff1f; }
.croix:focus-visible { outline-color: #fff; outline-offset: -3px; }
.corps { position: relative; display: flex; flex-direction: column; gap: 18px; overflow-y: auto; overscroll-behavior: contain; padding: 18px 20px; }
p { text-align: left; }
ol { display: grid; gap: 22px; }
ol li { display: grid; gap: 12px; animation: monte .32s var(--sortie); }
.question { justify-self: end; max-width: 88%; padding: 10px 14px; border-radius: 14px 14px 4px; background: var(--brume); overflow-wrap: anywhere; }
.reponse { display: grid; justify-items: start; gap: 8px; padding-left: 14px; border-left: 2px solid var(--action); overflow-wrap: anywhere; }
.sources { position: relative; display: grid; gap: 6px; width: 100%; }
.sources:empty { display: none; }
/* Les passages trouvés se posent un par un ; ceux qui ne servent pas tombent à travers la maille. */
.lu { padding: 4px 12px 4px 26px; position: relative; color: var(--gris); }
.lu::before { content: ''; position: absolute; left: 10px; top: 11px; width: 8px; height: 8px; border-radius: 2px; background: var(--action); }
.crible-enter-active { transition: opacity .3s calc(var(--i, 0) * 45ms), transform .3s calc(var(--i, 0) * 45ms) var(--sortie); }
.crible-enter-from { opacity: 0; transform: translateY(-8px); }
.crible-leave-active { position: absolute; width: 100%; transition: opacity .35s, transform .35s ease-in; }
.crible-leave-to { opacity: 0; transform: translateY(34px); }
.crible-move { transition: transform .35s var(--sortie); }
.passe { animation: revele .5s var(--sortie); }
details { border-radius: 10px; background: var(--brume); }
summary { display: grid; gap: 2px; min-height: 44px; align-content: center; padding: 8px 34px 8px 12px; border-radius: 10px; cursor: pointer; list-style: none; position: relative; }
summary::-webkit-details-marker { display: none; }
summary::after { content: ''; position: absolute; right: 15px; top: calc(50% - 6px); width: 8px; height: 8px; border: solid currentColor; border-width: 0 2px 2px 0; transform: rotate(45deg); transition: transform .25s var(--sortie); }
details[open] summary::after { transform: translateY(4px) rotate(225deg); }
summary strong { font-weight: 600; }
summary span { color: var(--gris); font-size: 14px; }
.extrait { max-height: 220px; overflow-y: auto; margin: 0 12px; padding-top: 4px; font-size: 15px; white-space: pre-line; }
details a { display: inline-flex; align-items: center; min-height: 44px; margin: 0 12px; }
/* Pendant l'attente seulement : trois grains passent la maille. */
.attente { display: flex; align-items: center; gap: 6px; color: var(--gris); }
.attente i { width: 8px; height: 8px; border-radius: 2px; background: var(--action); animation: passe 1s infinite var(--sortie); }
.attente i:nth-child(2) { animation-delay: .14s; }
.attente i:nth-child(3) { animation-delay: .28s; }
.attente span { margin-left: 6px; }
ul { display: flex; flex-wrap: wrap; gap: 8px; margin: auto 0 0; padding: 0; list-style: none; }
/* L'avis, puis la suite : des boutons discrets, la réponse reste ce qu'on lit d'abord. */
.retour { display: flex; flex-wrap: wrap; gap: 8px; }
.retour button { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 6px 14px; border: 1px solid var(--champ); border-radius: 10px; background: none; cursor: pointer; transition: background .15s; }
.retour button:hover { background: var(--brume); }
.retour svg { color: var(--action); }
.suite-avis { display: grid; gap: 4px; }
.suite-avis:empty { display: none; }
.suite-avis p { display: flex; align-items: center; gap: 8px; }
.suite-avis svg { flex: none; color: var(--ok); }
.proches { display: grid; justify-items: start; gap: 8px; margin-top: 6px; }
.proches button, ul button { min-height: 44px; padding: 8px 14px; border: 1px solid var(--champ); border-radius: 10px; background: none; text-align: left; cursor: pointer; transition: background .15s; }
:is(.proches, ul) button:hover:enabled { background: var(--brume); }
:is(.proches, ul) button:disabled { color: var(--gris); border-color: var(--trait); cursor: default; }
form { display: flex; flex-wrap: wrap; gap: 8px; padding: 12px; border-top: 1px solid var(--trait); }
input { flex: 1; min-height: 48px; padding: 10px 14px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; }
input::placeholder { color: var(--gris); }
.partir { display: grid; place-items: center; flex: none; width: 48px; height: 48px; border: 0; border-radius: 10px; background: var(--action); color: var(--sur-action); cursor: pointer; }
.partir:disabled { background: var(--brume); color: var(--gris); cursor: default; }
@keyframes monte { from { opacity: 0; transform: translateY(10px); } }
@keyframes revele { from { clip-path: inset(0 0 100%); } to { clip-path: inset(0 0 0); } }
@keyframes passe { 0% { opacity: 0; transform: translateY(-9px); } 40%, 60% { opacity: 1; transform: none; } 100% { opacity: 0; transform: translateY(9px); } }
@media (max-width: 720px) {
  dialog { inset: 0; width: 100%; height: 100dvh; border: 0; border-radius: 0; clip-path: inset(88% 0 0 80% round 14px); }
  dialog[open] { clip-path: inset(0); }
  form { padding-bottom: max(12px, env(safe-area-inset-bottom)); }
  @starting-style { dialog[open] { clip-path: inset(88% 0 0 80% round 14px); } }
}
@media print { .assistant { display: none; } }
</style>
<style>
/* Une barre reste en bas de l'écran (action, étapes de l'accueil) : le bouton passe au-dessus d'elle. */
html:has(.barre-fixe, .barre-action) { --libre: 84px; }
@media (max-width: 999px) { html:has(.barre-lancer) { --libre: 86px; } }
@media (max-width: 600px) { html:has(.barre-lancer) { --libre: 124px; } }
@media (min-width: 1000px) and (min-height: 620px) { html:has(.fil) { --libre: 84px; } }
</style>
