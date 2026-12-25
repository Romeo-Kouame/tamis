<script setup lang="ts">
/* Ce que chaque ligne reçue est devenue. Les épaisseurs suivent les vrais effectifs. */
const { flux } = defineProps<{ flux: Impact['flow'] }>()
const zone = useTemplateRef('zone')
const taille = useTaille(() => zone.value)
const H = 300, NOEUD = 12, ECART = 44, MINI = 2

const garder = (f: (k: Impact['flow']['kept'][number]) => boolean) => flux.kept.filter(f).reduce((s, k) => s + k.count, 0)
const retirees = flux.removed.reduce((s, r) => s + r.count, 0)
const lignes = (n: number, un: string, plusieurs = `${un}s`) => ({ n, texte: `${nombre(n)}\u00a0${n > 1 ? plusieurs : un}` })
const milieu = [
  { cle: 'inchangees', ...lignes(garder(k => !k.corrected), 'inchangée'), aide: 'Aucune case modifiée' },
  { cle: 'corrigees', ...lignes(garder(k => k.corrected), 'corrigée'), aide: 'Au moins une case modifiée' },
  { cle: 'retirees', ...lignes(retirees, 'retirée'), aide: flux.removed.map(r => r.title).join(', ') },
].filter(m => m.n)
const fin = [
  { cle: 'completes', ...lignes(garder(k => k.complete), 'complète'), aide: 'Toutes les cases sont remplies' },
  { cle: 'trouees', ...lignes(garder(k => !k.complete), 'avec un vide', 'avec un vide'), aide: 'Au moins une case vide, laissée vide' },
].filter(m => m.n)

const dessin = computed(() => {
  const l = taille.value.l
  if (!l || !flux.received) return null
  const place = Math.max(milieu.length, fin.length) - 1, echelle = (H - place * ECART) / flux.received
  const epais = (n: number) => Math.max(MINI, n * echelle)
  const xs = [0, l * (l < 480 ? 0.3 : 0.44), l - NOEUD]
  const ranger = <T extends { cle: string, n: number, texte: string }>(liste: T[], x: number) => {
    let y = 0
    return liste.map((m) => {
      const h = epais(m.n), noeud = { ...m, x, y, h, sort: y, entre: y }
      y += h + ECART
      return noeud
    })
  }
  const debut = { cle: 'recues', ...lignes(flux.received, 'reçue'), x: xs[0]!, y: 0, h: flux.received * echelle, sort: 0, entre: 0 }
  const m = ranger(milieu, xs[1]!), f = ranger(fin, xs[2]!)
  type Noeud = { x: number, sort: number, entre: number, y: number }
  const rubans: { cle: string, d: string, noms: string[] }[] = []
  const relier = (a: Noeud & { cle: string }, b: Noeud & { cle: string }, n: number) => {
    if (!n) return
    const h = epais(n), x1 = a.x + NOEUD, x2 = b.x, c = (x1 + x2) / 2, y1 = a.sort, y2 = b.entre
    rubans.push({ cle: `${a.cle}-${b.cle}`, noms: [a.cle, b.cle], d: `M${x1} ${y1}C${c} ${y1} ${c} ${y2} ${x2} ${y2}V${y2 + h}C${c} ${y2 + h} ${c} ${y1 + h} ${x1} ${y1 + h}Z` })
    a.sort += h
    b.entre += h
  }
  for (const n of m) relier(debut, n, n.n)
  for (const n of m) {
    if (n.cle === 'retirees') continue
    for (const g of f) relier(n, g, garder(k => k.corrected === (n.cle === 'corrigees') && k.complete === (g.cle === 'completes')))
  }
  return { noeuds: [debut, ...m, ...f], rubans }
})
const vise = ref<string | null>(null)
const decrit = computed(() => [...milieu, ...fin].find(m => m.cle === vise.value)?.aide)
</script>

<template>
  <section class="flux" aria-labelledby="titre-flux">
    <h2 id="titre-flux">Ce que chaque ligne est devenue</h2>
    <p class="muet" aria-live="polite">{{ decrit ?? `${nombre(flux.received)} lignes reçues, ${nombre(flux.received - retirees)} gardées. Aucune n'est comptée deux fois.` }}</p>
    <div ref="zone" class="zone" :style="{ height: `${H + 26}px` }">
      <svg v-if="dessin" aria-hidden="true">
        <path v-for="r in dessin.rubans" :key="r.cle" :d="r.d" :class="[r.noms[1], { pale: vise && !r.noms.includes(vise) }]" />
        <rect v-for="n in dessin.noeuds" :key="n.cle" :x="n.x" :y="n.y" :width="NOEUD" :height="n.h" rx="3" :class="n.cle" />
      </svg>
      <ul v-if="dessin" class="num">
        <li v-for="(n, i) in dessin.noeuds" :key="n.cle" :class="{ droite: n.x > taille.l / 2 }" :style="{ left: n.x > taille.l / 2 ? undefined : `${n.x}px`, top: `${n.y + n.h + 2}px`, '--n': i }">
          <button v-if="i" type="button" @pointerenter="vise = n.cle" @pointerleave="vise = null" @focus="vise = n.cle" @blur="vise = null" @click="vise = n.cle">{{ n.texte }}</button>
          <span v-else>{{ n.texte }}</span>
        </li>
      </ul>
    </div>
  </section>
</template>

<style scoped>
.flux { display: grid; gap: 8px; padding-top: 32px; border-top: 2px solid var(--encre); }
h2 { font-size: clamp(24px, 3vw, 34px); }
.zone { position: relative; margin-top: 20px; }
svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; animation: couler 1s var(--sortie); }
@keyframes couler { from { clip-path: inset(-4px 100% -4px 0); } to { clip-path: inset(-4px 0 -4px 0); } }
path { fill: color-mix(in oklab, var(--s1) 26%, var(--surface)); transition: opacity .2s; }
path.retirees, path.trouees { fill: color-mix(in oklab, var(--s2) 60%, var(--surface)); }
path.corrigees { fill: color-mix(in oklab, var(--s1) 60%, var(--surface)); }
.pale { opacity: .25; }
rect { fill: var(--s1); }
rect.recues { fill: var(--champ); }
rect.retirees, rect.trouees { fill: var(--s2); }
ul { margin: 0; padding: 0; list-style: none; }
li { position: absolute; font-weight: 600; white-space: nowrap; animation: vient .3s calc(.2s + var(--n) * 90ms) both; }
.droite { right: 0; }
button { min-height: 32px; padding: 0; border: 0; background: none; font-weight: 600; cursor: help; }
li span { display: inline-block; line-height: 32px; }
@keyframes vient { from { opacity: 0; } }
@media (max-width: 480px) { li { font-size: 13px; } }
</style>
