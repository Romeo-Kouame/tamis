<script setup lang="ts">
/* Une seule bulle pour tout le site. Elle explique l'élément marqué « data-aide », sans jamais prendre le clavier. */
const ID = 'bulle-aide', ATTENTE = 300
const boite = useTemplateRef('boite')
const mot = ref<Mot>('score'), place = ref({ x: 0, y: 0 })
const e = computed<Explication>(() => LEXIQUE[mot.value])
let cible: HTMLElement | null = null, lu: Element | null = null, minuteur: ReturnType<typeof setTimeout> | undefined
const trouver = (ev: Event) => (ev.target as Element | null)?.closest?.<HTMLElement>('[data-aide]') ?? null

function cacher() {
  clearTimeout(minuteur)
  if (!cible) return
  lu?.removeAttribute('aria-describedby')
  cible = lu = null
  if (boite.value?.matches(':popover-open')) boite.value.hidePopover()
}
async function montrer(el: HTMLElement, decrit: Element = el) {
  clearTimeout(minuteur)
  if (cible === el || !estMot(el.dataset.aide!)) return
  cacher()
  cible = el
  mot.value = el.dataset.aide as Mot
  await nextTick()
  if (cible !== el || !el.isConnected || !boite.value) return
  boite.value.showPopover()
  // Un champ qui a déjà sa description la garde.
  if (!decrit.hasAttribute('aria-describedby')) {
    lu = decrit
    lu.setAttribute('aria-describedby', ID)
  }
  const r = el.getBoundingClientRect(), { offsetWidth: l, offsetHeight: h } = boite.value, bord = 12
  const dessous = r.bottom + 10 + h < innerHeight - bord
  place.value = { x: Math.max(bord, Math.min(r.left, innerWidth - l - bord)), y: dessous ? r.bottom + 10 : Math.max(bord, r.top - h - 10) }
}
const survoler = (ev: PointerEvent) => {
  if (ev.pointerType !== 'mouse') return
  clearTimeout(minuteur)
  // La souris peut aller sur la bulle sans la fermer.
  if (boite.value?.contains(ev.target as Node)) return
  const el = trouver(ev)
  if (el) minuteur = setTimeout(montrer, cible ? 60 : ATTENTE, el)
  else if (cible) minuteur = setTimeout(cacher, 160)
}
const viser = (ev: FocusEvent) => {
  const el = trouver(ev)
  if (el && (ev.target as Element).matches(':focus-visible') && !('souris' in document.documentElement.dataset)) void montrer(el, ev.target as Element)
  else if (!el) cacher()
}
/* Au doigt, un mot souligné s'ouvre et se referme d'un toucher. */
const toucher = (ev: MouseEvent) => {
  const el = trouver(ev)
  if (!el?.classList.contains('mot')) return cacher()
  if (cible === el && (ev as PointerEvent).pointerType !== 'mouse') cacher()
  else void montrer(el)
}
const touche = (ev: KeyboardEvent) => ev.key === 'Escape' && cacher()
const ECOUTES = [['pointerover', survoler], ['focusin', viser], ['click', toucher], ['keydown', touche]] as [string, EventListener][]
onMounted(() => {
  for (const [nom, f] of ECOUTES) document.addEventListener(nom, f)
  addEventListener('scroll', cacher, { passive: true, capture: true })
})
onBeforeUnmount(() => {
  for (const [nom, f] of ECOUTES) document.removeEventListener(nom, f)
  removeEventListener('scroll', cacher, { capture: true })
})
</script>

<template>
  <div :id="ID" ref="boite" class="aide" popover="manual" role="tooltip" :style="{ transform: `translate(${place.x}px, ${place.y}px)` }">
    <strong>{{ e.titre }}</strong>
    <p><b v-if="e.comment" class="quand">Pourquoi</b><TexteTamis :texte="lier(e.texte)" /></p>
    <p v-if="e.comment"><b class="quand">Comment</b><TexteTamis :texte="lier(e.comment)" /></p>
    <p v-if="e.avant" class="passage"><span class="cache">Avant : </span><s v-for="(a, i) in e.avant" :key="i">{{ lier(a) }}</s><span aria-hidden="true">→</span><span class="cache"> Après : </span><b>{{ lier(e.apres!) }}</b></p>
    <p v-if="e.exemple" class="exemple">{{ lier(e.exemple) }}</p>
  </div>
</template>

<style scoped>
.aide { position: fixed; inset: 0 auto auto 0; width: max-content; max-width: min(380px, calc(100vw - 24px)); margin: 0; padding: 14px 18px 16px; border: 1px solid var(--champ); border-radius: 14px; background: var(--surface); color: var(--encre); font: 400 15px/1.5 "Atkinson Hyperlegible Next Variable", sans-serif; }
.aide:popover-open { display: grid; gap: 6px; animation: vient-aide .16s ease-out; }
strong { color: var(--action); }
p { text-align: left; hyphens: manual; }
.exemple { margin-top: 4px; color: var(--gris); }
/* « Pourquoi », « Comment » : deux réponses, deux lignes qui se repèrent d'un coup d'œil. */
.quand { display: block; color: var(--gris); font-size: 14px; font-weight: 600; }
.passage { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; margin-top: 4px; font-size: 14px; }
.passage s { padding: 2px 9px; border-radius: 7px; background: var(--err-f); color: var(--err); text-decoration-thickness: 1px; }
.passage b { padding: 2px 9px; border-radius: 7px; background: var(--ok-f); color: var(--ok); }
@keyframes vient-aide { from { opacity: 0; } }
</style>
