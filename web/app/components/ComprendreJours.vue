<script setup lang="ts">
/* Les jours les plus forts : une semaine type, puis un vrai calendrier colorié, puis les heures quand le fichier les donne. */
const { cube, etat, filtres } = defineProps<{ cube: Cube, etat: EtatComprendre, filtres: string[] }>()
const emit = defineEmits<{ changer: [Partial<EtatComprendre>] }>()
const ouvrir = useLignes()

const jours = cube.days!, premier = jourSemaine(jours.start)
const mesures = [EFFECTIF, ...cube.measures]
const mesure = computed(() => mesures.find(m => m.id === etat.m) ?? cube.measures[0] ?? EFFECTIF)
const lu = computed(() => lireJours(cube, mesure.value)!), heures = computed(() => lireHeures(cube, mesure.value))
const valeurs = computed(() => parJour(cube, jours, mesure.value)), niveau = computed(() => niveler(valeurs.value))
const ecrire = (v: number) => ecrireMesure(mesure.value, mesure.value.role === 'sum' ? Math.round(v * 10) / 10 : v)

/* --- La semaine type --- */
const semaine = computed(() => {
  const v = lu.value.types.map(t => t.valeur ?? 0), haut = Math.max(0, ...v), bas = Math.min(0, ...v)
  return lu.value.types.map(t => ({ ...t, nom: JOURS_SEMAINE[t.jour]!, haute: Math.abs(t.valeur ?? 0) / ((haut - bas) || 1) * 100, fort: t.jour === lu.value.net }))
})
/* Sept nombres côte à côte sur un téléphone : pas de décimale inutile. Le détail est dans le tableau. */
const abreger = (v: number) => court(Math.abs(v) >= 1e4 && Math.abs(v) < 1e6 ? Math.round(v / 1000) * 1000 : Math.abs(v) >= 100 ? Math.round(v) : v)
const lignesJour = (jour: number) => ouvrir?.({ titre: `Tous les ${JOURS_SEMAINE[jour]}s`, volets: [{ nom: JOURS_SEMAINE[jour]!, question: { measure: mesure.value.id, filters: {}, weekday: jour } }] })

/* --- Le calendrier, une année à la fois --- */
const MOIS = ['Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre']
const dates = jours.n.map((_, i) => ajouterJours(jours.start, i))
const annees = [...new Set(dates.map(d => d.slice(0, 4)))]
const annee = ref(annees.at(-1)!)
const visibles = computed(() => dates.flatMap((d, i) => d.startsWith(annee.value) ? [i] : []))
const mois = computed(() => {
  const blocs: { nom: string, vides: number, jours: { i: number, j: number }[] }[] = []
  for (const i of visibles.value) {
    const d = dates[i]!, nom = MOIS[+d.slice(5, 7) - 1]!, j = +d.slice(8)
    if (blocs.at(-1)?.nom !== nom) blocs.push({ nom, vides: (premier + i) % 7, jours: [] })
    blocs.at(-1)!.jours.push({ i, j })
  }
  return blocs
})
const long = new Intl.DateTimeFormat('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })
const dire = (i: number) => long.format(new Date(`${dates[i]}T00:00:00Z`))
const ouvrirJour = (i: number) => {
  if (jours.n[i]) ouvrir?.({ titre: `Le ${dire(i)}`, volets: [{ nom: dates[i]!, question: { measure: mesure.value.id, filters: {}, from_day: dates[i], to_day: dates[i] } }] })
}
const { actif, touche } = useLecture(() => visibles.value.length, () => 7, k => ouvrirJour(visibles.value[k]!))
watch(annee, () => actif.value = null)
const sous = (e: Event) => {
  const i = (e.target as HTMLElement).closest<HTMLElement>('[data-i]')?.dataset.i
  return i === undefined ? null : +i
}
const phraseJour = computed(() => {
  const i = actif.value === null ? undefined : visibles.value[actif.value]
  if (i === undefined) return ouvrir ? 'Passez sur un jour pour le lire, cliquez pour voir ses lignes.' : 'Passez sur un jour pour lire son chiffre.'
  const v = valeurs.value[i]
  return `Le ${dire(i)} : ${v === null || !jours.n[i] ? 'aucune ligne' : `${ecrire(v!)}${mesure.value === EFFECTIF ? ' lignes' : `, ${compter(jours.n[i]!, 'ligne')}`}`}.`
})

/* --- Les heures --- */
const caseHeure = computed(() => new Map(heures.value?.cases.map(c => [c.jour * 24 + c.heure, c])))
const plage = computed(() => heures.value ? Array.from({ length: heures.value.heures[1] - heures.value.heures[0] + 1 }, (_, i) => heures.value!.heures[0] + i) : [])
const niveauHeure = computed(() => niveler(heures.value?.cases.map(c => c.valeur) ?? []))
const ouvrirHeure = (k: number) => {
  const jour = Math.floor(k / plage.value.length), h = plage.value[k % plage.value.length]!
  if (caseHeure.value.has(jour * 24 + h)) ouvrir?.({ titre: `Le ${JOURS_SEMAINE[jour]}, entre ${h} h et ${h + 1} h`, volets: [{ nom: `${h} h`, question: { measure: mesure.value.id, filters: {}, weekday: jour, hour: h } }] })
}
const { actif: actifHeure, touche: toucheHeure } = useLecture(() => plage.value.length * 7, () => plage.value.length, ouvrirHeure)
const phraseHeure = computed(() => {
  if (actifHeure.value === null) return heures.value!.phrase
  const jour = Math.floor(actifHeure.value / plage.value.length), h = plage.value[actifHeure.value % plage.value.length]!, c = caseHeure.value.get(jour * 24 + h)
  return `Le ${JOURS_SEMAINE[jour]} entre ${h}\u00a0h et ${h + 1}\u00a0h : ${c ? `${ecrire(c.valeur)}${mesure.value === EFFECTIF ? ' lignes' : `, ${compter(c.n, 'ligne')}`}` : 'aucune ligne'}.`
})
</script>

<template>
  <ReponseComprendre :phrase="lu.phrase" :detail="lu.detail" :filtres="filtres" entier>
    <template #choix>
      <label>Mesurer <select :value="mesure.id" @change="emit('changer', { m: ($event.target as HTMLSelectElement).value })"><option v-for="m in mesures" :key="m.id" :value="m.id">{{ optionMesure(m) }}</option></select></label>
      <label v-if="annees.length > 1">Année <select v-model="annee"><option v-for="a in annees" :key="a">{{ a }}</option></select></label>
    </template>
    <CadreGraphique
      balise="h3" titre="Une semaine type" :detail="`${titreMesure(mesure)}, ${mesure.role === 'sum' ? 'moyenne de chaque jour, jours sans ligne compris' : 'moyenne des lignes de chaque jour'}`"
      :entetes="['Jour', titreMesure(mesure)]" :lignes="() => semaine.map(t => [t.nom, t.valeur === null ? 'vide' : ecrire(t.valeur)])"
    >
      <ul class="semaine">
        <li v-for="t in semaine" :key="t.jour" :class="{ fort: t.fort }">
          <component :is="ouvrir ? 'button' : 'div'" :type="ouvrir ? 'button' : undefined" @click="lignesJour(t.jour)">
            <span class="colonne" aria-hidden="true"><i :class="{ negatif: (t.valeur ?? 0) < 0 }" :style="{ height: `${t.haute}%` }" /></span>
            <span class="num petit valeur">{{ t.valeur === null ? 'vide' : mesure.role === 'rate' ? enPourcentRond(t.valeur) : abreger(t.valeur) }}</span>
            <span class="nom"><span class="entier">{{ t.nom }}</span><span class="abrege" aria-hidden="true">{{ t.nom.slice(0, 3) }}</span></span>
          </component>
        </li>
      </ul>
    </CadreGraphique>

    <CadreGraphique
      balise="h3" :titre="`Le calendrier ${annee}`" :detail="`${titreMesure(mesure)} par jour. Plus la case est foncée, plus la valeur est grande.${jours.cut ? ' Les trois dernières années seulement.' : ''}`"
      :entetes="['Jour', titreMesure(mesure), 'Lignes']" :lignes="() => visibles.map(i => [dire(i), valeurs[i] === null || !jours.n[i] ? 'vide' : ecrire(valeurs[i]!), nombre(jours.n[i]!)])"
    >
      <p class="lu num" aria-live="polite">{{ phraseJour }}</p>
      <div
        class="mois" :class="{ cliquable: ouvrir }" tabindex="0" role="group" :aria-label="`Calendrier ${annee}. Les flèches passent d'un jour à l'autre, Entrée ouvre ses lignes.`" @keydown="touche" @blur="actif = null"
        @pointerover="e => { const i = sous(e); if (i !== null) actif = visibles.indexOf(i) }" @pointerleave="$event.pointerType === 'touch' || (actif = null)" @click="e => { const i = sous(e); if (i !== null) ouvrirJour(i) }"
      >
        <div v-for="m in mois" :key="m.nom" class="bloc">
          <p class="petit" aria-hidden="true">{{ m.nom }}</p>
          <div class="grille" aria-hidden="true">
            <span v-for="v in m.vides" :key="`v${v}`" />
            <i v-for="d in m.jours" :key="d.i" :data-i="d.i" :data-n="niveau(valeurs[d.i]!)" :class="{ negatif: (valeurs[d.i] ?? 0) < 0, vise: actif !== null && visibles[actif] === d.i }" />
          </div>
        </div>
      </div>
      <p class="echelle petit muet" aria-hidden="true">Moins <i v-for="n in 6" :key="n" :data-n="n - 1" /> Plus<template v-if="visibles.some(i => (valeurs[i] ?? 0) < 0)"><i class="negatif" />Négatif</template></p>
    </CadreGraphique>

    <CadreGraphique
      v-if="heures" balise="h3" titre="Jour et heure" :detail="`${titreMesure(mesure)}, ${mesure.role === 'sum' ? 'total' : 'moyenne'} de chaque créneau`"
      :entetes="['Jour', ...plage.map(h => `${h} h`)]" :lignes="() => JOURS_SEMAINE.map((nom, j) => [nom, ...plage.map(h => caseHeure.has(j * 24 + h) ? ecrire(caseHeure.get(j * 24 + h)!.valeur) : 'vide')])"
    >
      <p class="lu num" aria-live="polite">{{ phraseHeure }}</p>
      <div
        class="heures" :class="{ cliquable: ouvrir }" :style="{ '--h': plage.length }" tabindex="0" role="group" aria-label="Jour et heure. Les flèches passent d'une case à l'autre, Entrée ouvre ses lignes."
        @keydown="toucheHeure" @blur="actifHeure = null" @pointerover="e => { const i = sous(e); if (i !== null) actifHeure = i }" @pointerleave="$event.pointerType === 'touch' || (actifHeure = null)" @click="e => { const i = sous(e); if (i !== null) ouvrirHeure(i) }"
      >
        <template v-for="(nom, j) in JOURS_SEMAINE" :key="nom">
          <span class="petit" aria-hidden="true">{{ nom.slice(0, 3) }}</span>
          <i v-for="(h, k) in plage" :key="h" aria-hidden="true" :data-i="j * plage.length + k" :data-n="niveauHeure(caseHeure.get(j * 24 + h)?.valeur ?? null)" :class="{ negatif: (caseHeure.get(j * 24 + h)?.valeur ?? 0) < 0, vise: actifHeure === j * plage.length + k }" />
        </template>
        <span /><span v-for="(h, k) in plage" :key="h" class="petit num heure" aria-hidden="true">{{ k % (plage.length > 14 ? 3 : 2) ? '' : h }}</span>
      </div>
    </CadreGraphique>
    <p v-else class="muet petit gauche">Votre fichier ne donne pas l'heure : seuls les jours se comparent.</p>
  </ReponseComprendre>
</template>

<style scoped>
.semaine { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; margin: 0; padding: 0; list-style: none; text-align: center; }
.semaine :is(button, div) { display: grid; gap: 2px; width: 100%; padding: 8px 4px; border: 0; border-radius: 10px; background: none; text-align: center; }
.semaine button { cursor: pointer; }
.semaine button:hover { background: var(--brume); }
.colonne { display: flex; align-items: end; justify-content: center; height: 110px; border-bottom: 1.5px solid var(--champ); }
.colonne i { width: min(54px, 72%); min-height: 2px; border-radius: 4px 4px 0 0; background: color-mix(in oklab, var(--s1) 55%, var(--surface)); transition: height .45s var(--sortie); }
.fort .colonne i { background: var(--s1); }
.colonne i.negatif { background: var(--s2); }
.valeur { color: var(--gris); }
.fort :is(.valeur, .nom) { color: var(--encre); font-weight: 700; }
.abrege { display: none; }
.lu { min-height: 28px; margin-bottom: 14px; font-weight: 600; text-align: left; }
.mois { display: grid; grid-template-columns: repeat(auto-fill, minmax(124px, 1fr)); gap: 20px 18px; border-radius: 8px; }
.bloc p { margin-bottom: 6px; font-weight: 650; }
.grille { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 3px; }
:is(.grille, .heures, .echelle) i { aspect-ratio: 1; border-radius: 4px; background: color-mix(in oklab, var(--teinte) var(--force), var(--surface)); --teinte: var(--s1); --force: 100%; }
.cliquable i { cursor: pointer; }
i.negatif { --teinte: var(--s2); }
i[data-n="0"] { background: var(--brume); }
i[data-n="1"] { --force: 24%; }
i[data-n="2"] { --force: 42%; }
i[data-n="3"] { --force: 62%; }
i[data-n="4"] { --force: 81%; }
i.vise { outline: 2.5px solid var(--encre); outline-offset: 1px; }
.echelle { display: flex; align-items: center; gap: 4px; margin-top: 16px; }
.echelle i { width: 16px; }
.echelle .negatif { margin-left: 14px; }
.heures { display: grid; grid-template-columns: 34px repeat(var(--h), minmax(0, 1fr)); gap: 3px; align-items: center; border-radius: 8px; }
.heures i { aspect-ratio: auto; height: clamp(22px, 3vw, 34px); }
.heure { text-align: center; color: var(--gris); }
.gauche { text-align: left; }
@media (max-width: 700px) { .semaine { gap: 2px; } .entier { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); } .abrege { display: inline; } .mois { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; } }
</style>
