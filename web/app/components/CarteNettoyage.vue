<script setup lang="ts">
/* Le fichier couché, une bande par colonne. La maille passe dessus : à sa gauche, le fichier propre ; à sa droite, le fichier reçu. */
import { RotateCcw } from '@lucide/vue'
import type { Trace } from '~/utils/toile'

const { impact, colonnes } = defineProps<{ impact: Impact, colonnes: { id: string, name: string }[] }>()
const MAX = 12, RANG = 30, BANDE = 14
const carte = impact.map, B = carte.lines.length
const somme = (t: number[]) => t.reduce((s, v) => s + v, 0)
const retirees = somme(carte.removed)

/* Les colonnes sans problème se montrent aussi, tant qu'il reste de la place. */
const rangs = (() => {
  const connues = new Map(carte.columns.map(c => [c.id, c]))
  const nettes = colonnes.filter(c => !connues.has(c.id)).length, place = MAX - +(retirees > 0)
  const toutes = colonnes.map(c => ({ nom: c.name, c: connues.get(c.id) }))
  const montrees = toutes.length <= place ? toutes : toutes.filter(r => r.c).slice(0, place)
  return { montrees, cachees: toutes.length - montrees.length, nettes }
})()
const lignes = [...(retirees ? [{ nom: 'Lignes en trop', c: undefined }] : []), ...rangs.montrees]
const totaux = (['wrong', 'empty', 'wrong_after', 'empty_after'] as const).map(k => carte.columns.reduce((s, c) => s + somme(c[k]), 0)) as [number, number, number, number]

const zone = useTemplateRef('zone')
const taille = useTaille(() => zone.value)
const curseur = ref(B)
const formes = computed(() => {
  const pas = taille.value.l / B, sortie: Trace[] = []
  const grain = (cle: string, r: number, b: number, n: number, teinte: 'fond' | 's2', reste: boolean) => {
    const d = Math.min(BANDE - 2, pas * 0.86, 5 + 2 * Math.sqrt(n))
    // Un problème réglé traverse la maille ; un problème laissé reste à sa place.
    sortie.push({ cle, x: (b + 0.5) * pas - d / 2, y: r * RANG + (BANDE - d) / 2 + (reste ? 0 : RANG * 0.7), l: d, h: d, arrondi: d / 2, teinte, opacite: reste ? 1 : 0 })
  }
  lignes.forEach(({ c }, r) => {
    for (let b = 0; b < B; b++) {
      const propre = b < curseur.value
      if (!c) {
        if (retirees && r === 0 && carte.removed[b]) grain(`${r}-${b}`, r, b, carte.removed[b]!, 's2', !propre)
        continue
      }
      const vides = propre ? c.empty_after[b]! : c.empty[b]!, souci = propre ? c.wrong_after[b]! : c.wrong[b]!
      if (c.empty[b] || c.empty_after[b]) grain(`${r}-${b}-v`, r, b, vides || 1, 'fond', vides > 0)
      if (c.wrong[b] || c.wrong_after[b]) grain(`${r}-${b}-p`, r, b, souci || c.wrong[b]!, 's2', souci > 0)
    }
  })
  return sortie
})

let arreter = () => {}
function jouer() {
  arreter()
  arreter = animer(1900, t => curseur.value = Math.round(t / 1900 * B))
}
let oeil: IntersectionObserver | undefined
onMounted(() => {
  if (calme()) return
  curseur.value = 0
  oeil = new IntersectionObserver(([e]) => {
    if (!e!.isIntersecting) return
    oeil!.disconnect()
    jouer()
  }, { threshold: 0.4 })
  oeil.observe(zone.value!)
})
onBeforeUnmount(() => {
  oeil?.disconnect()
  arreter()
})
const etat = computed(() => curseur.value === 0 ? 'Fichier reçu' : curseur.value === B ? 'Fichier nettoyé' : `Nettoyé jusqu'à la ligne ${nombre(somme(carte.lines.slice(0, curseur.value)))}`)
const accord = (n: number, un: string, plusieurs: string) => `${nombre(n)}${'\u00a0'}${n > 1 ? plusieurs : un}`
</script>

<template>
  <section class="nettoyage" aria-labelledby="titre-carte">
    <div class="tete">
      <div>
        <h2 id="titre-carte">Où étaient les problèmes</h2>
        <p>À la réception : {{ accord(totaux[0], 'case à vérifier', 'cases à vérifier') }} et {{ accord(totaux[1], 'case vide', 'cases vides') }}. Après nettoyage : {{ accord(totaux[2], 'case laissée telle quelle', 'cases laissées telles quelles') }} et {{ accord(totaux[3], 'case vide', 'cases vides') }}.</p>
        <p v-if="totaux[3] > totaux[1]" class="muet">Il y a plus de cases vides qu'avant, car des valeurs illisibles ou écartées ont été vidées plutôt que devinées.</p>
        <div class="rang bulles"><MotAide mot="nettoyer" pastille>Pourquoi nettoyer&nbsp;?</MotAide><MotAide mot="carte" pastille>Comment lire ce dessin&nbsp;?</MotAide></div>
      </div>
      <button class="btn rejouer" type="button" @click="jouer"><RotateCcw :size="20" :stroke-width="1.75" aria-hidden="true" />Revoir le nettoyage</button>
    </div>
    <div class="corps">
      <ul class="noms" :style="{ gridAutoRows: `${RANG}px` }">
        <li v-for="(l, i) in lignes" :key="i">{{ l.nom }}<span v-if="l.c" class="cache"> : {{ somme(l.c.wrong) }} à vérifier et {{ somme(l.c.empty) }} vides avant, {{ somme(l.c.wrong_after) }} et {{ somme(l.c.empty_after) }} après</span></li>
      </ul>
      <div ref="zone" class="zone" :style="{ height: `${lignes.length * RANG}px` }" aria-hidden="true">
        <i v-for="(_, i) in lignes" :key="i" class="bande" :style="{ top: `${i * RANG}px`, height: `${BANDE}px` }" />
        <div class="propre" :style="{ clipPath: `inset(0 ${100 - curseur / B * 100}% 0 0)` }"><i v-for="(_, i) in lignes" :key="i" class="bande" :style="{ top: `${i * RANG}px`, height: `${BANDE}px` }" /></div>
        <ToileFormes v-if="taille.l" class="toile" :formes="formes" :largeur="taille.l" :hauteur="lignes.length * RANG" :duree="420" />
        <i class="maille" :style="{ left: `${curseur / B * 100}%` }" />
      </div>
      <input v-model.number="curseur" class="curseur" type="range" min="0" :max="B" aria-label="Passer la maille sur le fichier" :aria-valuetext="etat" @pointerdown="arreter()" @keydown="arreter()">
      <p class="bornes petit muet num"><span>Première ligne</span><strong>{{ etat }}</strong><span>Dernière ligne</span></p>
    </div>
    <p class="legende petit muet"><span><i class="orange" />au moins une case à vérifier</span><span><i class="trou" />au moins une case vide</span><span>Un grain couvre {{ Math.max(...carte.lines) > 1 ? 'jusqu\'à ' : '' }}{{ accord(Math.max(...carte.lines), 'ligne', 'lignes') }}{{ rangs.cachees ? `. ${accord(rangs.cachees, 'autre colonne n\'est pas dessinée', 'autres colonnes ne sont pas dessinées')}, dont ${accord(Math.min(rangs.nettes, rangs.cachees), 'sans problème', 'sans problème')}` : '' }}.</span></p>
  </section>
</template>

<style scoped>
.nettoyage { display: grid; gap: 24px; padding-top: 32px; border-top: 2px solid var(--encre); }
.tete { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: end; gap: 16px 40px; }
.tete > div { display: grid; gap: 8px; flex: 1 1 420px; }
.tete p { max-width: 68ch; }
h2 { font-size: clamp(24px, 3vw, 34px); }
.corps { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 0 20px; }
.noms { display: grid; margin: 0; padding: 0; list-style: none; max-width: 150px; }
.noms li { height: 14px; line-height: 14px; overflow: hidden; text-align: right; text-overflow: ellipsis; white-space: nowrap; font-size: 15px; overflow: clip; overflow-clip-margin: 6px; }
.zone { position: relative; }
.bande { position: absolute; inset-inline: 0; border-radius: 4px; background: var(--trait); }
.propre { position: absolute; inset: 0; }
.propre .bande { background: var(--s1); }
.toile { position: absolute; inset: 0; }
.maille { position: absolute; inset-block: -10px 0; width: 0; border-left: 3px dashed var(--encre); transform: translateX(-1.5px); }
.curseur { grid-column: 2; width: calc(100% + 22px); height: 44px; margin: 0 -11px; accent-color: var(--action); cursor: ew-resize; }
.bornes { grid-column: 2; display: flex; justify-content: space-between; gap: 12px; }
.bornes strong { color: var(--encre); }
.legende { display: flex; flex-wrap: wrap; gap: 4px 22px; }
.legende span { display: inline-flex; align-items: center; gap: 8px; }
.legende i { flex: none; width: 12px; height: 12px; border-radius: 50%; }
.orange { background: var(--s2); }
.trou { background: var(--fond); box-shadow: 0 0 0 4px var(--s1); margin-inline: 4px; }
@media (max-width: 560px) { .noms { max-width: 92px; } .noms li { font-size: 13px; } .corps { gap: 0 12px; } .bornes span { display: none; } .bornes { justify-content: center; } }
.bulles { margin-top: 14px; gap: 8px; }
</style>
