<script setup lang="ts">
const { corrections: toutes, colonnes, action = undefined, occupe = false, modele = null, oublier = undefined } = defineProps<{
  corrections: Correction[], colonnes: string[], action?: string, occupe?: boolean
  /** Réponses d'un fichier semblable, et de quoi les oublier. Sans elles, la case « Retenir » disparaît : c'est la démo. */
  modele?: Modele | null, oublier?: () => Promise<void>
}>()
const emit = defineEmits<{ appliquer: [Reponses, boolean] }>()
const sures = computed(() => toutes.filter(c => c.safe))
const risquees = computed(() => toutes.filter(c => !c.safe))
/* Aucun choix n'est coché d'avance, sauf ceux que le visiteur a retenus d'un fichier semblable. */
const repris = computed(() => risquees.value.filter(c => modele?.corrections[c.id]))
const reponses = ref<Record<string, boolean>>(Object.fromEntries(repris.value.map(c => [c.id, modele!.corrections[c.id]!.accept])))
const methodes = ref<Record<string, number>>(Object.fromEntries(repris.value.map(c => [c.id, Math.max(0, c.options.findIndex(o => o.method === modele!.corrections[c.id]!.method))])))
const rappel = ref(repris.value.length > 0), retenir = ref(!!modele)
function effacer() {
  reponses.value = {}
  methodes.value = {}
  rappel.value = false
}
const reste = computed(() => risquees.value.filter(c => !(c.id in reponses.value)).length)
const appliquer = () => emit('appliquer', Object.fromEntries(risquees.value.map((c) => {
  const accept = reponses.value[c.id] === true, method = c.options[methodes.value[c.id] ?? 0]?.method
  return [c.id, { accept, ...(accept && method && { method }) }]
})), retenir.value)
/* La page prévient avant de perdre des réponses non envoyées. */
const etat = () => JSON.stringify([reponses.value, methodes.value])
const depart = etat()
defineExpose({ commence: computed(() => etat() !== depart) })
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
    <CarteFichier class="carte" :corrections="toutes" :colonnes="colonnes" :reponses="reponses" />
    <h2>{{ risquees.length ? 'À valider' : 'Rien à valider' }}</h2>
    <p v-if="risquees.length" class="muet">Ces corrections changent le sens des données. Tamis ne les applique jamais sans votre accord.</p>
    <p v-else class="muet">Aucune correction ne change le sens de vos données. Vous pouvez lancer l'analyse.</p>
    <div class="rang bulles"><MotAide mot="nettoyer" pastille>Pourquoi nettoyer&nbsp;?</MotAide><MotAide v-if="risquees.length" mot="repondre" pastille>Comment répondre&nbsp;?</MotAide></div>
    <RappelChoix v-if="modele && oublier && rappel" class="repris" :modele="modele" :nombre="repris.length" :oublier="async () => { await oublier!(); retenir = false; effacer() }" @effacer="effacer" />
    <ol v-if="risquees.length" class="liste">
      <li v-for="c in risquees" :key="c.id" :class="{ oui: reponses[c.id] === true, non: reponses[c.id] === false }">
        <div class="quoi">
          <h3>{{ c.title }}</h3>
          <p class="muet">{{ c.reason }}</p>
          <MotAide v-if="estMot(c.kind)" class="pourquoi" :mot="c.kind" pastille>Pourquoi, et que choisir&nbsp;?<span class="cache"> {{ c.title }}</span></MotAide>
          <p v-if="rappel && modele?.corrections[c.id]" class="petit muet">Comme la dernière fois : {{ modele.corrections[c.id]!.accept ? 'acceptée' : 'refusée' }}.</p>
          <fieldset v-if="c.options.length > 1">
            <legend class="cache">Méthode</legend>
            <label v-for="(o, i) in c.options" :key="o.method" :data-aide="estMot(o.method) ? o.method : undefined"><input type="radio" :name="c.id" :checked="(methodes[c.id] ?? 0) === i" @change="methodes[c.id] = i"> {{ o.label }}</label>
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

    <details v-if="sures.length">
      <summary>{{ sures.length > 1 ? `${sures.length} corrections sans risque, appliquées automatiquement` : 'Une correction sans risque, appliquée automatiquement' }}</summary>
      <dl><div v-for="c in sures" :key="c.id"><dt><MotAide :mot="c.kind">{{ c.title }}</MotAide></dt><dd class="muet">{{ c.reason }}</dd></div></dl>
    </details>

    <label v-if="oublier && risquees.length" class="retenir"><input v-model="retenir" type="checkbox">Retenir ces choix pour mon prochain fichier du même modèle</label>
    <div class="barre-action">
      <p v-if="risquees.length" role="status">
        <span class="progres" aria-hidden="true"><i :style="{ transform: `scaleX(${1 - reste / risquees.length})` }" /></span>
        {{ reste ? `${reste} ${reste > 1 ? 'réponses attendues' : 'réponse attendue'}` : 'Toutes les réponses sont données' }}
      </p>
      <button v-if="risquees.length" class="btn" type="button" :disabled="!reste || occupe" @click="toutRefuser">Tout refuser</button>
      <button class="btn principal" type="button" :disabled="!!reste || occupe" @click="appliquer">{{ occupe ? 'Envoi…' : action ?? (risquees.length ? 'Appliquer et analyser' : 'Analyser') }}</button>
    </div>
  </div>
</template>

<style scoped>
/* La carte reste visible pendant les réponses : on voit les grains tomber. */
.carte { position: sticky; top: calc(var(--nav) + var(--repere)); z-index: 3; margin-bottom: 36px; padding-block: 16px 12px; background: var(--fond); border-bottom: 1px solid var(--trait); }
h2 { font-size: clamp(26px, 3vw, 36px); margin-bottom: 8px; }
.bulles { gap: 8px; margin-top: 14px; }
.pourquoi { justify-self: start; }
.liste { margin-block: 20px; }
.liste > li { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr) auto; gap: 16px 32px; align-items: center; padding-block: 26px; border-top: 1px solid var(--trait); scroll-margin-top: 40px; }
.quoi { display: grid; gap: 6px; }
h3 { font-size: 19px; line-height: 1.3; }
fieldset { display: flex; flex-wrap: wrap; gap: 0 20px; margin: 0; padding: 0; border: 0; }
label { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; cursor: pointer; }
input { width: 18px; height: 18px; margin: 0; accent-color: var(--action); }
.exemples { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; }
.exemples li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 10px; }
.exemples li > .petit { flex: none; width: 82px; }
s, .exemples strong { transition: color .3s, opacity .3s; overflow-wrap: anywhere; }
s { color: var(--gris); }
.oui strong { color: var(--ok); }
.oui s { font-weight: 400; }
.non strong { color: var(--gris); font-weight: 400; }
.non s { color: var(--encre); font-weight: 700; text-decoration: none; }
.choix { display: flex; gap: 8px; }
.choix .btn { width: 104px; padding: 0; }
.choix .btn[aria-pressed="true"] { background: var(--encre); border-color: var(--encre); color: var(--fond); }
.repris { margin-top: 20px; }
summary { min-height: 48px; display: flex; align-items: center; font-weight: 600; cursor: pointer; }
summary::before { content: "+"; width: 20px; }
[open] > summary::before { content: "−"; }
dl div { padding-block: 10px; border-top: 1px solid var(--trait); }
dt { font-weight: 600; }
.barre-action { position: sticky; bottom: 0; z-index: 3; display: flex; align-items: center; gap: 12px; margin-top: 24px; padding-block: 14px; background: var(--fond); border-top: 1px solid var(--trait); }
.barre-action p { margin-right: auto; }
.progres { display: block; width: 180px; height: 6px; margin-bottom: 4px; border-radius: 3px; background: var(--trait); overflow: hidden; }
.progres i { display: block; height: 100%; background: var(--action); transform-origin: left; transition: transform .3s var(--sortie); }
@media (max-width: 600px), (max-height: 700px) { .carte { position: static; } }
@media (max-width: 960px) { .liste > li { grid-template-columns: minmax(0, 1fr); } .choix .btn { flex: 1; } }
@media (max-width: 600px) { .barre-action { flex-wrap: wrap; } .barre-action p { width: 100%; } .barre-action .btn { flex: 1; width: auto; padding: 0 10px; } .progres { width: 100%; } }
</style>
