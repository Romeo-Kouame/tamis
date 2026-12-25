<script setup lang="ts">
useSeoMeta({
  title: 'Essai en direct',
  description: 'Votre navigateur crée un fichier fictif de 200 200 lignes et l\'envoie au vrai serveur de Tamis, qui recherche les doublons.',
})

interface Resultat { lignes: number, doublons: number, envoi_s: number, traitement_s: number }
type Etat = 'attente' | 'cours' | 'fait' | 'echec'

const { public: { filesUrl } } = useRuntimeConfig()
const nombre = (n: number) => n.toLocaleString('fr-FR').replace(/\u202f/g, '\u00a0')
const secondes = (n: number) => n < .1 ? 'moins de 0,1 s' : `${n.toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s`

const NOMS = [
  ['Réveiller le serveur', 'Il s\'endort après quelques minutes sans visite, pour ne rien coûter.'],
  ['Ouvrir une session', 'Un cookie temporaire, effacé après 15 minutes.'],
  ['Créer le fichier', 'Votre navigateur fabrique 200 200 ventes fictives.'],
  ['Envoyer le fichier', 'Il part directement vers le serveur d\'analyse.'],
  ['Chercher les doublons', 'Le serveur lit chaque ligne et compare.'],
] as const
/* Part de chaque étape dans la progression du tamis. */
const PARTS = [0, .1, .14, .2, .8, 1]

const etats = ref<Etat[]>(NOMS.map(() => 'attente'))
const durees = ref<(number | undefined)[]>([])
const envoye = ref(0)
const enCours = ref(false)
const erreur = ref('')
const resultat = ref<Resultat>()
const titre = useTemplateRef('titre')
let arret: AbortController | undefined

const progres = computed(() => {
  const i = etats.value.findIndex(e => e !== 'fait')
  if (i < 0) return 1
  return PARTS[i]! + (i === 3 ? envoye.value * (PARTS[4]! - PARTS[3]!) : 0)
})

async function etape<T>(i: number, action: () => Promise<T>): Promise<T> {
  etats.value[i] = 'cours'
  const t0 = performance.now()
  const r = await action()
  durees.value[i] = (performance.now() - t0) / 1000
  etats.value[i] = 'fait'
  return r
}

/* XMLHttpRequest plutôt que fetch : lui seul donne la progression réelle d'un envoi. */
function envoyer(fichier: Blob, jeton: string, signal: AbortSignal) {
  const xhr = new XMLHttpRequest()
  const reponse = new Promise<Resultat>((ok, non) => {
    xhr.onload = () => {
      if (xhr.status === 200) return ok(JSON.parse(xhr.responseText))
      non(new Error(xhr.status === 429
        ? 'Un autre essai est en cours. Réessayez dans une minute.'
        : 'Le serveur a refusé le fichier. Relancez l\'essai.'))
    }
    xhr.onerror = () => non(new Error('L\'envoi a été interrompu. Vérifiez votre connexion, puis relancez.'))
    xhr.ontimeout = () => non(new Error('Le serveur a mis trop de temps à répondre. Relancez l\'essai.'))
    xhr.onabort = () => non(new Error('Essai arrêté.'))
  })
  const parti = new Promise<void>((ok) => {
    xhr.upload.onprogress = (e) => {
      envoye.value = e.loaded / e.total
    }
    xhr.upload.onload = () => ok()
  })
  signal.addEventListener('abort', () => xhr.abort())
  xhr.open('POST', `${filesUrl}/essai`)
  xhr.timeout = 480_000
  xhr.setRequestHeader('Authorization', `Bearer ${jeton}`)
  xhr.setRequestHeader('Content-Type', 'text/csv')
  xhr.send(fichier)
  return { parti, reponse }
}

async function lancer() {
  if (enCours.value) return
  enCours.value = true
  erreur.value = ''
  resultat.value = undefined
  envoye.value = 0
  durees.value = []
  etats.value = NOMS.map(() => 'attente')
  arret = new AbortController()
  const { signal } = arret
  try {
    await etape(0, () => $fetch('/api/service', { signal }))
    await etape(1, () => $fetch('/api/essai/session', { method: 'POST', signal }))
    const fichier = await etape(2, async () => {
      await new Promise(r => setTimeout(r, 50)) // laisse l'écran se mettre à jour avant le calcul
      return creerFichierEssai()
    })
    const { jeton } = await $fetch('/api/essai/jeton', { method: 'POST', signal })
    signal.throwIfAborted()
    const { parti, reponse } = envoyer(fichier, jeton, signal)
    await etape(3, () => Promise.race([parti, reponse]))
    resultat.value = await etape(4, () => reponse)
    await nextTick()
    titre.value?.focus()
  }
  catch (e) {
    const i = etats.value.findIndex(x => x !== 'fait')
    if (i >= 0) etats.value[i] = 'echec'
    const api = e as { data?: { message?: string }, message?: string }
    erreur.value = signal.aborted
      ? 'Essai arrêté.'
      : api.data?.message ?? (e instanceof Error && !('request' in e) ? e.message : 'Le site ne répond pas. Vérifiez votre connexion, puis relancez.')
  }
  finally {
    enCours.value = false
  }
}
onBeforeUnmount(() => arret?.abort())
</script>

<template>
  <div class="w essai">
    <header class="une">
      <div class="mots">
        <h1>Essai en direct</h1>
        <p class="muet">
          Votre navigateur crée un <mark>fichier fictif</mark>, l'envoie au <mark>vrai serveur</mark>, puis affiche ce qu'il a trouvé.
          Aucun fichier personnel n'est demandé.
        </p>
      </div>
      <div class="dessin"><SculptureGrains forme="chrono" /></div>
    </header>

    <div class="panneau">
      <TamisAnime class="toile" mode="progres" :progres="progres" aria-hidden="true" />
      <div class="commande">
        <button v-if="!enCours" class="btn blanc" type="button" @click="lancer">
          {{ resultat || erreur ? 'Relancer l\'essai (9,4 Mo)' : 'Lancer l\'essai (9,4 Mo)' }}
        </button>
        <button v-else class="btn contour" type="button" @click="arret?.abort()">Arrêter l'essai</button>
        <p>{{ enCours ? 'Vous pouvez arrêter à tout moment.' : 'L\'envoi utilise votre connexion internet : préférez le Wi-Fi.' }}</p>
      </div>
    </div>

    <p v-if="erreur" class="erreur" role="alert"><strong>× Essai interrompu.</strong> {{ erreur }}</p>

    <Transition name="resultat">
      <section v-if="resultat" class="resultat">
        <h2 ref="titre" tabindex="-1">{{ nombre(resultat.doublons) }} doublons trouvés dans {{ nombre(resultat.lignes) }} lignes</h2>
        <p v-if="resultat.doublons === DOUBLONS && resultat.lignes === LIGNES + DOUBLONS">
          C'est exact : le fichier en cachait {{ nombre(DOUBLONS) }}. L'analyse a pris {{ secondes(resultat.traitement_s) }}, et le fichier est déjà supprimé.
        </p>
        <p v-else>Le fichier en cachait {{ nombre(DOUBLONS) }} dans {{ nombre(LIGNES + DOUBLONS) }} lignes : ce résultat est faux.</p>
      </section>
    </Transition>

    <ol class="etapes">
      <li v-for="(n, i) in NOMS" :key="n[0]" :class="etats[i]">
        <span class="signe" aria-hidden="true">{{ { attente: '', cours: '', fait: '✓', echec: '×' }[etats[i]!] }}</span>
        <div>
          <strong>{{ n[0] }}</strong>
          <p class="muet">{{ n[1] }}</p>
          <span v-if="i === 3" class="jauge" role="progressbar" aria-label="Envoi du fichier" :aria-valuenow="Math.round(envoye * 100)" aria-valuemin="0" aria-valuemax="100"><i :style="{ transform: `scaleX(${envoye})` }" /></span>
        </div>
        <span class="num mesure">
          <template v-if="etats[i] === 'fait'">{{ secondes(durees[i] ?? 0) }}</template>
          <template v-else-if="etats[i] === 'cours'">{{ i === 3 ? `${Math.round(envoye * 100)} %` : 'En cours' }}</template>
          <template v-else-if="etats[i] === 'echec'">Échec</template>
          <span v-else class="lecteur">En attente</span>
        </span>
      </li>
    </ol>
  </div>
</template>

<style scoped>
.essai { padding-block: clamp(32px, 5vw, 56px) 72px; display: grid; gap: 24px; }
header, .mots { display: grid; gap: 14px; }
header p { max-width: 62ch; font-size: 18px; }
@media (min-width: 1000px) { .essai { padding-top: 0; } header { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: center; padding-block: 24px 42px; margin-bottom: 24px; } }
.panneau { border: 1px solid light-dark(transparent, #272d55); background: radial-gradient(70% 120% at 50% 40%, var(--lueur), transparent 75%), var(--indigo); color: #fff; border-radius: 18px; overflow: clip; }
.toile { display: block; width: 100%; height: clamp(230px, 34vw, 340px); }
.commande { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 20px; padding: 20px 24px; background: #14173a; color: #dfe2ff; }
.blanc { --plein: #aab1ff; background: #fff; border-color: #fff; color: #14173a; }
.blanc:hover { background: #dfe2ff; }
.contour { box-shadow: none; background: none; border-color: #aab1ff; color: #fff; }
.contour:hover { background: #ffffff1f; }
.commande :focus-visible { outline-color: #fff; }
.erreur { padding: 14px 18px; border-radius: 10px; background: var(--err-f); color: var(--err); }

.resultat { display: grid; gap: 10px; padding: clamp(20px, 3vw, 36px); border-radius: 18px; background: var(--citron); color: var(--sur-citron); }
.resultat h2 { outline: none; }
.resultat p { max-width: 62ch; font-size: 18px; }
.resultat-enter-active { transition: transform .55s var(--sortie), opacity .3s; }
.resultat-enter-from { transform: translateY(20px); opacity: 0; }

.etapes li { display: grid; grid-template-columns: 28px minmax(0, 1fr) auto; gap: 14px; padding-block: 16px; border-bottom: 1px solid var(--trait); }
.signe { display: grid; place-items: center; width: 26px; height: 26px; border: 2px solid var(--champ); border-radius: 50%; font-size: 15px; font-weight: 700; line-height: 1; transition: background .25s, border-color .25s; }
.cours .signe { border-color: var(--trait); border-top-color: var(--action); animation: tourne .8s linear infinite; }
.fait .signe { background: var(--ok-f); border-color: var(--ok); color: var(--ok); }
.echec .signe { background: var(--err-f); border-color: var(--err); color: var(--err); }
@keyframes tourne { to { transform: rotate(1turn); } }
.mesure { font-weight: 600; }
.jauge { display: block; height: 6px; margin-top: 10px; border-radius: 9px; background: var(--trait); overflow: hidden; }
.jauge i { display: block; height: 100%; background: var(--action); transform-origin: left; transition: transform .2s linear; }
.lecteur { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
</style>
