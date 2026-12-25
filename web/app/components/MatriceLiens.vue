<script setup lang="ts">
/* Tous les liens entre mesures, y compris ceux qui ne prouvent rien. Une case ouvre ses grains. */
const { matrice } = defineProps<{ matrice: Matrice }>()
const emit = defineEmits<{ ouvrir: [[string, string]] }>()
const noms = computed(() => matrice.measures)
const lienDe = (a: string, b: string) => matrice.links.find(l => (l.a === a && l.b === b) || (l.a === b && l.b === a))
/* La plus prudente des deux mesures du lien, comme dans les décisions. */
const valeur = (l: Matrice['links'][number]) => Math.abs(l.pearson) < Math.abs(l.spearman) ? l.pearson : l.spearman
const ETATS = { linked: '', none: 'pas de lien sûr', computed: 'calculé', same: 'identiques' }
const fond = (l: Matrice['links'][number]) => l.state === 'linked' ? `color-mix(in oklab, var(${valeur(l) < 0 ? '--s2' : '--s1'}) ${Math.round(8 + 50 * Math.abs(valeur(l)))}%, var(--surface))` : undefined
</script>

<template>
  <CadreGraphique
    balise="h3" titre="Liens entre les mesures" detail="De −1 à 1 ; 0 veut dire aucun lien. Choisissez une case pour voir ses lignes." :entetes="['Mesures', 'Lien', 'Conclusion']"
    :lignes="() => matrice.links.map(l => [`${noms.find(m => m.id === l.a)!.label} et ${noms.find(m => m.id === l.b)!.label}`, nombre(Math.round(valeur(l) * 100) / 100), ETATS[l.state] || 'lien confirmé'])"
  >
    <div class="matrice num" :style="{ gridTemplateColumns: `minmax(0, 1.1fr) repeat(${noms.length - 1}, minmax(0, 1fr))` }">
      <template v-for="(a, r) in noms.slice(1)" :key="a.id">
        <span class="nom">{{ a.label }}</span>
        <template v-for="(b, c) in noms.slice(0, -1)" :key="b.id">
          <button
            v-if="c <= r && lienDe(a.id, b.id)" type="button" :class="lienDe(a.id, b.id)!.state" :style="{ background: fond(lienDe(a.id, b.id)!), '--n': r + c }"
            @click="emit('ouvrir', [b.id, a.id])"
          >
            <span class="cache">{{ b.label }} et {{ a.label }} : </span><strong>{{ nombre(Math.round(valeur(lienDe(a.id, b.id)!) * 100) / 100) }}</strong><small>{{ ETATS[lienDe(a.id, b.id)!.state] }}</small><span class="cache">. Voir les lignes</span>
          </button>
          <i v-else />
        </template>
      </template>
      <i /><span v-for="b in noms.slice(0, -1)" :key="b.id" class="pied">{{ b.label }}</span>
    </div>
  </CadreGraphique>
</template>

<style scoped>
.matrice { display: grid; gap: 4px; }
button { position: relative; display: grid; align-content: center; justify-items: center; min-height: 64px; padding: 4px; border: 0; border-radius: 8px; background: var(--brume); cursor: pointer; animation: vient .4s var(--sortie) calc(var(--n) * 50ms) both; transition: transform .15s, box-shadow .15s; }
button:hover { box-shadow: 0 0 0 2px var(--encre); }
button:active { transform: scale(.97); }
strong { font-size: 18px; }
small { font-size: 13px; line-height: 1.2; color: var(--gris); text-align: center; }
.none strong, .computed strong, .same strong { font-weight: 400; color: var(--gris); }
.nom { align-self: center; padding-right: 8px; text-align: right; font-size: 15px; overflow-wrap: anywhere; }
.pied { padding: 4px 2px; font-size: 14px; line-height: 1.25; color: var(--gris); text-align: center; overflow-wrap: anywhere; }
@keyframes vient { from { opacity: 0; transform: scale(.8); } }
</style>
