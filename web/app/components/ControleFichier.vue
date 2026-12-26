<script setup lang="ts">
/* Le premier regard sur le fichier choisi : ses trois premières lignes, et ce qu'il vaut mieux corriger avant l'envoi. */
import { CircleCheck, Info, TriangleAlert } from '@lucide/vue'

const { controle } = defineProps<{ controle: Controle }>()
const COLONNES = 6
const montrees = computed(() => controle.entete.slice(0, COLONNES)), cachees = computed(() => controle.entete.length - montrees.value.length)
const alertes = computed(() => controle.remarques.filter(r => r.attention).length)
</script>

<template>
  <section class="controle" aria-labelledby="titre-controle">
    <h2 id="titre-controle">{{ alertes ? `${compter(alertes, 'point')} à regarder avant l'envoi` : 'Votre fichier a l\'air prêt' }}</h2>
    <div v-if="controle.lignes.length" class="apercu" tabindex="0" role="region" aria-label="Premières lignes">
      <table>
        <thead><tr><th v-for="(c, i) in montrees" :key="i" scope="col"><template v-if="c">{{ c }}</template><i v-else>sans titre</i></th></tr></thead>
        <tbody><tr v-for="(l, i) in controle.lignes" :key="i"><td v-for="(c, j) in montrees" :key="j">{{ l[j] }}<i v-if="!l[j]">vide</i></td></tr></tbody>
      </table>
    </div>
    <p v-if="cachees > 0" class="muet petit">Et {{ compter(cachees, 'autre colonne', 'autres colonnes') }}.</p>
    <ul>
      <li v-for="r in controle.remarques" :key="r.titre" :class="{ attention: r.attention }">
        <component :is="r.attention ? TriangleAlert : Info" :size="21" :stroke-width="1.75" aria-hidden="true" />
        <p><strong>{{ lier(r.titre) }}</strong><TexteTamis :texte="lier(r.conseil)" /></p>
      </li>
      <li v-if="!alertes" class="bon"><CircleCheck :size="21" :stroke-width="1.75" aria-hidden="true" /><p><strong>Rien à signaler</strong>Colonnes nommées et remplies.</p></li>
    </ul>
    <p class="muet petit">{{ controle.vues ? `Regard sur ${controle.tout ? 'les' : 'les premières'} ${compter(controle.vues, 'ligne')}, dans votre navigateur.` : 'Regard fait dans votre navigateur.' }} Rien n'est encore envoyé, et vous pouvez lancer l'analyse sans rien changer.</p>
  </section>
</template>

<style scoped>
.controle { display: grid; gap: 14px; margin-top: 20px; }
h2 { font-size: 22px; line-height: 1.25; }
.apercu { overflow-x: auto; border-radius: 12px; background: var(--brume); }
table { width: 100%; border-collapse: collapse; font-size: 15px; }
th, td { max-width: 190px; padding: 9px 14px; overflow: hidden; text-align: left; text-overflow: ellipsis; white-space: nowrap; }
th { font-weight: 650; }
td { border-top: 1px solid var(--trait); font-variant-numeric: tabular-nums; }
i { color: var(--gris); }
ul { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
li { display: grid; grid-template-columns: 21px minmax(0, 1fr); gap: 12px; }
li p { display: grid; gap: 1px; text-align: left; hyphens: none; }
svg { margin-top: 2px; color: var(--gris); }
.attention svg { color: var(--att); }
.bon svg { color: var(--ok); }
</style>
