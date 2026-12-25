<script setup lang="ts">
/* Les premières lignes, telles qu'elles sont dans le fichier. */
const { apercu } = defineProps<{ apercu: Apercu }>()
</script>

<template>
  <div class="defile" tabindex="0" role="region" aria-label="Premières lignes du fichier">
    <table>
      <thead>
        <tr>
          <th scope="col">Ligne</th>
          <th v-for="c in apercu.columns" :key="c.name" scope="col">{{ c.name }}<span>{{ TYPES[c.type] }}{{ c.unit ? `, ${c.unit.toUpperCase()}` : '' }}</span></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="l in apercu.sample" :key="l.row">
          <td class="muet">{{ l.row }}</td>
          <td v-for="(c, i) in l.cells" :key="i"><span v-if="!c" class="vide">vide</span><template v-else>{{ c }}</template></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.defile { overflow: auto; max-height: 560px; border-top: 2px solid var(--encre); }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { padding: 9px 18px 9px 0; text-align: left; white-space: nowrap; border-bottom: 1px solid var(--trait); }
thead th { position: sticky; top: 0; background: var(--fond); font-size: 15px; }
th span { display: block; font-size: 14px; font-weight: 400; color: var(--gris); }
td { max-width: 320px; overflow: hidden; text-overflow: ellipsis; font-family: var(--mono); }
.vide { padding: 1px 6px; border-radius: 5px; background: var(--att-f); color: var(--att); }
</style>
