<script setup lang="ts">
const { tranches, unite } = defineProps<{ tranches: [number, number, number][], unite: string | null }>()
const max = computed(() => Math.max(1, ...tranches.map(t => t[2])))
const lu = ref<number | null>(null)
</script>

<template>
  <div class="histo">
    <p class="lecture num petit" aria-live="polite">{{ lu === null ? `Tranche la plus fournie : ${nombre(max)} lignes` : `${nombre(tranches[lu]![2])} lignes, de ${nombre(tranches[lu]![0], unite)} à ${nombre(tranches[lu]![1], unite)}` }}</p>
    <div class="zone" aria-hidden="true" @pointerleave="lu = null">
      <span v-for="(t, i) in tranches" :key="i" @pointerenter="lu = i"><i :style="{ height: `${t[2] / max * 100}%` }" /></span>
    </div>
    <div class="bornes muet num" aria-hidden="true"><span>{{ nombre(tranches[0]![0], unite) }}</span><span>{{ nombre(tranches.at(-1)![1], unite) }}</span></div>
  </div>
</template>

<style scoped>
.zone { display: flex; gap: 2px; height: 190px; margin-top: 10px; border-bottom: 1px solid var(--champ); }
.zone span { flex: 1; display: flex; align-items: end; }
.zone span:hover { background: var(--brume); }
.zone i { width: 100%; background: var(--s1); border-radius: 3px 3px 0 0; transition: height .5s var(--sortie); }
.bornes { display: flex; justify-content: space-between; margin-top: 6px; font-size: 13px; }
</style>
