<script setup lang="ts">
/* « Et si ? » : on règle un prix, un coût ou des quantités ; les totaux du fichier se recalculent aussitôt. Le scénario est gardé dans l'adresse. */
import { RotateCcw } from '@lucide/vue'

const { cube, depart = null } = defineProps<{ cube: Cube, depart?: { dimension: string, valeur: string } | null }>()
const adresse = defineModel<string | undefined>('scenario')

const LEVIERS: Record<Levier, { nom: string, aide: string }> = {
  prix: { nom: 'Prix de vente', aide: 'Plus cher ou moins cher' },
  cout: { nom: 'Coûts', aide: 'Achat, transport, tout ce qui sépare les ventes de la marge' },
  quantite: { nom: 'Quantités', aide: 'Votre hypothèse : vendre plus, vendre moins, ou arrêter' },
}
const connu = lireScenario(cube, adresse.value)
const dimension = ref(connu?.dimension ?? depart?.dimension ?? cube.dimensions[0]!.id)
const roles = ref<Roles>(connu?.roles ?? devinerRoles(cube))
const reglages = ref<Record<number, Reglage>>(connu?.reglages ?? {})

const d = computed(() => cube.dimensions.find(x => x.id === dimension.value)!)
const bases = computed(() => basesDe(cube, dimension.value, roles.value))
const resultat = computed(() => resultatDe(cube, roles.value)!)
const leviers = computed(() => leviersDe(roles.value))
/* D'abord ce qui est déjà réglé, sinon ce qui va le plus mal. Null : toutes les valeurs à la fois. */
const pire = () => bases.value.at(-1)?.i ?? null
const cible = ref<number | null>(Object.keys(reglages.value).map(Number)[0] ?? bases.value.find(b => b.nom === depart?.valeur)?.i ?? pire())
const visee = computed(() => bases.value.find(b => b.i === cible.value))
const reglage = computed(() => reglages.value[cible.value ?? bases.value[0]?.i ?? 0] ?? NEUTRE)

const lignes = computed(() => bases.value.map((b) => {
  const r = reglages.value[b.i], apres = simuler(b, r)
  return { ...b, apres, change: !neutre(r), dit: r ? direReglage(r) : '' }
}))
const avant = computed(() => bases.value.reduce((s, b) => s + b.valeur, 0))
const apres = computed(() => lignes.value.reduce((s, l) => s + l.apres, 0))
const touche = computed(() => lignes.value.some(l => l.change))
const ecart = computed(() => apres.value - avant.value)
const ecrire = (v: number) => nombre(v, resultat.value.unite)
const signer = (v: number) => `${v > 0 ? '+' : ''}${ecrire(v)}`
const part = computed(() => avant.value > 0 ? ` (${pourcent(Math.round(ecart.value / avant.value * 1000) / 10).replace('.', ',')})` : '')

/* Les barres gardent la même échelle avant et après. */
const echelle = computed(() => {
  const v = lignes.value.flatMap(l => [l.valeur, l.apres]), bas = Math.min(0, ...v), haut = Math.max(0, ...v)
  return { bas, etendue: haut - bas || 1 }
})
const place = (v: number) => (v - echelle.value.bas) / echelle.value.etendue * 100
const barre = (v: number) => ({ left: `${place(Math.min(0, v))}%`, width: `${Math.abs(v) / echelle.value.etendue * 100}%` })

const seuil = computed(() => {
  const b = visee.value
  if (!b || !leviers.value.includes('prix') || reglage.value.quantite === -100) return null
  const p = equilibre(b, reglage.value)
  // À l'entier supérieur : au prix proposé, on ne perd plus rien.
  return p !== null && p > 0 && p <= BORNES.prix[1] ? { exact: p, prix: Math.ceil(p) } : null
})
const supportee = computed(() => visee.value ? perteSupportee(visee.value, reglage.value) : null)
const incompletes = computed(() => bases.value.reduce((s, b) => s + b.incompletes, 0))
const impossible = computed(() => bases.value.some(b => b.ventes !== null && b.cout !== null && b.cout < 0))

function regler(suite: Partial<Reglage>) {
  const r = { ...reglage.value, ...suite }
  if (cible.value === null) reglages.value = Object.fromEntries(bases.value.map(b => [b.i, { ...r }]))
  else reglages.value = { ...reglages.value, [cible.value]: r }
}
const garder = () => adresse.value = ecrireScenario({ dimension: dimension.value, roles: roles.value, reglages: reglages.value })
function poser(suite: Partial<Reglage>) {
  regler(suite)
  garder()
}
function vider() {
  reglages.value = {}
  garder()
}
watch(dimension, () => {
  vider()
  cible.value = pire()
})
function attribuer(role: keyof Roles, id: string) {
  const suite = { ...roles.value, [role]: id || null }
  // Une colonne ne tient qu'un rôle, et une marge connue rend le coût inutile.
  for (const autre of Object.keys(suite) as (keyof Roles)[]) if (autre !== role && suite[autre] === suite[role]) suite[autre] = null
  if (suite.marge) suite.cout = null
  if (!suite.ventes && !suite.marge && !suite.cout) return
  roles.value = suite
  vider()
}
const ROLES: [keyof Roles, string][] = [['ventes', 'Ventes'], ['marge', 'Marge'], ['cout', 'Coût']]
const nomDe = (id: string | null) => cube.measures.find(m => m.id === id)?.label
const formule = computed(() => {
  const { ventes, marge, cout } = roles.value
  if (ventes && marge) return lier(`Les coûts sont l'écart entre « ${nomDe(ventes)} » et « ${nomDe(marge)} ». Marge simulée = (ventes × prix − coûts × coût) × quantités.`)
  if (ventes && cout) return lier(`La marge est l'écart entre « ${nomDe(ventes)} » et « ${nomDe(cout)} ». Marge simulée = (ventes × prix − coûts × coût) × quantités.`)
  return lier(`Le total de « ${resultat.value.nom} » suit ${ventes ? 'le prix et les quantités' : 'les quantités'}, sans autre effet. Pour simuler une marge, il faut une colonne de ventes et une colonne de marge ou de coût.`)
})
const valeurLevier = (l: Levier) => l === 'quantite' && reglage.value.quantite === -100 ? 'Arrêt' : pourcent(reglage.value[l])
</script>

<template>
  <div class="simulateur">
    <div class="intro">
      <h2>Et si vous changiez quelque chose ?</h2>
      <p>Réglez un prix, un coût ou des quantités : Tamis refait le calcul sur <mark>vos ventes passées</mark>. Ce n'est pas une prévision : il ne sait pas comment vos clients réagiraient.</p>
    </div>

    <div class="bilan" :class="{ mieux: touche && ecart > 0, moins: touche && ecart < 0 }">
      <p class="nom">{{ resultat.nom }}&nbsp;: {{ touche ? 'total après vos changements' : 'total du fichier' }}</p>
      <p class="grand num"><NombreAnime :key="`${roles.ventes}${roles.marge}${roles.cout}`" :valeur="apres" :ecrire="ecrire" /></p>
      <p class="num" role="status">{{ touche ? `${ecart ? signer(ecart) + part : 'Aucun écart'}, contre ${ecrire(avant)} aujourd'hui` : 'Aucun changement pour le moment' }}</p>
    </div>

    <div class="corps">
      <section class="reglages" aria-label="Réglages">
        <div class="choix">
          <label v-if="cube.dimensions.length > 1" class="champ">Agir par
            <select v-model="dimension"><option v-for="x in cube.dimensions" :key="x.id" :value="x.id">{{ x.label }}</option></select>
          </label>
          <label class="champ">{{ d.label }}
            <select v-model="cible">
              <option v-for="b in bases" :key="b.i" :value="b.i">{{ b.nom }}</option>
              <option :value="null">Toutes les valeurs</option>
            </select>
          </label>
        </div>
        <div v-for="l in leviers" :key="l" class="levier">
          <label :for="`levier-${l}`">{{ LEVIERS[l].nom }}</label>
          <output class="num" :class="{ change: reglage[l] }">{{ valeurLevier(l) }}</output>
          <input
            :id="`levier-${l}`" type="range" :min="BORNES[l][0]" :max="BORNES[l][1]" step="1" :value="reglage[l]" :aria-valuetext="valeurLevier(l)" :aria-describedby="`aide-${l}`"
            :style="{ '--p': `${(reglage[l] - BORNES[l][0]) / (BORNES[l][1] - BORNES[l][0]) * 100}%`, '--z': `${-BORNES[l][0] / (BORNES[l][1] - BORNES[l][0]) * 100}%` }"
            @input="regler({ [l]: +($event.target as HTMLInputElement).value })" @change="garder"
          >
          <p :id="`aide-${l}`" class="muet petit">{{ LEVIERS[l].aide }}</p>
        </div>
        <p v-if="seuil" class="avis">{{ visee!.nom }} ne perd plus rien à partir de <strong class="num">+{{ nombre(Math.round(seuil.exact * 10) / 10) }}&nbsp;%</strong> de prix{{ reglage.cout ? ', avec ces coûts' : '' }}.</p>
        <p v-else-if="supportee" class="avis">Avec ce réglage, {{ visee!.nom }} peut perdre jusqu'à <strong class="num">{{ nombre(Math.floor(supportee * 10) / 10) }}&nbsp;%</strong> de ses quantités sans gagner moins qu'aujourd'hui.</p>
        <div class="rang">
          <button v-if="seuil && reglage.prix !== seuil.prix" class="btn" type="button" @click="poser({ prix: seuil.prix })">Prix à {{ pourcent(seuil.prix) }}</button>
          <button v-if="cible !== null && reglage.quantite !== -100" class="btn" type="button" @click="poser({ quantite: -100 })">Tout arrêter</button>
          <button v-if="touche" class="lien" type="button" @click="vider"><RotateCcw :size="18" :stroke-width="2" aria-hidden="true" />Tout remettre à zéro</button>
        </div>
      </section>

      <section class="effet" :aria-label="`${resultat.nom} par ${d.label.toLowerCase()}`">
        <p class="legende petit"><span><i class="avant" />Aujourd'hui</span><span><i class="apres" />Après</span></p>
        <ul>
          <li v-for="l in lignes" :key="l.i">
            <button type="button" :aria-pressed="cible === l.i" @click="cible = l.i">
              <span class="nom">{{ l.nom }}</span>
              <span class="num valeur"><s v-if="l.change" class="muet petit"><span class="cache">Avant : </span>{{ ecrire(l.valeur) }}</s><span class="cache">{{ l.change ? 'Après : ' : '' }}</span><strong>{{ ecrire(l.apres) }}</strong></span>
              <span v-if="l.change" class="dit petit">{{ l.dit }}</span>
              <span class="piste" aria-hidden="true">
                <i class="avant" :style="barre(l.valeur)" />
                <i class="apres" :class="{ perte: l.apres < 0, change: l.change }" :style="barre(l.apres)" />
                <b v-if="echelle.bas < 0" :style="{ left: `${place(0)}%` }" />
              </span>
            </button>
          </li>
        </ul>
      </section>
    </div>

    <p v-if="impossible" class="avis attente">Avec ces colonnes, certains coûts seraient négatifs. Vérifiez ci-dessous que les bonnes colonnes sont choisies.</p>
    <p v-if="incompletes" class="avis attente">{{ compter(incompletes, 'ligne') }} n'{{ incompletes > 1 ? 'ont' : 'a' }} pas toutes les valeurs nécessaires : le résultat est approché.</p>
    <details>
      <summary>Comment c'est calculé</summary>
      <p>{{ formule }}</p>
      <p>Les autres valeurs ne bougent pas : un client qui n'achète plus un produit n'est pas compté comme achetant autre chose.</p>
      <div class="choix">
        <label v-for="[role, nom] in ROLES" :key="role" class="champ">{{ nom }}
          <select :value="roles[role] ?? ''" @change="attribuer(role, ($event.target as HTMLSelectElement).value)">
            <option value="">{{ role === 'cout' && roles.marge ? 'Déduit de la marge' : 'Aucune colonne' }}</option>
            <option v-for="m in additives(cube)" :key="m.id" :value="m.id">{{ m.label }}</option>
          </select>
        </label>
      </div>
    </details>
  </div>
</template>

<style scoped>
.simulateur { display: grid; gap: 28px; }
.intro { display: grid; gap: 12px; }
.intro p { max-width: 68ch; font-size: 18px; }
.bilan { display: grid; gap: 4px; padding: clamp(18px, 3vw, 32px) clamp(20px, 3.4vw, 40px); border-radius: 18px; background: var(--brume); transition: background .3s, color .3s; }
.bilan.mieux { background: var(--citron); color: var(--sur-citron); }
.bilan.moins { background: var(--err-f); color: var(--err); }
.bilan p, .levier p, .reglages .avis { text-align: left; }
.bilan .nom { font-weight: 600; }
.grand { font-family: var(--titres); font-weight: 800; font-size: clamp(34px, 5.4vw, 72px); line-height: 1.05; letter-spacing: -.03em; text-align: left; }
.corps { display: grid; gap: 32px clamp(32px, 5vw, 80px); }
.reglages { display: grid; align-content: start; gap: 22px; }
.choix { display: flex; flex-wrap: wrap; gap: 12px 16px; }
.choix .champ { flex: 1 1 150px; }
.levier { display: grid; grid-template-columns: 1fr auto; align-items: baseline; gap: 2px 12px; }
.levier label { font-weight: 600; }
.levier output { font-family: var(--titres); font-weight: 800; font-size: 24px; letter-spacing: -.02em; color: var(--gris); }
.levier output.change { color: var(--action); }
.levier > :is(input, p) { grid-column: 1 / -1; }
/* La piste se remplit depuis zéro, vers la gauche ou vers la droite. */
input[type=range] { appearance: none; width: 100%; height: 44px; margin: 0; background: none; cursor: grab; touch-action: pan-y; }
input[type=range]:active { cursor: grabbing; }
input[type=range]::-webkit-slider-runnable-track { height: 8px; border-radius: 8px; background: linear-gradient(90deg, transparent min(var(--p), var(--z)), var(--action) 0 max(var(--p), var(--z)), transparent 0), var(--trait); }
input[type=range]::-moz-range-track { height: 8px; border-radius: 8px; background: linear-gradient(90deg, transparent min(var(--p), var(--z)), var(--action) 0 max(var(--p), var(--z)), transparent 0), var(--trait); }
input[type=range]::-webkit-slider-thumb { appearance: none; width: 28px; height: 28px; margin-top: -10px; border: 4px solid var(--fond); border-radius: 50%; background: var(--action); box-shadow: 0 0 0 1.5px var(--action); }
input[type=range]::-moz-range-thumb { width: 20px; height: 20px; border: 4px solid var(--fond); border-radius: 50%; background: var(--action); box-shadow: 0 0 0 1.5px var(--action); }
.effet { display: grid; align-content: start; gap: 8px; }
.legende { display: flex; gap: 20px; padding-inline: 10px; }
.legende span { display: inline-flex; align-items: center; gap: 8px; }
.legende i { width: 22px; height: 10px; border-radius: 3px; }
ul { margin: 0; padding: 0; list-style: none; }
.effet button { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 6px 14px; width: 100%; padding: 12px 10px; border: 0; border-radius: 12px; background: none; text-align: left; cursor: pointer; transition: background .15s; }
.effet button:hover { background: color-mix(in oklab, var(--brume) 60%, transparent); }
.effet button[aria-pressed="true"] { background: var(--brume); }
.effet .nom { font-weight: 600; }
.dit { grid-column: 1 / -1; margin-top: -6px; font-weight: 600; color: var(--action); }
.valeur { display: flex; flex-wrap: wrap; justify-content: flex-end; align-items: baseline; gap: 0 10px; }
.piste { grid-column: 1 / -1; position: relative; height: 22px; }
.piste i { position: absolute; min-width: 2px; border-radius: 4px; }
i.avant { border: 1.5px solid var(--champ); background: none; }
i.apres { background: var(--s1); }
.piste .avant { inset-block: 0; }
.piste .apres { inset-block: 5px; transition: left .35s var(--sortie), width .35s var(--sortie), background .2s; }
.piste .apres.perte { background: var(--s2); }
.piste b { position: absolute; inset-block: -4px; width: 1.5px; background: var(--champ); }
details { padding-top: 8px; border-top: 1px solid var(--trait); }
details > :not(summary) { max-width: 70ch; margin-top: 12px; }
summary { min-height: 44px; display: flex; align-items: center; color: var(--gris); cursor: pointer; }
summary::before { content: "+"; width: 20px; font-weight: 700; }
[open] > summary::before { content: "−"; }
@media (min-width: 900px) {
  .simulateur { gap: 40px; }
  .corps { grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr); }
}
/* Sur un petit écran, le total reste en vue pendant qu'on déplace un curseur. */
@media (max-width: 899px) and (min-height: 560px) {
  .bilan { position: sticky; top: calc(var(--nav) + var(--repere) + 8px); z-index: 4; box-shadow: 0 14px 30px -20px #0b0f3a; }
}
</style>
