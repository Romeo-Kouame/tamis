<script setup lang="ts">
/* Le dessin 3D du site. Il n'en existe qu'un : la page qui s'ouvre le reçoit, et ses grains prennent la nouvelle forme. */
const { forme, actif = true, accent = '#d8f24a' } = defineProps<{ forme: Forme, actif?: boolean, accent?: string }>()
const cadre = useTemplateRef('cadre'), plat = ref(false), sombre = useSombre()
let parti = false, scene: Awaited<ReturnType<typeof sculpture>> = null

async function montrer() {
  if (!actif) return
  scene = await sculpture()
  if (parti || !actif) return
  if (!scene) {
    plat.value = true
    return
  }
  if (scene.toile.parentElement !== cadre.value) cadre.value?.append(scene.toile)
  scene.prendre(forme, accent, sombre.value)
}
const bouger = (e: PointerEvent) => {
  if (!actif || !scene || e.pointerType !== 'mouse' || scene.toile.parentElement !== cadre.value) return
  const r = cadre.value!.getBoundingClientRect()
  if (r.bottom < 0) return
  scene.pointer((e.clientX - r.left) / r.width * 2 - 1, (e.clientY - r.top) / r.height * 2 - 1)
}
const sortir = () => scene?.quitter()
onMounted(() => {
  void montrer()
  addEventListener('pointermove', bouger, { passive: true })
  document.documentElement.addEventListener('pointerleave', sortir)
})
watch([() => forme, () => actif, () => accent, sombre], montrer)
onBeforeUnmount(() => {
  parti = true
  removeEventListener('pointermove', bouger)
  document.documentElement.removeEventListener('pointerleave', sortir)
})
</script>

<template>
  <div ref="cadre" class="sculpture" aria-hidden="true"><TamisAnime v-if="plat" mode="accueil" /></div>
</template>

<style scoped>
.sculpture { position: relative; width: 100%; height: 100%; min-height: 160px; }
.sculpture :deep(canvas) { position: absolute; inset: 0; width: 100%; height: 100%; }
</style>
