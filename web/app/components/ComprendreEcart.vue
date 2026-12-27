<script setup lang="ts">
/* La cascade : ce que chaque valeur ajoute ou retire, entre deux périodes ou dans un total. Seulement pour ce qui s'additionne. */
const { cube, etat, selection, filtres } = defineProps<{ cube: Cube, etat: EtatComprendre, selection: Choix, filtres: string[] }>()
const emit = defineEmits<{ changer: [Partial<EtatComprendre>], vider: [] }>()
const ouvrir = useLignes()

const mesures = [EFFECTIF, ...cube.measures.filter(m => m.role === 'sum')]
const mesure = computed(() => mesures.find(m => m.id === etat.m) ?? mesures[1] ?? EFFECTIF)
const dimension = computed(() => cube.dimensions.find(d => d.id === etat.par) ?? cube.dimensions[0]!)
const dates = cube.periods.length > 1
/* « 3.8 » : de la période 3 à la période 8. « total » : de quoi le total est fait. */
const bornes = computed<[number, number] | null>(() => {
  if (!dates || etat.entre === 'total') return null
  const [de, a] = (etat.entre ?? '').split('.').map(Number), n = cube.periods.length
  return Number.isInteger(de) && Number.isInteger(a) && de! >= 0 && a! >= 0 && de! < n && a! < n && de !== a ? [de!, a!] : deuxDernieres(cube)
})
const lu = computed(() => bornes.value ? cascadePeriodes(cube, mesure.value, dimension.value, selection, ...bornes.value) : cascadeTotal(cube, mesure.value, dimension.value, selection))
const nomPeriode = (i: number) => periode(cube.periods[i]!, cube.period)

/* De petites marches entre deux grandes barres ne se verraient pas : l'échelle se resserre alors, et le dit. */
const echelle = computed(() => {
  const v = lu.value.marches.flatMap(m => m.genre === 'borne' ? [m.a] : [m.de, m.a]), bas = Math.min(...v), haut = Math.max(...v)
  const serre = !!bornes.value && bas > 0 && (haut - bas) / haut < 0.4
  const debut = serre ? Math.max(0, bas - (haut - bas || haut * 0.1) * 0.6) : Math.min(0, bas)
  return { debut, serre: debut > 0, etendue: (Math.max(0, haut) - debut) || 1 }
})
const place = (v: number) => (Math.max(v, echelle.value.debut) - echelle.value.debut) / echelle.value.etendue * 100
const barre = (m: Marche) => {
  const de = place(Math.min(m.de, m.a)), a = place(Math.max(m.de, m.a))
  return { left: `${de}%`, width: `${a - de}%` }
}
const dit = (m: Marche) => m.genre === 'borne' ? ecrireMesure(mesure.value, m.a) : ecrireEcart(mesure.value, m.a - m.de)

function lignesDe(m: Marche) {
  const b = bornes.value, choix = (periode: [number, number] | null): Choix => ({ valeurs: { ...selection.valeurs, [dimension.value.id]: m.valeurs ?? [] }, periode })
  const volet = (i: number) => ({ nom: nomPeriode(i), question: questionDe(cube, mesure.value, choix([i, i])) })
  const quoi = m.valeurs ? `${dimension.value.label} : ${m.nom}` : titreMesure(mesure.value)
  if (!b) return ouvrir?.({ titre: quoi, volets: [{ nom: m.nom, question: questionDe(cube, mesure.value, choix(selection.periode)) }] })
  ouvrir?.({ titre: m.valeurs ? quoi : `${quoi}, ${m.nom}`, volets: m.valeurs ? b.map(volet) : [volet(m.cle === 'depart' ? b[0] : b[1])] })
}
const poser = (cote: 0 | 1, i: number) => {
  const b: [number, number] = [...bornes.value!]
  b[cote] = i
  // Deux fois la même période ne se comparent pas : l'autre se décale.
  if (b[0] === b[1]) b[1 - cote] = i ? i - 1 : 1
  emit('changer', { entre: b.join('.') })
}
</script>

<template>
  <ReponseComprendre :phrase="lu.phrase" :detail="lu.detail" :filtres="filtres" @vider="emit('vider')">
    <template #choix>
      <label>Mesurer <select :value="mesure.id" @change="emit('changer', { m: ($event.target as HTMLSelectElement).value })"><option v-for="m in mesures" :key="m.id" :value="m.id">{{ m.label }}</option></select></label>
      <label v-if="cube.dimensions.length > 1">Par <select :value="dimension.id" @change="emit('changer', { par: ($event.target as HTMLSelectElement).value })"><option v-for="d in cube.dimensions" :key="d.id" :value="d.id">{{ d.label }}</option></select></label>
      <template v-if="dates">
        <label>Expliquer <select :value="bornes ? 'ecart' : 'total'" @change="emit('changer', { entre: ($event.target as HTMLSelectElement).value === 'total' ? 'total' : undefined })"><option value="ecart">Un changement</option><option value="total">Le total</option></select></label>
        <template v-if="bornes">
          <label v-for="(nom, k) in ['Entre', 'Et']" :key="nom">{{ nom }} <select :value="bornes[k]" @change="poser(k as 0 | 1, +($event.target as HTMLSelectElement).value)"><option v-for="(p, i) in cube.periods" :key="p" :value="i">{{ nomPeriode(i) }}</option></select></label>
        </template>
      </template>
    </template>
    <CadreGraphique
      balise="h3" :titre="`${titreMesure(mesure)} : ${bornes ? 'du départ à l\'arrivée' : 'de quoi le total est fait'}`"
      :detail="`${mesure.unit ? `En ${mesure.unit.toUpperCase()}. ` : ''}${echelle.serre ? 'L\'échelle ne part pas de zéro, pour que les marches se voient.' : 'Chaque marche part où la précédente s\'arrête.'}`"
      :entetes="[dimension.label, titreMesure(mesure)]" :lignes="() => lu.marches.map(m => [m.nom, dit(m)])"
    >
      <ol :class="{ serre: echelle.serre }">
        <li v-for="(m, i) in lu.marches" :key="m.cle" :class="m.genre">
          <component :is="ouvrir ? 'button' : 'div'" class="ligne" :type="ouvrir ? 'button' : undefined" @click="lignesDe(m)">
            <span class="nom">{{ m.nom }}</span>
            <span class="piste" aria-hidden="true">
              <u v-if="i" :style="{ left: `${place(lu.marches[i - 1]!.a)}%` }" />
              <i :style="barre(m)" />
              <b v-if="echelle.debut < 0" :style="{ left: `${place(0)}%` }" />
            </span>
            <strong class="num">{{ dit(m) }}</strong>
          </component>
        </li>
      </ol>
      <p class="legende petit muet"><span><i class="plus" />Ajoute</span><span><i class="moins" />Retire</span></p>
    </CadreGraphique>
  </ReponseComprendre>
</template>

<style scoped>
ol { display: grid; }
.ligne { display: grid; grid-template-columns: minmax(120px, 1fr) minmax(0, 3.4fr) minmax(120px, auto); align-items: center; gap: 4px 18px; width: 100%; min-height: 44px; padding: 0 10px; border: 0; border-radius: 10px; background: none; text-align: left; }
button.ligne { cursor: pointer; }
button.ligne:hover { background: var(--brume); }
.borne .nom { font-weight: 700; }
.ligne strong { text-align: right; }
.piste { position: relative; align-self: stretch; }
.piste i { position: absolute; inset-block: 9px; min-width: 2px; border-radius: 3px; transition: left .45s var(--sortie), width .45s var(--sortie); }
.piste u { position: absolute; top: -9px; height: 18px; border-left: 1.5px solid var(--champ); }
.piste b { position: absolute; inset-block: 0; border-left: 1.5px solid var(--champ); }
.borne i { background: var(--gris); }
.plus i, i.plus { background: var(--s1); }
.moins i, i.moins { background: var(--s2); }
/* Une barre coupée s'efface à gauche : elle commence avant le bord. */
.serre .borne i { mask: linear-gradient(90deg, transparent, #000 46px); }
.legende { display: flex; gap: 20px; margin-top: 12px; padding-inline: 10px; }
.legende span { display: inline-flex; align-items: center; gap: 8px; }
.legende i { width: 20px; height: 10px; border-radius: 3px; }
@media (max-width: 700px) {
  .ligne { grid-template-columns: minmax(0, 1fr) auto; padding-block: 8px; }
  .piste { grid-area: 2 / 1 / auto / span 2; height: 14px; }
  .piste i { inset-block: 0; }
  .piste u { display: none; }
}
</style>
