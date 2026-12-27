<script setup lang="ts">
/* Type et confidentialité de chaque colonne. On n'envoie que ce qui change. */
const { apercu, occupe, modele = null, essayer } = defineProps<{ apercu: Apercu, occupe: boolean, modele?: Modele | null, oublier: () => Promise<void>, essayer: (f: Formule[], types: Record<string, TypeColonne>) => Promise<FormuleEssayee[]> }>()
const emit = defineEmits<{ continuer: [{ columns: Record<string, TypeColonne>, sensitive: string[], computed: Formule[], remember: boolean }] }>()
const CHOIX = (Object.keys(TYPES) as TypeColonne[]).filter(t => t !== 'empty')

const detectes = () => Object.fromEntries(apercu.columns.map(c => [c.name, c.type]))
const signalees = () => apercu.columns.filter(c => c.sensitive).map(c => c.name)
/* Les choix d'un fichier semblable s'ajoutent à la détection. Une colonne signalée le reste. */
const calculees = ref<Formule[]>(modele?.computed ?? [])
const repris = new Set([...Object.keys(modele?.columns ?? {}), ...modele?.sensitive ?? [], ...calculees.value.map(f => f.name)])
const types = ref({ ...detectes(), ...modele?.columns })
const sensibles = ref([...signalees(), ...modele?.sensitive ?? []])
const rappel = ref(repris.size > 0)
/* Retenir se demande la première fois, puis continue. */
const retenir = ref(!!modele)
function effacer() {
  types.value = detectes()
  sensibles.value = signalees()
  calculees.value = []
  rappel.value = false
}
/* La page prévient avant de perdre un choix fait ici ; une réponse reprise reviendra toute seule. */
const etat = () => JSON.stringify([types.value, sensibles.value, calculees.value.map(f => f.name)])
const depart = etat()
defineExpose({ commence: computed(() => etat() !== depart || !!calcul.value?.commence) })
/* Le serveur a compté ce qui se lit dans chaque type. */
const illisibles = (c: Colonne) => {
  const t = types.value[c.name]
  return t === 'number' || t === 'date' || t === 'boolean' ? c.filled - c.readable[t] : 0
}
const changes = () => Object.fromEntries(apercu.columns.filter(c => types.value[c.name] !== c.type).map(c => [c.name, types.value[c.name]!]))
const actuelles = computed(() => apercu.columns.map(c => ({ name: c.name, type: types.value[c.name]! })))
const calcul = useTemplateRef('calcul')
const continuer = () => emit('continuer', {
  columns: changes(),
  computed: calculees.value,
  sensitive: sensibles.value,
  remember: retenir.value,
})
</script>

<template>
  <form @submit.prevent="continuer">
    <RappelChoix v-if="modele && rappel" class="repris" :modele="modele" :nombre="repris.size" :oublier="async () => { await oublier(); retenir = false; effacer() }" @effacer="effacer" />
    <ul>
      <li v-for="c in apercu.columns" :key="c.name">
        <div class="nom">
          <strong>{{ c.name }}</strong>
          <span class="petit muet num">{{ compter(c.filled, 'case remplie', 'cases remplies') }}, {{ compter(c.distinct, 'valeur différente', 'valeurs différentes') }}</span>
        </div>
        <label v-if="c.type !== 'empty'" class="type" data-aide="type"><span class="cache">Type de {{ c.name }}</span>
          <select v-model="types[c.name]"><option v-for="t in CHOIX" :key="t" :value="t">{{ TYPES[t] }}</option></select>
        </label>
        <span v-else class="muet">Colonne vide</span>
        <label class="sensible" data-aide="sensible"><input v-model="sensibles" type="checkbox" :value="c.name">Sensible<span class="cache"> : {{ c.name }}</span></label>
        <p v-if="illisibles(c)" class="attention petit" role="status">! {{ compter(illisibles(c), 'valeur ne se lit pas ainsi et sera proposée', 'valeurs ne se lisent pas ainsi et seront proposées') }} à la correction.</p>
        <p v-if="rappel && repris.has(c.name)" class="petit muet">Comme la dernière fois.</p>
        <p v-if="c.sensitive && sensibles.includes(c.name)" class="petit muet">Signalée automatiquement. Elle n'est ni analysée ni transmise à l'IA.</p>
      </li>
    </ul>
    <ColonnesCalculees ref="calcul" v-model="calculees" class="calculees" :colonnes="actuelles" :essayer="f => essayer(f, changes())" />
    <div class="fin barre-fixe">
      <p class="muet">Une colonne sensible n'est jamais transmise à l'IA, nom compris.</p>
      <label class="retenir"><input v-model="retenir" type="checkbox">Retenir ces choix pour mon prochain fichier du même modèle</label>
      <button class="btn principal" type="submit" :disabled="occupe">{{ occupe ? 'Envoi…' : 'Continuer' }}</button>
    </div>
  </form>
</template>

<style scoped>
ul { margin: 0; padding: 0; list-style: none; }
li { display: grid; grid-template-columns: minmax(0, 1fr) 190px 130px; gap: 4px 28px; align-items: center; padding-block: 12px; border-top: 1px solid var(--trait); }
.nom { display: grid; }
.nom strong { overflow-wrap: anywhere; }
li > p { grid-column: 1 / -1; }
select { width: 100%; min-height: 44px; padding: 0 10px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; }
.sensible { display: inline-flex; align-items: center; gap: 10px; min-height: 44px; cursor: pointer; }
.repris { margin-bottom: 20px; }
.calculees { margin-block: 24px; }
.retenir { display: inline-flex; align-items: center; gap: 10px; min-height: 44px; cursor: pointer; }
input { width: 20px; height: 20px; margin: 0; accent-color: var(--action); }
.attention { color: var(--att); font-weight: 600; }
.fin { position: sticky; bottom: 0; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px 24px; padding-block: 14px; border-top: 1px solid var(--trait); background: var(--fond); }
@media (max-width: 600px) { li { grid-template-columns: minmax(0, 1fr) auto; } .nom { grid-column: 1 / -1; } }
</style>
