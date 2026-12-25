<script setup lang="ts">
/* Le vrai nombre de visites. Absent tant qu'il est trop petit pour dire quelque chose, ou si le serveur ne répond pas. */
const vu = ref<{ total: number, depuis: string | null }>()
onMounted(async () => {
  const r = await $fetch<{ total: number, depuis: string | null }>('/api/visites', { retry: 0 }).catch(() => null)
  if (r && r.total >= SEUIL_VISITES) vu.value = r
})
</script>

<template>
  <Transition name="compteur">
    <p v-if="vu" class="compteur"><i aria-hidden="true" /><span><strong class="num"><NombreAnime :valeur="vu.total" :ecrire="v => nombre(Math.round(v))" /></strong> visites<template v-if="vu.depuis"> depuis le {{ dateLongue(vu.depuis) }}</template></span></p>
  </Transition>
</template>

<style scoped>
.compteur { display: inline-flex; align-items: center; gap: 12px; margin-top: 18px; padding: 8px 18px 8px 14px; border-radius: 999px; background: #ffffff1f; color: #fff; font-size: 16px; text-align: left; }
.compteur i { flex: none; width: 10px; height: 10px; border-radius: 50%; background: #7fdcaa; animation: battre 2.4s ease-out infinite; }
@keyframes battre { from { box-shadow: 0 0 0 0 #7fdcaa80; } 70%, to { box-shadow: 0 0 0 11px #7fdcaa00; } }
.compteur-enter-active { transition: opacity .5s, transform .6s var(--sortie); }
.compteur-enter-from { opacity: 0; transform: translateY(12px); }
</style>
