<script setup lang="ts">
/* Les lignes d'une analyse, versées sur la maille puis rangées. Le dessin est muet : la légende et les colonnes disent la même chose en texte. */
const { cube, vise = null, depart = '', sur = false, retirees = 0, exemple = false } = defineProps<{
  cube: Cube, vise?: { dimension: string | null, valeur: string | null } | null, depart?: string, sur?: boolean, retirees?: number, exemple?: boolean
}>()
/* La page recrée la scène pour chaque analyse : les données ne changent pas en cours de route. */
const lignes = computed(() => lignesDe(cube))
const choisi = ref(depart), actif = ref<number | null>(null), verse = ref(false)
const rang = computed(() => lignes.value.rangs.find(r => r.id === choisi.value) ?? lignes.value.rangs[0]!)
const vises = computed(() => {
  const r = lignes.value.rangs.find(x => x.id === vise?.dimension), c = r?.colonnes.findIndex(x => x.nom === vise?.valeur) ?? -1
  return Uint8Array.from({ length: lignes.value.montrees }, (_, i) => c >= 0 && r!.place[i] === c ? 1 : 0)
})
const marque = computed(() => vises.value.includes(1) ? vise!.valeur : null)

const boite = useTemplateRef('boite'), toile = useTemplateRef('toile')
const taille = useTaille(() => boite.value)
const maille = computed(() => taille.value.h > 330 ? 104 : 56)
const zone = computed<Zone>(() => ({ x: 0, y: maille.value + 46, l: taille.value.l, h: taille.value.h - maille.value - 46 }))
const pas = computed(() => taille.value.l / rang.value.colonnes.length)
/* Trop de colonnes pour écrire tous les noms : le premier et le dernier restent, la légende donne les autres. */
const ecrits = computed(() => pas.value >= 52 ? 'noms' : pas.value >= 36 && rang.value.id === 't' ? 'courts' : 'bouts')
/* Un mot plus large que sa colonne ne déborde pas sur la voisine : chaque nom tient alors sur une ligne coupée. */
const serre = computed(() => Math.max(...rang.value.colonnes.flatMap(c => c.nom.split(/[\s-]/)).map(m => m.length)) * 7.2 > pas.value - 4)
const reposees = computed<[number, number][]>(() => {
  const { l } = taille.value, parRang = Math.max(1, Math.floor(l / 15))
  const n = Math.min(parRang * 3, Math.max(retirees ? 1 : 0, Math.round(retirees * lignes.value.montrees / lignes.value.total)))
  const r = hasard(5)
  return Array.from({ length: n }, (_, i) => {
    const etage = Math.floor(i / parRang), ici = Math.min(parRang, n - etage * parRang)
    return [(i % parRang + 0.5) / ici * l + (r() - 0.5) * 6, maille.value - 6 - etage * 10]
  })
})

let versement: ReturnType<typeof creerVersement> | undefined
const empile = () => empiler(rang.value, vises.value, zone.value)
function jouer() {
  if (!versement || !taille.value.l) return
  versement.dimensionner(taille.value.l, taille.value.h)
  versement.charger(vises.value, { vise: sur ? '#d8f24a' : '#ffffff' })
  versement.verser(rang.value, empile(), reposees.value, maille.value)
  verse.value = true
}
onMounted(() => {
  versement = creerVersement(toile.value!)
})
watch(taille, (t, avant) => {
  if (!avant.l) return jouer()
  versement?.dimensionner(t.l, t.h)
  versement?.poser(rang.value, empile(), reposees.value)
})
function ranger(id: string) {
  if (id === rang.value.id) return
  choisi.value = id
  actif.value = null
  versement?.ranger(rang.value, empile())
}
const viser = (e: PointerEvent) => {
  const r = boite.value!.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top
  const c = Math.floor(x / pas.value)
  survoler(y > maille.value + 16 && c >= 0 && c < rang.value.colonnes.length ? c : null)
}
function survoler(c: number | null) {
  actif.value = c
  versement?.survoler(c)
}
onBeforeUnmount(() => versement?.detruire())
const legende = computed(() => {
  const c = actif.value === null ? undefined : rang.value.colonnes[actif.value]
  if (c) return `${c.nom} : ${compter(c.lignes, 'ligne')}`
  const { total, montrees } = lignes.value
  return [
    exemple ? 'Exemple : un grain est une vente fictive de la démo.' : montrees < total ? `Un grain est une ligne de votre fichier : ${nombre(montrees)} tirées sur ${nombre(total)}.` : 'Un grain est une ligne de votre fichier.',
    marque.value ? `En ${sur ? 'citron' : 'blanc'} : ${marque.value}.` : '',
    retirees ? `Sur la maille : ${compter(retirees, 'ligne retirée', 'lignes retirées')}.` : '',
  ].filter(Boolean).join(' ')
})
</script>

<template>
  <figure class="versement">
    <div ref="boite" class="boite" @pointermove="viser" @pointerdown="viser" @pointerleave="$event.pointerType === 'touch' || survoler(null)">
      <div class="maille" :class="{ vibre: verse }" :style="{ top: `${maille}px` }" aria-hidden="true" />
      <canvas ref="toile" aria-hidden="true" />
    </div>
    <ul class="colonnes" :class="[ecrits, { serre: serre && ecrits === 'noms' }]" :style="{ gridTemplateColumns: `repeat(${rang.colonnes.length}, minmax(0, 1fr))` }">
      <li v-for="(c, i) in rang.colonnes" :key="`${rang.id}-${i}`" :class="{ vise: c.nom === marque && rang.id === vise?.dimension, actif: i === actif }">
        <span class="num combien">{{ nombre(c.lignes) }}<span class="cache"> lignes</span></span><span :title="c.nom">{{ ecrits === 'courts' ? c.court : c.nom }}</span>
      </li>
    </ul>
    <figcaption>{{ legende }}</figcaption>
    <div v-if="lignes.rangs.length > 1" class="tri" role="group" aria-label="Ranger les lignes">
      <span aria-hidden="true">Ranger par</span>
      <button v-for="r in lignes.rangs" :key="r.id" type="button" :aria-pressed="r.id === rang.id" @click="ranger(r.id)">{{ r.nom }}</button>
    </div>
  </figure>
</template>

<style scoped>
.versement { display: grid; grid-template-rows: minmax(0, 1fr) auto auto auto; margin: 0; color: #fff; }
.boite { position: relative; min-height: 300px; }
canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
/* La maille entre par le bord droit de l'écran. */
.maille { position: absolute; left: -22px; right: -100vmax; height: 16px; border-left: 5px solid #aab1ff; border-radius: 4px 0 0 4px; background: #14173a url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='16'%3E%3Cpath d='M0 0L10 16M10 0L0 16' stroke='%23aab1ff' stroke-width='1.5' fill='none'/%3E%3C/svg%3E") 0 0 / 10px 16px; }
.vibre { animation: tamise .11s ease-in-out 16 alternate; }
@keyframes tamise { from { translate: -1.6px 0; } to { translate: 1.6px 0; } }
/* Hauteur réservée : la scène garde sa taille quand le rangement change. */
.colonnes { display: grid; min-height: 68px; margin: 10px 0 0; padding: 0; border-top: 1px solid #ffffff59; list-style: none; }
.colonnes li { display: grid; align-content: start; gap: 2px; padding: 8px 1px 0; text-align: center; font-size: 14px; line-height: 1.25; color: #d3d8ff; hyphens: auto; transition: color .15s; }
.combien { font-weight: 600; }
.colonnes .vise, .colonnes .actif { color: #fff; font-weight: 600; }
@media (max-width: 600px) { .colonnes li { padding-inline: 1px; font-size: 13px; } }
.serre li > :last-child { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.courts li { font-size: 13px; padding-inline: 0; }
.bouts li { height: 28px; padding-inline: 0; }
.bouts li > * { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
.bouts li:is(:first-child, :last-child) > :last-child { position: static; width: max-content; height: auto; clip-path: none; font-size: 13px; }
.bouts li:last-child { direction: rtl; }
figcaption { min-height: 3em; margin-top: 12px; line-height: 1.5; color: #e6e8ff; }
.tri { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; margin-top: 6px; }
.tri > span { margin-right: 8px; font-size: 15px; color: #d3d8ff; }
.tri button { min-height: 44px; padding: 0 14px; border: 0; border-radius: 10px; background: none; color: #fff; cursor: pointer; transition: background .2s; }
.tri button:hover { background: #ffffff1f; }
.tri [aria-pressed="true"] { background: #ffffff2e; font-weight: 600; box-shadow: inset 0 0 0 1px #aab1ff; }
</style>
