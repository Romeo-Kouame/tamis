<script setup lang="ts">
/* Une colonne de plus, écrite comme dans un tableur. Le serveur essaie la formule sur les premières lignes avant de l'accepter. */
import { Calculator, X } from '@lucide/vue'

const { colonnes, essayer } = defineProps<{ colonnes: { name: string, type: TypeColonne }[], essayer: (f: Formule[]) => Promise<FormuleEssayee[]> }>()
const liste = defineModel<Formule[]>({ required: true })
const ouvert = ref(!!liste.value.length), nom = ref(''), formule = ref(''), genre = ref<boolean>()
const souci = ref(''), occupe = ref(false), essais = ref<Record<string, FormuleEssayee>>({})
const champ = useTemplateRef('champ'), premier = useTemplateRef('premier')
const idees = computed(() => proposerFormules(colonnes).filter(i => !liste.value.some(f => f.name === i.name)))
const utiles = computed(() => [...colonnes.filter(c => c.type !== 'empty'), ...liste.value])
const plein = computed(() => liste.value.length >= MAX_CALCULEES)

async function ouvrir() {
  ouvert.value = true
  await nextTick()
  premier.value?.focus()
}
/* Le nom d'une colonne se place là où est le curseur. */
async function inserer(texte: string) {
  const c = champ.value!, de = c.selectionStart ?? formule.value.length, a = c.selectionEnd ?? de
  formule.value = formule.value.slice(0, de) + texte + formule.value.slice(a)
  await nextTick()
  c.focus()
  c.setSelectionRange(de + texte.length, de + texte.length)
}
function reprendre(i: IdeeFormule) {
  nom.value = i.name
  formule.value = i.formula
  genre.value = i.total ?? undefined
  champ.value?.focus()
}
async function ajouter() {
  if (occupe.value || plein.value || !nom.value.trim() || !formule.value.trim()) return
  occupe.value = true
  souci.value = ''
  const f: Formule = { name: nom.value.trim(), formula: formule.value.trim(), ...genre.value !== undefined && { total: genre.value } }
  try {
    const r = (await essayer([...liste.value, f])).at(-1)!
    if (r.message) {
      souci.value = lier(r.message)
      champ.value?.focus()
      champ.value?.setSelectionRange(r.at, formule.value.length)
      return
    }
    essais.value[f.name] = r
    liste.value = [...liste.value, r.kind === 'number' ? { ...f, total: r.total } : f]
    nom.value = formule.value = ''
    genre.value = undefined
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
/* Des formules déjà retenues montrent elles aussi un exemple. */
onMounted(async () => {
  if (!liste.value.length) return
  const r = await essayer(liste.value).catch(() => [])
  for (const e of r) essais.value[e.name] = e
})
const additionner = (f: Formule, total: boolean) => liste.value = liste.value.map(x => x === f ? { ...x, total } : x)
const exemple = (e: FormuleEssayee) => e.examples.slice(0, 3).map(([ligne, v]) => `ligne ${nombre(ligne)} : ${ecrireCase(v)}`).join(' ; ')
defineExpose({ commence: computed(() => !!(nom.value.trim() || formule.value.trim())) })
</script>

<template>
  <section class="calcul" aria-labelledby="titre-calcul">
    <div class="tete">
      <Calculator :size="24" :stroke-width="1.75" aria-hidden="true" />
      <div><h2 id="titre-calcul">Colonnes calculées</h2><p class="muet">Une marge, un délai, une tranche d'âge : <b>Tamis</b> la calcule sur chaque ligne et l'analyse comme les autres.</p></div>
      <button v-if="!ouvert" class="btn" type="button" @click="ouvrir">Ajouter une colonne</button>
    </div>

    <ul v-if="liste.length" class="faites">
      <li v-for="f in liste" :key="f.name">
        <div>
          <strong>{{ f.name }}</strong> <code>= {{ f.formula }}</code>
          <p v-if="essais[f.name]?.examples.length" class="muet petit num">{{ exemple(essais[f.name]!) }}</p>
          <p v-if="essais[f.name]?.message" class="erreur petit">{{ lier(essais[f.name]!.message!) }}</p>
        </div>
        <label v-if="essais[f.name]?.kind === 'number'" class="genre"><span class="cache">{{ f.name }} : </span><select :value="f.total ? 'oui' : 'non'" @change="additionner(f, ($event.target as HTMLSelectElement).value === 'oui')"><option value="oui">Se totalise</option><option value="non">Se moyenne</option></select></label>
        <button class="retirer" type="button" :aria-label="`Retirer ${f.name}`" @click="liste = liste.filter(x => x !== f)"><X :size="20" :stroke-width="2" aria-hidden="true" /></button>
      </li>
    </ul>

    <div v-if="ouvert && !plein" class="saisie">
      <div v-if="idees.length" class="idees"><p class="petit muet">Avec vos colonnes, vous pourriez ajouter</p><div class="rang"><button v-for="i in idees" :key="i.name" class="lien" type="button" :title="i.pourquoi" @click="reprendre(i)">{{ i.name }}</button></div></div>
      <div class="champs">
        <label class="champ">Nom de la colonne<input ref="premier" v-model="nom" maxlength="60" autocomplete="off" placeholder="Marge" @keydown.enter.prevent="ajouter"></label>
        <label class="champ">Formule<input ref="champ" v-model="formule" class="formule" maxlength="300" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="[Montant] - [Coût]" aria-describedby="aide-formule" @keydown.enter.prevent="ajouter"></label>
        <button class="btn principal" type="button" :disabled="occupe || !nom.trim() || !formule.trim()" @click="ajouter">{{ occupe ? 'Essai…' : 'Ajouter' }}</button>
      </div>
      <div id="aide-formule" class="citer"><p class="petit muet">Cliquez sur une colonne pour la placer dans la formule</p><div><button v-for="c in utiles" :key="c.name" type="button" @click="inserer(citer(c.name))">{{ c.name }}</button></div></div>
      <details>
        <summary>Ce qu'on peut écrire</summary>
        <dl><div v-for="f in FONCTIONS" :key="f.ecrire"><dt><code>{{ f.ecrire }}</code></dt><dd>{{ f.quoi }}</dd></div></dl>
      </details>
      <AvisErreur v-model="souci" />
    </div>
    <p v-else-if="plein" class="muet petit">Cinq colonnes calculées au maximum : retirez-en une pour en ajouter une autre.</p>
  </section>
</template>

<style scoped>
.calcul { display: grid; gap: 18px; padding: clamp(18px, 2.4vw, 28px); border-radius: 18px; background: var(--brume); }
.tete { display: grid; grid-template-columns: 24px minmax(0, 1fr) auto; gap: 6px 16px; align-items: center; }
.tete > svg { align-self: start; margin-top: 3px; color: var(--action); }
.tete p { text-align: left; }
h2 { font-size: 22px; }
.faites { display: grid; margin: 0; padding: 0; list-style: none; }
.faites li { display: grid; grid-template-columns: minmax(0, 1fr) auto 44px; gap: 8px 14px; align-items: center; padding-block: 10px; border-top: 1px solid var(--trait); text-align: left; }
code { font-family: var(--mono); font-size: .92em; overflow-wrap: anywhere; }
.retirer { display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; cursor: pointer; }
.retirer:hover { background: var(--marque); }
select { min-height: 44px; padding: 0 10px; border: 1px solid var(--champ); border-radius: 10px; background: var(--surface); color: var(--encre); font: inherit; }
.saisie { display: grid; gap: 16px; }
.idees, .citer { display: grid; gap: 6px; }
.idees .rang { gap: 8px; }
.champs { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 2fr) auto; gap: 14px; align-items: end; }
.formule { font-family: var(--mono) !important; }
.citer > div { display: flex; flex-wrap: wrap; gap: 8px; max-height: 148px; overflow-y: auto; }
.citer button { min-height: 40px; padding: 0 12px; border: 1px solid var(--champ); border-radius: 9px; background: var(--surface); font-size: 15px; cursor: pointer; transition: border-color .15s, background .15s; }
.citer button:hover { border-color: var(--action); background: var(--marque); }
summary { display: flex; align-items: center; min-height: 44px; font-weight: 650; cursor: pointer; }
summary::before { content: "+"; width: 20px; }
[open] > summary::before { content: "−"; }
dl > div { display: grid; grid-template-columns: minmax(0, 270px) minmax(0, 1fr); gap: 2px 20px; padding-block: 8px; border-top: 1px solid var(--trait); }
@media (max-width: 700px) { .tete { grid-template-columns: 24px minmax(0, 1fr); } .tete .btn { grid-column: 1 / -1; } .champs, dl > div { grid-template-columns: minmax(0, 1fr); } .faites li { grid-template-columns: minmax(0, 1fr) 44px; } .faites li > div { grid-column: 1; } .genre { grid-row: 2; } .retirer { grid-area: 1 / 2; } }
</style>
