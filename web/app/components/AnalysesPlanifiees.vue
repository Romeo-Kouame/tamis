<script setup lang="ts">
/* Une feuille Google relue chaque semaine : la même question, des chiffres neufs, sans rien renvoyer. */
import { CalendarClock, Pause, Play, Plus, Trash2 } from '@lucide/vue'

interface Planification { id: string, name: string, objective: string | null, ai: boolean, weekday: number, next_run: string, last_error: string | null, paused: 'asked' | 'failures' | 'away' | null, created_at: string, last_job: string | null, last_run: string | null }
const JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'], MAX = 3
const RATES: Record<string, string> = {
  sheet_unavailable: 'Google Sheets n\'a pas répondu. Tamis réessaiera la semaine prochaine.',
  too_large: 'Elle est devenue trop lourde pour Tamis.',
}
const { appeler, patienter } = useApi(), route = useRoute(), compte = useCompte()
const liste = ref<Planification[]>(), souci = ref(''), occupe = ref(''), dort = ref(false), section = useTemplateRef('section')
const fenetre = useTemplateRef('fenetre'), confirmation = useTemplateRef('confirmation'), visee = ref<Planification>()
const saisie = reactive({ name: '', url: '', objective: '', weekday: 1, ai: true, consent: false })
onMounted(async () => {
  try {
    liste.value = await appeler<Planification[]>('schedules')
  }
  catch { return /* la page dit déjà la panne ; sans liste, la partie reste cachée */ }
  if (route.hash !== '#planifiees') return
  await nextTick()
  section.value?.scrollIntoView({ block: 'start' })
})
async function agir(quoi: string, action: () => Promise<unknown>) {
  if (occupe.value) return
  occupe.value = quoi
  souci.value = ''
  try {
    await action()
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = ''
  }
}
function ouvrir() {
  Object.assign(saisie, { name: '', url: '', objective: '', weekday: new Date().getDay() || 7, ai: true, consent: false })
  souci.value = ''
  fenetre.value?.ouvrir()
}
const creer = () => agir('creer', async () => {
  if (!estFeuille(saisie.url)) throw new ErreurApi('invalid', 'Collez le lien de partage d\'une feuille Google Sheets. Il commence par https://docs.google.com/spreadsheets/.', 422)
  liste.value!.push(await patienter(() => appeler<Planification>('schedules', { method: 'POST', body: { ...saisie, name: saisie.name.trim(), url: saisie.url.trim(), objective: saisie.objective.trim() } }), oui => dort.value = oui))
  fenetre.value?.fermer()
})
const basculer = (p: Planification) => agir(p.id, async () => {
  const r = await appeler<Planification>(`schedules/${p.id}/pause`, { method: 'POST', body: { paused: !p.paused } })
  liste.value = liste.value!.map(x => x.id === p.id ? r : x)
})
async function demander(p: Planification) {
  visee.value = p
  await nextTick()
  confirmation.value?.ouvrir()
}
async function supprimer() {
  await appeler(`schedules/${visee.value!.id}`, { method: 'DELETE' })
  liste.value = liste.value!.filter(p => p.id !== visee.value!.id)
}
const etat = (p: Planification) => p.paused === 'failures' ? 'Arrêtée : la feuille n\'a pas pu être lue trois fois de suite.'
  : p.paused === 'away' ? 'En pause : vous n\'êtes pas venu depuis deux mois.'
    : p.paused ? 'En pause.' : `Prochaine lecture dans la nuit du ${dateLongue(`${p.next_run}T12:00:00Z`)}.`
</script>

<template>
  <section v-if="liste" id="planifiees" ref="section" class="planifiees" aria-labelledby="titre-planifiees">
    <div class="tete">
      <CalendarClock :size="34" :stroke-width="1.5" aria-hidden="true" />
      <div>
        <h2 id="titre-planifiees">Analyses planifiées</h2>
        <p>Vos ventes sont dans une feuille Google ? Tamis la relit <mark>chaque semaine</mark> et refait l'analyse tout seul. {{ compte?.kind === 'account' ? 'Chacune compte dans vos analyses du jour.' : '' }}</p>
      </div>
      <button class="btn" type="button" :disabled="liste.length >= MAX" @click="ouvrir"><Plus :size="20" :stroke-width="2.25" aria-hidden="true" />Planifier une analyse</button>
    </div>
    <ul v-if="liste.length">
      <li v-for="p in liste" :key="p.id" :class="{ dort: p.paused }">
        <div>
          <h3>{{ p.name }}</h3>
          <p>Chaque {{ JOURS[p.weekday - 1] }}{{ p.objective ? `\u00a0: ${lier(`« ${p.objective} »`)}` : '' }}</p>
          <p class="muet petit">{{ etat(p) }} <NuxtLink v-if="p.last_job" :to="`/analyses/${p.last_job}`">Dernière analyse, le {{ dateLongue(p.last_run!) }}</NuxtLink></p>
          <p v-if="p.last_error && !p.paused" class="rate petit">La dernière fois, {{ p.last_error === 'internal' ? 'Tamis n\'a pas pu lancer l\'analyse' : 'la feuille n\'a pas pu être lue' }}. {{ RATES[p.last_error] ?? 'Vérifiez que la feuille est ouverte à toute personne disposant du lien.' }}</p>
        </div>
        <div class="gestes">
          <button class="btn" type="button" :disabled="!!occupe" @click="basculer(p)"><component :is="p.paused ? Play : Pause" :size="18" :stroke-width="2" aria-hidden="true" />{{ p.paused ? 'Reprendre' : 'Mettre en pause' }}<span class="cache"> : {{ p.name }}</span></button>
          <button class="retirer" type="button" :aria-label="`Supprimer la planification ${p.name}`" @click="demander(p)"><Trash2 :size="20" :stroke-width="1.75" aria-hidden="true" /></button>
        </div>
      </li>
    </ul>
    <AvisErreur v-model="souci" />
    <FenetreModale ref="fenetre" titre="Planifier une analyse" :verrou="occupe === 'creer'">
      <form @submit.prevent="creer">
        <label class="champ">Lien de la feuille Google<input v-model="saisie.url" type="url" inputmode="url" autocomplete="off" required maxlength="2000" placeholder="https://docs.google.com/spreadsheets/d/…" aria-describedby="aide-plan"><span id="aide-plan" class="aide">Elle doit être ouverte à « Tous les utilisateurs disposant du lien ».</span></label>
        <div class="paire">
          <label class="champ">Son nom ici<input v-model="saisie.name" type="text" autocomplete="off" required maxlength="60" placeholder="Ventes de la boutique"></label>
          <label class="champ">Jour de lecture<select v-model.number="saisie.weekday"><option v-for="(j, i) in JOURS" :key="j" :value="i + 1">Chaque {{ j }}</option></select></label>
        </div>
        <label class="champ">Votre question, si vous en avez une<input v-model="saisie.objective" type="text" autocomplete="off" maxlength="500" placeholder="Quels produits font baisser la marge ?"></label>
        <label class="accord"><input v-model="saisie.ai" type="checkbox"><span>Laisser l'intelligence artificielle reformuler les explications</span></label>
        <label class="accord"><input v-model="saisie.consent" type="checkbox" required><span>J'accepte que Tamis garde ce lien, chiffré, et relise la feuille chaque semaine. J'ai le droit d'utiliser ces données.</span></label>
        <p class="petit muet">Les corrections sans risque sont appliquées seules. Celles qui demandent votre avis attendent dans la partie « Qualité ». Sans visite pendant deux mois, la lecture s'arrête.</p>
        <div class="rang fin"><button class="btn" type="button" :disabled="occupe === 'creer'" @click="fenetre?.fermer()">Annuler</button><button class="btn principal" type="submit" :disabled="!!occupe">{{ dort ? 'Démarrage du serveur…' : occupe ? 'Lecture de la feuille…' : 'Planifier' }}</button></div>
      </form>
    </FenetreModale>
    <ConfirmerAction ref="confirmation" titre="Supprimer cette planification ?" :texte="`« ${visee?.name} » ne sera plus relue et son lien est effacé. Les analyses déjà faites restent jusqu'à leur date.`" action="Supprimer" :faire="supprimer" />
  </section>
</template>

<style scoped>
.planifiees { display: grid; gap: 22px; margin-top: 48px; padding: clamp(20px, 2.4vw, 34px); border: 1px solid var(--trait); border-radius: 20px; background: var(--surface); }
.tete { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 14px 22px; }
.tete svg:not(.btn svg) { color: var(--action); }
.tete div { display: grid; gap: 4px; }
h2 { font-size: clamp(21px, 1.8vw, 28px); }
p { max-width: 74ch; text-align: left; }
ul { margin: 0; padding: 0; list-style: none; }
li { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 12px 28px; padding-block: 18px; border-top: 1px solid var(--trait); }
li > div:first-child { display: grid; gap: 3px; }
h3 { font-size: 20px; overflow-wrap: anywhere; }
.dort h3 { color: var(--gris); }
.rate { color: var(--att); }
.gestes { display: flex; align-items: center; gap: 10px; }
.retirer { display: grid; place-items: center; flex: none; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; color: var(--gris); cursor: pointer; }
.retirer:hover { background: var(--err-f); color: var(--err); }
form { display: grid; gap: 16px; }
.paire { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 16px; }
.fin { justify-content: flex-end; }
@media (max-width: 760px) { .tete { grid-template-columns: auto minmax(0, 1fr); } .tete > .btn { grid-column: 1 / -1; } li { grid-template-columns: minmax(0, 1fr); } .gestes .btn { width: auto; } }
</style>
