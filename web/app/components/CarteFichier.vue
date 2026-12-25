<script setup lang="ts">
/* Où sont les problèmes : un grain par case touchée. Accepté, il traverse la maille ; refusé, il reste dessus. */
const { corrections, colonnes, reponses } = defineProps<{ corrections: Correction[], colonnes: string[], reponses: Record<string, boolean> }>()
const RANG = 20, LIGNES = 3, PAS = 8

type Sort = 'passe' | 'attend' | 'reste'
const utiles = computed(() => corrections.filter(c => c.kind !== 'convert' && c.count > 0))
/* Au-delà de 60 cases dans une colonne, chaque grain en représente plusieurs, et la légende le dit. */
const parGrain = computed(() => {
  const totaux = new Map<number | null, number>()
  for (const c of utiles.value) totaux.set(c.column, (totaux.get(c.column) ?? 0) + c.count)
  return Math.max(1, Math.ceil(Math.max(0, ...totaux.values()) / (RANG * LIGNES - 8)))
})
const cartes = computed(() => {
  const groupes = new Map<number | null, Correction[]>()
  for (const c of utiles.value) groupes.set(c.column, [...groupes.get(c.column) ?? [], c])
  return [...groupes].map(([colonne, liste]) => {
    const place = { haut: 0, bas: 0 }
    const compte: Record<Sort, number> = { passe: 0, attend: 0, reste: 0 }
    const grains = liste.flatMap((c) => {
      const sort: Sort = c.safe || reponses[c.id] === true ? 'passe' : reponses[c.id] === false ? 'reste' : 'attend'
      compte[sort] += c.count
      return Array.from({ length: Math.ceil(c.count / parGrain.value) }, (_, i) => {
        const k = sort === 'passe' ? place.bas++ : place.haut++
        const y = (sort === 'passe' ? 62 : 26) - Math.floor(k / RANG) * PAS
        return { cle: `${c.id}-${i}`, sort, x: 4 + (k % RANG) * PAS, y, n: i }
      })
    })
    return { colonne, nom: colonne === null ? 'Lignes en double' : colonnes[colonne] ?? `Colonne ${colonne + 1}`, grains, total: liste.reduce((s, c) => s + c.count, 0), compte }
  }).sort((a, b) => (a.colonne ?? -1) - (b.colonne ?? -1))
})
</script>

<template>
  <div v-if="cartes.length" class="fichier">
    <ul>
      <li v-for="c in cartes" :key="c.nom">
        <svg viewBox="0 0 160 68" aria-hidden="true">
          <path d="M0 34H160" />
          <circle v-for="g in c.grains" :key="g.cle" r="3.1" :class="g.sort" :style="{ transform: `translate(${g.x}px, ${g.y}px)`, transitionDelay: `${g.n * 9}ms` }" />
        </svg>
        <strong>{{ c.nom }}</strong>
        <span class="petit muet num">{{ nombre(c.total) }}<span class="cache"> {{ c.colonne === null ? 'lignes' : 'cases' }} : {{ c.compte.passe }} corrigées, {{ c.compte.attend }} en attente, {{ c.compte.reste }} laissées</span></span>
      </li>
    </ul>
    <p class="legende petit muet">
      <span>{{ parGrain > 1 ? `Un grain = ${nombre(parGrain)} cases` : 'Un grain = une case' }}</span>
      <span><i class="attend" />à décider</span><span><i class="passe" />corrigée</span><span><i class="reste" />laissée telle quelle</span>
    </p>
  </div>
</template>

<style scoped>
.fichier { display: grid; gap: 8px; }
ul { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 12px 20px; margin: 0; padding: 0; list-style: none; }
li { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 0 8px; align-items: baseline; max-width: 220px; }
li strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 15px; }
svg { grid-column: 1 / -1; display: block; width: 100%; overflow: visible; }
path { stroke: var(--action); stroke-width: 1.5; stroke-dasharray: 5 3; }
circle { transition: transform .55s cubic-bezier(.5, 0, .3, 1), fill .3s, stroke .3s; stroke-width: 1.4; }
.passe { fill: var(--s1); stroke: var(--s1); }
.attend { fill: var(--champ); stroke: var(--champ); }
.reste { fill: var(--fond); stroke: var(--s2); }
.legende { display: flex; flex-wrap: wrap; gap: 0 18px; }
.legende span { display: inline-flex; align-items: center; gap: 6px; }
i { width: 10px; height: 10px; border: 1.5px solid; border-radius: 50%; }
i.passe { background: var(--s1); border-color: var(--s1); }
i.attend { background: var(--champ); border-color: var(--champ); }
i.reste { border-color: var(--s2); }
@media (max-width: 600px) { ul { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
</style>
