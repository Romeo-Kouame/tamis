<script setup lang="ts">
/* Les avis du compte, à côté de sa pastille. Les ouvrir les marque comme lus. « lateral » : dans la barre du propriétaire. */
import { Bell } from '@lucide/vue'

defineProps<{ lateral?: boolean }>()
const compte = useCompte(), route = useRoute(), { appeler } = useApi()
const avis = ref<Avis[]>([]), ouvert = ref(false), nouveaux = ref<string[]>([])
const boite = useTemplateRef('boite'), bouton = useTemplateRef('bouton')
const nonLus = computed(() => avis.value.filter(a => !a.read).length)
let dernier = 0
async function charger() {
  if (Date.now() - dernier < 30_000 || document.visibilityState !== 'visible') return
  dernier = Date.now()
  try {
    const avant = nonLus.value
    avis.value = await appeler<Avis[]>('notices')
    // Le nombre d'analyses vient de changer : les pages ouvertes l'apprennent aussi.
    if (nonLus.value > avant) compte.value = await appeler<Compte>('me')
  }
  catch { /* la cloche reste muette ; la page ouverte dira la panne */ }
}
async function basculer() {
  ouvert.value = !ouvert.value
  if (!ouvert.value || !nonLus.value) return
  nouveaux.value = avis.value.filter(a => !a.read).map(a => a.id)
  try {
    await appeler('notices/read', { method: 'POST', body: {} })
    avis.value = avis.value.map(a => ({ ...a, read: true }))
  }
  catch { /* ils resteront « nouveaux » à la prochaine visite */ }
}
function fermer() {
  if (!ouvert.value) return
  ouvert.value = false
  bouton.value?.focus()
}
const dehors = (e: Event) => {
  if (!boite.value?.contains(e.target as Node)) ouvert.value = false
}
onMounted(() => {
  void charger()
  document.addEventListener('visibilitychange', charger)
  document.addEventListener('pointerdown', dehors)
  document.addEventListener('focusin', dehors)
})
onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', charger)
  document.removeEventListener('pointerdown', dehors)
  document.removeEventListener('focusin', dehors)
})
watch(() => route.fullPath, () => ouvert.value = false)
</script>

<template>
  <div ref="boite" class="cloche" :class="{ lateral }" @keydown.esc.stop="fermer">
    <button ref="bouton" type="button" :aria-expanded="ouvert" aria-controls="avis-compte" :aria-label="nonLus ? `Vos avis, ${compter(nonLus, 'nouveau', 'nouveaux')}` : 'Vos avis'" title="Vos avis" @click="basculer">
      <Bell :size="22" :stroke-width="1.75" aria-hidden="true" /><b v-if="nonLus" class="num" aria-hidden="true">{{ nonLus }}</b>
    </button>
    <div v-show="ouvert" id="avis-compte" class="panneau">
      <h2>Vos avis</h2>
      <p v-if="!avis.length" class="vide">Rien pour le moment. Ici arrivent les commentaires sur vos partages, vos analyses planifiées et celles qui vont être effacées.</p>
      <ul v-else>
        <li v-for="a in avis" :key="a.id" :class="{ neuf: nouveaux.includes(a.id) }"><p><span v-if="nouveaux.includes(a.id)" class="cache">Nouveau : </span>{{ direAvis(a).texte }} <NuxtLink v-if="direAvis(a).vers" :to="direAvis(a).vers!">{{ direAvis(a).lien }}</NuxtLink></p><p class="quand">{{ dateHeure(a.created_at) }}</p></li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.cloche { position: relative; flex: none; }
.cloche > button { position: relative; display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 50%; background: none; color: #fff; cursor: pointer; transition: background .15s; }
.cloche > button:hover, .cloche > [aria-expanded="true"] { background: #ffffff1f; }
b { position: absolute; top: 2px; right: 1px; min-width: 20px; padding: 0 5px; border-radius: 10px; background: var(--citron); color: var(--sur-citron); font-size: 13px; line-height: 20px; text-align: center; box-shadow: 0 0 0 2px var(--indigo); }
.panneau { --encre: light-dark(#14173a, #f5f6ff); --action: light-dark(#2a349f, #98a4ff); --marque: light-dark(#e0e4ff, #2a3270); --brume: light-dark(#eef0fb, #161a35); position: absolute; top: calc(100% + 12px); right: 0; z-index: 2; display: grid; gap: 10px; width: 340px; max-height: min(420px, 70svh); overflow: auto; padding: 18px; border: 1px solid var(--trait); border-radius: 16px; background: var(--surface); color: var(--encre); box-shadow: 0 24px 48px -20px #05071a99; animation: deplie .2s var(--sortie); }
h2 { font-size: 19px; }
p { text-align: left; }
.vide, .quand { color: var(--gris); font-size: 15px; }
ul { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
li { padding: 12px 14px; border-radius: 12px; background: var(--brume); }
.neuf { box-shadow: inset 0 0 0 2px light-dark(#2a349f, #98a4ff); }
/* La barre latérale est étroite : la liste s'ouvre à côté d'elle, en haut. */
.lateral .panneau { position: fixed; inset: 16px auto auto calc(var(--cote) + 12px); }
@keyframes deplie { from { opacity: 0; transform: translateY(-6px); } }
@media (max-width: 860px) { .panneau { position: fixed; inset: calc(var(--nav) + 4px) 16px auto; width: auto; } }
</style>
