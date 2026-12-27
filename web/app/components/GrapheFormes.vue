<script setup lang="ts">
/* Une comparaison en trois formes. Chaque valeur est un seul trait : couché, c'est une barre ; étiré dans le temps, une courbe ; ramassé, un point.
   Au repos, les barres sont celles de GrapheBarres : elles donnent aussi la place de départ et d'arrivée. */
const { forme, barres, choix, ecrire, periodes, unite, bande, suites = undefined, points = undefined, axes = ['', ''], role = 'mean', dire = String } = defineProps<{
  forme: FormeBarres, barres: { i: number, nom: string, valeur: number }[], choix: number[], ecrire: (v: number) => string
  suites?: Map<number, (number | null)[]>, periodes: string[], unite: string | null, bande: [number, number] | null
  points?: Map<number, { x: number, y: number | null }>, axes?: [string, string], role?: Role, dire?: (v: number | null) => string
}>()
const emit = defineEmits<{ basculer: [number] }>()
const DUREE = 560, RANG = 68, HAUT = 33, TRAIT = 28, COTE = 8, PIED = 28, GAUCHE = 54

const scene = useTemplateRef('scene')
const taille = useTaille(() => scene.value)
const triees = computed(() => [...barres].sort((a, b) => b.valeur - a.valeur || a.i - b.i))
/* L'ordre des traits ne dépend pas du classement : chacun reste lui-même quand le classement change. */
const fixes = computed(() => triees.value.map((b, rang) => ({ ...b, rang })).sort((a, b) => a.i - b.i))
const K = Math.max(2, periodes.length)

/* --- Les barres au repos, mesurées dans la page --- */
const lignes = shallowRef<{ x: number, y: number, l: number, piste: number }[]>([])
const bas = ref(0)
const mesurer = () => {
  if (!scene.value) return
  lignes.value = [...scene.value.querySelectorAll<HTMLElement>('.repos li:not(.rang-leave-active)')].map((li) => {
    const nom = li.querySelector<HTMLElement>('.nom')!, piste = li.querySelector<HTMLElement>('.piste')!
    return { x: piste.offsetLeft, y: nom.offsetTop, l: piste.offsetWidth, piste: piste.offsetTop + piste.offsetHeight / 2 }
  })
  bas.value = lignes.value.length ? lignes.value.at(-1)!.piste + 12 : 0
}
watch([() => taille.value.l, triees], mesurer, { flush: 'post' })
onMounted(mesurer)

const hauteur = computed(() => forme === 'courbes' ? barres.length * RANG + PIED : forme === 'nuage' ? Math.max(300, bas.value) : bas.value)
const plan = computed(() => {
  if (forme !== 'nuage' || !points) return null
  const vus = barres.map(b => points.get(b.i)).filter(p => p && p.y !== null) as { x: number, y: number }[]
  if (!vus.length) return null
  const gx = graduer(Math.min(...vus.map(p => p.x)), Math.max(...vus.map(p => p.x)), 2), gy = graduer(Math.min(...vus.map(p => p.y)), Math.max(...vus.map(p => p.y)))
  const large = taille.value.l - GAUCHE - 16, haut = hauteur.value - 30 - 56
  return {
    gx, gy, x: (v: number) => GAUCHE + (v - gx[0]!) / (gx.at(-1)! - gx[0]!) * large, y: (v: number) => 30 + (1 - (v - gy[0]!) / (gy.at(-1)! - gy[0]!)) * haut,
  }
})
const echelles = computed(() => {
  const v = barres.map(b => b.valeur), min = Math.min(0, ...v)
  return { min, etendue: (Math.max(0, ...v) - min) || 1 }
})
/** Position d'une période dans la largeur d'une courbe. */
const pt = (t: number) => COTE + t / (K - 1) * (taille.value.l - 2 * COTE)
/** Hauteur d'une valeur dans sa ligne : chaque courbe a son échelle, depuis zéro. */
function niveaux(i: number, rang: number) {
  const s = suites?.get(i) ?? [], pleines = s.map(v => v ?? 0), max = Math.max(0, ...pleines), min = Math.min(0, ...pleines)
  const y = (v: number) => rang * RANG + HAUT + (max - v) / ((max - min) || 1) * TRAIT
  return { y, zero: y(0), s }
}

/* --- Un nom et K points par valeur, puis l'épaisseur du trait : tout glisse ensemble --- */
const cible = () => {
  const sortie: number[] = [], l = taille.value.l, noms = etiquettes.value
  for (const b of fixes.value) {
    const r = lignes.value[b.rang] ?? { x: COTE, y: 0, l, piste: 0 }
    if (forme === 'courbes') {
      const { y, s } = niveaux(b.i, b.rang)
      sortie.push(COTE, b.rang * RANG + 6)
      let dernier = s.find(v => v !== null) ?? 0
      for (let t = 0; t < K; t++) sortie.push(pt(t), y(dernier = s[t] ?? dernier))
    }
    else if (plan.value) {
      const p = points!.get(b.i), x = p ? plan.value.x(p.x) : 0, y = plan.value.y(p?.y ?? plan.value.gy[0]!)
      sortie.push(...noms.get(b.i)!.coin)
      for (let t = 0; t < K; t++) sortie.push(x, y)
    }
    else {
      const place = (v: number) => r.x + (v - echelles.value.min) / echelles.value.etendue * r.l
      // Le bout rond du trait dépasse de sa moitié : la barre dessinée garde la longueur de la vraie.
      const debut = Math.min(place(0), place(b.valeur)) + 6, fin = Math.max(debut, Math.max(place(0), place(b.valeur)) - 6)
      sortie.push(r.x, r.y)
      for (let t = 0; t < K; t++) sortie.push(debut + (fin - debut) * t / (K - 1), r.piste)
    }
  }
  sortie.push(forme === 'courbes' ? 2.5 : forme === 'nuage' ? 14 : 12)
  return sortie
}

/* --- Les noms du nuage : à droite, à gauche, au-dessus ou au-dessous, seulement où ils tiennent --- */
const crayon = import.meta.client ? document.createElement('canvas').getContext('2d') : null
function largeurDe(texte: string) {
  if (!crayon || !scene.value) return texte.length * 8
  crayon.font = `700 14px ${getComputedStyle(scene.value).fontFamily}`
  return crayon.measureText(texte).width
}
const etiquettes = computed(() => {
  const sortie = new Map<number, { coin: [number, number], libre: boolean }>()
  if (!plan.value || !points) return sortie
  const ronds = barres.flatMap((b) => {
    const p = points.get(b.i)
    return p && p.y !== null ? [{ i: b.i, x: plan.value!.x(p.x), y: plan.value!.y(p.y) }] : []
  })
  const prises = ronds.map(r => [r.x - 9, r.y - 9, r.x + 9, r.y + 9])
  for (const b of triees.value) {
    const r = ronds.find(x => x.i === b.i), l = largeurDe(b.nom) + 4
    if (!r) {
      sortie.set(b.i, { coin: [0, 0], libre: false })
      continue
    }
    const essais: [number, number][] = [[r.x + 13, r.y - 10], [r.x - 13 - l, r.y - 10], [r.x - l / 2, r.y - 31], [r.x - l / 2, r.y + 11]]
    const coin = essais.find(([x, y]) => x >= GAUCHE - 8 && x + l <= taille.value.l && y >= 0 && y + 20 <= hauteur.value - 44
      && prises.every(([a, c, d, e]) => x > d! || x + l < a! || y > e! || y + 20 < c!))
    if (coin) prises.push([coin[0], coin[1], coin[0] + l, coin[1] + 20])
    sortie.set(b.i, { coin: coin ?? essais[0]!, libre: !!coin })
  }
  return sortie
})

const vu = useGlisse(cible, DUREE)
/* Le calque ne sert que hors des barres, et le temps d'y revenir. */
const pose = ref(true)
let minuteur: ReturnType<typeof setTimeout> | undefined
watch(() => forme, () => {
  clearTimeout(minuteur)
  pose.value = false
  minuteur = setTimeout(() => pose.value = true, calme() ? 0 : DUREE + 40)
}, { flush: 'sync' })
onBeforeUnmount(() => clearTimeout(minuteur))
const calque = computed(() => forme !== 'barres' || !pose.value)
const traits = computed(() => calque.value
  ? fixes.value.map((b, n) => {
      const de = n * (2 + 2 * K), v = vu.value, s = forme === 'courbes' ? suites?.get(b.i) : undefined, p = forme === 'nuage' ? points?.get(b.i) : undefined
      let d = ''
      // Une période sans valeur coupe la courbe.
      for (let t = 0; t < K; t++) if (!s || s[t] != null) d += `${t && (!s || s[t - 1] != null) ? 'L' : 'M'}${v[de + 2 + 2 * t]!.toFixed(1)} ${v[de + 3 + 2 * t]!.toFixed(1)}`
      return { ...b, d: `${d}h.01`, nomX: v[de]!, nomY: v[de + 1]!, absent: !!p && p.y === null, negatif: (p?.y ?? b.valeur) < 0 }
    })
  : [])
const epaisseur = computed(() => vu.value.at(-1)!)

/* --- Lire --- */
const actif = ref<number | null>(null), instant = ref<number | null>(null)
watch(() => forme, () => actif.value = instant.value = null)
const position = (e: PointerEvent) => {
  if (forme !== 'courbes') return
  const r = scene.value!.getBoundingClientRect()
  instant.value = Math.min(K - 1, Math.max(0, Math.round((e.clientX - r.left - COTE) / (r.width - 2 * COTE) * (K - 1))))
}
function touche(e: KeyboardEvent) {
  const pas = { ArrowRight: 1, ArrowLeft: -1 }[e.key]
  if (forme !== 'courbes' || !pas) return
  instant.value = Math.min(K - 1, Math.max(0, instant.value === null ? (pas > 0 ? 0 : K - 1) : instant.value + pas))
  e.preventDefault()
}
const valeurA = (i: number, t: number) => {
  const v = suites?.get(i)?.[t]
  return v == null ? 'vide' : ecrire(v)
}
const texteDe = (b: { i: number, valeur: number }) => forme === 'courbes' && instant.value !== null ? valeurA(b.i, instant.value) : ecrire(b.valeur)
const nomLu = (b: { i: number, nom: string, valeur: number }) => {
  const p = forme === 'nuage' ? points?.get(b.i) : null
  return p ? `${b.nom} : ${compter(p.x, 'ligne')}, ${dire(p.y)}` : `${b.nom} : ${ecrire(b.valeur)}`
}
const bulle = computed(() => {
  const b = forme === 'nuage' && pose.value ? barres.find(x => x.i === actif.value) : undefined, p = b && points?.get(b.i)
  if (!b || !p || p.y === null || !plan.value) return null
  const y = plan.value.y(p.y), dessous = y < 90
  return { nom: b.nom, texte: `${compter(p.x, 'ligne')}, ${dire(p.y)}`, x: Math.min(taille.value.l - 90, Math.max(90, plan.value.x(p.x))), y: y + (dessous ? 14 : -14), dessous }
})
/* La zone à toucher de chaque valeur prend tout de suite sa place définitive. */
const zones = computed(() => triees.value.map((b, rang) => {
  if (forme !== 'nuage') return { b, style: { left: '0', top: `${rang * RANG}px`, width: '100%', height: `${RANG - 4}px` } }
  const p = points?.get(b.i)
  return { b, style: p && p.y !== null && plan.value ? { left: `${plan.value.x(p.x) - 22}px`, top: `${plan.value.y(p.y) - 22}px`, width: '44px', height: '44px' } : { display: 'none' } }
}))
const axe = (v: number) => role === 'rate' ? `${nombre(v * 100)}\u00a0%` : court(v)
const pale = (i: number) => (choix.length && !choix.includes(i)) || (actif.value !== null && actif.value !== i)
</script>

<template>
  <div
    ref="scene" class="scene" :class="[forme, { calque }]" :style="calque ? { height: `${hauteur}px` } : {}"
    @pointermove="position" @pointerdown="position" @pointerleave="instant = null" @keydown="touche"
  >
    <GrapheBarres class="repos" :barres="triees" :choix="choix" :ecrire="ecrire" @basculer="i => emit('basculer', i)" />
    <template v-if="calque">
      <div v-if="forme === 'courbes'" class="fond" aria-hidden="true">
        <i v-if="bande" class="bande" :style="{ left: `${pt(bande[0]) - 3}px`, width: `${pt(bande[1]) - pt(bande[0]) + 6}px`, bottom: `${PIED}px` }" />
        <i v-for="b in fixes" :key="b.i" class="zero" :style="{ top: `${niveaux(b.i, b.rang).zero}px` }" />
        <i v-if="instant !== null" class="curseur" :style="{ left: `${pt(instant)}px`, bottom: `${PIED}px` }" />
        <span class="bout petit">{{ periodesCourtes(periodes, unite)[0] }}</span><span class="bout fin petit">{{ periodesCourtes(periodes, unite).at(-1) }}</span>
        <span v-if="instant !== null" class="date" :style="{ left: `${pt(instant)}px`, transform: `translateX(${-instant / (K - 1) * 100}%)` }">{{ periode(periodes[instant]!, unite) }}</span>
      </div>
      <div v-else-if="plan" class="fond num" aria-hidden="true">
        <i v-for="g in plan.gy" :key="`y${g}`" class="grille" :class="{ zero: g === 0 }" :style="{ top: `${plan.y(g)}px`, left: `${GAUCHE}px` }" />
        <span v-for="g in plan.gy" :key="`ty${g}`" class="gy" :style="{ top: `${plan.y(g)}px`, width: `${GAUCHE - 10}px` }">{{ axe(g) }}</span>
        <span v-for="g in plan.gx" :key="`tx${g}`" class="gx" :style="{ left: `${plan.x(g)}px` }">{{ court(g) }}</span>
        <span class="titre-y">{{ axes[1] }}</span><span class="titre-x">{{ axes[0] }}</span>
      </div>
      <svg :width="taille.l" :height="hauteur" aria-hidden="true">
        <path v-for="b in traits" :key="b.i" :d="b.d" :stroke-width="epaisseur" :class="{ negatif: b.negatif, pale: pale(b.i), absent: b.absent }" />
        <template v-if="forme === 'courbes' && instant !== null && pose">
          <template v-for="b in fixes" :key="b.i"><circle v-if="suites?.get(b.i)?.[instant] != null" r="5" :cx="pt(instant)" :cy="niveaux(b.i, b.rang).y(suites!.get(b.i)![instant]!)" /></template>
        </template>
      </svg>
      <div class="textes" aria-hidden="true">
        <template v-for="b in traits" :key="b.i">
          <span class="nom" :class="{ choisi: choix.includes(b.i), tu: forme === 'nuage' && !etiquettes.get(b.i)?.libre, pale: pale(b.i) }" :style="{ transform: `translate(${b.nomX.toFixed(1)}px, ${b.nomY.toFixed(1)}px)` }">{{ b.nom }}</span>
          <span class="valeur num" :style="{ transform: `translateY(${b.nomY.toFixed(1)}px)` }">{{ texteDe(b) }}</span>
        </template>
      </div>
      <button
        v-for="z in zones" :key="z.b.i" type="button" class="touche" :style="z.style" :aria-label="nomLu(z.b)" :aria-pressed="choix.includes(z.b.i)"
        @click="emit('basculer', z.b.i)" @pointerenter="actif = z.b.i" @pointerleave="actif = null" @focus="actif = z.b.i" @blur="actif = instant = null"
      />
      <p v-if="bulle" class="bulle num" :class="{ dessous: bulle.dessous }" aria-hidden="true" :style="{ left: `${bulle.x}px`, top: `${bulle.y}px` }"><strong>{{ bulle.nom }}</strong>{{ bulle.texte }}</p>
      <p class="cache" aria-live="polite">{{ forme === 'courbes' && instant !== null && actif !== null ? `${periode(periodes[instant]!, unite)} : ${valeurA(actif, instant)}` : '' }}</p>
    </template>
  </div>
</template>

<style scoped>
.scene { position: relative; }
.scene.courbes { touch-action: pan-y; }
.calque .repos { visibility: hidden; position: absolute; inset: 0 0 auto; }
svg { position: absolute; inset: 0; overflow: visible; }
path { fill: none; stroke: var(--s1); stroke-linecap: round; stroke-linejoin: round; transition: opacity .2s; }
.negatif { stroke: var(--s2); }
path.pale { opacity: .3; }
path.absent { opacity: 0; }
circle { fill: var(--s1); stroke: var(--fond); stroke-width: 2; }
.textes, .fond { position: absolute; inset: 0; pointer-events: none; }
.fond { animation: poindre .35s .2s backwards; }
@keyframes poindre { from { opacity: 0; } }
.nom, .valeur { position: absolute; top: 0; left: 0; white-space: nowrap; transition: opacity .2s; }
.nom { max-width: calc(100% - 120px); overflow: hidden; text-overflow: ellipsis; }
.nom.choisi { font-weight: 700; }
.valeur { left: auto; right: 8px; }
.nuage .nom { max-width: none; font-size: 14px; line-height: 20px; }
.nuage .nom.pale { opacity: .45; }
.nuage :is(.valeur, .nom.tu) { opacity: 0; }
.touche { position: absolute; padding: 0; border: 0; border-radius: 8px; background: none; cursor: pointer; transition: background .15s; }
.courbes .touche:is(:hover, [aria-pressed="true"]) { background: color-mix(in oklab, var(--s1) 9%, transparent); }
.nuage .touche { border-radius: 50%; }
.nuage .touche[aria-pressed="true"] { box-shadow: inset 0 0 0 2px var(--encre); scale: .58; }
.zero, .grille { position: absolute; left: 8px; right: 8px; height: 1px; background: var(--trait); }
.zero { background: var(--champ); }
.bande { position: absolute; top: 0; background: color-mix(in oklab, var(--s1) 12%, transparent); }
.curseur { position: absolute; top: 0; width: 1px; background: var(--s1); opacity: .6; }
.fond span { position: absolute; color: var(--gris); font-size: 13px; white-space: nowrap; }
.fond .bout { left: 8px; bottom: 0; }
.fond .fin { left: auto; right: 8px; }
.fond .date { bottom: 0; padding: 2px 10px; border-radius: 99px; background: var(--s1); color: var(--fond); font-weight: 600; }
.gy { left: 0; text-align: right; transform: translateY(-50%); }
.gx { bottom: 26px; transform: translateX(-50%); }
.fond .titre-y { top: 0; left: 0; font-weight: 600; }
.fond .titre-x { bottom: 0; right: 16px; font-weight: 600; }
.bulle { position: absolute; z-index: 2; display: grid; width: max-content; max-width: 230px; padding: 8px 12px; border-radius: 10px; background: var(--encre); color: var(--fond); font-size: 14px; line-height: 1.4; text-align: center; transform: translate(-50%, -100%); pointer-events: none; }
.bulle.dessous { transform: translate(-50%, 0); }
</style>
