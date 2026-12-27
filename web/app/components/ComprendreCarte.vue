<script setup lang="ts">
/* La carte de Côte d'Ivoire. Un total se lit par la taille d'un cercle ; une moyenne ou une région, par la couleur. */
const { cube, geo, colonnes, etat, selection, filtres } = defineProps<{ cube: Cube, geo: Geo, colonnes: { d: Dimension, lieux: Reperage }[], etat: EtatComprendre, selection: Choix, filtres: string[] }>()
const emit = defineEmits<{ changer: [Partial<EtatComprendre>], vider: [] }>()
const ouvrir = useLignes()

const colonne = computed(() => colonnes.find(c => c.d.id === etat.par) ?? colonnes[0]!)
const mesures = [EFFECTIF, ...cube.measures]
const mesure = computed(() => mesures.find(m => m.id === etat.m) ?? cube.measures[0] ?? EFFECTIF)
/* Le filtre posé sur la colonne de la carte ne s'applique pas à elle-même : tous les lieux restent. */
const groupes = computed(() => regrouper(cube, mesure.value.id, colonne.value.d.id, { ...selection, valeurs: { ...selection.valeurs, [colonne.value.d.id]: [] } }))
const valeur = (i: number) => valeurDe(mesure.value.role, groupes.value.get(i))
const ecrire = (v: number) => ecrireMesure(mesure.value, v)
const lieux = computed(() => [...colonne.value.lieux.pays.map(p => ({ ...p, ou: 'pays' as const })), ...colonne.value.lieux.communes.map(p => ({ ...p, ou: 'abidjan' as const }))]
  .flatMap((p) => {
    const v = valeur(p.i)
    return v === null ? [] : [{ ...p, v }]
  }).sort((a, b) => b.v - a.v))
const villes = computed(() => colonne.value.lieux.genre === 'villes'), somme = computed(() => mesure.value.role === 'sum')
const niveau = computed(() => niveler(lieux.value.map(l => l.v)))
const grande = computed(() => Math.max(...lieux.value.map(l => Math.abs(l.v))) || 1)
/* La surface du cercle suit la valeur, donc son rayon suit la racine. */
/* Le gros plan suit les communes citées : à l'échelle du district, elles se marcheraient dessus. */
const gros = computed(() => {
  const c = colonne.value.lieux.communes, { largeur: L, hauteur: H } = geo.abidjan
  const x = c.map(p => p.x), y = c.map(p => p.y), bord = 34
  const large = Math.min(L, Math.max(130, Math.max(...x) - Math.min(...x) + 2 * bord, (Math.max(...y) - Math.min(...y) + 2 * bord) * L / H)), haut = large * H / L
  const cadrer = (v: number[], taille: number) => (Math.min(...v) + Math.max(...v)) / 2 - taille / 2
  return { x: cadrer(x, large), y: cadrer(y, haut), large, haut, k: large / L }
})
const rayon = (v: number, max: number, min: number) => somme.value ? Math.max(min, Math.sqrt(Math.abs(v) / grande.value) * max) : max * 0.42
const regionDe = computed(() => new Map(villes.value ? [] : lieux.value.flatMap(l => (l.regions ?? []).map(r => [r, l] as const))))
const cote = (ou: 'pays' | 'abidjan') => lieux.value.filter(l => l.ou === ou)
/* Les plus grands d'abord. Un nom se met du côté libre ; s'il touche un autre nom ou un autre cercle des deux côtés, il ne s'écrit pas. */
const nommes = (ou: 'pays' | 'abidjan', haut: number, large: number) => {
  const cercles = cote(ou).map(p => ({ ...p, r: villes.value ? rayon(p.v, ou === 'pays' ? 62 : 26 * gros.value.k, ou === 'pays' ? 9 : 4 * gros.value.k) : 0 }))
  const poses: { x: number, y: number, l: number }[] = [], droite = ou === 'pays' ? geo.largeur * 0.72 : gros.value.x + gros.value.large / 2
  return cercles.flatMap((p) => {
    const l = p.nom.length * large, ecart = p.r + haut * 0.3
    const cotes = !villes.value ? [p.x - l / 2] : (ou === 'pays') === (p.x > droite) ? [p.x - ecart - l, p.x + ecart] : [p.x + ecart, p.x - ecart - l]
    const x = cotes.find(x => !poses.some(q => Math.abs(q.y - p.y) < haut && x < q.x + q.l && q.x < x + l)
      && !(villes.value && cercles.some(q => q !== p && Math.abs(q.y - p.y) < q.r + haut * 0.3 && x < q.x + q.r && q.x - q.r < x + l)))
    if (poses.length > 11 || x === undefined) return []
    poses.push({ x, y: p.y, l })
    return [{ i: p.i, nom: p.nom, x, y: p.y }]
  })
}
const vise = ref<number | null>(null)
const lu = computed(() => lieux.value.find(l => l.i === vise.value))
const lignesDe = (l: { i: number, nom: string }) => ouvrir?.({ titre: `${colonne.value.d.label} : ${l.nom}`, volets: [{ nom: l.nom, question: questionDe(cube, mesure.value, { ...selection, valeurs: { ...selection.valeurs, [colonne.value.d.id]: [l.i] } }) }] })
const phrase = computed(() => {
  const [haut, second] = lieux.value, total = [...groupes.value.values()].reduce((s, g) => s + g.somme, 0)
  if (!haut) return 'Aucun lieu à placer avec ces filtres.'
  const quoi = mesure.value.id === EFFECTIF.id ? 'des lignes' : lier(`du total de « ${mesure.value.label} »`)
  const chacun = somme.value && second && total > 0 && enPourcentRond(haut.v / total) === enPourcentRond(second.v / total)
  if (chacun && lieux.value.every(l => l.v >= 0)) return `${haut.nom} et ${second.nom} font chacun ${enPourcentRond(haut.v / total)} ${quoi}.`
  if (somme.value && total > 0 && haut.v > 0 && lieux.value.every(l => l.v >= 0)) return `${haut.nom} fait ${enPourcentRond(haut.v / total)} ${quoi}${second ? `, devant ${second.nom} (${enPourcentRond(second.v / total)})` : ''}.`
  return `${haut.nom} arrive en tête avec ${ecrire(haut.v)}${second ? `, devant ${second.nom} (${ecrire(second.v)})` : ''}.`
})
const inconnus = computed(() => colonne.value.lieux.inconnus.map(i => colonne.value.d.values[i]!.label))
const entrer = (e: Event) => {
  const i = (e.target as Element).closest<HTMLElement>('[data-i]')?.dataset.i
  if (i !== undefined) vise.value = +i
}
const cliquer = (e: Event) => {
  entrer(e)
  if ((e.target as Element).closest('[data-i]') && lu.value) lignesDe(lu.value)
}
const quitter = (e: PointerEvent) => {
  if (e.pointerType !== 'touch') vise.value = null
}
</script>

<template>
  <ReponseComprendre :phrase="phrase" :filtres="filtres" @vider="emit('vider')">
    <template #choix>
      <label>Mesurer <select :value="mesure.id" @change="emit('changer', { m: ($event.target as HTMLSelectElement).value })"><option v-for="m in mesures" :key="m.id" :value="m.id">{{ optionMesure(m) }}</option></select></label>
      <label v-if="colonnes.length > 1">Colonne <select :value="colonne.d.id" @change="emit('changer', { par: ($event.target as HTMLSelectElement).value })"><option v-for="c in colonnes" :key="c.d.id" :value="c.d.id">{{ c.d.label }}</option></select></label>
    </template>
    <CadreGraphique
      balise="h3" :titre="`${titreMesure(mesure)} par ${colonne.d.label.toLowerCase()}`" :detail="villes && somme ? 'Un cercle plus grand vaut plus.' : 'Une couleur plus forte vaut plus.'"
      :entetes="[colonne.d.label, titreMesure(mesure)]" :lignes="() => lieux.map(l => [l.nom, ecrire(l.v)])"
    >
      <div class="carte" :class="{ cliquable: ouvrir }" @pointerover="entrer" @pointerleave="quitter" @click="cliquer">
        <div class="cartes">
          <svg class="pays" :viewBox="`0 0 ${geo.largeur} ${geo.hauteur}`" role="img" :aria-label="`Carte de la Côte d'Ivoire. ${phrase}`">
            <path v-for="(r, i) in geo.regions" :key="r.nom" class="region" :d="r.d" :data-i="regionDe.get(i)?.i" :data-n="regionDe.has(i) ? niveau(regionDe.get(i)!.v) : undefined" :class="{ negatif: (regionDe.get(i)?.v ?? 0) < 0, vise: regionDe.has(i) && regionDe.get(i)!.i === vise }"><title>{{ regionDe.get(i) ? `${regionDe.get(i)!.nom} : ${ecrire(regionDe.get(i)!.v)}` : r.nom }}</title></path>
            <template v-if="villes"><circle v-for="l in cote('pays')" :key="l.i" :data-i="l.i" :data-n="somme ? undefined : niveau(l.v)" :cx="l.x" :cy="l.y" :r="rayon(l.v, 62, 9)" :class="{ negatif: l.v < 0, vise: l.i === vise }" /></template>
            <text v-for="n in nommes('pays', 34, 15)" :key="n.i" :x="n.x" :y="n.y" dy=".35em">{{ n.nom }}</text>
          </svg>
          <figure v-if="cote('abidjan').length">
            <figcaption class="petit">Abidjan, commune par commune</figcaption>
            <svg class="abidjan" :viewBox="`${gros.x} ${gros.y} ${gros.large} ${gros.haut}`" :style="{ '--k': gros.k }" aria-hidden="true">
              <path class="region" :d="geo.abidjan.d" />
              <circle v-for="l in cote('abidjan')" :key="l.i" :data-i="l.i" :data-n="somme ? undefined : niveau(l.v)" :cx="l.x" :cy="l.y" :r="rayon(l.v, 26 * gros.k, 4 * gros.k)" :class="{ negatif: l.v < 0, vise: l.i === vise }" />
              <text v-for="n in nommes('abidjan', 15 * gros.k, 6.4 * gros.k)" :key="n.i" :x="n.x" :y="n.y" dy=".35em">{{ n.nom }}</text>
            </svg>
          </figure>
        </div>
        <ol>
          <li v-for="l in lieux" :key="l.i">
            <component :is="ouvrir ? 'button' : 'div'" class="ligne" :type="ouvrir ? 'button' : undefined" :data-i="l.i" :class="{ vise: l.i === vise }" @focus="vise = l.i">
              <span>{{ l.nom }}</span><strong class="num">{{ ecrire(l.v) }}</strong>
              <span class="piste" aria-hidden="true"><i :class="{ negatif: l.v < 0 }" :style="{ width: `${Math.abs(l.v) / grande * 100}%` }" /></span>
            </component>
          </li>
        </ol>
      </div>
      <p v-if="inconnus.length" class="petit gauche">Pas sur la carte : {{ inconnus.slice(0, 8).join(', ') }}{{ inconnus.length > 8 ? ` et ${inconnus.length - 8} autres` : '' }}.</p>
      <p class="petit muet gauche">Fond de carte : <a href="https://www.geoboundaries.org" target="_blank" rel="noopener">geoBoundaries</a> (Banque mondiale, OCHA). Villes : <a href="https://www.geonames.org" target="_blank" rel="noopener">GeoNames</a>. Licence <a href="https://creativecommons.org/licenses/by/4.0/deed.fr" target="_blank" rel="noopener">CC&nbsp;BY&nbsp;4.0</a>, tracés simplifiés.</p>
    </CadreGraphique>
  </ReponseComprendre>
</template>

<style scoped>
.carte { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 24px clamp(24px, 4vw, 64px); align-items: start; margin-bottom: 16px; }
.cartes { display: grid; gap: 20px; }
svg { display: block; width: 100%; overflow: visible; }
.pays { max-height: min(640px, 82svh); }
.region { fill: var(--brume); stroke: var(--champ); stroke-width: 1.5; stroke-linejoin: round; }
.abidjan { overflow: hidden; border-radius: 12px; }
.abidjan .region { stroke-width: calc(.8px * var(--k)); }
circle { fill: var(--s1); fill-opacity: .72; stroke: var(--surface); stroke-width: 2; }
.abidjan circle { stroke-width: calc(.8px * var(--k)); }
.negatif { --teinte: var(--s2); }
circle.negatif { fill: var(--s2); }
:is(path, circle)[data-n] { fill: color-mix(in oklab, var(--teinte, var(--s1)) var(--force, 100%), var(--surface)); fill-opacity: 1; }
[data-n="0"] { --force: 8%; }
[data-n="1"] { --force: 24%; }
[data-n="2"] { --force: 42%; }
[data-n="3"] { --force: 62%; }
[data-n="4"] { --force: 81%; }
:is(path, circle).vise { stroke: var(--encre); stroke-width: 5; }
.abidjan circle.vise { stroke-width: calc(1.6px * var(--k)); }
text { fill: var(--encre); font-size: 28px; font-weight: 650; paint-order: stroke; stroke: var(--fond); stroke-width: 7px; stroke-linejoin: round; pointer-events: none; }
.abidjan text { font-size: calc(11.5px * var(--k)); stroke-width: calc(3px * var(--k)); }
.cliquable [data-i] { cursor: pointer; }
figure { margin: 0; }
figcaption { margin-bottom: 8px; font-weight: 650; }
ol { display: grid; max-height: min(640px, 82svh); overflow: auto; overscroll-behavior: contain; }
.ligne { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 14px; width: 100%; padding: 8px 10px; border: 0; border-radius: 10px; background: none; text-align: left; }
.ligne.vise { background: var(--brume); }
.piste { grid-column: 1 / -1; height: 8px; }
.piste i { display: block; height: 100%; min-width: 2px; border-radius: 0 4px 4px 0; background: var(--s1); }
.piste i.negatif { background: var(--s2); }
.gauche { text-align: left; }
.gauche + .gauche { margin-top: 6px; }
@media (max-width: 820px) { .carte { grid-template-columns: minmax(0, 1fr); } .pays { max-height: 62svh; } ol { max-height: none; } text { font-size: 38px; } .abidjan text { font-size: calc(14px * var(--k)); } }
</style>
