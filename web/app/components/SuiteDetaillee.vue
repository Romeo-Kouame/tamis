<script setup lang="ts">
/* Au niveau simple, ce qui est rangé se dit, et s'ouvre d'un clic : rien n'est caché en silence. */
const { quoi } = defineProps<{ quoi: string }>()
const { niveau, detaille } = useDetail()
</script>

<template>
  <p v-if="!detaille" class="rangee"><span>{{ quoi }}</span><button class="lien" type="button" @click="niveau = 'detaille'">Tout afficher</button></p>
</template>

<style scoped>
.rangee { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; padding: 14px 18px; border-radius: 14px; background: var(--brume); text-align: left; }
</style>
