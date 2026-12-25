<script setup lang="ts">
/* La toile n'est qu'une image : chaque graphique garde à côté son texte, son clavier et son tableau. */
const { formes, largeur, hauteur, actif = null, duree = 620, marge = 0 } = defineProps<{
  formes: Trace[], largeur: number, hauteur: number, actif?: number | null, duree?: number, marge?: number
}>()
const emit = defineEmits<{ survol: [number | null], choisir: [number] }>()
const toile = useTemplateRef('toile')
let dessin: ReturnType<typeof creerToile> | undefined
let theme: MutationObserver | undefined

const trouver = (e: PointerEvent | MouseEvent) => {
  const r = toile.value!.getBoundingClientRect()
  return dessin!.trouver(e.clientX - r.left, e.clientY - r.top, marge)
}
const choisir = (e: MouseEvent) => {
  const i = trouver(e)
  if (i !== null) emit('choisir', i)
}
onMounted(() => {
  dessin = creerToile(toile.value!)
  dessin.dimensionner(largeur, hauteur)
  dessin.aller(formes, 0)
  const recolorer = () => dessin!.recolorer()
  theme = new MutationObserver(recolorer)
  theme.observe(document.documentElement, { attributeFilter: ['data-theme'] })
  const systeme = matchMedia('(prefers-color-scheme: dark)')
  systeme.addEventListener('change', recolorer)
  onBeforeUnmount(() => systeme.removeEventListener('change', recolorer))
})
const visible = () => {
  const r = toile.value!.getBoundingClientRect()
  return r.bottom > 0 && r.top < innerHeight
}
/* Un écran redimensionné se redessine d'un coup ; seule une nouvelle lecture s'anime, et seulement sous les yeux du lecteur. */
watch([() => formes, () => largeur, () => hauteur], ([f, l, h], [, avant]) => {
  dessin?.dimensionner(l, h)
  dessin?.aller(f, l === avant && visible() ? duree : 0)
}, { flush: 'post' })
watch(() => actif, i => dessin?.survoler(i))
onBeforeUnmount(() => {
  theme?.disconnect()
  dessin?.detruire()
})
</script>

<template>
  <canvas
    ref="toile" aria-hidden="true" :style="{ width: `${largeur}px`, height: `${hauteur}px` }"
    @pointermove="emit('survol', trouver($event))" @pointerdown="emit('survol', trouver($event))" @pointerleave="$event.pointerType === 'touch' || emit('survol', null)" @click="choisir"
  />
</template>
