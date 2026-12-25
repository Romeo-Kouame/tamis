<script setup lang="ts">
/* Un nombre qui défile sans faire redessiner ce qui l'entoure. */
const { valeur, ecrire } = defineProps<{ valeur: number, ecrire: (v: number) => string }>()
const el = useTemplateRef('el')
let vu = valeur
let arreter = () => {}
watch(() => valeur, (fin) => {
  arreter()
  const debut = vu, duree = 480
  arreter = animer(duree, (t) => {
    vu = t === duree ? fin : debut + (fin - debut) * adoucir(t / duree)
    if (el.value) el.value.textContent = ecrire(vu)
  })
}, { flush: 'post' })
onBeforeUnmount(() => arreter())
</script>

<template>
  <span v-once ref="el">{{ ecrire(valeur) }}</span>
</template>
