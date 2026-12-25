<script setup lang="ts">
const { corrections: toutes } = defineProps<{ corrections: Correction[] }>()
const emit = defineEmits<{ appliquer: [] }>()
const sures = computed(() => toutes.filter(c => c.safe))
const risquees = computed(() => toutes.filter(c => !c.safe))
/* Aucun choix n'est coché d'avance. */
const reponses = ref<Record<string, boolean>>({})
const methodes = ref<Record<string, number>>({})
const reste = computed(() => risquees.value.filter(c => !(c.id in reponses.value)).length)
function toutRefuser() {
  for (const c of risquees.value) reponses.value[c.id] ??= false
}
const apres = (c: Correction, suggestion: string | null) => {
  const option = c.options[methodes.value[c.id] ?? 0]
  if (option?.method === 'remove_row' || c.id === 'duplicates') return 'ligne supprimée'
  return (option?.value ?? suggestion) || 'vide'
}
const montrer = (c: Correction) => c.examples.filter((e, i, t) => t.findIndex(x => x.value === e.value) === i).slice(0, 3)
</script>

<template>
  <div>
    <h2>À valider</h2>
    <p class="muet">Ces corrections changent le sens des données. Tamis ne les applique jamais sans votre accord.</p>
    <ol class="liste">
      <li v-for="c in risquees" :key="c.id" :class="{ oui: reponses[c.id] === true, non: reponses[c.id] === false }">
        <div class="quoi">
          <h3>{{ c.title }}</h3>
          <p>{{ c.reason }}</p>
          <fieldset v-if="c.options.length > 1">
            <legend class="cache">Méthode</legend>
            <label v-for="(o, i) in c.options" :key="o.method"><input type="radio" :name="c.id" :checked="(methodes[c.id] ?? 0) === i" @change="methodes[c.id] = i"> {{ o.label }}</label>
          </fieldset>
        </div>
        <ul class="exemples num">
          <li v-for="e in montrer(c)" :key="e.row">
            <span class="muet petit">Ligne {{ nombre(e.row) }}</span>
            <s v-if="e.value">{{ e.value }}</s><span v-else-if="c.id !== 'duplicates'" class="muet">vide</span><span v-else class="muet">copie de la ligne {{ e.suggestion }}</span>
            <span aria-hidden="true">→</span><span class="cache">devient</span><strong>{{ apres(c, e.suggestion) }}</strong>
          </li>
        </ul>
        <div class="choix" role="group" :aria-label="c.title">
          <button class="btn" type="button" :aria-pressed="reponses[c.id] === false" @click="reponses[c.id] = false">Refuser</button>
          <button class="btn" type="button" :aria-pressed="reponses[c.id] === true" @click="reponses[c.id] = true">Accepter</button>
        </div>
      </li>
    </ol>

    <details>
      <summary>{{ sures.length }} corrections sans risque, appliquées automatiquement</summary>
      <dl><div v-for="c in sures" :key="c.id"><dt>{{ c.title }}</dt><dd class="muet">{{ c.reason }}</dd></div></dl>
    </details>

    <div class="barre-action">
      <p role="status">
        <span class="progres" aria-hidden="true"><i :style="{ transform: `scaleX(${1 - reste / risquees.length})` }" /></span>
        {{ reste ? `${reste} ${reste > 1 ? 'réponses attendues' : 'réponse attendue'}` : 'Toutes les réponses sont données' }}
      </p>
      <button class="btn" type="button" :disabled="!reste" @click="toutRefuser">Tout refuser</button>
      <button class="btn principal" type="button" :disabled="!!reste" @click="emit('appliquer')">Appliquer et analyser</button>
    </div>
  </div>
</template>

<style scoped>
h2 { font-size: 24px; line-height: 1.2; margin-bottom: 6px; }
.liste { display: grid; gap: 12px; margin-block: 20px; }
.liste > li { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr) auto; gap: 16px 32px; align-items: center; padding: 20px; border: 1px solid var(--trait); border-radius: 14px; background: var(--surface); transition: border-color .3s; }
.liste > li.oui, .liste > li.non { border-color: var(--champ); }
.quoi { display: grid; gap: 6px; }
h3 { font-size: 18px; line-height: 1.3; }
.quoi p { color: var(--gris); }
fieldset { display: flex; flex-wrap: wrap; gap: 0 20px; margin: 0; padding: 0; border: 0; }
label { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; cursor: pointer; }
input { width: 18px; height: 18px; margin: 0; accent-color: var(--action); }
.exemples { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; }
.exemples li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 10px; }
.exemples li > .petit { flex: none; width: 82px; }
s, .exemples strong { transition: color .3s, opacity .3s; overflow-wrap: anywhere; }
s { color: var(--gris); }
.oui strong { color: var(--ok); }
.oui s { opacity: .55; }
.non strong { opacity: .4; font-weight: 400; }
.non s { color: var(--encre); font-weight: 700; text-decoration: none; }
.choix { display: flex; gap: 8px; }
.choix .btn { width: 104px; padding: 0; }
.choix .btn[aria-pressed="true"] { background: var(--encre); border-color: var(--encre); color: var(--fond); }
summary { min-height: 48px; display: flex; align-items: center; font-weight: 600; cursor: pointer; }
summary::before { content: "+"; width: 20px; }
[open] > summary::before { content: "−"; }
dl div { padding-block: 10px; border-top: 1px solid var(--trait); }
dt { font-weight: 600; }
.barre-action { position: sticky; bottom: 0; z-index: 3; display: flex; align-items: center; gap: 12px; margin-top: 24px; padding-block: 14px; background: var(--fond); border-top: 1px solid var(--trait); }
.barre-action p { margin-right: auto; }
.progres { display: block; width: 180px; height: 6px; margin-bottom: 4px; border-radius: 3px; background: var(--trait); overflow: hidden; }
.progres i { display: block; height: 100%; background: var(--action); transform-origin: left; transition: transform .3s var(--sortie); }
@media (max-width: 960px) { .liste > li { grid-template-columns: minmax(0, 1fr); } .choix .btn { flex: 1; } }
@media (max-width: 600px) { .barre-action { flex-wrap: wrap; } .barre-action p { width: 100%; } .barre-action .btn { flex: 1; width: auto; padding: 0 10px; } .progres { width: 100%; } }
</style>
