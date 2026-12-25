<script setup lang="ts">
const sombre = ref<boolean>()
const nom = computed(() => sombre.value ? 'Passer au thème clair' : 'Passer au thème sombre')
const lire = () => {
  const choix = document.documentElement.dataset.theme
  sombre.value = choix ? choix === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches
}
onMounted(() => {
  lire()
  const systeme = matchMedia('(prefers-color-scheme: dark)')
  systeme.addEventListener('change', lire)
  onBeforeUnmount(() => systeme.removeEventListener('change', lire))
})

function changer(e: MouseEvent) {
  const racine = document.documentElement
  const appliquer = async () => {
    racine.dataset.theme = sombre.value ? 'light' : 'dark'
    try {
      localStorage.setItem('theme', racine.dataset.theme)
    }
    catch { /* stockage refusé : le choix dure le temps de la visite */ }
    lire()
    await nextTick()
  }
  if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return appliquer()
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect()
  racine.style.setProperty('--tx', `${r.left + r.width / 2}px`)
  racine.style.setProperty('--ty', `${r.top + r.height / 2}px`)
  racine.classList.add('change-theme')
  document.startViewTransition(appliquer).finished.finally(() => racine.classList.remove('change-theme'))
}
</script>

<template>
  <button class="theme" type="button" :aria-label="nom" :title="nom" @click="changer">
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <template v-if="sombre">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M6.3 17.7l-1.4 1.4M19.1 4.9l-1.4 1.4" />
      </template>
      <path v-else d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
    </svg>
  </button>
</template>

<style scoped>
.theme { display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 50%; background: none; cursor: pointer; transition: background .15s; }
svg { width: 22px; height: 22px; transition: transform .5s var(--sortie); }
.theme:hover svg { transform: rotate(-20deg); }
.theme:hover { background: var(--brume); }
</style>
