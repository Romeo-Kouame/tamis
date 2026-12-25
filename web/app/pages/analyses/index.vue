<script setup lang="ts">
import { FileUp, Trash2 } from '@lucide/vue'

definePageMeta({ layout: 'prive' })
useSeoMeta({ title: 'Vos analyses', robots: 'noindex' })
interface Page { items: Tache[], next: string | null }
const { appeler } = useApi()
/* La ligne choisie devient le titre de la page suivante. */
const ouverte = useState<{ id: string, titre: string } | null>('analyse-ouverte', () => null)
ouverte.value = null
const taches = ref<Tache[]>(), suite = ref<string | null>(null), souci = ref(''), plus = ref(false)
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
  <div class="w page">
    <div class="tete une">
      <h1>Vos analyses</h1>
      <NuxtLink v-if="taches?.length" class="btn principal" to="/analyses/nouvelle">Nouvelle analyse</NuxtLink>
    </div>

    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger">Réessayer</button></div>
    <div v-if="!taches && !souci" role="status"><span class="cache">Chargement des analyses</span><div v-for="i in 4" :key="i" class="squelette ligne" /></div>
    <div v-else-if="taches && !taches.length" class="rien">
      <FileUp :size="44" :stroke-width="1.5" aria-hidden="true" />
      <h2>Tout commence par un fichier</h2>
      <p>Donnez un CSV ou un classeur Excel et la question qui vous préoccupe. Tamis vous montre ce qu'il corrige avant de conclure.</p>
      <NuxtLink class="btn principal" to="/analyses/nouvelle">Lancer ma première analyse</NuxtLink>
    </div>
    <template v-else-if="taches">
      <TransitionGroup name="ligne" tag="ul" class="liste">
        <li v-for="t in taches" :key="t.id">
          <div class="nom">
            <h2 :style="{ viewTransitionName: ouverte?.id === t.id ? 'analyse' : undefined }">
              <NuxtLink v-if="t.status !== 'expired'" :to="`/analyses/${t.id}`" @click="ouverte = { id: t.id, titre: t.objective || t.file.name }">{{ t.objective || t.file.name }}</NuxtLink>
              <template v-else>{{ t.objective || t.file.name }}</template>
            </h2>
            <p class="muet petit">{{ t.objective ? `${t.file.name}, ` : '' }}{{ poids(t.file.bytes) }}, le {{ dateHeure(t.created_at) }}</p>
          </div>
          <EtatAnalyse :tache="t" />
          <p v-if="t.quality.after !== null || t.quality.before !== null" class="note"><strong class="num">{{ t.quality.after ?? t.quality.before }}</strong><span class="muet petit">{{ t.quality.after !== null ? 'qualité sur 100' : 'avant nettoyage' }}</span></p>
          <span v-else class="note" />
          <button class="retirer" type="button" :aria-label="`Supprimer l'analyse « ${t.objective || t.file.name} »`" @click="demander(t)"><Trash2 :size="20" :stroke-width="1.75" aria-hidden="true" /></button>
        </li>
      </TransitionGroup>
      <button v-if="suite" class="btn suite" type="button" :disabled="plus" @click="suivantes">{{ plus ? 'Chargement…' : 'Voir les analyses plus anciennes' }}</button>
    </template>
    <ConfirmerAction ref="confirmation" titre="Supprimer cette analyse ?" :texte="`« ${visee?.objective || visee?.file.name} » et tous ses fichiers seront effacés. Cette action est définitive.`" action="Supprimer" :faire="supprimer" />
  </div>
</template>

<style scoped>
.page { display: grid; gap: 32px; padding-block: clamp(32px, 5vw, 64px) 96px; }
@media (min-width: 1000px) { .page { padding-top: 0; } .tete { padding-block: clamp(48px, 5vw, 88px) clamp(56px, 5.5vw, 96px); } }
.tete { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: end; gap: 20px; }
.ligne { height: 84px; margin-top: 12px; }
.liste { position: relative; margin: 0; padding: 0; list-style: none; }
.liste li { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) 230px 110px 44px; gap: 12px 28px; align-items: center; min-height: 96px; padding-block: 18px; border-top: 1px solid var(--trait); text-align: left; }
.liste li:hover { background: linear-gradient(90deg, transparent, var(--brume) 12% 88%, transparent); }
h2 { font-size: clamp(19px, 2vw, 23px); font-weight: 700; line-height: 1.25; letter-spacing: -.01em; overflow-wrap: anywhere; }
.nom { display: grid; gap: 4px; }
.nom a { color: inherit; text-decoration: none; }
/* Toute la ligne ouvre l'analyse, sauf le bouton de suppression. */
.nom a::after { content: ""; position: absolute; inset: 0; }
.note { display: grid; text-align: right; }
.note strong { font: 800 32px/1 var(--titres); letter-spacing: -.02em; }
.retirer { position: relative; z-index: 1; display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; color: var(--gris); cursor: pointer; }
.retirer:hover { background: var(--err-f); color: var(--err); }
.suite { justify-self: center; }
.rien { display: grid; justify-items: start; gap: 18px; padding: clamp(32px, 7vw, 88px) clamp(24px, 6vw, 72px); border-radius: 18px; background: var(--indigo); color: #fff; }
.rien svg { color: var(--citron); }
.rien h2 { font-size: clamp(28px, 4vw, 48px); font-weight: 800; line-height: 1.05; }
.rien p { max-width: 52ch; font-size: 18px; color: #dfe2ff; }
.rien .btn { background: var(--citron); border-color: var(--citron); color: var(--sur-citron); }
.rien :focus-visible { outline-color: #fff; }
.ligne-move, .ligne-leave-active { transition: transform .35s var(--sortie), opacity .2s; }
.ligne-leave-active { position: absolute !important; width: 100%; }
.ligne-leave-to { opacity: 0; }
@media (max-width: 820px) {
  .liste li { grid-template-columns: minmax(0, 1fr) auto 44px; }
  .nom { grid-column: 1 / -1; }
  .note { display: flex; align-items: baseline; gap: 6px; }
  .note strong { font-size: 24px; }
}
</style>
