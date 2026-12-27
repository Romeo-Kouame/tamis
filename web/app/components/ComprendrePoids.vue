<script setup lang="ts">
/* 80/20 : les valeurs de la plus lourde à la plus légère, et la ligne où les 80 % du total sont atteints. Un seul axe, en part du total. */
const { cube, etat, filtres, fichier, lignes } = defineProps<{ cube: Cube, etat: EtatComprendre, filtres: string[], fichier: string, lignes: number }>()
const emit = defineEmits<{ changer: [Partial<EtatComprendre>] }>()
const ouvrir = useLignes()

const part = computed(() => cube.shares!.find(p => p.id === etat.par) ?? cube.shares!.find(p => p.measures.some(m => m.id === etat.m)) ?? cube.shares![0]!)
const mesures = computed(() => [EFFECTIF, ...cube.measures].filter(m => part.value.measures.some(p => p.id === m.id)))
const mesure = computed(() => mesures.value.find(m => m.id === etat.m) ?? mesures.value.find(m => m !== EFFECTIF) ?? mesures.value[0]!)
const lu = computed(() => lirePareto(part.value, mesure.value)!)

const PREMIERES = 10
const tout = ref(false)
watch([part, mesure], () => tout.value = false)
const barres = computed(() => tout.value ? lu.value.barres : lu.value.barres.slice(0, PREMIERES))
const grande = computed(() => lu.value.barres[0]!.part)
const lignesDe = (nom: string) => ouvrir?.({ titre: `${part.value.label} : ${nom}`, volets: [{ nom, question: { measure: mesure.value.id, filters: { [part.value.id]: [nom] } } }] })
const affiche = (): Affiche => ({
  forme: 'barres', noms: lu.value.barres.map(b => b.nom), valeurs: lu.value.barres.map(b => b.valeur), vises: lu.value.barres.flatMap((b, i) => b.pese ? [i] : []),
  ecrire: v => nombre(v), source: sourceDe(fichier, [], lignes),
})
</script>

<template>
  <ReponseComprendre :phrase="lu.phrase" :detail="lu.conseil" :filtres="filtres" entier>
    <template #choix>
      <label>Mesurer <select :value="mesure.id" @change="emit('changer', { m: ($event.target as HTMLSelectElement).value })"><option v-for="m in mesures" :key="m.id" :value="m.id">{{ optionMesure(m) }}</option></select></label>
      <label>Par <select :value="part.id" @change="emit('changer', { par: ($event.target as HTMLSelectElement).value })"><option v-for="p in cube.shares" :key="p.id" :value="p.id">{{ p.label }}</option></select></label>
    </template>
    <CadreGraphique
      balise="h3" :titre="`${titreMesure(mesure)} par ${part.label.toLowerCase()}`" detail="Part du total, de la plus grande à la plus petite" :affiche="affiche"
      :entetes="[part.label, titreMesure(mesure), 'Part', 'Cumul']" :lignes="() => lu.barres.map(b => [b.nom, ecrireMesure(mesure, b.valeur), enPourcent(b.part), enPourcent(b.cumul)])"
    >
      <div class="bande" aria-hidden="true">
        <i v-for="b in lu.barres" :key="b.nom" :class="{ pese: b.pese }" :style="{ flexGrow: b.part }" />
        <i v-if="lu.reste.n" :style="{ flexGrow: Math.max(0, lu.reste.valeur / lu.total) }" />
        <b><span class="petit">80&nbsp;%</span></b>
      </div>
      <ol>
        <template v-for="(b, i) in barres" :key="b.nom">
          <li :class="{ pese: b.pese }">
            <component :is="ouvrir ? 'button' : 'div'" class="ligne" :type="ouvrir ? 'button' : undefined" @click="lignesDe(b.nom)">
              <span class="nom">{{ b.nom }}</span>
              <span class="piste" aria-hidden="true"><i :style="{ width: `${b.part / grande * 100}%` }" /></span>
              <span class="num part"><strong>{{ enPourcent(b.part) }}</strong> <span class="muet petit">{{ ecrireMesure(mesure, b.valeur) }}</span></span>
            </component>
          </li>
          <li v-if="i === lu.besoin - 1 && lu.barres.length > lu.besoin" class="seuil petit"><span>Jusqu'ici, {{ enPourcentRond(lu.atteint) }} du total</span></li>
        </template>
      </ol>
      <p v-if="barres.length < lu.barres.length || lu.reste.n" class="suite">
        <button v-if="barres.length < lu.barres.length" class="lien" type="button" @click="tout = true">Voir les {{ lu.barres.length - barres.length }} suivantes</button>
        <span v-else class="muet">Et {{ compter(lu.reste.n, 'autre valeur', 'autres valeurs') }}, soit {{ enPourcent(Math.max(0, lu.reste.valeur / lu.total)) }} du total.</span>
      </p>
    </CadreGraphique>
  </ReponseComprendre>
</template>

<style scoped>
.bande { position: relative; display: flex; gap: 2px; height: 34px; margin: 26px 0 18px; }
.bande i { flex: 0 1 0; min-width: 1px; background: color-mix(in oklab, var(--gris) 34%, var(--surface)); }
.bande i:first-child { border-radius: 8px 0 0 8px; }
.bande i:nth-last-child(2) { border-radius: 0 8px 8px 0; }
.bande .pese, .pese .piste i { background: var(--s1); }
.bande b { position: absolute; left: 80%; inset-block: -8px; width: 2px; background: var(--encre); }
.bande b span { position: absolute; bottom: 100%; left: 50%; transform: translateX(-50%); }
ol { display: grid; }
.ligne { display: grid; grid-template-columns: minmax(110px, 1fr) minmax(0, 2.6fr) minmax(170px, auto); align-items: center; gap: 4px 18px; width: 100%; min-height: 44px; padding: 4px 10px; border: 0; border-radius: 10px; background: none; text-align: left; }
button.ligne { cursor: pointer; }
button.ligne:hover { background: var(--brume); }
.pese .nom { font-weight: 650; }
.piste { height: 14px; }
.piste i { display: block; height: 100%; min-width: 2px; border-radius: 0 4px 4px 0; background: color-mix(in oklab, var(--gris) 45%, var(--surface)); }
.part { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
.seuil { display: flex; align-items: center; gap: 12px; padding: 2px 10px; color: var(--action); font-weight: 650; }
.seuil::after { content: ""; flex: 1; border-top: 2px dashed currentColor; }
.suite { padding: 10px; text-align: left; }
@media (max-width: 700px) { .ligne { grid-template-columns: minmax(0, 1fr) auto; padding-block: 8px; } .piste { grid-area: 2 / 1 / auto / span 2; height: 10px; } }
</style>
