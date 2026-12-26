<script setup lang="ts">
/* Aller droit à une page ou à une analyse. Ctrl et K amènent au champ ; les flèches descendent dans la liste. */
import { Search } from '@lucide/vue'

const { taches } = defineProps<{ taches: Tache[] }>()
const PAGES = [
  ['Analyses', '/analyses'], ['Nouvelle analyse', '/analyses/nouvelle'], ['Suivi des décisions', '/suivi'], ['Comparer deux analyses', '/comparer'], ['Comptes', '/comptes'],
  ['Clés API et demandes de clé', '/cles'], ['Messages et erreurs du site', '/messages'], ['Documentation', '/documentation'], ['Démo', '/demo'], ['Accueil du site', '/'],
] as const
const boite = useTemplateRef('boite'), champ = useTemplateRef('champ'), texte = ref(''), ouvert = ref(false)
const plat = (t: string) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const trouves = computed(() => {
  const mots = plat(texte.value).split(/\s+/).filter(Boolean)
  if (!mots.length) return []
  const tout = [
    ...taches.map(t => ({ nom: t.objective || t.file.name, note: t.objective ? t.file.name : 'Analyse', vers: `/analyses/${t.id}` })),
    ...PAGES.map(([nom, vers]) => ({ nom, note: 'Page', vers })),
  ]
  return tout.filter(x => mots.every(m => plat(`${x.nom} ${x.note}`).includes(m))).slice(0, 7)
})
const liens = () => [...boite.value!.querySelectorAll<HTMLElement>('li a')]
function bouger(e: KeyboardEvent, sens: number) {
  const l = liens(), i = l.indexOf(document.activeElement as HTMLElement) + sens
  if (!l.length) return
  e.preventDefault()
  if (i < 0) champ.value!.focus()
  else l[Math.min(i, l.length - 1)]!.focus()
}
function fermer() {
  ouvert.value = false
  champ.value!.focus()
}
const quitter = (e: FocusEvent) => {
  if (!boite.value!.contains(e.relatedTarget as Node | null)) ouvert.value = false
}
const raccourci = (e: KeyboardEvent) => {
  if (!(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== 'k' || document.querySelector('dialog:modal')) return
  e.preventDefault()
  champ.value!.focus()
  champ.value!.select()
}
onMounted(() => addEventListener('keydown', raccourci))
onBeforeUnmount(() => removeEventListener('keydown', raccourci))
</script>

<template>
  <form ref="boite" role="search" class="recherche" @submit.prevent="liens()[0]?.click()" @focusout="quitter" @keydown.down="bouger($event, 1)" @keydown.up="bouger($event, -1)" @keydown.esc="fermer">
    <Search :size="21" :stroke-width="1.9" aria-hidden="true" />
    <input ref="champ" v-model="texte" type="search" aria-label="Chercher une analyse ou une page" placeholder="Chercher une analyse, une page…" autocomplete="off" maxlength="80" @focus="ouvert = true" @input="ouvert = true">
    <kbd aria-hidden="true">Ctrl K</kbd>
    <div v-if="ouvert && texte.trim()" class="resultats">
      <ul v-if="trouves.length"><li v-for="t in trouves" :key="t.vers"><NuxtLink :to="t.vers"><strong>{{ t.nom }}</strong><small>{{ t.note }}</small></NuxtLink></li></ul>
      <p v-else>Rien à ce nom dans vos pages ni dans vos analyses.</p>
    </div>
    <p class="cache" role="status">{{ texte.trim() && (trouves.length ? compter(trouves.length, 'résultat') : 'Aucun résultat') }}</p>
  </form>
</template>

<style scoped>
.recherche { position: relative; display: flex; align-items: center; color: var(--gris); }
.recherche > svg { position: absolute; left: 14px; pointer-events: none; }
input { width: 100%; min-height: 48px; padding: 0 76px 0 46px; border: 1.5px solid var(--champ); border-radius: 13px; background: var(--surface); color: var(--encre); font: inherit; font-size: 16px; appearance: none; }
input::placeholder { color: var(--gris); opacity: 1; }
kbd { position: absolute; right: 10px; padding: 3px 9px; border-radius: 7px; background: var(--brume); font: inherit; font-size: 14px; pointer-events: none; }
.resultats { position: absolute; inset: calc(100% + 6px) 0 auto; z-index: 7; padding: 6px; border: 1px solid var(--champ); border-radius: 14px; background: var(--surface); color: var(--encre); box-shadow: 0 18px 40px -22px #0b0f3a; }
ul { margin: 0; padding: 0; list-style: none; }
.resultats a { display: flex; align-items: baseline; justify-content: space-between; gap: 14px; min-height: 44px; padding: 9px 12px; border-radius: 9px; color: inherit; text-decoration: none; }
.resultats a:is(:hover, :focus-visible) { background: var(--brume); }
.resultats strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
small { flex: none; max-width: 45%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--gris); font-size: 14px; }
.resultats p { padding: 10px 12px; text-align: left; }
@media (hover: none), (max-width: 700px) { kbd { display: none; } input { padding-right: 14px; } }
</style>
