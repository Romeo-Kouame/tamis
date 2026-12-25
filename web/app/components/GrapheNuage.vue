<script setup lang="ts">
const { nuage } = defineProps<{ nuage: Nuage }>()
const etendue = (k: 0 | 1) => {
  const v = nuage.points.map(p => p[k]), g = graduer(Math.min(...v), Math.max(...v))
  return { bas: g[0]!, haut: g.at(-1)!, g }
}
const x = computed(() => etendue(0)), y = computed(() => etendue(1))
const part = (v: number, e: { bas: number, haut: number }) => (v - e.bas) / (e.haut - e.bas) * 100
const lu = ref<[number, number] | null>(null)
function survoler(e: PointerEvent) {
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect()
  const cx = (e.clientX - r.left) / r.width * 100, cy = 100 - (e.clientY - r.top) / r.height * 100
  let mieux = 5
  lu.value = null
  for (const p of nuage.points) {
    const d = Math.hypot(part(p[0], x.value) - cx, part(p[1], y.value) - cy)
    if (d < mieux) [mieux, lu.value] = [d, p]
  }
}
</script>

<template>
  <div class="nuage">
    <p class="lecture num petit">{{ lu ? `${nuage.x.label} ${nombre(lu[0], nuage.x.unit)}, ${nuage.y.label} ${nombre(lu[1], nuage.y.unit)}` : 'Survolez un point pour lire ses valeurs' }}</p>
    <div class="corps" aria-hidden="true">
      <div class="axe-y num"><span v-for="g in y.g" :key="g" :style="{ bottom: `${part(g, y)}%` }">{{ court(g) }}</span></div>
      <div class="zone" @pointermove="survoler" @pointerleave="lu = null">
        <i v-for="g in y.g" :key="g" class="grille" :class="{ zero: !g }" :style="{ bottom: `${part(g, y)}%` }" />
        <i v-for="(p, i) in nuage.points" :key="i" class="point" :style="{ left: `${part(p[0], x)}%`, bottom: `${part(p[1], y)}%` }" />
        <i v-if="lu" class="point lu" :style="{ left: `${part(lu[0], x)}%`, bottom: `${part(lu[1], y)}%` }" />
      </div>
      <div class="axe-x num"><span v-for="g in x.g" :key="g" :style="{ left: `${part(g, x)}%` }">{{ court(g) }}</span></div>
    </div>
  </div>
</template>

<style scoped>
.corps { display: grid; grid-template-columns: 52px minmax(0, 1fr); margin-top: 16px; font-size: 13px; color: var(--gris); }
.axe-y { position: relative; }
.axe-y span { position: absolute; right: 10px; transform: translateY(50%); white-space: nowrap; }
.zone { position: relative; height: 180px; margin-right: 18px; }
.grille { position: absolute; inset-inline: 0; height: 1px; background: var(--trait); }
.zero { background: var(--champ); }
.point { position: absolute; width: 7px; height: 7px; margin: 0 0 -3.5px -3.5px; border-radius: 50%; background: var(--s1); opacity: .5; }
.lu { width: 14px; height: 14px; margin: 0 0 -7px -7px; opacity: 1; border: 2px solid var(--surface); }
.axe-x { position: relative; grid-column: 2; height: 20px; margin: 8px 18px 0 0; }
.axe-x span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
</style>
