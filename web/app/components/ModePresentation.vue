<script setup lang="ts">
/* Une décision par écran, pour une réunion. Les mêmes grains passent d'un graphique au suivant. L'adresse garde l'écran affiché. */
import { ChevronLeft, ChevronRight, Maximize, Minimize, X } from '@lucide/vue'

const { resultat: res, cube, scenario = '' } = defineProps<{ resultat: Resultat, cube: Cube, scenario?: string }>()
const ecran = defineModel<number>({ required: true })
const emit = defineEmits<{ fermer: [] }>()

interface Diapo { cle: string, titre: string, sorte: 'titre' | 'decision' | 'simulation' | 'suite', decision?: Decision, figure: Figure | null, texte?: string, chiffres?: { nom: string, texte: string }[] }

/* Le scénario réglé dans « Et si ? » a son écran : il montre la marge d'après, valeur par valeur. */
const simulee = ((): Diapo | null => {
  const s = lireScenario(cube, scenario)
  if (!s || !ecrireScenario(s)) return null
  const quoi = resultatDe(cube, s.roles)!, bases = basesDe(cube, s.dimension, s.roles), d = cube.dimensions.find(x => x.id === s.dimension)!
  const apres = bases.map(b => ({ b, r: s.reglages[b.i], v: simuler(b, s.reglages[b.i]) })), regles = apres.filter(x => !neutre(x.r))
  const somme = (v: number[]) => v.reduce((a, b) => a + b, 0), total = somme(apres.map(x => x.v)), avant = somme(bases.map(b => b.valeur))
  return {
    cle: 'simulation', sorte: 'simulation', titre: `Et si ? ${regles.length === 1 ? `${regles[0]!.b.nom} : ${direReglage(regles[0]!.r!)}` : `${regles.length} changements à la fois`}`,
    chiffres: [{ nom: `${quoi.nom} aujourd'hui`, texte: nombre(avant, quoi.unite) }, { nom: 'Après', texte: nombre(total, quoi.unite) }],
    texte: 'Calcul sur les ventes passées, pas une prévision : la réaction des clients est une hypothèse.',
    figure: { sorte: 'colonnes', legende: `${quoi.nom} après changement, par ${d.label.toLowerCase()}${quoi.unite ? `, en ${quoi.unite.toUpperCase()}` : ''}`, colonnes: apres.map(x => ({ nom: x.b.nom, v: x.v, texte: court(x.v), vise: !neutre(x.r) })) },
  }
})()
const diapos: Diapo[] = [
  { cle: 'titre', sorte: 'titre', titre: res.objective || 'Ce que disent ces données', figure: { sorte: 'pluie' }, texte: res.answer ?? undefined },
  ...res.decisions.map((d): Diapo => ({ cle: d.id, sorte: 'decision', titre: d.title, decision: d, figure: figureDe(cube, res, d) })),
  ...(simulee ? [simulee] : []),
  ...(res.decisions.length > 1 ? [{ cle: 'suite', sorte: 'suite' as const, titre: 'Ce qu\'il faut retenir', figure: { sorte: 'sol' as const } }] : []),
]
/* Ni « dois- / je », ni un point-virgule seul en début de ligne. */
const souder = (t: string) => t.replace(/ (?=[:;?!»])/g, '\u00a0').replace(/(?<=\p{L})-(?=\p{L})/gu, '\u2060-\u2060')
const rang = computed(() => Math.min(diapos.length, Math.max(1, ecran.value)) - 1)
const diapo = computed(() => diapos[rang.value]!)
const aller = (n: number) => {
  if (n >= 0 && n < diapos.length && n !== rang.value) ecran.value = n + 1
}

const boite = useTemplateRef('boite'), toile = useTemplateRef('toile'), zone = useTemplateRef('zone'), titre = useTemplateRef<HTMLElement>('titre'), barre = useTemplateRef('barre')
const taille = useTaille(() => boite.value), place = useTaille(() => zone.value)
const TETE = 30, PIED = 46
const affichee = computed((): Figure | null => {
  const f = diapo.value.figure
  // Douze mois se lisent en colonnes fines ; des catégories ont besoin de place pour leur nom.
  if (f?.sorte !== 'colonnes' || diapo.value.decision && !diapo.value.decision.filter.dimension) return f
  return { ...f, colonnes: reduire(f.colonnes, Math.max(3, Math.min(8, Math.floor(place.value.l / 56)))) }
})
const cachees = computed(() => diapo.value.figure?.sorte === 'colonnes' && affichee.value?.sorte === 'colonnes' ? diapo.value.figure.colonnes.length - affichee.value.colonnes.length : 0)
const reperes = computed(() => {
  const f = affichee.value
  if (f?.sorte !== 'colonnes' || !place.value.l) return null
  const h = Math.max(40, place.value.h - TETE - PIED - (f.colonnes.some(c => c.v < 0) ? TETE : 0)), { zero, pas, hauteurs } = calibrer(f.colonnes, place.value.l, h)
  const temps = !!diapo.value.decision && !diapo.value.decision.filter.dimension
  return {
    h, pas, zero: TETE + zero,
    // Une série de mois ne garde que ses deux bouts ; le reste se lit à la hauteur.
    colonnes: f.colonnes.map((c, i) => ({ ...c, x: i * pas, y: c.v < 0 ? TETE + zero + hauteurs[i]! + 4 : TETE + zero - hauteurs[i]! - 27, dit: !temps || c.vise || i === 0 || i === f.colonnes.length - 1, nomme: pas > 34 || i % Math.ceil(34 / pas) === 0 })),
  }
})

let dessin: ReturnType<typeof creerToile> | undefined
function placer(duree: number) {
  if (!dessin || !boite.value || !zone.value || !taille.value.l) return
  const b = boite.value.getBoundingClientRect(), z = zone.value.getBoundingClientRect()
  dessin.dimensionner(taille.value.l, taille.value.h)
  const cadre = { x: z.left - b.left, y: z.top - b.top, l: z.width, h: z.height }
  if (affichee.value?.sorte === 'colonnes' && reperes.value) Object.assign(cadre, { y: cadre.y + TETE, h: reperes.value.h })
  dessin.aller(disposer(affichee.value, cadre, { l: taille.value.l, h: taille.value.h - barre.value!.offsetHeight }), duree)
}

/* Plein écran, écran allumé : le minimum pour projeter. Les deux sont facultatifs selon le navigateur. */
const plein = ref(false), possible = ref(false)
let sortie = false, veille: WakeLockSentinel | undefined
const basculer = () => {
  sortie = plein.value
  void (plein.value ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {})
}
function surPlein() {
  const avant = plein.value
  plein.value = !!document.fullscreenElement
  // Échap quitte le plein écran : c'est aussi la fin de la présentation, sauf si le bouton a été utilisé.
  if (avant && !plein.value && !sortie) boite.value?.close()
  sortie = false
}
function fermee() {
  if (document.fullscreenElement) void document.exitFullscreen().catch(() => {})
  emit('fermer')
}

function touche(e: KeyboardEvent) {
  if (e.ctrlKey || e.metaKey || e.altKey) return
  const surBouton = (e.target as HTMLElement).closest('button')
  const vers = { ArrowRight: 1, ArrowDown: 1, PageDown: 1, ArrowLeft: -1, ArrowUp: -1, PageUp: -1 }[e.key] ?? (e.key === ' ' && !surBouton ? (e.shiftKey ? -1 : 1) : 0)
  if (vers) aller(rang.value + vers)
  else if (e.key === 'Home') aller(0)
  else if (e.key === 'End') aller(diapos.length - 1)
  else return
  e.preventDefault()
}
let appui: { x: number, y: number } | null = null
function lever(e: PointerEvent) {
  if (!appui || e.pointerType === 'mouse') return
  const x = e.clientX - appui.x, y = e.clientY - appui.y
  appui = null
  if (Math.abs(x) > 50 && Math.abs(x) > 1.5 * Math.abs(y)) aller(rang.value + (x < 0 ? 1 : -1))
}

onMounted(() => {
  boite.value!.showModal()
  possible.value = !!document.fullscreenEnabled
  plein.value = !!document.fullscreenElement
  document.addEventListener('fullscreenchange', surPlein)
  dessin = creerToile(toile.value!)
  void navigator.wakeLock?.request('screen').then(v => veille = v).catch(() => {})
  titre.value?.focus({ preventScroll: true })
})
onBeforeUnmount(() => {
  document.removeEventListener('fullscreenchange', surPlein)
  void veille?.release()
  // Fermée par le bouton « retour » : la fenêtre n'a pas eu le temps de le faire.
  if (document.fullscreenElement) void document.exitFullscreen().catch(() => {})
  dessin?.detruire()
})
watch([taille, place], () => placer(0), { flush: 'post' })
watch(rang, async () => {
  await nextTick()
  placer(900)
  titre.value?.focus({ preventScroll: true })
})
</script>

<template>
  <dialog ref="boite" class="presentation" :class="diapo.sorte" aria-label="Mode présentation" @keydown="touche" @close="fermee" @pointerdown="appui = { x: $event.clientX, y: $event.clientY }" @pointerup="lever" @pointercancel="appui = null">
    <canvas ref="toile" aria-hidden="true" />
    <div class="scene">
      <div :key="diapo.cle" class="texte">
        <h2 ref="titre" tabindex="-1">{{ souder(diapo.titre) }}<span class="cache">, écran {{ rang + 1 }} sur {{ diapos.length }}</span></h2>
        <template v-if="diapo.decision">
          <p class="fort">{{ souder(diapo.decision.action) }}</p>
          <p class="detail">{{ souder(diapo.decision.explanation ?? diapo.decision.evidence) }}</p>
          <NiveauConfiance :niveau="diapo.decision.confidence" />
        </template>
        <template v-else-if="diapo.sorte === 'suite'">
          <ol>
            <li v-for="d in res.decisions" :key="d.id"><strong>{{ d.title }}</strong><NiveauConfiance :niveau="d.confidence" /></li>
          </ol>
        </template>
        <template v-else>
          <p v-if="diapo.texte" class="fort">{{ souder(diapo.texte) }}</p>
          <dl>
            <template v-if="diapo.chiffres"><div v-for="c in diapo.chiffres" :key="c.nom"><dt>{{ c.nom }}</dt><dd class="num">{{ c.texte }}</dd></div></template>
            <template v-else><div v-for="f in faitsDe(res)" :key="f.nom"><dt>{{ f.nom }}<span v-if="f.suite">{{ f.suite }}</span></dt><dd class="num">{{ nombre(f.valeur) }}</dd></div></template>
          </dl>
        </template>
      </div>
      <figure v-show="diapo.sorte !== 'suite' && (diapo.figure || diapo.sorte === 'titre')">
        <figcaption v-if="affichee && 'legende' in affichee">{{ affichee.legende }}{{ cachees ? `. ${cachees > 1 ? `${cachees} autres valeurs ne tiennent` : 'Une autre valeur ne tient'} pas sur cet écran.` : '' }}</figcaption>
        <div ref="zone" class="zone">
          <div v-if="reperes" :key="diapo.cle" class="reperes" aria-hidden="true">
            <b :style="{ top: `${reperes.zero}px` }" />
            <template v-for="c in reperes.colonnes" :key="c.nom">
              <span v-if="c.dit" class="valeur num" :class="{ vise: c.vise }" :style="{ left: `${c.x}px`, width: `${reperes.pas}px`, top: `${c.y}px` }"><i>{{ c.texte }}</i></span>
              <span v-if="c.nomme" class="nom" :class="{ vise: c.vise }" :style="{ left: `${c.x}px`, width: `${reperes.pas}px` }">{{ c.nom }}</span>
            </template>
          </div>
        </div>
      </figure>
    </div>
    <div ref="barre" class="commandes">
      <button type="button" :disabled="rang === 0" aria-label="Écran précédent" @click="aller(rang - 1)"><ChevronLeft :size="26" aria-hidden="true" /></button>
      <span class="num" aria-hidden="true">{{ rang + 1 }} / {{ diapos.length }}</span>
      <button type="button" :disabled="rang === diapos.length - 1" aria-label="Écran suivant" @click="aller(rang + 1)"><ChevronRight :size="26" aria-hidden="true" /></button>
      <i class="avance" aria-hidden="true"><i :style="{ transform: `scaleX(${(rang + 1) / diapos.length})` }" /></i>
      <button v-if="possible" type="button" :aria-label="plein ? 'Quitter le plein écran' : 'Plein écran'" @click="basculer"><component :is="plein ? Minimize : Maximize" :size="22" aria-hidden="true" /></button>
      <button type="button" class="fin-presentation" @click="boite?.close()"><X :size="24" aria-hidden="true" />Quitter</button>
    </div>
  </dialog>
</template>

<style scoped>
.presentation {
  --s1: #aab1ff; --s2: #ff9a5f; --encre: #fff; --gris: #d3d8ff; --action: #d3d8ff; --surface: #2a349f;
  position: fixed; inset: 0; width: 100vw; height: 100dvh; max-width: none; max-height: none; margin: 0; padding: 0; border: 0; overflow: hidden; touch-action: pan-y;
  background: radial-gradient(60vw 80vh at 76% 40%, var(--lueur), transparent 76%), var(--indigo); color: #fff;
}
.presentation[open] { display: grid; grid-template-rows: minmax(0, 1fr) auto; animation: parait .3s; }
@keyframes parait { from { opacity: 0; } }
canvas { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
.scene { position: relative; display: grid; grid-template-rows: auto minmax(0, 1fr); gap: 20px; padding: clamp(20px, 4vh, 56px) max(20px, 5vw) 8px; overflow: auto; }
.texte { display: grid; align-content: center; justify-items: start; gap: clamp(12px, 2vh, 26px); animation: vient .45s .08s var(--sortie) backwards; }
@keyframes vient { from { opacity: 0; transform: translateY(16px); } }
h2 { max-width: 20ch; outline: none; font-size: clamp(27px, 4.1vw, 84px); line-height: 1.06; }
.titre h2 { font-size: clamp(36px, 5.8vw, 120px); }
.texte p { max-width: 46ch; text-align: left; font-size: clamp(16px, 1.35vw, 28px); }
.fort { font-weight: 650; font-size: clamp(18px, 1.7vw, 36px) !important; }
.detail { color: var(--gris); }
.texte :deep(.niveau) { font-size: clamp(15px, 1.15vw, 22px); }
dl { display: flex; flex-wrap: wrap; gap: 20px clamp(28px, 4vw, 80px); }
dl > div { display: flex; flex-direction: column-reverse; justify-content: flex-end; gap: 6px; }
dd { font: 800 clamp(34px, 4.2vw, 88px)/1 var(--titres); letter-spacing: -.03em; white-space: nowrap; }
dt { max-width: 20ch; font-size: clamp(15px, 1.2vw, 24px); font-weight: 600; }
dt span { display: block; color: var(--gris); font-weight: 400; }
figure { display: grid; grid-template-rows: auto minmax(0, 1fr); gap: 10px; min-height: 250px; margin: 0; }
figcaption { color: var(--gris); font-size: clamp(14px, 1.15vw, 22px); }
.zone { position: relative; grid-row: 2; }
.reperes { animation: parait .4s .55s backwards; }
.reperes > * { position: absolute; }
.reperes > b { left: 0; right: 0; height: 1.5px; background: #ffffff80; }
.reperes span { text-align: center; font-size: clamp(12px, 1.12vw, 22px); line-height: 1.15; }
.valeur i { display: inline-block; padding: 1px 6px; border-radius: 6px; font-weight: 700; white-space: nowrap; }
.valeur.vise i { background: var(--citron); color: var(--sur-citron); }
.nom { bottom: 0; height: 40px; padding: 4px 3px 0; overflow: hidden; color: var(--gris); }
.nom.vise { color: #fff; font-weight: 700; }
.suite .scene { grid-template: minmax(0, 1fr) / minmax(0, 1fr); padding-bottom: 60px; }
.suite h2 { max-width: none; }
.suite ol { display: grid; gap: 0 clamp(32px, 5vw, 90px); width: 100%; }
.suite li { display: grid; justify-items: start; gap: 4px; padding-block: clamp(8px, 1.6vh, 20px); border-top: 1px solid #ffffff40; text-align: left; hyphens: manual; }
.suite strong { font-size: clamp(16px, 1.45vw, 30px); line-height: 1.25; }
.suite li :deep(.niveau) { color: var(--gris); font-size: clamp(13px, .95vw, 18px); }
.commandes { position: relative; display: flex; align-items: center; gap: 8px; padding: 10px max(12px, 3vw) max(12px, env(safe-area-inset-bottom)); }
.commandes button { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-width: 48px; min-height: 48px; padding: 0 10px; border: 0; border-radius: 12px; background: #14173a80; color: #fff; font-weight: 650; cursor: pointer; transition: background .15s; }
.commandes button:hover:enabled { background: #14173acc; }
.commandes button:disabled { opacity: .4; cursor: default; }
.commandes > .num { min-width: 58px; text-align: center; font-weight: 650; }
.commandes .fin-presentation { padding-inline: 14px 18px; }
.presentation :focus-visible { outline-color: #fff; }
.presentation h2:focus-visible { outline: none; }
.avance { flex: 1; height: 4px; margin-inline: 8px; border-radius: 4px; background: #ffffff33; overflow: hidden; }
.avance i { display: block; height: 100%; background: var(--citron); transform-origin: left; transition: transform .5s var(--sortie); }
@media (min-width: 900px) and (orientation: landscape) {
  .scene { grid-template: minmax(0, 1fr) / minmax(0, 1fr) minmax(0, 1.05fr); gap: 5vw; align-items: stretch; }
  figure { padding-block: 5vh 2vh; }
  .suite ol { grid-template-columns: 1fr 1fr; }
}
/* Téléphone couché : tout tient en hauteur. */
@media (max-height: 520px) and (orientation: landscape) {
  .scene { grid-template: minmax(0, 1fr) / minmax(0, 1fr) minmax(0, 1fr); padding-block: 12px 0; gap: 24px; }
  h2, .titre h2 { font-size: 24px; }
  .detail { display: none; }
  figure { min-height: 0; }
  .commandes { padding-block: 4px; }
}
</style>
