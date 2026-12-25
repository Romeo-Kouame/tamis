<script setup lang="ts">
const { mode, progres = 0 } = defineProps<{ mode: 'accueil' | 'progres', progres?: number }>()

const toile = useTemplateRef('toile')
let tamis: ReturnType<typeof creerTamis> | undefined
let taille: ResizeObserver | undefined

const ecarter = (e: PointerEvent) => {
  if (e.pointerType === 'touch' || !toile.value) return
  const r = toile.value.getBoundingClientRect()
  tamis?.ecarter(e.clientX - r.left, e.clientY - r.top)
}
onMounted(() => {
  tamis = creerTamis(toile.value!, mode)
  let largeur = toile.value!.clientWidth
  if (mode === 'accueil') tamis.jouer()
  else {
    tamis.recaler()
    tamis.progresser(progres)
  }
  // Sur mobile, la barre d'adresse change la hauteur : seule la largeur compte.
  taille = new ResizeObserver(() => {
    if (toile.value && toile.value.clientWidth !== largeur) {
      largeur = toile.value.clientWidth
      tamis?.recaler()
    }
  })
  taille.observe(toile.value!)
})
watch(() => progres, p => tamis?.progresser(p))
onBeforeUnmount(() => {
  taille?.disconnect()
  tamis?.arreter()
})
defineExpose({ ecarter, jouer: () => tamis?.jouer() })
</script>

<template>
  <canvas ref="toile" />
</template>
