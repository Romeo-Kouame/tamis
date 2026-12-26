<script setup lang="ts">
import { Presentation } from '@lucide/vue'

/* Le fichier raconté simplement, avant tout graphique : de quoi le présenter à quelqu'un, et savoir quoi demander. */
const { cube, resultat } = defineProps<{ cube: Cube, resultat: Resultat }>()
const emit = defineEmits<{ presenter: [] }>()
const passages = resumer(cube, resultat)
const copie = passages.map(p => `${p.titre}\n${p.texte}`).join('\n\n')
</script>

<template>
  <section class="recit" aria-labelledby="titre-recit">
    <div class="tete">
      <h2 id="titre-recit">Vos données en bref</h2>
      <p class="muet">Un résumé à lire avant les graphiques, ou à présenter tel quel à un responsable ou à un investisseur. Le code calcule chaque chiffre, sur toutes les lignes.</p>
    </div>
    <dl>
      <div v-for="(p, i) in passages" :key="p.titre" :style="{ '--n': i }"><dt>{{ p.titre }}</dt><dd><TexteTamis :texte="p.texte" /></dd></div>
    </dl>
    <div class="rang">
      <button class="btn citron" type="button" @click="emit('presenter')"><Presentation :size="22" :stroke-width="2" aria-hidden="true" />Présenter</button>
      <BoutonCopier :texte="copie" nom="Copier le résumé" />
      <p class="petit muet">« Présenter » reprend tout, un écran à la fois : le fichier, chaque décision avec sa preuve, puis l'essentiel à retenir.</p>
    </div>
  </section>
</template>

<style scoped>
.recit { display: grid; align-content: start; justify-items: start; gap: 18px; }
.tete { display: grid; gap: 8px; max-width: 62ch; }
h2 { font-size: clamp(26px, 2.6vw, 40px); }
.tete p { text-align: left; }
dl { display: grid; width: 100%; }
dl div { display: grid; gap: 4px; padding-block: 14px; border-top: 1px solid var(--trait); }
dt { font-weight: 700; }
dd { max-width: 74ch; hyphens: manual; }
.rang { gap: 14px 16px; }
.rang :deep(.copier) { color: var(--action); }
.rang p { flex-basis: 100%; max-width: 62ch; text-align: left; }
@media (min-width: 700px) { dl div { grid-template-columns: 190px minmax(0, 1fr); gap: 24px; } }
</style>
