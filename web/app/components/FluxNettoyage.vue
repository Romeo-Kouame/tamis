<script setup lang="ts">
/* Ce que chaque ligne reçue est devenue : le fichier entier, un seul tas, se trie en trois sous les yeux du lecteur. Toucher un tas dit ce qui lui est arrivé. */
import { RotateCcw } from '@lucide/vue'
import type { Trace } from '~/utils/toile'

const { flux, journal } = defineProps<{ flux: Impact['flow'], journal: Resultat['corrections']['journal'] }>()
const garder = (f: (k: Impact['flow']['kept'][number]) => boolean) => flux.kept.filter(f).reduce((s, k) => s + k.count, 0)
const TAS = [
  { cle: 'bonnes', n: garder(k => !k.corrected), vides: garder(k => !k.corrected && !k.complete), nom: 'déjà bonnes', un: 'déjà bonne', teinte: 's1', force: 0.55 },
  { cle: 'corrigees', n: garder(k => k.corrected), vides: garder(k => k.corrected && !k.complete), nom: 'réparées', un: 'réparée', teinte: 's1', force: 1 },
  { cle: 'retirees', n: flux.removed.reduce((s, r) => s + r.count, 0), vides: 0, nom: 'retirées', un: 'retirée', teinte: 's2', force: 1 },
] as const
/* Un tas vide n'a rien à montrer. */
const tas = TAS.filter(t => t.n)
type Cle = typeof TAS[number]['cle']
const parties = flux.received - (TAS[2].n), lignes = (n: number) => compter(n, 'ligne')

const enlevees = new Set(flux.removed.map(r => r.id))
const reparations = journal.filter(j => j.status === 'applied' && j.count && !enlevees.has(j.id) && !j.id.startsWith('convert')).sort((a, b) => b.count - a.count)
const sorte = (id: string) => id.split('-')[0]!

/* Au plus 260 grains : au-delà, un grain compte pour plusieurs lignes, et la page le dit. */
const PAR = Math.max(1, Math.ceil(flux.received / 260)), H = 230
const grains = tas.flatMap((t, k) => {
  const nb = Math.max(1, Math.round(t.n / PAR)), troues = t.vides ? Math.max(1, Math.round(t.vides / PAR)) : 0
  return Array.from({ length: nb }, (_, i) => ({ k, vide: i >= nb - troues, rang: i, nb }))
})
/* Le même désordre à chaque fois : un fichier reçu est mélangé. */
const melange = (() => {
  const r = hasard(11), ordre = grains.map((_, i) => i)
  for (let i = ordre.length - 1; i > 0; i--) {
    const j = Math.floor(r() * (i + 1))
    ;[ordre[i], ordre[j]] = [ordre[j]!, ordre[i]!]
  }
  return ordre
})()

const zone = useTemplateRef('zone'), taille = useTaille(() => zone.value)
const trie = ref(true), choix = ref<Cle | null>(null), survol = ref<number | null>(null)
const formes = computed((): Trace[] => {
  const l = taille.value.l
  if (!l) return []
  const col = l / tas.length, plus = Math.max(...grains.map(g => g.nb))
  let d = 20
  for (; d > 3; d -= 0.5) if (Math.ceil(plus / Math.floor(col * 0.84 / d)) * d <= H) break
  const par = Math.max(1, Math.floor(col * 0.84 / d)), large = Math.max(1, Math.min(Math.floor(l * 0.9 / d), Math.ceil(Math.sqrt(grains.length * 3))))
  return grains.map((g, i) => {
    const m = melange[i]!, range = trie.value ? { x: (g.k + 0.5) * col + (g.rang % par - (Math.min(par, g.nb) - 1) / 2) * d, y: H - (Math.floor(g.rang / par) + 0.5) * d } : { x: l / 2 + (m % large - (large - 1) / 2) * d, y: H - (Math.floor(m / large) + 0.5) * d }
    // Une ligne qui garde un trou est un grain plus petit.
    const c = d * (g.vide ? 0.46 : 0.88), t = tas[g.k]!
    return { cle: `l${i}`, x: range.x - c / 2, y: range.y - c / 2, l: c, h: c, arrondi: c / 2, teinte: t.teinte, force: t.force, opacite: trie.value && choix.value && choix.value !== t.cle ? 0.28 : 1, retard: g.k * 160 + g.rang % 30 * 8 }
  })
})
const vise = computed(() => tas.find(t => t.cle === choix.value))
const choisir = (c: Cle) => choix.value = choix.value === c ? null : c

let minuteur: ReturnType<typeof setTimeout> | undefined
function jouer() {
  clearTimeout(minuteur)
  choix.value = null
  trie.value = false
  minuteur = setTimeout(() => trie.value = true, 1500)
}
let oeil: IntersectionObserver | undefined
onMounted(() => {
  if (calme()) return
  trie.value = false
  oeil = new IntersectionObserver(([e]) => {
    if (!e!.isIntersecting) return
    oeil!.disconnect()
    minuteur = setTimeout(() => trie.value = true, 700)
  }, { threshold: 0.5 })
  oeil.observe(zone.value!)
})
onBeforeUnmount(() => {
  oeil?.disconnect()
  clearTimeout(minuteur)
})
</script>

<template>
  <section class="flux" aria-labelledby="titre-flux">
    <div class="tete">
      <h2 id="titre-flux">Ce que chaque ligne est devenue</h2>
      <p>Vous avez envoyé <strong>{{ lignes(flux.received) }}</strong>. Tamis en garde <strong>{{ nombre(parties) }}</strong> pour l'analyse{{ TAS[2].n ? ` et en met ${nombre(TAS[2].n)} de côté` : '' }}.</p>
      <div class="rang">
        <MotAide mot="lignes" pastille>Comment lire ce dessin&nbsp;?</MotAide>
        <button class="lien" type="button" @click="jouer"><RotateCcw :size="18" :stroke-width="2" aria-hidden="true" />Revoir le tri</button>
      </div>
    </div>
    <div class="corps">
      <div>
        <div ref="zone" class="zone" :class="{ main: survol !== null }" :style="{ height: `${H}px` }">
          <ToileFormes v-if="taille.l" :formes="formes" :largeur="taille.l" :hauteur="H" :duree="760" :marge="14" @survol="survol = $event" @choisir="i => trie && choisir(tas[grains[i]!.k]!.cle)" />
        </div>
        <div class="tas" :class="{ attend: !trie }" role="group" aria-label="Les tas de lignes" :style="{ gridTemplateColumns: `repeat(${tas.length}, minmax(0, 1fr))` }">
          <button v-for="t in tas" :key="t.cle" type="button" :class="t.cle" :aria-pressed="choix === t.cle" @click="choisir(t.cle)"><b class="num">{{ nombre(t.n) }}</b>{{ t.n > 1 ? t.nom : t.un }}</button>
        </div>
        <p class="petit muet">{{ PAR > 1 ? `Un grain vaut environ ${PAR} lignes.` : 'Un grain est une ligne.' }}{{ tas.some(t => t.vides) ? ' Un petit grain : la ligne garde une case vide.' : '' }}</p>
      </div>
      <div class="detail" aria-live="polite">
        <Transition name="detail" mode="out-in">
          <div v-if="!vise" key="rien"><h3>Touchez un tas</h3><p>Vous verrez ce qui est arrivé à ses lignes, et pourquoi.</p></div>
          <div v-else :key="vise.cle">
            <template v-if="vise.cle === 'bonnes'">
              <h3>Rien à réparer</h3>
              <p>{{ vise.n > 1 ? `Ces ${nombre(vise.n)} lignes étaient propres dès l'arrivée. Tamis n'a changé aucune de leurs valeurs.` : 'Cette ligne était propre dès l\'arrivée. Tamis n\'a changé aucune de ses valeurs.' }}</p>
            </template>
            <template v-else-if="vise.cle === 'corrigees'">
              <h3>Au moins une case réparée</h3>
              <ul><li v-for="j in reparations.slice(0, 6)" :key="j.id"><MotAide :mot="sorte(j.id)">{{ j.title }}</MotAide><span class="num">{{ compter(j.count, 'case') }}</span></li></ul>
              <!-- Le reste vient des dates et des nombres réécrits : leur colonne entière est comptée, pas ces lignes seules. -->
              <p v-if="reparations.reduce((s, j) => s + j.count, 0) < vise.n" class="muet">Dans les autres, une date ou un nombre a été réécrit au même format que le reste.</p>
              <p v-if="reparations.length > 6" class="muet">Et {{ compter(reparations.length - 6, 'autre réparation', 'autres réparations') }}, dans le journal plus bas.</p>
            </template>
            <template v-else>
              <h3>Mises de côté</h3>
              <ul><li v-for="r in flux.removed" :key="r.id"><MotAide :mot="sorte(r.id)">{{ r.title }}</MotAide><span class="num">{{ lignes(r.count) }}</span></li></ul>
              <p>Elles ne comptent plus dans les totaux. Votre fichier d'origine, lui, n'a pas changé.</p>
            </template>
            <p v-if="vise.vides"><strong>{{ lignes(vise.vides) }}</strong> {{ vise.vides > 1 ? 'gardent' : 'garde' }} une case vide. Tamis la laisse vide plutôt que d'inventer une valeur.</p>
          </div>
        </Transition>
      </div>
    </div>
  </section>
</template>

<style scoped>
.flux { display: grid; gap: 28px; padding-top: 32px; border-top: 2px solid var(--encre); }
.tete { display: grid; gap: 12px; }
h2 { font-size: clamp(24px, 3vw, 34px); }
.tete p { font-size: 18px; }
.corps { display: grid; gap: 28px clamp(28px, 4vw, 64px); }
.zone { position: relative; border-bottom: 2px solid var(--champ); }
.main { cursor: pointer; }
.tas { display: grid; margin-top: 10px; transition: opacity .3s; }
.attend { opacity: 0; }
.tas button { --teinte: var(--s1); display: grid; justify-items: center; gap: 2px; margin-inline: 4px; padding: 12px 4px; border: 0; border-radius: 14px; background: none; color: var(--encre); font-weight: 600; cursor: pointer; transition: background .15s; }
.tas .retirees { --teinte: var(--s2); }
.tas button:hover { background: color-mix(in oklab, var(--teinte) 14%, transparent); }
.tas button[aria-pressed="true"] { background: color-mix(in oklab, var(--teinte) 20%, transparent); box-shadow: inset 0 0 0 2px var(--teinte); }
.tas b { font: 800 clamp(26px, 3vw, 44px)/1.05 var(--titres); letter-spacing: -.02em; }
.corps .petit { margin-top: 10px; }
.detail { min-height: 250px; padding: clamp(20px, 2.4vw, 32px); border-radius: 20px; background: var(--brume); }
.detail > div { display: grid; gap: 14px; }
h3 { font-size: 22px; }
ul { margin: 0; padding: 0; list-style: none; }
.detail :is(p, li, button) { text-align: left; }
li { display: flex; align-items: baseline; justify-content: space-between; gap: 6px 20px; padding-block: 11px; border-top: 1px solid var(--trait); }
li .num { flex: none; font-weight: 650; }
.detail-enter-active { transition: opacity .22s, transform .22s var(--sortie); }
.detail-leave-active { transition: opacity .1s; }
.detail-enter-from { opacity: 0; transform: translateY(8px); }
.detail-leave-to { opacity: 0; }
@media (min-width: 960px) { .corps { grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); align-items: start; } }
</style>
