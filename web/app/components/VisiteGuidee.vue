<script setup lang="ts">
/* La visite de la première connexion : quatre repères posés sur la vraie page. Échap ou « Passer » la ferme pour de bon. */
interface Etape { cible: string, titre: string, texte: string }
const ETAPES: Etape[] = [
  { cible: '[data-visite="lancer"]', titre: 'Lancez une analyse ici', texte: 'Donnez un fichier Excel ou CSV, collez un tableau, ou un lien Google Sheets. Tamis vous montre les défauts avant l\'envoi.' },
  { cible: '[data-visite="exemple"]', titre: 'Pas de fichier ? Prenez l\'exemple', texte: 'Des ventes fictives, prêtes à analyser. C\'est la façon la plus rapide de voir ce que Tamis sait faire.' },
  { cible: '[data-visite="compte"]', titre: 'Votre compte est ici', texte: 'Il montre les analyses qui vous restent aujourd\'hui, votre façon d\'entrer et la suppression de vos données.' },
  { cible: '[data-visite="aide"]', titre: 'Une question ?', texte: 'L\'assistant répond à partir de la documentation et cite ses sources. Il est présent sur chaque page.' },
]
const CLE = 'tamis-visite'
const boite = useTemplateRef('boite'), n = ref(0), rond = ref({ x: 0, y: 0, l: 0, h: 0 }), dessous = ref(true)
const visible = ref<Etape[]>([]), etape = computed(() => visible.value[n.value])
const route = useRoute(), router = useRouter()
function placer() {
  const e = etape.value && document.querySelector(etape.value.cible)
  if (!e) return
  const r = e.getBoundingClientRect(), m = 8
  rond.value = { x: r.left - m, y: r.top - m, l: r.width + 2 * m, h: r.height + 2 * m }
  dessous.value = r.top + r.height / 2 < innerHeight / 2
}
async function aller(vers: number) {
  if (!visible.value[vers]) return boite.value?.close()
  n.value = vers
  await nextTick()
  document.querySelector(etape.value!.cible)?.scrollIntoView({ block: 'nearest', behavior: 'instant' })
  placer()
}
function finie() {
  try {
    localStorage.setItem(CLE, '1')
  }
  catch { /* stockage refusé : la visite reviendra, sans gravité */ }
  removeEventListener('resize', placer)
}
onMounted(async () => {
  const demandee = 'visite' in route.query
  let vue = false
  try {
    vue = localStorage.getItem(CLE) === '1'
  }
  catch { vue = true }
  if (vue && !demandee) return
  if (demandee) void router.replace({ query: { ...route.query, visite: undefined } })
  // Les polices et la scène se posent d'abord : le repère tombe juste.
  await new Promise(suite => setTimeout(suite, 700))
  visible.value = ETAPES.filter(e => document.querySelector(e.cible)?.getClientRects().length)
  if (!visible.value.length || !boite.value) return
  // Le bouton « Suivant » doit exister avant l'ouverture : c'est lui qui reçoit le clavier.
  await nextTick()
  boite.value?.showModal()
  addEventListener('resize', placer)
  void aller(0)
})
onBeforeUnmount(() => removeEventListener('resize', placer))
</script>

<template>
  <dialog ref="boite" class="visite" aria-labelledby="titre-visite" @close="finie">
    <i class="repere" :style="{ transform: `translate(${rond.x}px, ${rond.y}px)`, width: `${rond.l}px`, height: `${rond.h}px` }" aria-hidden="true" />
    <div v-if="etape" class="carte" :class="{ dessous }" :style="{ '--y': `${dessous ? rond.y + rond.h : rond.y}px`, '--x': `${rond.x + rond.l / 2}px` }">
      <p class="muet petit">{{ n + 1 }} sur {{ visible.length }}</p>
      <h2 id="titre-visite">{{ lier(etape.titre) }}</h2>
      <p><TexteTamis :texte="lier(etape.texte)" /></p>
      <div class="rang">
        <button class="btn principal" type="button" autofocus @click="aller(n + 1)">{{ n + 1 < visible.length ? 'Suivant' : 'C\'est compris' }}</button>
        <button v-if="n" class="btn" type="button" @click="aller(n - 1)">Précédent</button>
        <button v-if="n + 1 < visible.length" class="lien" type="button" @click="boite?.close()">Passer</button>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
.visite { position: fixed; inset: 0; width: 100vw; height: 100svh; max-width: none; max-height: none; margin: 0; padding: 0; overflow: clip; border: 0; background: none; color: var(--encre); }
.visite::backdrop { background: none; }
/* L'ombre géante du repère assombrit tout, sauf ce qu'il entoure. */
.repere { position: absolute; top: 0; left: 0; border-radius: 18px; outline: 3px solid var(--citron); box-shadow: 0 0 0 200vmax #0b0d20c7; transition: transform .5s var(--sortie), width .5s var(--sortie), height .5s var(--sortie); }
.carte { position: absolute; bottom: calc(100% - var(--y) + 16px); left: clamp(16px, var(--x) - 190px, 100vw - 396px); display: grid; gap: 10px; width: min(380px, 100vw - 32px); padding: 22px; border-radius: 18px; background: var(--surface); }
.carte.dessous { top: calc(var(--y) + 16px); bottom: auto; }
.carte h2 { font-size: 23px; line-height: 1.2; }
.carte p { text-align: left; }
.carte .rang { display: flex; flex-flow: row; flex-wrap: nowrap; margin-top: 8px; }
.carte .rang > * { flex: 0 1 auto; width: auto; }
@media (max-width: 430px) { .carte { left: 16px; } }
</style>
