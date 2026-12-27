<script setup lang="ts">
import { FilePlus2, FileSpreadsheet, FileUp, X } from '@lucide/vue'
import type { EtatEnvoi } from '~/components/BoutonProgression.vue'

definePageMeta({ layout: 'prive' })
useSeoMeta({ title: 'Nouvelle analyse', robots: 'noindex' })
const { appeler, patienter } = useApi()
const { public: { analyseUrl } } = useRuntimeConfig()

/* Combien d'analyses restent aujourd'hui. Le propriétaire n'a pas de limite. */
const compte = useCompte()
const reste = computed(() => compte.value?.daily_quota ? Math.max(0, compte.value.daily_quota - compte.value.used_today) : null)
onMounted(async () => {
  compte.value = await appeler<Compte>('me').catch(() => compte.value)
})

const fichiers = shallowRef<File[]>([]), refus = ref(''), survol = ref(false)
const seul = computed(() => fichiers.value.length === 1 ? fichiers.value[0]! : undefined), total = computed(() => fichiers.value.reduce((s, f) => s + f.size, 0))
/* Le début du fichier choisi, lu dans le navigateur, donne un contrôle et des questions : rien ne part avant l'envoi. */
const idees = ref<string[]>([]), controles = shallowRef(new Map<File, Controle>())
watch(fichiers, async (tous) => {
  idees.value = []
  controles.value = new Map()
  const lus = new Map<File, Controle>()
  for (const [i, f] of tous.entries()) {
    // Un fichier qui se lit mal ici n'est pas refusé : le serveur, lui, le lira en entier.
    const debut = await lireDebut(f).catch(() => undefined)
    if (fichiers.value !== tous) return
    if (!debut) continue
    if (!i) idees.value = proposer(observer(debut.lignes))
    lus.set(f, controler(debut))
  }
  controles.value = lus
})
const alertes = (f: File) => controles.value.get(f)?.remarques.filter(r => r.attention) ?? []
const objectif = ref(''), mode = ref<'review' | 'auto'>('review'), ia = ref(true)
const suite = computed(() => [
  ...(fichiers.value.length > 1 ? [['Tamis réunit vos fichiers', mode.value === 'review' ? 'Bout à bout, ou croisés par une colonne commune : vous choisissez.' : 'Bout à bout, ou croisés par une colonne commune : il prend la façon la plus sûre.']] : []),
  [`Tamis lit ${fichiers.value.length > 1 ? 'l\'ensemble' : 'le fichier'}`, 'Il reconnaît les colonnes et mesure la qualité des données.'],
  ...(mode.value === 'review'
    ? [['Vous vérifiez les colonnes', 'Le type et la confidentialité de chacune se corrigent ici.'], ['Vous validez les corrections', 'Rien de risqué ne change sans votre accord.']]
    : [['Tamis corrige sans risque', 'Les corrections qui demandent un avis ne sont pas appliquées. Elles sont signalées dans le résultat.']]),
  ['Vous lisez les décisions', 'Chacune montre sa preuve et son niveau de confiance. Vos fichiers restent accessibles 7 jours.'],
])
const etat = ref<EtatEnvoi>('repos'), envoye = ref(0), message = ref(''), souci = ref('')
const actif = computed(() => etat.value === 'envoi')
/* Même clé pour chaque nouvel essai de la même demande : une coupure ne crée pas deux analyses. */
const cle = ref('')
watch([fichiers, objectif, mode, ia], () => {
  cle.value = ''
  if (etat.value === 'echec') etat.value = 'repos'
})
const saisie = useTemplateRef('saisie'), encore = useTemplateRef('encore')
/** « ajout » : à la suite des fichiers déjà choisis. Sinon, ils les remplacent. */
function choisir(nouveaux: Iterable<File> | null | undefined, ajout = false) {
  survol.value = false
  const liste = [...nouveaux ?? []]
  if (!liste.length || actif.value) return
  const r = ajouterFichiers(ajout ? fichiers.value : [], liste)
  refus.value = r.refus
  fichiers.value = r.fichiers
}
/* Vider le champ permet de choisir deux fois de suite le même fichier. */
function parcourir(e: Event, ajout = false) {
  const champ = e.target as HTMLInputElement
  choisir(champ.files, ajout)
  champ.value = ''
}
async function retirer(f: File) {
  fichiers.value = fichiers.value.filter(x => x !== f)
  refus.value = ''
  await nextTick()
  ;(encore.value ?? saisie.value)?.focus()
}
/* Un exemple arrive avec sa question. Celle que la personne a déjà écrite reste. */
function recevoir(f: File, question?: string) {
  choisir([f], !question)
  if (question) objectif.value ||= question
}
/* Copier dans un tableur, coller ici : le tableau devient le fichier. Dans un champ, le collage reste un collage. */
function coller(e: ClipboardEvent) {
  if ((e.target as Element).closest?.('input:not([type=file]), textarea, dialog')) return
  const f = e.clipboardData?.files.length ? [...e.clipboardData.files] : [fichierColle(e.clipboardData?.getData('text/plain') ?? '')].filter(x => x !== undefined)
  if (!f.length) return
  e.preventDefault()
  choisir(f, true)
}
const sources = useTemplateRef('sources'), autres = useTemplateRef('autres'), route = useRoute()
onMounted(() => {
  document.addEventListener('paste', coller)
  choisir(depose.fichiers)
  depose.fichiers = undefined
  const exemple = MODELES.find(m => m.id === route.query.exemple)
  if (exemple && !fichiers.value.length) void sources.value?.essayer(exemple.id)
})
onBeforeUnmount(() => document.removeEventListener('paste', coller))
let xhr: XMLHttpRequest | undefined
/* XMLHttpRequest plutôt que fetch : lui seul donne la progression réelle d'un envoi. */
const envoyer = (jeton: string) => new Promise<Tache>((ok, non) => {
  xhr = new XMLHttpRequest()
  xhr.upload.onprogress = (e) => {
    envoye.value = e.loaded / e.total
  }
  xhr.onload = () => {
    let corps: (Tache & { error?: { code: string, message: string, request_id?: string, fields?: { message: string }[] } }) | undefined
    try {
      corps = JSON.parse(xhr!.responseText)
    }
    catch { /* réponse d'un serveur en cours de réveil */ }
    if (xhr!.status < 300 && corps) return ok(corps)
    const e = corps?.error as { code: string, message: string, request_id?: string, fields?: { message: string }[] } | undefined
    non(new ErreurApi(e?.code ?? 'internal', e?.fields?.[0]?.message ?? e?.message ?? 'L\'envoi a échoué. Réessayez.', xhr!.status, e?.request_id))
  }
  xhr.onerror = xhr.ontimeout = () => non(new ErreurApi('offline', 'L\'envoi a échoué. Vérifiez votre connexion, puis réessayez : aucune analyse ne sera créée en double.', 0))
  const formulaire = new FormData()
  formulaire.append('objective', objectif.value.trim())
  formulaire.append('mode', mode.value)
  formulaire.append('ai', String(ia.value))
  for (const f of fichiers.value) formulaire.append('file', f)
  xhr.open('POST', `${analyseUrl}/v1/jobs`)
  xhr.timeout = 270_000
  xhr.setRequestHeader('Authorization', `Bearer ${jeton}`)
  xhr.setRequestHeader('Idempotency-Key', cle.value)
  xhr.send(formulaire)
})
async function lancer() {
  if (actif.value) return
  if (!fichiers.value.length) {
    refus.value ||= 'Choisissez d\'abord un fichier.'
    saisie.value?.focus()
    return
  }
  etat.value = 'envoi'
  envoye.value = 0
  souci.value = ''
  message.value = 'Préparation de l\'envoi'
  cle.value ||= crypto.randomUUID()
  try {
    const { token } = await patienter(() => appeler<{ token: string }>('file-tokens', { method: 'POST', body: {} }), oui => message.value = oui ? 'Démarrage du serveur' : 'Préparation de l\'envoi')
    message.value = fichiers.value.length > 1 ? 'Envoi des fichiers' : 'Envoi du fichier'
    const tache = await envoyer(token)
    await navigateTo(`/analyses/${tache.id}`, { replace: true })
  }
  catch (e) {
    if (e instanceof ErreurApi && e.status === 401 && !e.numero) return
    // Le fichier lui-même est refusé : réessayer ne servirait à rien, il faut en choisir un autre.
    if (e instanceof ErreurApi && [413, 415, 422].includes(e.status)) {
      // Avec plusieurs, le message nomme celui qui bloque : les autres restent choisis.
      if (seul.value) fichiers.value = []
      refus.value = e.message
      etat.value = 'repos'
      return
    }
    message.value = ''
    souci.value = texteErreur(e)
    etat.value = 'echec'
  }
}
onBeforeUnmount(() => {
  if (!xhr) return
  xhr.onerror = null
  if (xhr.readyState < 4) xhr.abort()
})
onBeforeRouteLeave(to => !actif.value || to.path.startsWith('/analyses/') || to.path === '/connexion' || confirm('L\'envoi est en cours. Quitter la page l\'arrête.'))
</script>

<template>
  <div class="w page">
    <div class="une">
      <h1>Que <span class="lie">voulez-vous</span> savoir ?</h1>
      <div class="dessin"><SculptureGrains :forme="fichiers.length ? 'fichier' : 'depot'" /></div>
    </div>
    <form @submit.prevent="lancer">
      <fieldset class="saisie" :disabled="actif">
        <legend class="cache">Votre analyse</legend>
        <div>
          <label class="depot" :class="{ survol, rempli: fichiers.length, faux: refus }" @dragover.prevent="survol = !actif" @dragleave="survol = false" @drop.prevent="choisir($event.dataTransfer?.files)">
            <component :is="fichiers.length ? FileSpreadsheet : FileUp" :size="40" :stroke-width="1.5" aria-hidden="true" />
            <span v-if="seul"><strong>{{ seul.name }}</strong>{{ poids(seul.size) }}. Cliquez pour en choisir un autre.</span>
            <span v-else-if="fichiers.length"><strong>{{ fichiers.length }} fichiers</strong>{{ poids(total) }} en tout. Cliquez pour en choisir d'autres à la place.</span>
            <span v-else><strong>Déposez votre fichier ici</strong>ou cliquez pour le choisir. Excel, CSV, ODS ou JSON, 10 Mo au maximum. Vous pouvez en choisir plusieurs.</span>
            <input ref="saisie" class="cache" type="file" multiple :accept="ACCEPTES" :aria-invalid="!!refus" aria-describedby="refus" @change="parcourir($event)">
          </label>
          <div id="refus"><AvisErreur v-model="refus" /></div>
          <ul v-if="fichiers.length > 1" class="plusieurs" aria-label="Fichiers choisis">
            <li v-for="f in fichiers" :key="`${f.name}${f.size}${f.lastModified}`">
              <span><strong>{{ f.name }}</strong><span class="muet petit num">{{ poids(f.size) }}{{ controles.get(f)?.entete.length ? `, ${compter(controles.get(f)!.entete.length, 'colonne')}` : '' }}</span><span v-if="alertes(f).length" class="alerte petit">À regarder : {{ lier(alertes(f).map(r => r.titre).join(', ')) }}</span></span>
              <button type="button" :aria-label="`Retirer ${f.name}`" @click="retirer(f)"><X :size="20" :stroke-width="2" aria-hidden="true" /></button>
            </li>
          </ul>
          <div v-if="fichiers.length" class="encore">
            <button v-if="fichiers.length < MAX_FICHIERS" ref="encore" class="btn" type="button" @click="autres?.click()"><FilePlus2 :size="20" :stroke-width="1.75" aria-hidden="true" />Ajouter un fichier</button>
            <p class="muet petit">Un autre mois, ou une liste à croiser comme vos produits et leurs prix : <b>Tamis</b> réunit le tout avant d'analyser.</p>
            <input ref="autres" class="cache" type="file" multiple tabindex="-1" aria-hidden="true" :accept="ACCEPTES" @change="parcourir($event, true)">
          </div>
          <AutresSources ref="sources" @fichier="recevoir" />
          <ControleFichier v-if="seul && controles.get(seul)" :controle="controles.get(seul)!" />
        </div>

        <div class="question">
          <label class="champ">Votre question<textarea v-model="objectif" rows="2" maxlength="500" :placeholder="idees[0] ?? 'Quels produits dois-je arrêter ?'" aria-describedby="aide-question" /><span id="aide-question" class="aide">Facultatif. <b>Tamis</b> place en premier les réponses liées à votre question.</span></label>
          <IdeesQuestions v-model="objectif" :idees="idees" />
        </div>

        <fieldset class="choix">
          <legend>Corrections</legend>
          <label :class="{ pris: mode === 'review' }"><input v-model="mode" type="radio" value="review"><span><strong>Je valide les corrections</strong><b>Tamis</b> s'arrête et vous montre chaque changement risqué.</span></label>
          <label :class="{ pris: mode === 'auto' }"><input v-model="mode" type="radio" value="auto"><span><strong>Automatique</strong>Seules les corrections sans risque sont appliquées, sans pause.</span></label>
        </fieldset>

        <label class="ia"><input v-model="ia" type="checkbox"><span><strong>Explications par IA</strong>Votre question et les noms de colonnes sont envoyés à Groq, un service externe. <mark>Vos lignes de données ne le sont pas.</mark></span></label>
      </fieldset>
      <AvisErreur v-model="souci" />
      <div class="barre-lancer">
        <BoutonProgression :etat="etat" :fait="envoye" :etape="message" echec="Réessayer l'envoi" @lancer="lancer" />
        <p v-if="reste !== null && etat === 'repos'" class="reste" role="status"><strong>{{ reste ? `Il vous reste ${compter(reste, 'analyse')} aujourd'hui.` : 'Vos analyses du jour sont faites.' }}</strong> Le compteur repart à minuit UTC.</p>
      </div>
    </form>
    <aside>
      <h2>Ce qui va se passer</h2>
      <TransitionGroup name="suite" tag="ol"><li v-for="s in suite" :key="s[0]"><strong>{{ s[0] }}</strong><p>{{ s[1] }}</p></li></TransitionGroup>
    </aside>
  </div>
</template>

<style scoped>
.une { display: grid; gap: 20px; }
.page { display: grid; gap: 36px; max-width: 820px; padding-block: clamp(32px, 5vw, 64px) 96px; }
.lie { white-space: nowrap; }
aside { display: none; }
/* Sur ordinateur, la suite s'explique à côté du formulaire et change avec le mode choisi. */
@media (min-width: 1000px) {
  .page { grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 36px clamp(56px, 7vw, 128px); max-width: var(--large); padding-top: 0; align-items: start; }
  .une { grid-column: 1 / -1; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: center; padding-block: 12px 16px; }
  .une .dessin { height: clamp(190px, 17vw, 300px); }
  .une h1 { font-size: clamp(32px, 3.6vw, 62px); }
  @media (max-height: 700px) { .une { padding-block: 4px 8px; } .une .dessin { height: 164px; } .saisie .depot { grid-template-columns: auto auto; justify-content: center; justify-items: start; align-items: center; gap: 18px; padding-block: 20px; text-align: left; } }
  aside { display: grid; gap: 24px; position: sticky; top: calc(var(--nav) + 32px); }
  aside h2 { font-size: clamp(24px, 2vw, 32px); }
  aside ol { position: relative; display: grid; counter-reset: rang; }
  aside li { counter-increment: rang; position: relative; padding: 0 0 26px 52px; }
  aside li::before { content: counter(rang); position: absolute; left: 0; top: -4px; display: grid; place-items: center; width: 34px; height: 34px; border-radius: 50%; background: var(--action); color: var(--sur-action); font-weight: 700; }
  aside li:not(:last-child)::after { content: ""; position: absolute; left: 16px; top: 36px; bottom: 10px; width: 2px; background: var(--trait); }
  aside li p { margin-top: 4px; text-align: left; color: var(--gris); }
  .suite-enter-active, .suite-leave-active, .suite-move { transition: opacity .3s, transform .45s var(--sortie); }
  .suite-enter-from, .suite-leave-to { opacity: 0; }
  .suite-leave-active { position: absolute; }
}
form { display: grid; gap: 32px; }
/* Le bouton reste en bas de l'écran tant que l'on remplit le formulaire : jamais à chercher. */
.barre-lancer { position: sticky; bottom: 0; z-index: 3; display: flex; align-items: center; gap: 12px 24px; padding-block: 14px; border-top: 1px solid var(--trait); background: var(--fond); }
.barre-lancer :deep(.suivi) { flex: none; min-height: 0; }
.barre-lancer :deep(:is(.envoi, .traitement, .echec)) { flex: 1; }
.barre-lancer :deep(.repos .forme) { width: 250px; height: 58px; border-radius: 14px; background: var(--citron); color: var(--sur-citron); font-size: 20px; }
.barre-lancer :deep(p:empty) { display: none; }
.reste { text-align: left; font-size: 15px; line-height: 1.4; }
@media (max-width: 600px) { .barre-lancer { display: grid; gap: 8px; } .barre-lancer :deep(.repos .forme) { width: 100%; } }
fieldset { margin: 0; padding: 0; border: 0; }
.saisie { display: grid; gap: 32px; transition: opacity .2s; }
.saisie:disabled { opacity: .6; }
.question { font-size: 17px; }
.question textarea { resize: vertical; font-size: 21px; line-height: 1.4; padding: 16px 18px; }
.depot { display: grid; justify-items: center; gap: 14px; padding: clamp(28px, 6vw, 56px) 20px; border: 2px dashed var(--champ); border-radius: 18px; background: var(--brume); text-align: center; cursor: pointer; transition: background .2s, border-color .2s, transform .3s var(--sortie); }
/* Le bouton « Nouvelle analyse » s'ouvre et devient cette zone. */
:root:not(.change-theme) .depot { view-transition-name: depot; }
.depot span { display: grid; gap: 2px; }
.choix strong, .ia strong { display: block; margin-bottom: 2px; }
.depot strong { font: 700 22px/1.25 var(--titres); overflow-wrap: anywhere; }
.depot svg { color: var(--action); transition: transform .35s var(--sortie); }
.depot:hover, .survol { border-color: var(--action); }
.survol { background: color-mix(in oklab, var(--action) 14%, var(--brume)); }
.survol svg { transform: translateY(8px); }
.rempli { border-style: solid; border-color: var(--action); background: var(--surface); }
.faux { border-color: var(--err); }
.depot:focus-within { outline: 3px solid var(--action); outline-offset: 3px; }
#refus > * { margin-top: 10px; }
/* Plusieurs fichiers : un par ligne, chacun se retire. */
.plusieurs { margin: 14px 0 0; padding: 0; list-style: none; }
.plusieurs li { display: grid; grid-template-columns: minmax(0, 1fr) 44px; align-items: center; gap: 12px; padding: 8px 4px; border-bottom: 1px solid var(--trait); text-align: left; }
.plusieurs li > span { display: grid; }
.plusieurs strong { overflow-wrap: anywhere; }
.alerte { color: var(--att); font-weight: 600; }
.plusieurs button { display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; cursor: pointer; }
.plusieurs button:hover { background: var(--brume); }
.encore { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: 10px 18px; margin-block: 16px 20px; }
.encore p { text-align: left; }
@media (max-width: 600px) { .encore { grid-template-columns: minmax(0, 1fr); } }
legend { margin-bottom: 10px; padding: 0; font-weight: 600; }
.choix { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 16px; }
.choix label, .ia { display: grid; grid-template-columns: 20px minmax(0, 1fr); gap: 14px; cursor: pointer; }
.choix label { padding: 18px; border-radius: 14px; box-shadow: inset 0 0 0 1px var(--champ); transition: box-shadow .2s, background .2s; }
.choix .pris { background: var(--brume); box-shadow: inset 0 0 0 2px var(--action); }
input:is([type="radio"], [type="checkbox"]) { width: 20px; height: 20px; margin: 2px 0 0; accent-color: var(--action); }
@media (max-width: 600px) { .choix { grid-template-columns: minmax(0, 1fr); gap: 10px; } }
</style>
