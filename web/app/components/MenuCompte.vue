<script setup lang="ts">
/* Tout à droite de l'en-tête : la pastille du compte, et ce qui le concerne. */
import { ChevronDown, LogOut, UserRound } from '@lucide/vue'

const { compte, sortie } = defineProps<{ compte: Compte, sortie: boolean }>()
defineEmits<{ quitter: [] }>()
const route = useRoute(), ouvert = ref(false)
const boite = useTemplateRef('boite'), bouton = useTemplateRef('bouton')
const reste = computed(() => compte.daily_quota ? Math.max(0, compte.daily_quota - compte.used_today) : null)
function fermer() {
  if (!ouvert.value) return
  ouvert.value = false
  bouton.value?.focus()
}
/* Un clic à côté ou le clavier qui en sort le ferment. */
const dehors = (e: Event) => {
  if (!boite.value?.contains(e.target as Node)) ouvert.value = false
}
onMounted(() => {
  document.addEventListener('pointerdown', dehors)
  document.addEventListener('focusin', dehors)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', dehors)
  document.removeEventListener('focusin', dehors)
})
watch(() => route.fullPath, () => ouvert.value = false)
</script>

<template>
  <div ref="boite" class="compte" @keydown.esc.stop="fermer">
    <button ref="bouton" class="ouvrir" type="button" data-visite="compte" :aria-expanded="ouvert" aria-controls="menu-compte" aria-label="Votre compte" title="Votre compte" @click="ouvert = !ouvert">
      <span class="avatar" aria-hidden="true">{{ initiale(compte) }}</span><ChevronDown class="fleche" :size="18" :stroke-width="2" aria-hidden="true" />
    </button>
    <div v-show="ouvert" id="menu-compte" class="panneau">
      <p class="qui"><strong>{{ compte.email ?? compte.name }}</strong><span v-if="reste !== null">{{ reste ? `Il vous reste ${compter(reste, 'analyse')} aujourd'hui` : 'Vos analyses du jour sont faites' }}</span></p>
      <NuxtLink to="/compte"><UserRound :size="20" :stroke-width="1.75" aria-hidden="true" />Mon compte</NuxtLink>
      <button class="sortir" type="button" :disabled="sortie" @click="$emit('quitter')"><LogOut :size="20" :stroke-width="1.75" aria-hidden="true" />{{ sortie ? 'Déconnexion…' : 'Déconnexion' }}</button>
    </div>
  </div>
</template>

<style scoped>
.compte { position: relative; flex: none; }
.ouvrir { display: flex; align-items: center; gap: 6px; min-height: 48px; padding: 4px 8px 4px 4px; border: 0; border-radius: 24px; background: none; color: #fff; cursor: pointer; transition: background .15s; }
.ouvrir:hover, .ouvrir[aria-expanded="true"] { background: #ffffff1f; }
.avatar { display: grid; place-items: center; width: 40px; height: 40px; border-radius: 50%; background: #d3d8ff; color: #1d2580; font: 800 19px/1 var(--titres); }
.fleche { transition: transform .25s var(--sortie); }
[aria-expanded="true"] .fleche { transform: rotate(180deg); }
.panneau { --encre: light-dark(#14173a, #f5f6ff); --action: light-dark(#2a349f, #98a4ff); --brume: light-dark(#eef0fb, #161a35); position: absolute; top: calc(100% + 10px); right: 0; z-index: 2; width: 300px; padding: 8px; border: 1px solid var(--trait); border-radius: 16px; background: var(--surface); color: var(--encre); box-shadow: 0 24px 48px -20px #05071a99; animation: deplie .2s var(--sortie); }
.panneau > :is(a, button) { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 46px; padding: 0 12px; border: 0; border-radius: 10px; background: none; color: inherit; font-weight: 500; text-align: left; text-decoration: none; cursor: pointer; }
.panneau > :is(a, button):hover, .panneau > .router-link-exact-active { background: var(--brume); }
.panneau > .router-link-exact-active { font-weight: 650; }
.panneau svg { flex: none; color: var(--gris); }
.panneau :focus-visible { outline-color: var(--action); outline-offset: -3px; }
.qui { display: grid; gap: 2px; margin-bottom: 8px; padding: 10px 12px 14px; border-bottom: 1px solid var(--trait); text-align: left; hyphens: none; }
.qui strong { overflow-wrap: anywhere; }
.qui span { color: var(--gris); font-size: 15px; }
.sortir { margin-top: 8px; box-shadow: 0 -9px 0 -8px var(--trait); }
@keyframes deplie { from { opacity: 0; transform: translateY(-6px); } }
@media (max-width: 720px) { .panneau { width: min(300px, calc(100vw - 32px)); } }
</style>
