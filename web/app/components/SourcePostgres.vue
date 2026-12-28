<script setup lang="ts">
/* Une table d'une base PostgreSQL devient un fichier. Les identifiants restent dans cette fenêtre : fermée, elle les oublie. */
import { ShieldCheck, TriangleAlert } from '@lucide/vue'

const emit = defineEmits<{ fichier: [fichier: File], annuler: [] }>()
const { direct } = useApi()
const VIDE: AccesBase = { host: '', port: 5432, database: '', user: '', password: '' }
const acces = ref({ ...VIDE }), confiance = ref(false), demande = ref(false)
const souci = ref(''), occupe = ref(false), dort = ref(false)
const base = shallowRef<TablesBase>(), choix = ref(-1), colonnes = ref<string[]>([]), cherche = ref('')
const table = computed(() => base.value?.tables[choix.value])
const montrees = computed(() => (base.value?.tables ?? []).map((t, i) => ({ t, i })).filter(({ t }) => t.name.toLowerCase().includes(cherche.value.trim().toLowerCase())))
const personnelle = (nom: string) => PERSONNEL.test(simple(nom).replace(/[_\W]+/g, ' '))
const complet = computed(() => !!(acces.value.host.trim() && acces.value.database.trim() && acces.value.user.trim() && acces.value.password))

/* L'adresse complète, collée dans le premier champ, remplit les autres. Elle contient un mot de passe : le champ se vide aussitôt. */
function remplir(e: ClipboardEvent) {
  const lue = lireAdresseBase(e.clipboardData?.getData('text/plain') ?? '')
  if (!lue) return
  e.preventDefault()
  acces.value = lue
}
async function faire<T>(action: () => Promise<T>): Promise<T | undefined> {
  if (occupe.value) return
  occupe.value = true
  souci.value = ''
  try {
    return await action()
  }
  catch (e) {
    if (e instanceof ErreurApi && e.code === 'postgres_certificate') demande.value = true
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = dort.value = false
  }
}
const corps = () => ({ ...acces.value, host: acces.value.host.trim(), database: acces.value.database.trim(), user: acces.value.user.trim(), trust: confiance.value })
async function relier() {
  const r = await faire(async () => await (await direct('postgres/tables', corps(), oui => dort.value = oui)).json() as TablesBase)
  if (!r) return
  base.value = r
  choisir(r.tables.length === 1 ? 0 : -1)
  await nextTick()
  titre.value?.focus()
}
const titre = useTemplateRef('titre')
function choisir(i: number) {
  choix.value = i
  // Un nom ou un téléphone ne sert pas à l'analyse : ces colonnes ne partent que si la personne le demande.
  const c = base.value!.tables[i]?.columns ?? [], utiles = c.filter(x => !personnelle(x.name))
  colonnes.value = (utiles.length ? utiles : c).map(x => x.name)
}
async function lire() {
  const t = table.value
  if (!t || !colonnes.value.length) return
  const f = await faire(async () => enFichier(await direct('postgres/table', { ...corps(), schema: t.schema, table: t.name, columns: t.columns.map(c => c.name).filter(c => colonnes.value.includes(c)) }, oui => dort.value = oui), 'base.csv'))
  if (!f) return
  acces.value = { ...VIDE }
  emit('fichier', f)
}
</script>

<template>
  <form v-if="!base" class="boite" @submit.prevent="relier">
    <p>Collez l'adresse de votre base dans le premier champ : elle remplit tous les autres. Elle commence par <code>postgresql://</code>.</p>
    <div class="deux large">
      <label class="champ">Serveur<input v-model="acces.host" required maxlength="253" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="db.exemple.com" @paste="remplir"></label>
      <label class="champ">Port<input v-model.number="acces.port" required type="number" inputmode="numeric" min="1024" max="65535"></label>
    </div>
    <label class="champ">Nom de la base<input v-model="acces.database" required maxlength="63" autocomplete="off" autocapitalize="off" spellcheck="false"></label>
    <div class="deux">
      <label class="champ">Utilisateur<input v-model="acces.user" required maxlength="63" autocomplete="off" autocapitalize="off" spellcheck="false"></label>
      <label class="champ">Mot de passe<input v-model="acces.password" required type="password" maxlength="500" autocomplete="new-password"></label>
    </div>
    <label v-if="demande" class="accord"><input v-model="confiance" type="checkbox"><span>Je connais ce serveur. Continuer même si son certificat n'est pas reconnu : la connexion reste chiffrée.</span></label>
    <p class="garde petit"><ShieldCheck :size="20" :stroke-width="1.75" aria-hidden="true" /><span><b>Tamis</b> ne fait que lire, et n'enregistre jamais ces identifiants : ils sont oubliés dès la fin de la lecture.</span></p>
    <details>
      <summary>Créer un compte qui ne peut que lire</summary>
      <p class="petit">Plus sûr que votre compte habituel. Exécutez ces lignes dans votre base, avec votre propre mot de passe.</p>
      <figure><pre><code>{{ compteLecture(acces.database.trim() || undefined) }}</code></pre><BoutonCopier :texte="compteLecture(acces.database.trim() || undefined)" /></figure>
    </details>
    <AvisErreur v-model="souci" />
    <div class="rang"><button class="btn principal" type="submit" :disabled="occupe || !complet">{{ dort ? 'Démarrage du serveur…' : occupe ? 'Connexion…' : 'Voir les tables' }}</button><button class="btn" type="button" @click="emit('annuler')">Annuler</button></div>
  </form>

  <form v-else class="boite" @submit.prevent="lire">
    <h3 ref="titre" tabindex="-1">{{ base.tables.length ? 'Quelle table analyser ?' : 'Aucune table à lire' }}</h3>
    <p v-if="!base.tables.length">Ce compte ne voit aucune table. Donnez-lui le droit de lire, puis réessayez.</p>
    <p v-if="base.can_write" class="avis attente petit avertir"><TriangleAlert :size="20" :stroke-width="1.75" aria-hidden="true" /><span>Ce compte peut aussi modifier votre base. <b>Tamis</b> ne le fera pas, mais un compte de lecture serait plus sûr.</span></p>
    <label v-if="base.tables.length > 8" class="champ">Chercher une table<input v-model="cherche" type="search" autocomplete="off"></label>
    <fieldset v-if="base.tables.length" class="tables">
      <legend class="cache">Tables</legend>
      <label v-for="{ t, i } in montrees" :key="i" :class="{ pris: choix === i }"><input type="radio" name="table" :checked="choix === i" @change="choisir(i)"><span><strong>{{ t.name }}</strong><span class="muet petit">{{ t.schema === 'public' ? '' : `${t.schema}, ` }}{{ compter(t.columns.length, 'colonne') }}{{ t.rows ? `, environ ${compter(t.rows, 'ligne')}` : '' }}</span></span></label>
      <p v-if="!montrees.length" class="muet">Aucune table de ce nom.</p>
    </fieldset>
    <p v-if="base.more" class="muet petit">Seules les {{ base.tables.length }} premières tables sont listées.</p>
    <fieldset v-if="table" class="colonnes">
      <legend>Colonnes à lire</legend>
      <label v-for="c in table.columns" :key="c.name"><input v-model="colonnes" type="checkbox" :value="c.name">{{ c.name }}</label>
      <p v-if="table.columns.some(c => personnelle(c.name) && !colonnes.includes(c.name))" class="muet petit">Les colonnes qui désignent des personnes sont décochées : <b>Tamis</b> n'en a pas besoin.</p>
    </fieldset>
    <AvisErreur v-model="souci" />
    <div class="rang"><button v-if="base.tables.length" class="btn principal" type="submit" :disabled="occupe || !table || !colonnes.length">{{ occupe ? 'Lecture…' : 'Lire cette table' }}</button><button class="btn" type="button" :disabled="occupe" @click="base = undefined">Revenir</button></div>
  </form>
</template>

<style scoped>
.boite { display: grid; gap: 18px; }
.boite p { text-align: left; }
.deux { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.large { grid-template-columns: minmax(0, 1fr) 104px; }
.garde, .avertir { display: grid; grid-template-columns: 20px minmax(0, 1fr); gap: 10px; }
.garde svg { color: var(--ok); }
code { font-family: var(--mono); font-size: .92em; }
summary { display: flex; align-items: center; min-height: 44px; font-weight: 650; cursor: pointer; }
summary::before { content: "+"; width: 20px; }
[open] > summary::before { content: "−"; }
figure { margin: 10px 0 0; padding: 14px 6px 4px 16px; border-radius: 12px; background: var(--brume); }
pre { margin: 0; overflow-x: auto; font-size: 13px; line-height: 1.6; }
h3 { outline: none; }
fieldset { display: grid; gap: 8px; margin: 0; padding: 0; border: 0; }
legend { margin-bottom: 8px; padding: 0; font-weight: 600; }
.tables { max-height: 300px; padding: 2px; overflow-y: auto; }
.tables label { display: flex; align-items: center; gap: 14px; min-height: 58px; padding: 8px 16px; border-radius: 12px; box-shadow: inset 0 0 0 1px var(--champ); cursor: pointer; }
.tables label > span { display: grid; }
.tables strong { overflow-wrap: anywhere; }
.pris { background: var(--brume); box-shadow: inset 0 0 0 2px var(--action) !important; }
.colonnes { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 16px; }
.colonnes legend, .colonnes p { grid-column: 1 / -1; }
.colonnes label { display: flex; align-items: center; gap: 10px; min-height: 44px; cursor: pointer; overflow-wrap: anywhere; }
:is(.tables, .colonnes) input { flex: none; width: 20px; height: 20px; margin: 0; accent-color: var(--action); }
@media (max-width: 480px) { .deux:not(.large) { grid-template-columns: minmax(0, 1fr); } }
</style>
