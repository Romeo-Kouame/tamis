<script setup lang="ts">
/* Les analyses du propriétaire, cinq par page : le fichier, sa qualité et son état. Les siennes seulement ; celles des autres ne sortent jamais de leur espace. */
import { ChevronLeft, ChevronRight, Plus } from '@lucide/vue'

const { taches, plus } = defineProps<{ taches: Tache[], plus: boolean }>()
const ETATS = {
  toutes: { nom: 'Tous les états', de: () => true },
  finies: { nom: 'Terminées', de: (t: Tache) => t.status === 'completed' },
  cours: { nom: 'En cours', de: (t: Tache) => ['queued', 'running'].includes(t.status) },
  reponse: { nom: 'À valider', de: (t: Tache) => t.status === 'awaiting_review' },
  autres: { nom: 'Échouées ou expirées', de: (t: Tache) => ['failed', 'expired'].includes(t.status) },
}
const DIRE: Record<EtatTache, string> = { queued: 'En attente', running: 'En cours', awaiting_review: 'À valider', completed: 'Terminée', failed: 'Échec', expired: 'Expirée' }
const PAR = 5
const filtre = ref<keyof typeof ETATS>('toutes'), page = ref(0)
const triees = computed(() => taches.filter(ETATS[filtre.value].de))
const pages = computed(() => Math.max(1, Math.ceil(triees.value.length / PAR)))
const vues = computed(() => triees.value.slice(page.value * PAR, (page.value + 1) * PAR))
watch([filtre, pages], () => page.value = 0)
/* La première, la dernière, et celles qui entourent la page ouverte. */
const numeros = computed(() => {
  const l = Array.from({ length: pages.value }, (_, i) => i).filter(i => i === 0 || i === pages.value - 1 || Math.abs(i - page.value) < 2)
  return l.flatMap((n, i) => i && n - l[i - 1]! > 1 ? [null, n] : [n])
})
const titre = (t: Tache) => t.objective || t.file.name
</script>

<template>
  <div class="table">
    <div class="outils">
      <label><span class="cache">Afficher</span><select v-model="filtre"><option v-for="(e, id) in ETATS" :key="id" :value="id">{{ e.nom }}</option></select></label>
      <NuxtLink class="btn principal" to="/analyses/nouvelle"><Plus :size="19" :stroke-width="2.25" aria-hidden="true" />Analyser un fichier</NuxtLink>
    </div>
    <div v-if="vues.length" class="defile" role="region" aria-label="Tableau de vos analyses" tabindex="0">
      <table>
        <thead><tr><th scope="col">Fichier</th><th scope="col" class="num">Lignes</th><th scope="col">Qualité</th><th scope="col">État</th></tr></thead>
        <tbody>
          <tr v-for="t in vues" :key="t.id">
            <th scope="row"><NuxtLink :to="`/analyses/${t.id}`"><i aria-hidden="true">{{ t.file.format.slice(0, 4) }}</i><span><strong>{{ titre(t) }}</strong><small>{{ t.objective ? t.file.name : dateHeure(t.created_at) }}</small></span></NuxtLink></th>
            <td class="num">{{ t.rows === null ? '–' : nombre(t.rows) }}</td>
            <td><span v-if="t.quality.after !== null || t.quality.before !== null" class="qualite"><i aria-hidden="true"><i :style="{ width: `${t.quality.after ?? t.quality.before}%` }" /></i><b class="num">{{ nombre(Math.round((t.quality.after ?? t.quality.before)!)) }}</b></span><template v-else>–</template></td>
            <td><span class="etat" :class="t.status">{{ DIRE[t.status] }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-else class="rien">{{ taches.length ? 'Aucune analyse dans cet état.' : 'Aucune analyse pour l\'instant. Votre premier fichier s\'affichera ici.' }}</p>
    <div v-if="triees.length" class="pied">
      <p class="muet">{{ pages > 1 ? `${page * PAR + 1} à ${Math.min(triees.length, (page + 1) * PAR)} sur ` : '' }}{{ compter(triees.length, 'analyse') }}{{ plus ? ' récentes' : '' }}</p>
      <nav v-if="pages > 1" aria-label="Pages des analyses">
        <button type="button" aria-label="Page précédente" :disabled="!page" @click="page--"><ChevronLeft :size="19" aria-hidden="true" /></button>
        <template v-for="(n, i) in numeros" :key="i"><span v-if="n === null">…</span><button v-else type="button" :aria-label="`Page ${n + 1}`" :aria-current="n === page ? 'page' : undefined" @click="page = n">{{ n + 1 }}</button></template>
        <button type="button" aria-label="Page suivante" :disabled="page >= pages - 1" @click="page++"><ChevronRight :size="19" aria-hidden="true" /></button>
      </nav>
    </div>
  </div>
</template>

<style scoped>
.table { flex: 1; display: grid; grid-template-rows: auto 1fr auto; gap: 14px; }
.outils { display: flex; flex-wrap: wrap; gap: 10px; }
.outils select { min-height: 48px; padding: 0 12px; border: 1.5px solid var(--champ); border-radius: 12px; background: var(--surface); color: var(--encre); font: inherit; }
.outils .btn { width: auto; }
.defile { overflow-x: auto; margin-inline: calc(var(--bord) * -1); }
table { width: 100%; border-collapse: collapse; font-size: 16px; }
:is(th, td) { padding: 11px 12px; border-bottom: 1px solid var(--trait); text-align: left; white-space: nowrap; }
:is(th, td):first-child { padding-left: var(--bord); }
:is(th, td):last-child { padding-right: var(--bord); }
thead th { padding-block: 9px; border: 0; background: var(--brume); font-size: 15px; font-weight: 600; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
tbody th { width: 55%; max-width: 0; font-weight: 400; }
tbody tr { transition: background .15s; }
tbody tr:hover { background: color-mix(in oklab, var(--action) 6%, transparent); }
a:not(.btn) { display: flex; align-items: center; gap: 13px; min-height: 44px; color: inherit; text-decoration: none; border-radius: 8px; }
a > i { flex: none; display: grid; place-items: center; width: 42px; height: 42px; border-radius: 50%; background: #2a349f; color: #fff; font-size: 13px; font-weight: 700; text-transform: uppercase; }
tr:nth-child(even) a > i { background: var(--citron); color: var(--sur-citron); }
a > span { display: grid; line-height: 1.35; }
:is(strong, small) { overflow: hidden; text-overflow: ellipsis; }
a:hover strong { text-decoration: underline; text-underline-offset: 3px; }
small { color: var(--gris); font-size: 14px; }
.qualite { display: flex; align-items: center; gap: 10px; }
.qualite > i { width: clamp(44px, 9cqw, 96px); height: 8px; border-radius: 4px; background: var(--brume); overflow: hidden; }
.qualite > i > i { display: block; height: 100%; border-radius: 4px; background: var(--s1); }
.etat { display: inline-block; padding: 5px 12px; border-radius: 9px; background: var(--brume); font-size: 15px; font-weight: 600; }
.completed { background: var(--ok-f); color: var(--ok); }
.awaiting_review { background: var(--att-f); color: var(--att); }
.failed { background: var(--err-f); color: var(--err); }
.running { color: var(--action); }
/* Sur un écran étroit, le nom du fichier passe avant le nombre de lignes et la barre. */
@container (max-width: 480px) { :is(th, td):nth-child(2), .qualite > i { display: none; } :is(th, td) { padding-inline: 8px; } }
.rien { align-self: start; padding: 18px; border-radius: 12px; background: var(--brume); text-align: left; }
.pied { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 20px; font-size: 15px; }
.pied nav { display: flex; align-items: center; gap: 4px; }
.pied button { display: grid; place-items: center; min-width: 40px; height: 40px; padding: 0 8px; border: 0; border-radius: 10px; background: none; font-weight: 600; cursor: pointer; }
.pied button:hover:enabled { background: var(--brume); }
.pied button:disabled { color: var(--gris); opacity: .5; cursor: default; }
.pied [aria-current], .pied [aria-current]:hover:enabled { background: var(--action); color: var(--sur-action); }
</style>
