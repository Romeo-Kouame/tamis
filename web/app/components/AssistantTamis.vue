<script setup lang="ts">
/* L'assistant : questions fréquentes sans IA, questions libres par l'API. La conversation reste dans cette page. */
import { ArrowUp, MessageCircleQuestion, X } from '@lucide/vue'

interface Source { title: string, place: string, url: string, text: string }
interface Tour { question: string, reponse: string, page?: string, sources?: Source[], etat: 'attente' | 'ia' | 'ecrite' | 'passages' | 'inconnue' | 'panne' }
const { appeler, patienter } = useApi(), route = useRoute()
const boite = useTemplateRef('boite'), bouton = useTemplateRef('bouton'), champ = useTemplateRef('champ'), fil = useTemplateRef('fil'), corps = useTemplateRef('corps')
const id = useId()
const ouvert = ref(false), dort = ref(false), texte = ref(''), tours = ref<Tour[]>([])
const occupe = computed(() => tours.value.at(-1)?.etat === 'attente')
const restantes = computed(() => FREQUENTES.filter(f => !tours.value.some(t => t.question === f.question)))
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
  tours.value.push({ question: f.question, reponse: f.reponse, page: f.page, etat: 'ecrite' })
  void montrer()
}
async function envoyer() {
  const question = texte.value.trim()
  if (question.length < 2 || occupe.value) return
  const previous = tours.value.filter(t => t.reponse && t.etat !== 'panne').slice(-3).map(t => ({ question: t.question, answer: t.reponse }))
  tours.value.push({ question, reponse: '', etat: 'attente' })
  texte.value = ''
  void montrer()
  const tour = tours.value.at(-1)!
  try {
    const r = await patienter(
      () => appeler<{ status: 'answered' | 'unknown' | 'passages', answer: string | null, page: string | null, sources: Source[] }>('questions', { method: 'POST', body: { question, previous } }),
      oui => dort.value = oui,
    )
    if (r.status === 'answered' && r.answer) Object.assign(tour, { reponse: r.answer, page: r.page ?? undefined, sources: r.sources, etat: 'ia' })
    else Object.assign(tour, { sources: r.sources, etat: r.status === 'passages' ? 'passages' : 'inconnue' })
  }
  catch (e) {
    Object.assign(tour, {
      etat: 'panne',
      reponse: e instanceof ErreurApi && e.status === 429 ? 'Vous avez posé beaucoup de questions. Réessayez dans une heure.' : texteErreur(e),
    })
  }
  void montrer()
}
</script>

<template>
  <div class="assistant">
    <button ref="bouton" class="bulle" :class="{ ouvert }" type="button" :aria-expanded="ouvert" :aria-controls="id" @click="ouvrir">
      <component :is="ouvert ? X : MessageCircleQuestion" :size="24" :stroke-width="1.75" aria-hidden="true" />
      <span>{{ ouvert ? 'Fermer' : 'Une question ?' }}</span>
    </button>
    <dialog :id="id" ref="boite" :aria-labelledby="`${id}-titre`" @close="fermee" @keydown.esc.stop="fermer">
      <div class="tete">
        <h2 :id="`${id}-titre`">Une question sur Tamis ?</h2>
        <button type="button" class="croix" aria-label="Fermer l'assistant" @click="fermer"><X :size="24" :stroke-width="1.75" aria-hidden="true" /></button>
      </div>
      <div ref="corps" class="corps">
        <p class="muet petit">Une IA répond aux questions libres et peut se tromper. Votre question est envoyée à Groq : n'écrivez rien de personnel.</p>
        <div role="log" aria-label="Conversation"><ol ref="fil">
          <li v-for="(t, i) in tours" :key="i">
            <p class="question"><span class="cache">Vous : </span>{{ t.question }}</p>
            <div class="reponse">
              <p v-if="t.etat === 'attente'" class="attente"><i /><i /><i /><span>{{ dort ? 'Le serveur se réveille…' : 'Tamis cherche…' }}</span></p>
              <p v-else-if="t.etat === 'inconnue'">Je n'ai pas la réponse à cette question. Je connais seulement Tamis : son fonctionnement, ses limites et vos données. Pour le reste, écrivez à <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a>.</p>
              <p v-else-if="t.etat === 'panne'">{{ t.reponse || 'L\'assistant ne peut pas répondre pour le moment.' }} Les questions proposées marchent toujours, et vous pouvez écrire à <a :href="`mailto:${CONTACT}`">{{ CONTACT }}</a>.</p>
              <p v-else-if="t.etat === 'passages'">L'IA ne répond pas pour le moment. Voici ce que la documentation dit de plus proche :</p>
              <p v-else><TexteTamis :texte="t.reponse ?? ''" /></p>
              <div v-if="t.sources?.length" class="sources">
                <p v-if="t.etat === 'ia'" class="muet petit">Réponse rédigée par une IA à partir de {{ t.sources.length > 1 ? 'ces passages' : 'ce passage' }} :</p>
                <details v-for="s in t.sources" :key="s.url + s.text" :open="t.etat === 'passages' && s === t.sources[0]">
                  <summary><strong>{{ s.title }}</strong><span>{{ s.place }}</span></summary>
                  <p class="extrait">{{ s.text }}</p>
                  <NuxtLink :to="s.url" :target="s.url.startsWith('/') ? undefined : '_blank'">Ouvrir la source</NuxtLink>
                </details>
              </div>
              <NuxtLink v-if="t.page && t.page !== route.path" class="lien" :to="t.page">{{ PAGES_AIDE[t.page] }}</NuxtLink>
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
        <button type="submit" :disabled="occupe || texte.trim().length < 2" aria-label="Envoyer la question"><ArrowUp :size="22" :stroke-width="2" aria-hidden="true" /></button>
      </form>
    </dialog>
  </div>
</template>

<style scoped>
.bulle { position: fixed; right: max(16px, env(safe-area-inset-right)); bottom: calc(var(--libre, 0px) + max(16px, env(safe-area-inset-bottom))); z-index: 8; display: inline-flex; align-items: center; gap: 10px; min-height: 52px; padding: 0 20px 0 16px; border: 1px solid var(--champ); border-radius: 14px 14px 4px; background: var(--surface); color: var(--encre); font-weight: 600; cursor: pointer; transition: background .15s, transform .15s; }
.bulle:hover { background: var(--brume); }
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
.sources { display: grid; gap: 6px; width: 100%; }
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
ul button { min-height: 44px; padding: 8px 14px; border: 1px solid var(--champ); border-radius: 10px; background: none; text-align: left; cursor: pointer; transition: background .15s; }
ul button:hover:enabled { background: var(--brume); }
ul button:disabled { color: var(--gris); border-color: var(--trait); cursor: default; }
form { display: flex; gap: 8px; padding: 12px; border-top: 1px solid var(--trait); }
input { flex: 1; min-height: 48px; padding: 10px 14px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; }
input::placeholder { color: var(--gris); }
form button { display: grid; place-items: center; flex: none; width: 48px; height: 48px; border: 0; border-radius: 10px; background: var(--action); color: var(--sur-action); cursor: pointer; }
form button:disabled { background: var(--brume); color: var(--gris); cursor: default; }
@keyframes monte { from { opacity: 0; transform: translateY(10px); } }
@keyframes passe { 0% { opacity: 0; transform: translateY(-9px); } 40%, 60% { opacity: 1; transform: none; } 100% { opacity: 0; transform: translateY(9px); } }
@media (max-width: 720px) {
  .bulle { width: 52px; padding: 0; justify-content: center; }
  .bulle span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  dialog { inset: 0; width: 100%; height: 100dvh; border: 0; border-radius: 0; clip-path: inset(88% 0 0 80% round 14px); }
  dialog[open] { clip-path: inset(0); }
  form { padding-bottom: max(12px, env(safe-area-inset-bottom)); }
  @starting-style { dialog[open] { clip-path: inset(88% 0 0 80% round 14px); } }
}
@media print { .assistant { display: none; } }
</style>
<style>
/* Une barre reste en bas de l'écran (action, étapes de l'accueil) : le bouton passe au-dessus d'elle. */
html:has(.fin, .barre-action) { --libre: 84px; }
@media (min-width: 1000px) and (min-height: 620px) { html:has(.fil) { --libre: 84px; } }
</style>
