<script setup lang="ts">
/* Une question en français sur le résultat. Le serveur calcule ; la réponse mène au tableau de bord. */
const { adresse, cube, ia = true } = defineProps<{ adresse: string, cube: Cube, ia?: boolean }>()
const emit = defineEmits<{ voir: [{ mesure: string, choix: Choix }] }>()
const { appeler, patienter } = useApi()

const exemples = computed(() => exemplesQuestions(cube))
const micro = useTemplateRef('micro'), champ = useTemplateRef('champ')
const texte = ref(''), occupe = ref(false), dort = ref(false), souci = ref(''), posee = ref('')
const reponse = shallowRef<ReponseQuestion>()
async function demander(q = texte.value) {
  q = q.trim()
  if (occupe.value || q.length < 2) return
  micro.value?.couper()
  texte.value = q
  occupe.value = true
  souci.value = ''
  try {
    const r = await patienter(() => appeler<ReponseQuestion>(adresse, { method: 'POST', body: { question: q } }), oui => dort.value = oui)
    posee.value = q
    reponse.value = propre<ReponseQuestion>(r)
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
const mesure = computed(() => cube.measures.find(m => m.id === reponse.value?.measure) ?? EFFECTIF)
const ecrire = (v: number) => mesure.value.role === 'rate' ? `${nombre(Math.round(v * 1000) / 10)}\u00a0%` : nombre(v, mesure.value.unit)
const filtres = (r: ReponseQuestion): Choix => ({ valeurs: { ...r.filters }, periode: r.between })
/* Les six premières valeurs du classement. Une évolution se lit mieux sur la courbe du tableau de bord. */
const barres = computed(() => {
  const r = reponse.value
  if (!r?.by || r.by === 'period' || r.items.length < 2) return []
  return r.items.slice(0, 6).map(x => ({ i: x.place!, nom: x.label!, valeur: x.value }))
})
const ouvrir = useLignes()
/* Une réponse sur un groupe ouvre ses lignes ; un classement ouvre toutes celles qu'il a comptées. */
const direLignes = () => ouvrir?.({ titre: posee.value, volets: [{ nom: 'Réponse', question: questionDe(cube, mesure.value, filtres(reponse.value!)) }] })
/* Après une réponse, d'autres questions restent à portée de clic. */
const suites = computed(() => (reponse.value?.suggestions?.length ? reponse.value.suggestions : exemples.value).filter(e => e !== posee.value))
const voir = (i?: number) => {
  const r = reponse.value!, choix = filtres(r)
  if (i !== undefined && r.by) choix.valeurs[r.by] = [i]
  emit('voir', { mesure: r.measure!, choix })
}
</script>

<template>
  <section class="question" aria-label="Poser une question sur ce résultat">
    <form @submit.prevent="demander()">
      <label class="champ" for="question">Une question sur ces données ?</label>
      <div class="saisie">
        <input id="question" ref="champ" v-model="texte" type="text" maxlength="300" autocomplete="off" enterkeyhint="send" :placeholder="exemples[0]" aria-describedby="question-aide">
        <BoutonMicro ref="micro" v-model="texte" :disabled="occupe" @fini="champ?.focus()" />
        <button class="btn principal" type="submit" :disabled="occupe || texte.trim().length < 2">{{ dort ? 'Démarrage…' : occupe ? 'Calcul…' : 'Demander' }}</button>
      </div>
      <p id="question-aide" class="petit muet">{{ ia ? 'Le code calcule la réponse. S\'il ne comprend pas vos mots, l\'IA Groq l\'aide : elle reçoit la question, pas les chiffres.' : 'Le code calcule la réponse. L\'IA est désactivée pour cette analyse : rien ne sort du serveur.' }}</p>
    </form>
    <AvisErreur v-model="souci" />
    <div aria-live="polite">
      <Transition name="reponse" mode="out-in">
        <div v-if="reponse" :key="posee" class="reponse">
          <p class="muet petit">{{ posee }}</p>
          <p class="dite">{{ reponse.answer }}</p>
          <template v-if="reponse.status === 'answered'">
            <p class="muet petit">{{ reponse.basis }}<template v-if="reponse.ai"> L'IA a choisi la mesure : vérifiez que c'est la bonne.</template></p>
            <p v-for="n in reponse.notes" :key="n" class="petit note">{{ n }}</p>
            <GrapheBarres v-if="barres.length" :barres="barres" :choix="[]" :ecrire="ecrire" @basculer="voir" />
            <div class="rang">
              <button v-if="ouvrir" class="lien" type="button" @click="direLignes">Voir les lignes</button>
              <button class="lien" type="button" @click="voir()">Voir dans le tableau de bord</button>
            </div>
          </template>
        </div>
      </Transition>
    </div>
    <ul v-if="suites.length" class="exemples" aria-label="Exemples de questions">
      <li v-for="e in suites" :key="e"><button class="lien" type="button" :disabled="occupe" @click="demander(e)">{{ e }}</button></li>
    </ul>
  </section>
</template>

<style scoped>
.question { display: grid; gap: 16px; padding: clamp(18px, 2.4vw, 32px); border-radius: 18px; background: var(--brume); }
form { display: grid; gap: 10px; }
form .champ { font: 700 clamp(20px, 1.6vw, 26px)/1.2 var(--titres); letter-spacing: -.01em; }
.saisie { display: flex; flex-wrap: wrap; gap: 10px; }
.saisie :deep(.micro) { width: 52px; min-height: 52px; border-radius: 12px; background: var(--surface); }
.saisie :deep(.actif) { background: var(--citron); }
input { flex: 1; min-height: 52px; padding: 11px 16px; border: 1px solid var(--champ); border-radius: 12px; background: var(--surface); color: var(--encre); font: inherit; }
input::placeholder { color: var(--gris); }
.saisie .btn { min-height: 52px; }
p { text-align: left; }
.exemples { display: flex; flex-wrap: wrap; gap: 8px; margin: 0; padding: 0; list-style: none; }
.exemples .lien { text-align: left; }
.reponse { display: grid; gap: 10px; justify-items: start; padding: clamp(16px, 2vw, 26px); border-radius: 14px; background: var(--surface); }
.reponse :deep(.barres) { width: min(720px, 100%); margin-left: -8px; }
.dite { max-width: 68ch; font-size: clamp(18px, 1.3vw, 22px); line-height: 1.45; }
.note { color: var(--att); }
.reponse-enter-active { transition: opacity .35s, transform .5s var(--sortie); }
.reponse-leave-active { transition: opacity .12s; }
.reponse-enter-from { opacity: 0; transform: translateY(14px); }
.reponse-leave-to { opacity: 0; }
@media (max-width: 600px) { .saisie .btn { flex: 1 0 100%; } }
</style>
