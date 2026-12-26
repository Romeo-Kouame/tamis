<script setup lang="ts">
/* La première page du propriétaire : ce qui l'attend, puis comment va le site. Des totaux seulement, jamais une personne. */
import { ArrowRight, CircleCheck, KeyRound, Mail, TriangleAlert } from '@lucide/vue'

definePageMeta({ layout: 'prive', proprietaire: true })
useSeoMeta({ title: 'Tableau de bord', robots: 'noindex' })
const { appeler } = useApi()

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
    if (moi === demande) vue.value = r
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
const CHIFFRES: { id: Cle, nom: string, quoi: [string, string] }[] = [
  { id: 'visits', nom: 'Visites', quoi: ['visite', 'visites'] },
  { id: 'jobs', nom: 'Fichiers analysés', quoi: ['fichier', 'fichiers'] },
  { id: 'keys', nom: 'Clés données', quoi: ['clé', 'clés'] },
  { id: 'accounts', nom: 'Comptes ouverts', quoi: ['compte', 'comptes'] },
]
const choix = ref<Cle>('visits'), choisi = computed(() => CHIFFRES.find(c => c.id === choix.value)!)
const jours = computed(() => vue.value?.daily.map(j => ({ jour: j.day, valeur: j[choix.value] })) ?? [])
function comparer(c: { now: number, before: number | null }) {
  if (c.before === null) return { texte: 'pas encore de comparaison', sens: 0 }
  const e = c.now - c.before, avant = `les ${vue.value!.days} jours d'avant`
  return { texte: e ? `${nombre(Math.abs(e))} de ${e > 0 ? 'plus' : 'moins'} que ${avant}` : `autant que ${avant}`, sens: Math.sign(e) }
}

/* --- Ce qui attend une réponse --- */
const attente = computed(() => {
  const t = vue.value?.todo
  if (!t) return []
  return [
    { n: t.key_requests, texte: compter(t.key_requests, 'demande de clé', 'demandes de clé'), action: 'Répondre', vers: '/cles', icone: KeyRound },
    { n: t.messages, texte: compter(t.messages, 'message', 'messages'), action: 'Lire', vers: '/messages', icone: Mail },
    { n: t.errors, texte: compter(t.errors, 'erreur sur le site', 'erreurs sur le site'), action: 'Voir', vers: '/messages#erreurs', icone: TriangleAlert },
  ].filter(x => x.n)
})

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

/* --- D'où ils viennent --- */
const origines = computed(() => {
  const s = vue.value?.sources ?? [], total = s.reduce((t, o) => t + o.visits, 0)
  return s.map(o => ({ id: o.source, nom: ORIGINES[o.source as Origine] ?? o.source, n: o.visits, part: o.visits / total }))
})
const LIENS = (['whatsapp', 'linkedin', 'facebook', 'email', 'cv'] as const).map(id => ({ id, nom: ORIGINES[id], adresse: `${SITE}/?de=${id}` }))

/* --- La santé du service --- */
const tempsDe = (s: number) => s < 60 ? `${nombre(Math.max(1, Math.round(s)))}\u00a0s` : `${nombre(Math.round(s / 60))}\u00a0min`
const quotas = computed(() => {
  const a = vue.value?.ai
  return a ? [{ nom: 'Questions posées à l\'IA', n: a.calls, max: a.max_calls }, { nom: 'Texte échangé avec elle', n: a.tokens, max: a.max_tokens }] : []
})

/* --- Annonces --- */
const annonces = ref<Annonce[]>([]), refus = ref(''), occupe = ref(''), publiee = ref(false)
const lister = async () => annonces.value = await appeler<Annonce[]>('announcements')
onMounted(() => lister().catch(() => { /* la panne est déjà dite par les chiffres */ }))
const texte = ref(''), lien = ref(''), debut = ref(''), pendant = ref(7)
const aujourdhui = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
/* Les durées s'arrêtent à minuit chez le propriétaire : « pendant un jour » veut dire jusqu'à ce soir. */
function bornes() {
  const j = debut.value || aujourdhui(), de = new Date(`${j}T00:00:00`), fin = new Date(de)
  fin.setDate(fin.getDate() + pendant.value)
  return { starts_at: j > aujourdhui() ? de.toISOString() : null, ends_at: fin.toISOString() }
}
async function publier() {
  if (occupe.value) return
  occupe.value = 'publier'
  refus.value = ''
  publiee.value = false
  try {
    await appeler('announcements', { method: 'POST', body: { text: texte.value.trim(), link: lien.value.trim() || null, ...bornes() } })
    texte.value = lien.value = debut.value = ''
    publiee.value = true
    await lister()
  }
  catch (e) {
    refus.value = texteErreur(e)
  }
  finally {
    occupe.value = ''
  }
}
async function retirer(a: Annonce) {
  if (occupe.value) return
  occupe.value = a.id
  refus.value = ''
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
const etatDe = (a: Annonce) => a.id === affichee.value ? 'Affichée' : Date.parse(a.starts_at) > Date.now() ? `À partir du ${dateHeure(a.starts_at)}` : 'Remplacée par une plus récente'
</script>

<template>
  <div class="w page">
    <div class="tete une">
      <div>
        <h1>Tableau de bord</h1>
        <p class="muet">Ce qui vous attend et comment va le site. Vous seul voyez cette page. Elle compte <mark>des totaux, jamais des personnes</mark>.</p>
      </div>
      <div class="dessin"><SculptureGrains forme="barres" accent="#ffffff" /></div>
    </div>

    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger">Réessayer</button></div>
    <div v-if="!vue && !souci" role="status" class="attente"><span class="cache">Chargement du tableau de bord</span><div class="squelette" style="height: 90px" /><div class="squelette" style="height: 420px" /></div>
    <template v-else-if="vue">
      <section aria-labelledby="t-attente">
        <h2 id="t-attente">À traiter</h2>
        <ul v-if="attente.length" class="faire">
          <li v-for="a in attente" :key="a.vers"><NuxtLink :to="a.vers"><component :is="a.icone" :size="26" :stroke-width="1.75" aria-hidden="true" /><strong>{{ a.texte }}</strong><span>{{ a.action }}<ArrowRight :size="18" :stroke-width="2.25" aria-hidden="true" /></span></NuxtLink></li>
        </ul>
        <p v-else class="calme"><CircleCheck :size="24" :stroke-width="1.75" aria-hidden="true" />Rien ne vous attend. Aucune demande, aucun message, aucune erreur.</p>
      </section>

      <section aria-labelledby="t-chiffres" :aria-busy="charge">
        <div class="entete">
          <h2 id="t-chiffres">Les chiffres du site</h2>
          <div class="durees" role="group" aria-label="Période"><button v-for="d in DUREES" :key="d" type="button" :aria-pressed="duree === d" @click="duree = d">{{ d }} jours</button></div>
        </div>
        <div class="chiffres" :class="{ charge }">
          <div class="onglets" role="group" aria-label="Chiffre affiché jour par jour">
            <button v-for="c in CHIFFRES" :key="c.id" type="button" :aria-pressed="choix === c.id" @click="choix = c.id">
              <span>{{ c.nom }}</span><b class="num">{{ nombre(vue[c.id].now) }}</b><small :class="{ plus: comparer(vue[c.id]).sens > 0 }">{{ comparer(vue[c.id]).texte }}</small>
            </button>
          </div>
          <div class="trace">
            <h3>{{ choisi.nom }}, jour par jour</h3>
            <GrapheJours :jours="jours" :nom="choisi.nom" :quoi="choisi.quoi" />
            <p class="muet petit">Compté depuis le {{ dateLongue(`${vue.since}T12:00:00Z`) }}, à l'heure universelle.{{ choix === 'jobs' ? ` Vos propres essais n'y sont pas : ${compter(vue.own_jobs, 'fichier')} sur la période.` : choix === 'visits' ? ' Une personne compte une fois par jour.' : '' }}</p>
          </div>
        </div>
      </section>

      <section aria-labelledby="t-origines">
        <h2 id="t-origines">D'où viennent vos visiteurs</h2>
        <div class="duo">
          <div>
            <ol v-if="origines.length" class="parcours">
              <li v-for="o in origines" :key="o.id"><p><strong>{{ o.nom }}</strong><span class="num"><b>{{ nombre(o.n) }}</b><small>{{ nombre(Math.round(o.part * 100)) }}&nbsp;%</small></span></p><i aria-hidden="true"><i :style="{ width: `max(6px, ${o.part * 100}%)` }" /></i></li>
            </ol>
            <p v-else class="calme vide">Aucune visite à montrer pour l'instant. La prochaine s'affichera ici.</p>
            <p class="muet petit">{{ vue.sources_since ? `Compté depuis le ${dateLongue(`${vue.sources_since}T12:00:00Z`)}. ` : '' }}« Origine inconnue » : l'adresse a été tapée, ou l'application n'a rien dit.</p>
          </div>
          <div class="liens">
            <h3>Des liens qui disent d'où l'on vient</h3>
            <p>WhatsApp et les e-mails cachent souvent l'origine d'une visite. Partagez ces liens : chacun est compté au bon endroit.</p>
            <ul><li v-for="l in LIENS" :key="l.id" class="secret"><div><strong>{{ l.nom }}</strong><code>{{ l.adresse.replace('https://', '') }}</code></div><BoutonCopier :texte="l.adresse" :aria-label="`Copier le lien pour ${l.nom}`" /></li></ul>
          </div>
        </div>
      </section>

      <div class="duo">
        <section aria-labelledby="t-parcours">
          <h2 id="t-parcours">Du visiteur à l'utilisateur</h2>
          <ol class="parcours">
            <li v-for="e in parcours" :key="e.nom"><p><strong>{{ e.nom }}</strong><span class="num"><b>{{ nombre(e.n) }}</b><small v-if="e.suite">{{ e.suite }}</small></span></p><i aria-hidden="true"><i :style="{ width: `max(${e.n ? 6 : 0}px, ${e.part * 100}%)` }" /></i></li>
          </ol>
          <p class="muet petit">Des totaux sur {{ vue.days }} jours. Une personne peut visiter un jour et demander un accès un autre.</p>
        </section>
        <section aria-labelledby="t-sante">
          <h2 id="t-sante">La santé du service</h2>
          <dl class="sante">
            <div><dt>Analyses réussies</dt><dd class="num">{{ nombre(vue.health.completed) }}</dd></div>
            <div :class="{ mal: vue.health.failed }"><dt>Analyses en échec</dt><dd class="num">{{ nombre(vue.health.failed) }}</dd></div>
            <div><dt>En attente d'une réponse</dt><dd class="num">{{ nombre(vue.health.waiting) }}</dd></div>
            <div><dt>Temps de calcul habituel</dt><dd class="num">{{ vue.health.seconds === null ? 'pas encore' : tempsDe(vue.health.seconds) }}</dd></div>
          </dl>
          <div v-for="q in quotas" :key="q.nom" class="quota">
            <p><strong>{{ q.nom }}</strong><span class="num">{{ nombre(q.n) }} sur {{ nombre(q.max) }} aujourd'hui</span></p>
            <i aria-hidden="true"><i :class="{ plein: q.n / q.max > 0.8 }" :style="{ width: `${Math.min(100, q.n / q.max * 100)}%` }" /></i>
          </div>
          <p class="muet petit">Vos propres analyses sont comprises.</p>
        </section>
      </div>
    </template>

    <section class="annonces" aria-labelledby="t-annonces">
      <h2 id="t-annonces">Faire passer une annonce</h2>
      <p>Elle s'affiche en haut de toutes les pages du site. Un visiteur qui la ferme ne la revoit plus.</p>
      <form @submit.prevent="publier">
        <label class="champ large">Votre annonce<input v-model="texte" type="text" required maxlength="160" autocomplete="off" placeholder="Nouveau : les présentations se téléchargent en PowerPoint."><span class="aide num">{{ 160 - texte.length }} signes restants</span></label>
        <label class="champ large">Page à ouvrir, si besoin<input v-model="lien" type="text" maxlength="300" autocomplete="off" pattern="(\/([^\/\\\s]\S*)?|https:\/\/\S+)" title="Une page du site, comme /demo, ou une adresse qui commence par https://" placeholder="/demo"></label>
        <label class="champ">À partir du<input v-model="debut" type="date" :min="aujourdhui()"><span class="aide">Vide : tout de suite.</span></label>
        <label class="champ">Pendant<select v-model.number="pendant"><option :value="1">1 jour</option><option :value="3">3 jours</option><option :value="7">1 semaine</option><option :value="30">1 mois</option></select></label>
        <div v-if="texte.trim()" class="apercu large"><p class="petit muet">Aperçu</p><BandeAnnonce :texte="texte" :lien="/^(\/([^/\\\s]\S*)?|https:\/\/\S+)$/.test(lien) ? lien : null" /></div>
        <div class="rang large"><button class="btn principal" type="submit" :disabled="!!occupe || !texte.trim()">{{ occupe === 'publier' ? 'Publication…' : 'Publier l\'annonce' }}</button><p v-if="publiee" role="status" class="fait"><CircleCheck :size="20" aria-hidden="true" />Publiée. Les visiteurs la verront d'ici dix minutes.</p></div>
      </form>
      <ul v-if="annonces.length" class="liste">
        <li v-for="a in annonces" :key="a.id">
          <div><h3>{{ a.text }}</h3><p class="muet petit"><strong :class="{ ok: a.id === affichee }">{{ etatDe(a) }}</strong>, jusqu'au {{ dateHeure(a.ends_at) }}{{ a.link ? `, vers ${a.link}` : '' }}</p></div>
          <button class="btn" type="button" :disabled="!!occupe" @click="retirer(a)">{{ occupe === a.id ? 'Retrait…' : 'Retirer' }}<span class="cache"> l'annonce {{ a.text }}</span></button>
        </li>
      </ul>
      <AvisErreur v-model="refus" />
    </section>
  </div>
</template>

<style scoped>
.page { display: grid; gap: clamp(40px, 5vw, 72px); padding-block: clamp(32px, 5vw, 64px) 96px; }
.tete { display: grid; align-items: center; gap: 20px; }
.tete > div:first-child { display: grid; justify-items: start; gap: 18px; }
.tete p { max-width: 52ch; }
section { display: grid; gap: 20px; align-content: start; }
h2 { font-size: clamp(24px, 2.4vw, 36px); }
ul, ol { margin: 0; padding: 0; list-style: none; }
.attente { display: grid; gap: 20px; }
.faire { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(300px, 100%), 1fr)); gap: 14px; }
.faire a { display: flex; align-items: center; gap: 14px; min-height: 76px; padding: 12px 20px; border-radius: 16px; background: var(--att-f); color: var(--encre); text-decoration: none; transition: transform .2s var(--sortie); }
.faire a:hover { transform: translateY(-2px); }
.faire svg { flex: none; color: var(--att); }
.faire strong { font-size: 19px; }
.faire span { display: inline-flex; align-items: center; gap: 6px; margin-left: auto; color: var(--att); font-weight: 650; }
.calme { display: flex; align-items: center; gap: 12px; padding: 18px 22px; border-radius: 16px; background: var(--ok-f); text-align: left; }
.calme svg, .fait svg { flex: none; color: var(--ok); }
.entete { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px; }
.durees { display: flex; padding: 4px; border-radius: 12px; background: var(--brume); }
.durees button { min-height: 44px; padding: 0 16px; border: 0; border-radius: 9px; background: none; font-weight: 600; cursor: pointer; }
.durees [aria-pressed="true"] { background: var(--action); color: var(--sur-action); }
.chiffres { border: 1px solid var(--champ); border-radius: 20px; overflow: hidden; background: var(--surface); transition: opacity .2s; }
.charge { opacity: .55; }
.onglets { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
.onglets button { display: grid; justify-items: start; align-content: start; gap: 4px; padding: 20px clamp(12px, 1.6vw, 26px); border: 0; border-bottom: 1px solid var(--champ); background: var(--brume); text-align: left; cursor: pointer; transition: background .2s; }
.onglets button + button { border-left: 1px solid var(--champ); }
.onglets button:hover { background: color-mix(in oklab, var(--action) 14%, var(--surface)); }
.onglets [aria-pressed="true"], .onglets [aria-pressed="true"]:hover { border-bottom-color: transparent; background: var(--surface); box-shadow: inset 0 4px 0 var(--action); }
.onglets span { font-weight: 650; }
.onglets b { font: 800 clamp(30px, 3.6vw, 56px)/1.05 var(--titres); letter-spacing: -.03em; }
.onglets small { color: var(--gris); font-size: 14px; }
.onglets .plus { color: var(--ok); font-weight: 600; }
.onglets button:focus-visible { outline-offset: -4px; }
.trace { display: grid; gap: 18px; padding: clamp(18px, 2.4vw, 34px); }
h3 { font-size: 19px; line-height: 1.35; }
.duo { display: grid; gap: clamp(40px, 5vw, 80px); }
.parcours { display: grid; gap: 18px; }
:is(.parcours, .quota) p { text-align: left; display: flex; align-items: baseline; justify-content: space-between; gap: 16px; margin-bottom: 8px; }
.parcours .num { display: inline-flex; align-items: baseline; gap: 10px; }
.parcours b { order: 2; font-size: 24px; }
.parcours small { color: var(--gris); font-size: 14px; }
:is(.parcours li, .quota) > i { display: block; height: 14px; border-radius: 7px; background: var(--brume); overflow: hidden; }
:is(.parcours li, .quota) > i > i { display: block; height: 100%; border-radius: 7px; background: var(--s1); transition: width .6s var(--sortie); }
.quota > i > .plein { background: var(--s2); }
.duo > div { display: grid; align-content: start; gap: 20px; }
.vide { background: var(--brume); }
.liens li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-block: 10px; border-top: 1px solid var(--trait); }
.liens li > div { display: grid; gap: 2px; min-width: 0; }
.liens code { color: var(--gris); font-size: 15px; overflow-wrap: anywhere; }
.sante > div { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; padding-block: 12px; border-bottom: 1px solid var(--trait); }
.sante dd { font-size: 22px; font-weight: 700; }
.mal dd { color: var(--err); }
.annonces { padding: clamp(20px, 3vw, 44px); border-radius: 20px; background: var(--brume); }
form { display: grid; gap: 18px 20px; align-items: start; }
.apercu { display: grid; gap: 8px; }
.apercu .bande { border-radius: 12px; }
.fait { display: inline-flex; align-items: center; gap: 8px; }
.liste li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 32px; padding-block: 18px; border-top: 1px solid var(--trait); }
.liste h3 { overflow-wrap: anywhere; }
.liste .btn { --plein: var(--surface); background: var(--surface); }
.ok { color: var(--ok); }
@media (min-width: 700px) { form { grid-template-columns: 1fr 1fr; } .large { grid-column: 1 / -1; } }
@media (min-width: 1000px) { .page { padding-top: 0; } .tete { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); padding-block: 24px 42px; } .duo { grid-template-columns: 1fr 1fr; } }
@media (max-width: 760px) { .onglets { grid-template-columns: 1fr 1fr; } .onglets button:nth-child(odd) { border-left: 0; } .onglets [aria-pressed="true"] { border-bottom-color: var(--champ); } }
</style>
