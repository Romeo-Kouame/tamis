<script setup lang="ts">
/* Ce que la personne vise, comparé à ce fichier. Dans la démo, l'objectif reste dans la page et disparaît avec elle. */
import { CircleCheck, CircleDashed, Flag, Minus, Target, X } from '@lucide/vue'

const { cube, garder } = defineProps<{ cube: Cube, garder: boolean }>()
const { appeler } = useApi()
const objectifs = ref<Objectif[]>([]), pret = ref(!garder), souci = ref('')
onMounted(async () => {
  if (!garder) return
  // Sans réponse, le tableau de bord s'ouvre quand même : l'objectif est un plus.
  objectifs.value = await appeler<Objectif[]>('goals').catch(() => [])
  pret.value = true
})
const suivis = computed(() => objectifs.value.flatMap((o) => {
  const s = suivreObjectif(cube, o)
  return s ? [{ o, s }] : []
}))
const ailleurs = computed(() => objectifs.value.length - suivis.value.length)

const mesures = computed(() => [...cube.measures, EFFECTIF])
const DUREES: { id: Duree, nom: string }[] = [
  ...(cube.days ? [{ id: 'month' as const, nom: 'Par mois' }, { id: 'week' as const, nom: 'Par semaine' }, { id: 'day' as const, nom: 'Par jour' }, { id: 'year' as const, nom: 'Par an' }] : []), { id: 'file', nom: 'Sur tout le fichier' },
]
const boite = useTemplateRef('boite')
const quoi = ref(''), sens = ref<1 | -1>(1), chiffre = ref(''), duree = ref<Duree>('file'), occupe = ref(false)
const mesure = computed(() => mesures.value.find(m => m.id === quoi.value) ?? mesures.value[0]!)
const actuel = computed(() => rythmeActuel(cube, mesure.value, duree.value))
function ouvrir() {
  quoi.value = mesures.value[0]!.id
  // Une durée que ce fichier couvre au moins une fois en entier.
  duree.value = DUREES.find(d => rythmeActuel(cube, mesures.value[0]!, d.id))?.id ?? 'file'
  sens.value = 1
  chiffre.value = ''
  boite.value?.ouvrir()
}
async function fixer() {
  if (occupe.value) return
  const lu = lireChiffre(chiffre.value)
  if (lu === null) return souci.value = 'Écrivez un nombre, par exemple 5 000 000.'
  const m = mesure.value, target = m.role === 'rate' ? lu / 100 : lu
  if (m.role === 'rate' && (lu < 0 || lu > 100)) return souci.value = 'Une part va de 0 à 100 %.'
  const demande = { measure: m.label.slice(0, 100), value: m.value, per: duree.value, direction: sens.value, target }
  occupe.value = true
  try {
    const o = garder ? await appeler<Objectif>('goals', { method: 'POST', body: demande }) : { id: `${m.id}-${duree.value}`, ...demande }
    const place = objectifs.value.findIndex(x => x.id === o.id)
    objectifs.value = place < 0 ? [...objectifs.value, o] : objectifs.value.with(place, o)
    boite.value?.fermer()
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
async function retirer(o: Objectif) {
  try {
    if (garder) await appeler(`goals/${o.id}`, { method: 'DELETE' })
    objectifs.value = objectifs.value.filter(x => x.id !== o.id)
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
}
/* La barre s'arrête un peu après l'objectif : le trait, lui, reste à la même place d'une ligne à l'autre. */
const PLEINE = 1.25
const largeur = (part: number) => `${Math.min(1, part / PLEINE) * 100}%`
const DERNIERES = 12
</script>

<template>
  <section v-if="pret" class="objectifs" :class="{ vide: !suivis.length }" aria-labelledby="titre-objectifs">
    <div class="tete">
      <Target :size="24" :stroke-width="1.75" aria-hidden="true" />
      <div>
        <h2 id="titre-objectifs">Vos objectifs</h2>
        <p v-if="!suivis.length" class="muet">Fixez un chiffre à atteindre : {{ garder ? 'il sera comparé à ce fichier, puis à chacun des suivants.' : 'il sera comparé à ces ventes. Dans la démo, rien n\'est gardé.' }}</p>
      </div>
      <button class="btn" type="button" @click="ouvrir"><Flag :size="19" :stroke-width="2" aria-hidden="true" />Fixer un objectif</button>
    </div>
    <ul v-if="suivis.length">
      <li v-for="{ o, s } in suivis" :key="o.id" :class="s.atteint === null ? 'inconnu' : s.atteint ? 'atteint' : 'manque'">
        <component :is="s.atteint === null ? Minus : s.atteint ? CircleCheck : CircleDashed" class="signe" :size="26" :stroke-width="2" aria-hidden="true" />
        <div class="dit">
          <h3>{{ s.titre }}</h3>
          <p><strong>{{ s.atteint === null ? 'Pas encore mesurable' : s.atteint ? 'Atteint' : 'Pas atteint' }}.</strong> {{ lier(s.detail) }}</p>
          <div v-if="s.part !== null" class="piste" aria-hidden="true"><i :style="{ width: largeur(s.part) }" /><b :style="{ left: largeur(1) }" /></div>
        </div>
        <div class="fin">
          <strong class="num">{{ s.valeur }}</strong>
          <span v-if="s.periodes.length > 1" class="suite" aria-hidden="true"><i v-for="p in s.periodes.slice(-DERNIERES)" :key="p.debut" :class="{ plein: p.atteint }" /></span>
        </div>
        <button class="retirer" type="button" :aria-label="`Retirer l'objectif ${s.titre}`" @click="retirer(o)"><X :size="20" :stroke-width="2" aria-hidden="true" /></button>
      </li>
    </ul>
    <p v-if="ailleurs" class="muet petit">{{ ailleurs > 1 ? `${ailleurs} autres objectifs visent` : 'Un autre objectif vise' }} une colonne absente de ce fichier.</p>
    <AvisErreur v-if="!occupe" v-model="souci" />

    <FenetreModale ref="boite" titre="Fixer un objectif">
      <form class="boite" @submit.prevent="fixer">
        <label class="champ">Ce que vous suivez<select v-model="quoi"><option v-for="m in mesures" :key="m.id" :value="m.id">{{ optionMesure(m) }}</option></select></label>
        <label class="champ">Sur quelle durée<select v-model="duree"><option v-for="d in DUREES" :key="d.id" :value="d.id">{{ d.nom }}</option></select></label>
        <div class="cible">
          <label class="champ">Sens<select v-model.number="sens"><option :value="1">Au moins</option><option :value="-1">Au plus</option></select></label>
          <label class="champ">Chiffre visé{{ mesure.role === 'rate' ? ', en %' : mesure.unit ? `, en ${mesure.unit.toUpperCase()}` : '' }}<input v-model="chiffre" required inputmode="decimal" autocomplete="off" maxlength="30" aria-describedby="aide-objectif"></label>
        </div>
        <p id="aide-objectif" class="muet petit">{{ actuel ? `En ce moment : ${ecrireMesure(mesure, actuel.valeur)} ${PAR_DUREE[duree]}${actuel.sur > 1 ? `, en moyenne sur ${actuel.sur} périodes entières` : ''}.` : 'Ce fichier ne couvre pas encore cette durée en entier.' }}</p>
        <p v-if="garder" class="petit">Tamis garde le nom de la colonne et ce chiffre, jusqu'à ce que vous les retiriez ou un an après votre dernière visite.</p>
        <p v-else class="petit">Dans la démo, cet objectif disparaît quand vous quittez la page.</p>
        <div class="rang"><button class="btn principal" type="submit" :disabled="occupe || !chiffre.trim()">{{ occupe ? 'Envoi…' : 'Fixer cet objectif' }}</button><button class="btn" type="button" @click="boite?.fermer()">Annuler</button></div>
      </form>
    </FenetreModale>
  </section>
</template>

<style scoped>
.objectifs { display: grid; gap: 8px; margin-bottom: 28px; padding: clamp(16px, 2vw, 24px); border: 1px solid var(--trait); border-radius: 18px; background: var(--surface); }
.tete { display: grid; grid-template-columns: 24px minmax(0, 1fr) auto; gap: 8px 14px; align-items: center; }
.tete > svg { color: var(--action); }
.tete p, li p { text-align: left; }
h2 { font-size: 22px; }
h3 { font-size: 18px; }
ul { margin: 0; padding: 0; list-style: none; }
li { display: grid; grid-template-columns: 26px minmax(0, 1fr) auto 44px; gap: 6px 14px; align-items: center; padding-block: 14px; border-top: 1px solid var(--trait); }
.signe { align-self: start; }
.atteint .signe { color: var(--ok); }
.manque .signe { color: var(--att); }
.inconnu .signe { color: var(--gris); }
.dit { display: grid; gap: 4px; }
.piste { position: relative; height: 10px; margin-top: 6px; border-radius: 5px; background: var(--trait); }
.piste i { display: block; height: 100%; border-radius: 5px; background: var(--action); transition: width .5s var(--sortie); }
.piste b { position: absolute; top: -4px; bottom: -4px; width: 3px; border-radius: 2px; background: var(--encre); }
.fin { display: grid; justify-items: end; gap: 8px; }
.fin strong { font: 800 clamp(20px, 2vw, 28px)/1.1 var(--titres); letter-spacing: -.02em; text-align: right; }
.suite { display: flex; gap: 4px; }
.suite i { width: 10px; height: 10px; border: 2px solid var(--champ); border-radius: 50%; }
.suite .plein { border-color: var(--ok); background: var(--ok); }
.retirer { display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; cursor: pointer; }
.retirer:hover { background: var(--brume); }
.boite { display: grid; gap: 16px; }
.boite p { text-align: left; }
.cible { display: grid; grid-template-columns: 130px minmax(0, 1fr); gap: 14px; }
@media (max-width: 700px) {
  .tete { grid-template-columns: 24px minmax(0, 1fr); } .tete .btn { grid-column: 1 / -1; }
  li { grid-template-columns: 26px minmax(0, 1fr) 44px; } .fin { grid-column: 2; grid-row: 2; justify-items: start; } .fin strong { text-align: left; } .retirer { grid-area: 1 / 3; align-self: start; }
}
</style>
