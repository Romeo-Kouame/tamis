<script setup lang="ts">
/* La première page du propriétaire : ce qui l'attend, comment va le site et où en sont ses analyses.
   Sur ses visiteurs, des totaux seulement, jamais une personne. */
import { ArrowRight, Bell, CalendarDays, CalendarPlus, CircleCheck, Clock, FileSpreadsheet, KeyRound, Link2, Mail, Megaphone, MessageCircleQuestionMark, ShieldCheck, TriangleAlert, UserPlus, Users } from '@lucide/vue'

definePageMeta({ layout: 'prive', proprietaire: true })
useSeoMeta({ title: 'Tableau de bord', robots: 'noindex' })
const { appeler } = useApi(), compte = useCompte(), enAttente = useAttente()

/* --- Les chiffres --- */
const DUREES = [7, 30, 90] as const
const duree = ref<number>(30), vue = shallowRef<VueEnsemble>(), souci = ref(''), charge = ref(false)
let demande = 0
async function charger() {
  const moi = ++demande
  souci.value = ''
  charge.value = true
  try {
    const r = await appeler<VueEnsemble>('overview', { query: { days: String(duree.value) } })
    if (moi !== demande) return
    vue.value = r
    enAttente.value = r.todo
  }
  catch (e) {
    if (moi === demande) souci.value = texteErreur(e)
  }
  finally {
    if (moi === demande) charge.value = false
  }
}
onMounted(charger)
watch(duree, charger)

type Cle = 'visits' | 'jobs' | 'keys' | 'accounts'
const CHIFFRES: { id: Cle, nom: string, quoi: [string, string], icone: Component }[] = [
  { id: 'visits', nom: 'Visites', quoi: ['visite', 'visites'], icone: Users },
  { id: 'jobs', nom: 'Fichiers analysés', quoi: ['fichier', 'fichiers'], icone: FileSpreadsheet },
  { id: 'accounts', nom: 'Comptes ouverts', quoi: ['compte', 'comptes'], icone: UserPlus },
  { id: 'keys', nom: 'Clés données', quoi: ['clé', 'clés'], icone: KeyRound },
]
const choix = ref<Cle>('visits'), choisi = computed(() => CHIFFRES.find(c => c.id === choix.value)!)
const serie = (l: JourCompte[] = []) => l.map(j => ({ jour: j.day, valeur: j[choix.value] }))
const jours = computed(() => serie(vue.value?.daily)), avant = computed(() => serie(vue.value?.previous))
/* Sous vingt, un pourcentage exagère : passer d'une clé à trois ferait « + 200 % ». */
function comparer(c: { now: number, before: number | null }) {
  if (c.before === null) return { texte: 'Pas encore de comparaison', suite: '', sens: 0 }
  const e = c.now - c.before, suite = `que les ${vue.value!.days} jours d'avant`
  if (!e) return { texte: 'Autant', suite, sens: 0 }
  const texte = c.before < 20 ? nombre(Math.abs(e)) : `${nombre(Math.round(Math.abs(e) / c.before * 100))}\u00a0%`
  return { texte: `${texte} de ${e > 0 ? 'plus' : 'moins'}`, suite, sens: Math.sign(e) }
}

/* --- Ce qui attend une réponse --- */
const attente = computed(() => {
  const t = vue.value?.todo
  if (!t) return []
  return [
    { n: t.key_requests, texte: compter(t.key_requests, 'demande de clé', 'demandes de clé'), action: 'Répondre', vers: '/cles', icone: KeyRound },
    { n: t.messages, texte: compter(t.messages, 'message', 'messages'), action: 'Lire', vers: '/messages', icone: Mail },
    { n: t.questions, texte: compter(t.questions, 'question sans bonne réponse', 'questions sans bonne réponse'), action: 'Lire', vers: '/messages#questions', icone: MessageCircleQuestionMark },
    { n: t.errors, texte: compter(t.errors, 'erreur sur le site', 'erreurs sur le site'), action: 'Voir', vers: '/messages#erreurs', icone: TriangleAlert },
  ].filter(x => x.n)
})
const aTraiter = computed(() => attente.value.reduce((t, a) => t + a.n, 0))
const cloche = useTemplateRef('cloche'), clocheOuverte = ref(false)
const dehors = (e: Event) => {
  if (!cloche.value?.contains(e.target as Node)) clocheOuverte.value = false
}
function refermer() {
  if (!clocheOuverte.value) return
  clocheOuverte.value = false
  cloche.value?.querySelector('button')?.focus()
}
onMounted(() => document.addEventListener('pointerdown', dehors))
onBeforeUnmount(() => document.removeEventListener('pointerdown', dehors))

/* --- Le propriétaire --- */
const nom = computed(() => compte.value?.name ?? ''), prenom = computed(() => nom.value.split(' ')[0])
const initiales = computed(() => nom.value.split(/\s+/).filter(Boolean).map(m => m[0]).slice(0, 2).join('').toUpperCase())
/* La page peut rester ouverte toute la journée : l'heure est relue chaque minute, la salutation et la date suivent. */
const maintenant = ref(new Date()), salut = computed(() => saluer(maintenant.value))
const aujourdhui = computed(() => maintenant.value.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }))
let horloge: ReturnType<typeof setInterval>
onMounted(() => horloge = setInterval(() => maintenant.value = new Date(), 60_000))
onBeforeUnmount(() => clearInterval(horloge))
const jourCourt = (iso: string) => new Date(iso).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })
const heure = (iso: string) => new Date(iso).toDateString() === maintenant.value.toDateString() ? `à ${new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}` : dateHeure(iso)

/* --- Ses analyses --- */
const taches = shallowRef<Tache[]>(), autres = ref(false), panneTaches = ref('')
async function listerTaches() {
  panneTaches.value = ''
  try {
    const p = await appeler<{ items: Tache[], next: string | null }>('jobs', { query: { limit: '100' } })
    taches.value = p.items
    autres.value = !!p.next
  }
  catch (e) {
    panneTaches.value = texteErreur(e)
  }
}
onMounted(listerTaches)

/* --- Le parcours des visiteurs --- */
const parcours = computed(() => {
  const f = vue.value?.funnel
  if (!f) return []
  const etapes = [
    { nom: 'Visitent le site', n: f.visits }, { nom: 'Demandent un accès', n: f.asked }, { nom: 'Reçoivent un accès', n: f.granted }, { nom: 'Analysent un fichier', n: f.active },
  ]
  const plus = Math.max(1, ...etapes.map(e => e.n))
  return etapes.map((e, i) => {
    const avant = etapes[i - 1]?.n ?? 0
    return { ...e, part: e.n / plus, suite: i && avant && e.n && e.n <= avant ? (avant / e.n >= 1.5 ? `1 sur ${nombre(Math.round(avant / e.n))}` : 'presque tous') : '' }
  })
})
const LIENS = (['whatsapp', 'linkedin', 'facebook', 'email', 'cv'] as const).map(id => ({ id, nom: ORIGINES[id], adresse: `${SITE}/?de=${id}` }))
const fenetreLiens = useTemplateRef('fenetreLiens')

/* --- La santé du service --- */
const tempsDe = (s: number) => s < 60 ? `${nombre(Math.max(1, Math.round(s)))}\u00a0s` : `${nombre(Math.round(s / 60))}\u00a0min`
const ia = computed(() => {
  const a = vue.value?.ai
  if (!a) return
  const de = (n: number, max: number) => ({ n, max, part: Math.min(1, n / max) })
  return { questions: de(a.calls, a.max_calls), texte: de(a.tokens, a.max_tokens) }
})
const enPart = (p: number) => p > 0 && p < .01 ? 'moins de 1\u00a0%' : `${nombre(Math.round(p * 100))}\u00a0%`

/* --- Annonces --- */
const annonces = ref<Annonce[]>([]), refus = ref(''), occupe = ref(''), publiee = ref(false)
const fenetreAnnonce = useTemplateRef('fenetreAnnonce')
const lister = async () => annonces.value = await appeler<Annonce[]>('announcements')
onMounted(() => lister().catch(() => { /* la panne est déjà dite par les chiffres */ }))
async function apresPublication() {
  publiee.value = true
  await lister().catch((e) => { refus.value = texteErreur(e) })
}
async function retirer(a: Annonce) {
  if (occupe.value) return
  occupe.value = a.id
  refus.value = ''
  publiee.value = false
  try {
    await appeler(`announcements/${a.id}`, { method: 'DELETE' })
    annonces.value = annonces.value.filter(x => x.id !== a.id)
  }
  catch (e) {
    refus.value = texteErreur(e)
  }
  finally {
    occupe.value = ''
  }
}
/* Une seule s'affiche : la dernière commencée. */
const affichee = computed(() => annonces.value.filter(a => Date.parse(a.starts_at) <= Date.now()).at(-1)?.id)
const etatDe = (a: Annonce) => a.id === affichee.value ? 'Affichée' : Date.parse(a.starts_at) > Date.now() ? 'À venir' : 'Remplacée'
const tuile = (iso: string) => ({ jour: new Date(iso).getDate(), mois: new Date(iso).toLocaleDateString('fr-FR', { month: 'short' }) })
</script>

<template>
  <div class="page">
    <header class="tete tete-figee">
      <div>
        <h1>{{ salut.mot }} {{ prenom }}</h1>
        <p class="muet">Voici où en est Tamis {{ salut.quand }}.</p>
      </div>
      <RechercheRapide class="cherche" :taches="taches ?? []" />
      <p class="date"><CalendarDays :size="24" :stroke-width="1.6" aria-hidden="true" /><span><strong>{{ aujourdhui }}</strong><small v-if="vue">Compté depuis le {{ dateLongue(`${vue.since}T12:00:00Z`) }}</small></span></p>
      <div ref="cloche" class="cloche" @keydown.esc="refermer">
        <button type="button" :aria-expanded="clocheOuverte" aria-controls="a-traiter" @click="clocheOuverte = !clocheOuverte"><Bell :size="25" :stroke-width="1.7" aria-hidden="true" /><span class="cache">À traiter</span><b v-if="aTraiter" class="num">{{ nombre(aTraiter) }}</b></button>
        <div v-show="clocheOuverte" id="a-traiter" class="volet">
          <ul v-if="attente.length"><li v-for="a in attente" :key="a.vers"><NuxtLink :to="a.vers"><component :is="a.icone" :size="21" :stroke-width="1.75" aria-hidden="true" /><strong>{{ a.texte }}</strong><ArrowRight :size="18" aria-hidden="true" /></NuxtLink></li></ul>
          <p v-else><CircleCheck :size="21" aria-hidden="true" />Rien ne vous attend.</p>
        </div>
      </div>
      <BoutonTheme class="theme-haut" />
      <p class="qui"><i aria-hidden="true">{{ initiales }}</i><span><strong>{{ prenom }}</strong><small>Propriétaire</small></span></p>
    </header>

    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger">Réessayer</button></div>
    <div v-if="!vue && !souci" role="status" class="grille"><span class="cache">Chargement du tableau de bord</span><div v-for="z in ['profil', 'chiffres', 'courbe', 'origines', 'semaine', 'liste', 'quota']" :key="z" class="squelette" :style="{ gridArea: z, minHeight: z === 'chiffres' ? '150px' : '320px' }" /></div>
    <template v-else-if="vue">
      <section v-if="attente.length" class="faire" aria-label="À traiter">
        <NuxtLink v-for="a in attente" :key="a.vers" :to="a.vers"><component :is="a.icone" :size="23" :stroke-width="1.75" aria-hidden="true" /><strong>{{ a.texte }}</strong><span>{{ a.action }}<ArrowRight :size="18" :stroke-width="2.25" aria-hidden="true" /></span></NuxtLink>
      </section>

      <div class="grille" :aria-busy="charge">
        <section class="carte profil" aria-labelledby="t-profil">
          <div class="toile" aria-hidden="true" />
          <i class="avatar" aria-hidden="true">{{ initiales }}</i>
          <h2 id="t-profil">{{ nom }}</h2>
          <p class="role">Propriétaire de Tamis</p>
          <dl>
            <div v-if="compte?.email"><dt><Mail :size="19" :stroke-width="1.8" aria-hidden="true" />E-mail</dt><dd class="adresse">{{ compte.email }}</dd></div>
            <div><dt><ShieldCheck :size="19" :stroke-width="1.8" aria-hidden="true" />Accès</dt><dd>Complet</dd></div>
            <div><dt><CalendarPlus :size="19" :stroke-width="1.8" aria-hidden="true" />Inscription</dt><dd>{{ jourCourt(vue.owner.created_at) }}</dd></div>
            <div v-if="vue.owner.connected_at"><dt><Clock :size="19" :stroke-width="1.8" aria-hidden="true" />Connexion</dt><dd>{{ heure(vue.owner.connected_at) }}</dd></div>
            <div><dt><FileSpreadsheet :size="19" :stroke-width="1.8" aria-hidden="true" />Analyses, {{ vue.days }} jours</dt><dd>{{ nombre(vue.own_jobs) }}</dd></div>
          </dl>
          <div class="deux"><NuxtLink class="btn principal" to="/suivi">Vos décisions suivies</NuxtLink><NuxtLink class="btn" to="/messages">Messages</NuxtLink></div>
        </section>

        <div class="chiffres" role="group" aria-label="Chiffre affiché sur la courbe" :class="{ charge }">
          <button v-for="c in CHIFFRES" :key="c.id" type="button" class="carte" :aria-pressed="choix === c.id" @click="choix = c.id">
            <i class="case" aria-hidden="true"><component :is="c.icone" :size="25" :stroke-width="1.6" /></i>
            <span class="lu"><span class="nom">{{ c.nom }}</span><b>{{ nombre(vue[c.id].now) }}</b><span class="ecart" :class="{ plus: comparer(vue[c.id]).sens > 0 }"><i v-if="comparer(vue[c.id]).sens" aria-hidden="true">{{ comparer(vue[c.id]).sens > 0 ? '▲' : '▼' }}</i>{{ comparer(vue[c.id]).texte }}</span><small v-if="comparer(vue[c.id]).suite">{{ comparer(vue[c.id]).suite }}</small></span>
          </button>
        </div>

        <section class="carte courbe" aria-labelledby="t-courbe" :class="{ charge }">
          <div class="entete">
            <div><h2 id="t-courbe">{{ choisi.nom }}, jour par jour</h2><p>Cliquez sur un chiffre pour changer de courbe.</p></div>
            <div class="durees" role="group" aria-label="Période"><button v-for="d in DUREES" :key="d" type="button" :aria-pressed="duree === d" @click="duree = d">{{ d }} jours</button></div>
          </div>
          <GrapheTendance :jours="jours" :avant="avant" :nom="choisi.nom" :quoi="choisi.quoi"><p class="petit">{{ choix === 'jobs' ? `Vos propres essais n'y sont pas : ${compter(vue.own_jobs, 'fichier')} sur la période.` : choix === 'visits' ? 'Une personne compte une fois par jour. Vos propres visites n\'y sont pas.' : '' }} {{ vue.previous.length ? '' : duree === 90 ? 'Sur 90 jours, la période d\'avant est déjà effacée.' : 'Pas assez de recul pour montrer la période d\'avant.' }}</p></GrapheTendance>
        </section>

        <section class="carte origines" aria-labelledby="t-origines">
          <div class="entete">
            <div><h2 id="t-origines">D'où viennent vos visiteurs</h2><p v-if="vue.sources_since">Depuis le {{ jourCourt(`${vue.sources_since}T12:00:00Z`) }}</p></div>
            <button class="lien" type="button" @click="fenetreLiens?.ouvrir()"><Link2 :size="19" aria-hidden="true" /><span class="mot">Liens à partager</span></button>
          </div>
          <AnneauOrigines :sources="vue.sources" />
        </section>

        <section class="carte semaine" aria-labelledby="t-semaine">
          <div class="entete"><div><h2 id="t-semaine">Quand on vous visite</h2><p>Visites par jour, en moyenne sur {{ vue.days }} jours</p></div></div>
          <BarresSemaine :jours="vue.daily" :depuis="vue.since" />
        </section>

        <section class="carte liste" aria-labelledby="t-liste">
          <div class="entete"><div><h2 id="t-liste">Vos analyses</h2><p>Les plus récentes d'abord</p></div><NuxtLink class="lien" to="/analyses">Tout voir<ArrowRight :size="18" aria-hidden="true" /></NuxtLink></div>
          <div v-if="panneTaches" class="avis erreur" role="alert">{{ panneTaches }} <button class="lien" type="button" @click="listerTaches">Réessayer</button></div>
          <TableAnalyses v-else-if="taches" :taches="taches" :plus="autres" />
          <div v-else class="squelette" style="height: 340px" />
        </section>

        <section class="carte quota" aria-labelledby="t-quota">
          <template v-if="ia">
            <div class="entete"><div><h2 id="t-quota">Quota d'IA du jour</h2><p>Gratuit, remis à zéro à minuit (heure universelle)</p></div></div>
            <p class="montant"><span><b>{{ nombre(ia.questions.n) }}</b>{{ ia.questions.n > 1 ? 'questions posées' : 'question posée' }}</span><span class="but">sur {{ nombre(ia.questions.max) }}</span></p>
            <div class="jauge" aria-hidden="true"><i :class="{ plein: ia.questions.part > .8 }" :style="{ width: `${ia.questions.part * 100}%` }" /></div>
            <p class="bouts"><span><strong>{{ enPart(ia.questions.part) }}</strong> utilisé</span><span><strong>{{ nombre(ia.questions.max - Math.min(ia.questions.max, ia.questions.n)) }}</strong> restantes</span></p>
            <p class="texte-ia"><span>Texte échangé avec elle</span><strong class="num">{{ enPart(ia.texte.part) }}</strong></p>
          </template>
          <component :is="ia ? 'h3' : 'h2'" :id="ia ? undefined : 't-quota'">Annonces sur le site</component>
          <ul v-if="annonces.length" class="annonces">
            <li v-for="a in annonces" :key="a.id">
              <p class="tuile" aria-hidden="true"><b>{{ tuile(a.starts_at).jour }}</b>{{ tuile(a.starts_at).mois }}</p>
              <div><strong>{{ a.text }}</strong><small><span class="etat" :class="{ vive: a.id === affichee }">{{ etatDe(a) }}</span>{{ etatDe(a) === 'À venir' ? `du ${dateHeure(a.starts_at)} ` : '' }}jusqu'au {{ dateHeure(a.ends_at) }}</small></div>
              <button class="lien" type="button" :disabled="!!occupe" @click="retirer(a)">{{ occupe === a.id ? 'Retrait…' : 'Retirer' }}<span class="cache"> l'annonce {{ a.text }}</span></button>
            </li>
          </ul>
          <p v-else class="rien">Aucune annonce en cours. Une annonce passe en haut de toutes les pages.</p>
          <p v-if="publiee" role="status" class="fait"><CircleCheck :size="20" aria-hidden="true" />Publiée. Les visiteurs la verront d'ici dix minutes.</p>
          <button class="btn principal large" type="button" @click="publiee = false; fenetreAnnonce?.ouvrir()"><Megaphone :size="20" aria-hidden="true" />Faire une annonce</button>
        </section>

        <section class="carte parcours" aria-labelledby="t-parcours">
          <div class="entete"><div><h2 id="t-parcours">Du visiteur à l'utilisateur</h2><p>Des totaux sur {{ vue.days }} jours. Une personne peut visiter un jour et demander un accès un autre.</p></div></div>
          <ol>
            <li v-for="e in parcours" :key="e.nom"><p><strong>{{ e.nom }}</strong><span class="num"><small v-if="e.suite">{{ e.suite }}</small><b>{{ nombre(e.n) }}</b></span></p><i aria-hidden="true"><i :style="{ width: `max(${e.n ? 6 : 0}px, ${e.part * 100}%)` }" /></i></li>
          </ol>
        </section>

        <section class="carte sante" aria-labelledby="t-sante">
          <div class="entete"><div><h2 id="t-sante">La santé du service</h2><p>Sur {{ vue.days }} jours, vos propres analyses comprises</p></div></div>
          <dl>
            <div><dt>Analyses réussies</dt><dd>{{ nombre(vue.health.completed) }}</dd></div>
            <div :class="{ mal: vue.health.failed }"><dt>Analyses en échec</dt><dd>{{ nombre(vue.health.failed) }}</dd></div>
            <div><dt>En attente d'une réponse</dt><dd>{{ nombre(vue.health.waiting) }}</dd></div>
            <div><dt>Temps de calcul habituel</dt><dd :class="{ court: vue.health.seconds === null }">{{ vue.health.seconds === null ? 'pas encore' : tempsDe(vue.health.seconds) }}</dd></div>
          </dl>
        </section>
      </div>
    </template>
    <AvisErreur v-model="refus" />

    <FenetreAnnonce ref="fenetreAnnonce" @publiee="apresPublication" />
    <FenetreModale ref="fenetreLiens" titre="Des liens qui disent d'où l'on vient">
      <p class="gauche">WhatsApp et les e-mails cachent souvent l'origine d'une visite. Partagez ces liens : chacun est compté au bon endroit. « Origine inconnue » veut dire que l'adresse a été tapée, ou que l'application n'a rien dit.</p>
      <ul class="liens"><li v-for="l in LIENS" :key="l.id" class="secret"><div><strong>{{ l.nom }}</strong><code>{{ l.adresse.replace('https://', '') }}</code></div><BoutonCopier :texte="l.adresse" :aria-label="`Copier le lien pour ${l.nom}`" /></li></ul>
      <div class="rang"><button class="btn" type="button" @click="fenetreLiens?.fermer()">Fermer</button></div>
    </FenetreModale>
  </div>
</template>

<style scoped>
/* En colonne, et non en grille : dans une grille, la barre du haut ne pourrait pas quitter sa rangée. */
.page { container: page / inline-size; display: flex; flex-direction: column; gap: 18px; max-width: 1760px; margin-inline: auto; padding: 18px clamp(14px, 1.8vw, 30px) 0; }
@media (max-height: 430px) { .page .tete { position: relative; top: 0; } }
/* Sans l'en-tête du site, qui porte déjà ce bouton. */
@media (min-width: 1100px) { .tete .theme-haut { display: grid; } }
.page :is(p, li) { text-align: left; hyphens: manual; }
ul { margin: 0; padding: 0; list-style: none; }
h1 { overflow: hidden; font-size: clamp(24px, 7vw, 30px); text-overflow: ellipsis; white-space: nowrap; }
h2 { font-size: 21px; line-height: 1.2; }
h3 { font-size: 17px; }
small { font-size: 14px; }

/* La barre du haut reste en vue : on cherche, on change de thème et on voit ce qui attend sans remonter.
   Sur téléphone, seule la recherche reste, sous l'en-tête du site : deux rangées mangeraient l'écran. */
.tete { --marge: clamp(14px, 1.8vw, 30px); --rangee: 68px; position: sticky; top: calc(var(--nav) - var(--rangee)); z-index: 6; display: grid; grid-template: 56px auto / minmax(0, 1fr) auto; align-items: center; gap: 12px 22px; margin: -18px calc(var(--marge) * -1) 0; padding: 10px var(--marge); background: var(--fond); }
.tete::after { content: ''; position: absolute; inset: auto 0 0; border-bottom: 1px solid var(--trait); }
.theme-haut { display: none; }
.tete > div:first-child { display: grid; gap: 1px; line-height: 1.25; }
.cherche { grid-column: 1 / -1; order: 1; }
:is(.date, .qui) { display: none; align-items: center; gap: 12px; line-height: 1.3; }
:is(.date, .qui) span { display: grid; }
:is(.date, .qui) small { color: var(--gris); }
.date { min-height: 52px; padding: 6px 16px 6px 13px; border: 1px solid var(--trait); border-radius: 13px; background: var(--surface); }
.date strong::first-letter { text-transform: uppercase; }
.date svg { flex: none; color: var(--action); }
.qui i, .avatar { display: grid; place-items: center; border-radius: 50%; background: #2a349f; color: #fff; font-family: var(--titres); font-weight: 800; }
.qui i { width: 46px; height: 46px; font-size: 17px; box-shadow: 0 0 0 2px var(--fond), 0 0 0 4px light-dark(#2a349f, var(--citron)); }
.cloche { position: relative; }
.cloche > button { position: relative; display: grid; place-items: center; width: 50px; height: 50px; border: 0; border-radius: 13px; background: none; cursor: pointer; }
.cloche > button:is(:hover, [aria-expanded="true"]) { background: var(--brume); }
.cloche b { position: absolute; top: 3px; right: 2px; min-width: 22px; padding: 0 6px; border-radius: 11px; background: var(--citron); color: var(--sur-citron); font-size: 13px; line-height: 22px; box-shadow: 0 0 0 2px var(--fond); }
.volet { position: absolute; inset: calc(100% + 6px) 0 auto auto; z-index: 7; width: min(330px, calc(100vw - 28px)); padding: 8px; border: 1px solid var(--champ); border-radius: 15px; background: var(--surface); box-shadow: 0 18px 40px -22px #0b0f3a; }
.volet a { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 0 12px; border-radius: 10px; color: inherit; text-decoration: none; }
.volet a:hover { background: var(--brume); }
.volet a svg:first-child { color: var(--att); }
.volet a svg:last-child { margin-left: auto; }
.volet p, .fait { display: flex; align-items: center; gap: 10px; }
.volet p { padding: 10px 12px; }
:is(.volet p, .fait) svg { flex: none; color: var(--ok); }

.faire { display: flex; flex-wrap: wrap; gap: 12px; }
.faire a { flex: 1 1 260px; display: flex; align-items: center; gap: 12px; min-height: 58px; padding: 8px 18px; border-radius: 14px; background: var(--att-f); color: var(--encre); text-decoration: none; transition: transform .2s var(--sortie); }
.faire a:hover { transform: translateY(-2px); }
.faire svg { flex: none; color: var(--att); }
.faire span { display: inline-flex; align-items: center; gap: 6px; margin-left: auto; color: var(--att); font-weight: 650; }

.grille { display: grid; gap: 16px; grid-template: "chiffres" "courbe" "semaine" "origines" "liste" "quota" "parcours" "sante" "profil" / minmax(0, 1fr); }
.carte { --bord: 20px; display: flex; flex-direction: column; gap: 16px; padding: var(--bord); border: 1px solid var(--trait); border-radius: 18px; background: var(--surface); text-align: left; }
.entete { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px 16px; }
.entete > div:first-child { display: grid; gap: 4px; }
.entete p, .petit { color: var(--gris); font-size: 15px; line-height: 1.4; }
.entete .lien { flex: none; }
.charge { opacity: .55; transition: opacity .2s; }

.profil { grid-area: profil; gap: 0; align-items: center; padding-top: 0; overflow: hidden; }
.toile {
  align-self: stretch; height: 104px; margin-inline: calc(var(--bord) * -1); background: radial-gradient(60% 130% at 50% 100%, var(--lueur), transparent 80%), var(--indigo);
}
.toile::before {
  content: ""; display: block; height: 100%; background: linear-gradient(90deg, var(--citron), #aab1ff 60%, var(--citron)); opacity: .5;
  mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='52' height='52'%3E%3Cpath d='M0 0L52 52M26 0L52 26M0 26L26 52M52 0L0 52M26 0L0 26M52 26L26 52' stroke='%23000' stroke-opacity='.6' fill='none'/%3E%3Ccircle cx='26' cy='26' r='4'/%3E%3Ccircle cx='13' cy='13' r='2.4'/%3E%3Ccircle cx='39' cy='39' r='3'/%3E%3C/svg%3E") 50% 0 / 52px;
}
.avatar { width: 112px; height: 112px; margin-top: -56px; border: 3px solid var(--citron); box-shadow: 0 0 0 4px var(--surface); font-size: 40px; z-index: 1; }
.profil h2 { margin-top: 16px; font-size: 26px; text-align: center; overflow-wrap: anywhere; }
.role { margin-top: 9px; padding: 5px 14px; border-radius: 9px; background: var(--marque); font-weight: 600; }
.profil dl { flex: 1; align-self: stretch; display: grid; align-content: space-evenly; margin-block: 16px; padding-top: 8px; border-top: 1px solid var(--trait); }
.profil dl > div { display: flex; flex-wrap: wrap; align-items: center; align-content: center; justify-content: space-between; gap: 2px 10px; min-height: 42px; }
.profil dt { display: flex; align-items: center; gap: 11px; flex: none; color: var(--gris); }
.profil dt svg { color: var(--action); }
.profil dd { margin-left: auto; text-align: right; line-height: 1.3; }
.adresse { overflow-wrap: anywhere; font-size: 15px; }
.deux { align-self: stretch; display: grid; gap: 14px; margin-top: auto; }
.deux .btn { width: 100%; padding-inline: 12px; }

.chiffres { grid-area: chiffres; display: grid; grid-template-columns: 1fr 1fr; gap: 16px; transition: opacity .2s; }
.chiffres button { flex-flow: row wrap; align-items: flex-start; align-content: flex-start; gap: 12px 16px; cursor: pointer; transition: border-color .15s, transform .2s var(--sortie), box-shadow .15s; }
.chiffres button:hover { transform: translateY(-2px); border-color: var(--champ); }
.chiffres [aria-pressed="true"], .chiffres [aria-pressed="true"]:hover { border-color: var(--action); box-shadow: inset 0 0 0 1px var(--action); }
.case { flex: none; display: grid; place-items: center; width: 50px; height: 50px; border-radius: 13px; background: light-dark(#2a349f, #3f4bd0); color: #fff; }
.chiffres button:nth-child(even) .case { background: var(--citron); color: var(--sur-citron); }
.lu { flex: 1 1 128px; display: grid; gap: 2px; line-height: 1.35; }
.nom { font-size: 15px; font-weight: 550; white-space: nowrap; }
.lu b { font: 800 clamp(30px, 3.4cqw, 42px)/1.08 var(--titres); letter-spacing: -.03em; }
.ecart { color: var(--gris); font-size: 15px; font-weight: 600; }
.ecart.plus { color: var(--ok); }
.ecart i { margin-right: 5px; font-size: 12px; }
.lu small { color: var(--gris); }

/* La courbe est la seule carte pleine : l'indigo de la marque, et la ligne en citron. */
.courbe {
  --encre: #fff; --gris: #d3d8ff; --action: #d3d8ff; --surface: transparent; --champ: #aab1ff80; --trait: #ffffff2b; --brume: #ffffff1f; --courbe: var(--citron); --fantome: #c3c9ff; --fond-carte: light-dark(#2a349f, #131846);
  grid-area: courbe; justify-content: space-between; border-color: transparent; background: radial-gradient(80% 90% at 100% 0, var(--lueur), transparent 72%), light-dark(#2a349f, #131846); color: var(--encre);
}
.courbe :deep(.cadre) { --bande: #39439f; --surface: #232b85; }
.courbe :focus-visible { outline-color: #fff; }
.courbe .entete { flex-wrap: wrap; }
.courbe .entete > div:first-child { flex: 1 1 190px; }
.durees { display: flex; padding: 3px; border-radius: 12px; background: #ffffff1f; }
.durees button { min-height: 44px; padding: 0 13px; border: 0; border-radius: 9px; background: none; font-size: 15px; font-weight: 600; white-space: nowrap; cursor: pointer; }
.durees button:hover { background: #ffffff1f; }
.durees [aria-pressed="true"], .durees [aria-pressed="true"]:hover { background: var(--citron); color: var(--sur-citron); }

.origines { grid-area: origines; container-type: inline-size; }
@container (max-width: 419px) { .origines .mot { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); } }
.semaine { grid-area: semaine; container-type: inline-size; }
.liste { grid-area: liste; container-type: inline-size; }
.quota { grid-area: quota; gap: 13px; }
.montant { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 12px; }
.montant > span:first-child { display: flex; align-items: baseline; gap: 9px; color: var(--gris); }
.montant b { color: var(--encre); font: 800 34px/1.1 var(--titres); letter-spacing: -.02em; }
.but { padding: 4px 13px; border-radius: 9px; background: var(--brume); font-size: 15px; font-weight: 550; }
.jauge { height: 12px; border-radius: 6px; background: var(--brume); overflow: hidden; }
.jauge i { display: block; min-width: 6px; height: 100%; border-radius: 6px; background: var(--s1); transition: width .6s var(--sortie); }
.jauge .plein { background: var(--s2); }
.bouts, .texte-ia { display: flex; justify-content: space-between; gap: 12px; font-size: 15px; }
.texte-ia { padding-block: 10px; border-block: 1px solid var(--trait); }
.annonces li { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 12px; padding-block: 10px; }
.annonces li + li { border-top: 1px solid var(--trait); }
.annonces div { display: grid; gap: 3px; line-height: 1.35; }
.annonces strong { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; font-size: 16px; }
.annonces small { color: var(--gris); }
.tuile { display: grid; place-items: center; width: 50px; padding-block: 5px; border: 1px solid var(--champ); border-radius: 11px; font-size: 13px; line-height: 1.2; }
.page .tuile { text-align: center; }
.tuile b { font-size: 19px; }
.etat { margin-right: 7px; font-weight: 650; }
.vive { color: var(--ok); }
.rien { padding: 14px 16px; border-radius: 12px; background: var(--brume); font-size: 15px; }
.large { width: 100%; margin-top: auto; }

.parcours { grid-area: parcours; }
.parcours ol { flex: 1; display: grid; align-content: space-evenly; gap: 15px; }
.parcours li p { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; margin-bottom: 6px; }
.parcours li .num { display: inline-flex; align-items: baseline; gap: 10px; }
.parcours li b { font-size: 21px; }
.parcours small { color: var(--gris); }
.parcours li > i { display: block; height: 12px; border-radius: 6px; background: var(--brume); overflow: hidden; }
.parcours li > i > i { display: block; height: 100%; border-radius: 6px; background: var(--s1); transition: width .6s var(--sortie); }
.sante { grid-area: sante; }
.sante dl { flex: 1; display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.sante dl > div { display: grid; align-content: space-between; gap: 6px; padding: 14px 16px; border-radius: 13px; background: var(--brume); }
.sante dt { color: var(--gris); font-size: 15px; line-height: 1.3; }
.sante dd { font: 800 30px/1.1 var(--titres); letter-spacing: -.02em; }
.sante .court { font-size: 20px; }
.mal { background: var(--err-f); }
.mal dd { color: var(--err); }

.liens li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-block: 10px; border-top: 1px solid var(--trait); }
.liens li > div { display: grid; gap: 2px; min-width: 0; }
.liens code { color: var(--gris); font-size: 15px; overflow-wrap: anywhere; }

@container page (min-width: 700px) {
  .cherche { grid-column: auto; order: 0; }
  .tete { top: var(--nav); grid-template: auto / auto minmax(220px, 1fr) auto auto; }
  .grille { grid-template: "chiffres chiffres" "courbe courbe" "semaine origines" "liste liste" "quota parcours" "profil sante" / repeat(2, minmax(0, 1fr)); }
  .chiffres { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .deux { grid-template-columns: 1.4fr 1fr; }
}
/* La grille du modèle : le profil à gauche sur deux rangées, les chiffres en haut, la courbe à côté de l'anneau. */
@container page (min-width: 980px) {
  .qui { display: flex; }
  .tete > div:first-child { min-width: max-content; }
  .tete { grid-template-columns: auto minmax(200px, 560px) auto auto auto; gap: 12px 14px; justify-content: space-between; }
  .grille { grid-template: "profil chiffres chiffres chiffres" "profil courbe courbe origines" "semaine liste liste liste" "quota quota parcours parcours" "sante sante sante sante" / minmax(0, 27fr) minmax(0, 21.5fr) minmax(0, 21.5fr) minmax(0, 30fr); }
  .sante dl { grid-template-columns: repeat(4, 1fr); }
  .deux { grid-template-columns: 1fr; }
}
@container page (min-width: 1240px) {
  .date { display: flex; }
  .sante dl { grid-template-columns: 1fr 1fr; }
  .tete { grid-template-columns: auto minmax(200px, 520px) auto auto auto auto; }
  .grille { grid-template: "profil chiffres chiffres" "profil courbe origines" "semaine liste quota" "parcours parcours sante" / minmax(0, 25fr) minmax(0, 45fr) minmax(0, 30fr); }
  h1 { font-size: 34px; }
}
@container page (min-width: 1420px) { .deux { grid-template-columns: 1.5fr 1fr; } }
</style>
