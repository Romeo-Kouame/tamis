<template>
  <span class="logo">
    <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
      <circle v-for="i in 9" :key="i" :cx="5 + (i - 1) % 3 * 10" :cy="5 + Math.floor((i - 1) / 3) * 10" r="3.9" :class="{ retenu: i === 5 }" />
    </svg>
    Tamis
  </span>
</template>

<style scoped>
.logo { display: inline-flex; align-items: center; gap: 10px; font-weight: 700; font-size: 21px; letter-spacing: -.02em; color: var(--encre); }
circle { fill: var(--action); transform-box: fill-box; transform-origin: center; transition: transform .3s var(--sortie); }
.retenu { fill: var(--citron); stroke: var(--encre); stroke-width: 1.4; }
a:hover circle:not(.retenu) { transform: scale(.7); }
</style>
