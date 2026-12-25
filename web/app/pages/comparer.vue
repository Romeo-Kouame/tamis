<script setup lang="ts">
/* Deux analyses côte à côte. Le serveur rapproche les colonnes de même nom et signale ce qui fausse la comparaison. */
import { ArrowLeftRight } from '@lucide/vue'

definePageMeta({ layout: 'prive' })
useSeoMeta({ title: 'Comparer deux analyses', robots: 'noindex' })
const { appeler } = useApi(), route = useRoute(), router = useRouter()

const taches = shallowRef<Tache[]>(), souci = ref('')
async function charger() {
  souci.value = ''
  try {
    const { items } = await appeler<{ items: Tache[] }>('jobs', { query: { limit: '100' } })
    taches.value = items.filter(t => t.status === 'completed')
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
}
onMounted(charger)

/* L'adresse garde les deux choix. */
const choisi = (cle: 'avant' | 'apres') => computed({
  get: () => taches.value?.some(t => t.id === route.query[cle]) ? String(route.query[cle]) : '',
  set: v => void router.replace({ query: { ...route.query, [cle]: v || undefined } }),
})
const avant = choisi('avant'), apres = choisi('apres')
const inverser = () => router.replace({ query: { avant: apres.value || undefined, apres: avant.value || undefined } })
const nom = (t: Tache) => `${t.objective || t.file.name}, le ${dateLongue(t.created_at)}`
const fiche = (id: string) => taches.value?.find(t => t.id === id)

const vue = shallowRef<Comparaison>(), occupe = ref(false), echec = ref('')
let demande = 0
async function comparer() {
  const moi = ++demande
  vue.value = undefined
  echec.value = ''
  if (!avant.value || !apres.value) return
  if (avant.value === apres.value) return echec.value = 'Choisissez deux analyses différentes.'
  occupe.value = true
  try {
    const r = propre<Comparaison>(await appeler(`jobs/${apres.value}/compare`, { method: 'POST', body: { before: avant.value } }))
    if (moi !== demande) return
    vue.value = r
    mesure.value = Math.max(0, r.measures.findIndex((m, i) => i && m.role === 'sum'))
    dimension.value = 0
  }
  catch (e) {
    if (moi === demande) echec.value = texteErreur(e)
  }
  finally {
    if (moi === demande) occupe.value = false
  }
}
watch([avant, apres], comparer)

const mesure = ref(0), dimension = ref(0)
const nomMesure = (m: MesureComparee) => m.role === 'rate' ? lier(`Part « ${m.value ?? 'Oui'} », ${m.label}`) : m.label
const ecrire = (m: MesureComparee, v: number | null) => v === null ? 'aucune valeur' : m.role === 'rate' ? `${nombre(Math.round(v * 1000) / 10)}\u00a0%` : nombre(v, m.unit)
const ecart = (m: MesureComparee, v: number | null) => v === null ? '' : v === 0 ? 'stable' : `${v > 0 ? '+' : ''}${nombre(v)}\u00a0${m.role === 'rate' ? 'points' : '%'}`
const duree = (x: { start: string | null, end: string | null }) => !x.start ? 'sans date' : x.start === x.end ? x.start : `de ${x.start} à ${x.end}`
const UNITES: Record<string, string> = { day: 'jour', week: 'semaine', month: 'mois', quarter: 'trimestre', year: 'an' }
const ETATS = { both: '', new: 'nouveau', gone: 'disparu', hidden_before: 'non détaillé avant', hidden_after: 'non détaillé après' }

const lignes = computed(() => {
  const d = vue.value?.dimensions[dimension.value]
  if (!d) return []
  const cases = d.cells[mesure.value] ?? []
  const tout = d.values.map((v, i) => ({ ...v, avant: cases[i]?.[0] ?? null, apres: cases[i]?.[1] ?? null })).filter(x => x.avant !== null || x.apres !== null)
  return tout.sort((a, b) => (b.apres ?? 0) - (a.apres ?? 0))
})
const bornes = computed(() => {
  const v = lignes.value.flatMap(x => [x.avant ?? 0, x.apres ?? 0]), bas = Math.min(0, ...v), haut = Math.max(0, ...v)
  return { bas, etendue: haut - bas || 1 }
})
const barre = (v: number | null) => {
  const { bas, etendue } = bornes.value, x = v ?? 0
  return { left: `${(Math.min(0, x) - bas) / etendue * 100}%`, width: `${Math.abs(x) / etendue * 100}%` }
}
</script>

<template>
  <div class="w page">
    <div class="tete une">
      <div>
        <h1>Comparer deux analyses</h1>
        <p class="muet">Ce mois-ci contre le mois dernier, une année contre une autre. Tamis rapproche les colonnes qui portent <mark>le même nom</mark>.</p>
      </div>
      <div class="dessin"><SculptureGrains forme="balance" /></div>
    </div>

    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger">Réessayer</button></div>
    <div v-else-if="!taches" role="status"><span class="cache">Chargement des analyses</span><div class="squelette" style="height: 96px" /></div>
    <div v-else-if="taches.length < 2" class="rien">
      <h2>Il faut deux analyses terminées</h2>
      <p>{{ taches.length ? 'Vous en avez une. Envoyez un deuxième fichier avec les mêmes colonnes, par exemple celui du mois précédent.' : 'Envoyez deux fichiers avec les mêmes colonnes, par exemple un par mois.' }}</p>
      <NuxtLink class="btn principal" to="/analyses/nouvelle">Nouvelle analyse</NuxtLink>
    </div>
    <template v-else>
      <form class="choix" @submit.prevent>
        <label class="champ">Référence<select v-model="avant"><option value="">Choisir une analyse</option><option v-for="t in taches" :key="t.id" :value="t.id">{{ nom(t) }}</option></select></label>
        <button class="btn" type="button" :disabled="!avant && !apres" @click="inverser"><ArrowLeftRight :size="20" :stroke-width="1.75" aria-hidden="true" />Inverser</button>
        <label class="champ">À comparer<select v-model="apres"><option value="">Choisir une analyse</option><option v-for="t in taches" :key="t.id" :value="t.id">{{ nom(t) }}</option></select></label>
      </form>

      <p v-if="echec" class="avis erreur" role="alert">{{ echec }}</p>
      <div v-else-if="occupe" role="status"><span class="cache">Comparaison en cours</span><div class="squelette" style="height: 280px" /></div>
      <p v-else-if="!vue" class="muet">Choisissez une référence, puis l'analyse à lui comparer.</p>
      <div v-else class="resultat">
        <section class="bilan" aria-live="polite">
          <h2>{{ vue.summary[0] ?? 'Rien de commun à comparer' }}</h2>
          <p v-for="s in vue.summary.slice(1)" :key="s">{{ s }}</p>
          <p class="muet petit">Référence : {{ fiche(avant)?.file.name }}, {{ duree(vue.before) }}. À comparer : {{ fiche(apres)?.file.name }}, {{ duree(vue.after) }}.</p>
        </section>
        <ul v-if="vue.warnings.length" class="avis attente"><li v-for="a in vue.warnings" :key="a">{{ a }}</li></ul>

        <section>
          <h2>Les chiffres</h2>
          <div class="defile" tabindex="0" role="region" aria-label="Mesures comparées">
            <table>
              <thead><tr><th scope="col">Mesure</th><th scope="col">Référence</th><th scope="col">À comparer</th><th scope="col">Écart</th></tr></thead>
              <tbody>
                <template v-for="(m, i) in vue.measures" :key="i">
                  <tr><th scope="row">{{ nomMesure(m) }}<span v-if="m.role === 'mean'" class="muet petit"> en moyenne</span></th><td class="num">{{ ecrire(m, m.before) }}</td><td class="num">{{ ecrire(m, m.after) }}</td><td class="num"><strong>{{ ecart(m, m.change) || 'non calculable' }}</strong></td></tr>
                  <tr v-if="m.per_period" class="sous"><th scope="row">par {{ UNITES[vue.period!] }}</th><td class="num">{{ ecrire(m, m.per_period.before) }}</td><td class="num">{{ ecrire(m, m.per_period.after) }}</td><td class="num"><strong>{{ ecart(m, m.per_period.change) }}</strong></td></tr>
                </template>
              </tbody>
            </table>
          </div>
        </section>

        <section v-if="vue.dimensions.length">
          <h2>Ce qui a bougé</h2>
          <div class="reglages">
            <label class="champ">Mesure<select v-model.number="mesure"><option v-for="(m, i) in vue.measures" :key="i" :value="i">{{ nomMesure(m) }}</option></select></label>
            <label class="champ">Rangée par<select v-model.number="dimension"><option v-for="(d, i) in vue.dimensions" :key="i" :value="i">{{ d.label }}</option></select></label>
            <p class="legende"><span><i class="a" />Référence</span><span><i class="b" />À comparer</span></p>
          </div>
          <TransitionGroup name="ligne" tag="ul" class="paires">
            <li v-for="(x, i) in lignes" :key="x.label" :style="{ '--retard': `${i / lignes.length * 0.44}s` }">
              <p class="nom">{{ x.label }}<span v-if="ETATS[x.state]" class="etat">{{ ETATS[x.state] }}</span></p>
              <div class="pistes">
                <span class="piste"><i class="a" :style="barre(x.avant)" /></span><span class="num muet">{{ ecrire(vue.measures[mesure]!, x.avant) }}</span>
                <span class="piste"><i class="b" :style="barre(x.apres)" /></span><span class="num">{{ ecrire(vue.measures[mesure]!, x.apres) }}</span>
              </div>
            </li>
          </TransitionGroup>
        </section>

        <p v-if="vue.only_before.length || vue.only_after.length" class="muet">
          Colonnes non comparées :
          <template v-if="vue.only_before.length">{{ vue.only_before.join(', ') }} (référence seulement)</template><template v-if="vue.only_before.length && vue.only_after.length"> ; </template><template v-if="vue.only_after.length">{{ vue.only_after.join(', ') }} (à comparer seulement)</template>.
        </p>
      </div>
    </template>
  </div>
</template>

<style scoped>
.page { display: grid; gap: 32px; padding-block: clamp(32px, 5vw, 64px) 96px; }
.tete { display: grid; align-items: center; gap: 20px; }
.tete > div:first-child { display: grid; gap: 18px; }
.tete p { max-width: 52ch; }
.choix { display: grid; gap: 14px 20px; align-items: end; }
.choix .btn { justify-self: start; }
select { text-overflow: ellipsis; }
.resultat { display: grid; gap: clamp(36px, 4vw, 64px); }
.resultat section { display: grid; gap: 18px; }
.resultat h2 { font-size: clamp(24px, 2.4vw, 38px); }
.bilan { padding: clamp(20px, 3vw, 44px); border-radius: 20px; background: var(--brume); }
.bilan p { font-size: 18px; }
.bilan .petit { font-size: 14px; text-align: left; }
.avis.attente { display: grid; gap: 6px; margin: 0; padding-left: 36px; }
.defile { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 14px 16px 14px 0; border-bottom: 1px solid var(--trait); text-align: right; white-space: nowrap; }
th:first-child { text-align: left; white-space: normal; }
thead th { color: var(--gris); font-weight: 400; }
tbody th { font-weight: 600; }
.sous th { padding-left: 20px; font-weight: 400; color: var(--gris); }
th:last-child, td:last-child { padding-right: 0; }
.reglages { display: flex; flex-wrap: wrap; align-items: end; gap: 14px 20px; }
.reglages .champ { flex: 0 1 280px; }
.legende { display: flex; gap: 20px; margin-left: auto; }
.legende span { display: inline-flex; align-items: center; gap: 8px; }
.legende i { width: 14px; height: 14px; border-radius: 4px; }
/* La référence est hachurée, la nouvelle est pleine : la différence se voit aussi sans la couleur. */
.a { color: var(--gris); background: var(--hachures); box-shadow: inset 0 0 0 1.5px var(--champ); }
.b { background: var(--s1); }
.paires { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; }
.paires li { display: grid; grid-template-columns: minmax(0, 220px) minmax(0, 1fr); gap: 4px 28px; align-items: center; padding-block: 14px; border-bottom: 1px solid var(--trait); }
.nom { font-weight: 600; text-align: left; overflow-wrap: anywhere; }
.etat { display: inline-block; margin-left: 10px; padding: 1px 9px; border-radius: 7px; background: var(--att-f); color: var(--att); font-size: 14px; }
.pistes { display: grid; grid-template-columns: minmax(0, 1fr) minmax(110px, auto); gap: 4px 16px; align-items: center; }
.pistes .num { text-align: right; white-space: nowrap; }
.piste { position: relative; height: 12px; }
.piste i { position: absolute; inset-block: 0; border-radius: 4px; transition: left .5s var(--sortie), width .5s var(--sortie); animation: grandir .66s var(--revele) var(--retard) backwards; }
@keyframes grandir { from { clip-path: inset(0 100% 0 0); } to { clip-path: inset(0); } }
.ligne-move { transition: transform .5s var(--sortie); }
.ligne-enter-from { opacity: 0; }
.ligne-enter-active { transition: opacity .3s; }
.ligne-leave-active { display: none; }
.rien { display: grid; justify-items: start; gap: 16px; padding: clamp(28px, 5vw, 56px); border-radius: 18px; background: var(--brume); }
.rien p { max-width: 58ch; }
@media (min-width: 820px) { .choix { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); } }
@media (min-width: 1000px) { .page { padding-top: 0; } .tete { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); padding-block: 24px 42px; } }
@media (max-width: 700px) { .paires li { grid-template-columns: minmax(0, 1fr); } .legende { margin-left: 0; } .pistes { grid-template-columns: minmax(0, 1fr) minmax(96px, auto); } }
</style>
