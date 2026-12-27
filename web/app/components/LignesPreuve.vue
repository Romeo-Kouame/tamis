<script setup lang="ts">
/* Les lignes qui donnent un chiffre, dans une fenêtre. Le chiffre est recalculé sur ces lignes : c'est la preuve. */
import { X } from '@lucide/vue'

const { cube, lire } = defineProps<{ cube: Cube, lire: (q: QuestionLignes) => Promise<PageLignes> }>()
const PAR_PAGE = 50
const boite = useTemplateRef('boite'), id = useId()
const demande = shallowRef<DemandeLignes | null>(null), volet = ref(0), ordre = ref<Ordre>('file')
const page = shallowRef<PageLignes | null>(null), souci = ref(''), occupe = ref(false)
const question = computed(() => demande.value?.volets[volet.value]?.question)
const mesure = computed(() => cube.measures.find(m => m.id === question.value?.measure) ?? EFFECTIF)
const colonnes = cube.rows?.columns ?? []
/* La colonne qui fait le chiffre se remarque. « m7 » lit la colonne 7. */
const visee = computed(() => mesure.value === EFFECTIF ? -1 : colonnes.findIndex(c => c.id === `c${mesure.value.id.slice(1).split('_')[0]}`))

let tour = 0
async function charger(suite = false) {
  const ici = ++tour
  occupe.value = true
  souci.value = ''
  if (!suite) page.value = null
  try {
    const r = await lire({ ...question.value!, order: ordre.value, offset: suite ? page.value!.rows.length : 0, limit: PAR_PAGE })
    if (ici === tour) page.value = suite ? { ...r, rows: [...page.value!.rows, ...r.rows] } : r
  }
  catch (e) {
    if (ici === tour) souci.value = e instanceof ErreurApi && e.code === 'no_rows' ? 'Cette analyse date d\'avant cette fonction. Relancez-la avec le même fichier pour voir ses lignes.' : texteErreur(e)
  }
  finally {
    if (ici === tour) occupe.value = false
  }
}
async function ouvrir(d: DemandeLignes) {
  demande.value = d
  volet.value = d.volets.length - 1
  ordre.value = 'file'
  await nextTick()
  boite.value?.showModal()
  await charger()
}
defineExpose({ ouvrir })
const fermer = () => {
  tour++
  demande.value = null
  page.value = null
}
/* Une décision compare souvent des moyennes : le total seul ne la prouverait pas. */
const parLigne = computed(() => {
  const p = page.value, m = mesure.value
  return p && p.value !== null && p.filled > 1 && m.role === 'sum' && m !== EFFECTIF ? ecrireMesure({ ...m, role: 'mean' }, p.value / p.filled) : null
})
const resultat = computed(() => {
  const p = page.value, m = mesure.value
  if (!p) return ''
  const lignes = compter(p.total, 'ligne')
  if (m === EFFECTIF || p.value === null || !p.total) return p.total ? `${lignes}.` : ''
  const quoi = { sum: `le total de « ${m.label} »`, mean: `la moyenne de « ${m.label} »`, rate: `la part « ${m.value} » de « ${m.label} »` }[m.role]
  return lier(`${p.total > 1 ? `Ces ${lignes} donnent` : 'Cette ligne donne'} ${quoi} : `)
})
</script>

<template>
  <dialog ref="boite" :aria-labelledby="id" @close="fermer" @click.self="boite?.close()">
    <template v-if="demande">
      <div class="tete">
        <div>
          <h2 :id="id">{{ demande.titre }}</h2>
          <p role="status"><template v-if="page?.total">{{ resultat }}<strong v-if="mesure !== EFFECTIF && page.value !== null" class="num">{{ ecrireMesure(mesure, page.value) }}</strong><template v-if="parLigne !== null">, soit <strong class="num">{{ parLigne }}</strong> par ligne en moyenne</template></template><template v-else-if="occupe">Recherche des lignes…</template></p>
        </div>
        <button class="btn" type="button" autofocus @click="boite?.close()"><X :size="20" aria-hidden="true" /><span>Fermer</span></button>
      </div>
      <div class="rang choix">
        <div v-if="demande.volets.length > 1" class="volets" role="group" aria-label="Quelles lignes">
          <button v-for="(v, i) in demande.volets" :key="v.nom" type="button" :aria-pressed="volet === i" @click="volet = i; charger()">{{ v.nom }}</button>
        </div>
        <label v-if="mesure !== EFFECTIF && mesure.role !== 'rate'">Ordre
          <select v-model="ordre" @change="charger()"><option value="file">Du fichier</option><option value="high">Les plus grandes d'abord</option><option value="low">Les plus petites d'abord</option></select>
        </label>
      </div>
      <div class="corps">
        <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger()">Réessayer</button></div>
        <div v-else-if="!page" class="squelette" aria-hidden="true" />
        <p v-else-if="!page.total" class="avis">Aucune ligne ici : le chiffre vaut zéro parce que le fichier ne contient rien pour cette sélection.</p>
        <template v-else>
          <CadreTableau seul :nom="demande.titre" hauteur="none">
            <table>
              <thead><tr><th scope="col">Ligne</th><th v-for="(c, i) in colonnes" :key="c.id" scope="col" :class="{ num: c.type === 'number', visee: i === visee }">{{ c.name }}</th></tr></thead>
              <tbody><tr v-for="l in page.rows" :key="l[0] as number"><th scope="row" class="num">{{ l[0] }}</th><td v-for="(c, i) in colonnes" :key="c.id" :class="{ num: c.type === 'number', visee: i === visee, muet: l[i + 1] === null }">{{ ecrireCase(l[i + 1]!) }}</td></tr></tbody>
            </table>
          </CadreTableau>
          <button v-if="page.rows.length < page.total" class="btn plus" type="button" :disabled="occupe" @click="charger(true)">{{ occupe ? 'Chargement…' : `Voir ${Math.min(PAR_PAGE, page.total - page.rows.length)} lignes de plus` }}</button>
        </template>
      </div>
      <p class="petit muet">Après nettoyage. « Ligne » est son numéro dans votre fichier, titres compris.<template v-if="cube.rows?.hidden.length">{{ ' ' }}{{ cube.rows.hidden.length > 1 ? 'Colonnes personnelles masquées' : 'Colonne personnelle masquée' }} : {{ cube.rows.hidden.join(', ') }}.</template></p>
    </template>
  </dialog>
</template>

<style scoped>
dialog { width: min(1240px, calc(100vw - 24px)); max-width: none; height: fit-content; max-height: calc(100dvh - 24px); padding: clamp(16px, 2vw, 28px); border: 0; border-radius: 20px; background: var(--surface); color: var(--encre); }
dialog[open] { display: grid; grid-template-rows: auto auto minmax(0, 1fr) auto; gap: 14px; animation: parait .24s var(--sortie); }
dialog::backdrop { background: #0b0d20a6; }
.tete { display: flex; align-items: start; justify-content: space-between; gap: 16px; }
.tete h2 { font-size: clamp(20px, 2vw, 28px); }
.tete p { min-height: 1.6em; margin-top: 6px; font-size: 18px; text-align: left; }
.tete .btn { flex: none; width: auto; }
.choix:empty { display: none; }
.volets { display: flex; flex-wrap: wrap; gap: 4px; padding: 4px; border-radius: 12px; background: var(--brume); }
.volets button { min-height: 44px; padding: 0 16px; border: 0; border-radius: 9px; background: none; font-weight: 600; cursor: pointer; }
.volets [aria-pressed="true"] { background: var(--surface); box-shadow: inset 0 0 0 1px var(--champ); }
label { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; }
select { min-height: 44px; padding: 0 10px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; font-weight: 400; }
.corps { display: grid; align-content: start; gap: 14px; overflow: auto; min-height: min(220px, 40dvh); }
/* Un seul défilement : celui du corps, pour que les titres du tableau restent en vue. */
.corps :deep(.defile) { overflow: visible; border-radius: 0; }
.corps :deep(.defile :is(th, td)) { padding: 10px 18px; }
.corps :deep(.visee) { background: color-mix(in oklab, var(--action) 12%, var(--surface)); font-weight: 650; }
.squelette { height: 240px; }
.plus { justify-self: start; position: sticky; left: 0; }
@keyframes parait { from { opacity: 0; transform: translateY(12px) scale(.98); } }
@media (max-width: 600px) { .tete .btn { padding: 0 14px; } .tete .btn span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); } .corps :deep(.defile :is(th, td)) { padding: 10px 12px; } label { width: 100%; } select { flex: 1; } }
</style>
