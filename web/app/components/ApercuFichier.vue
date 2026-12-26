<script setup lang="ts">
/* Les premières lignes, telles qu'elles sont dans le fichier. */
const { apercu } = defineProps<{ apercu: Apercu }>()
</script>

<template>
  <CadreTableau nom="Premières lignes du fichier">
    <table>
      <thead>
        <tr>
          <th scope="col">Ligne</th>
          <th v-for="c in apercu.columns" :key="c.name" scope="col">{{ c.name }}<span class="type">{{ TYPES[c.type] }}{{ c.unit ? `, ${c.unit.toUpperCase()}` : '' }}</span></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="l in apercu.sample" :key="l.row">
          <td class="rang">{{ l.row }}</td>
          <td v-for="(c, i) in l.cells" :key="i" class="case"><span v-if="!c" class="vide">vide</span><template v-else>{{ c }}</template></td>
        </tr>
      </tbody>
    </table>
  </CadreTableau>
</template>

<style scoped>
.type { display: block; font-size: 14px; font-weight: 400; color: var(--gris); }
.rang { color: var(--gris); }
.case { max-width: 420px; overflow: hidden; text-overflow: ellipsis; font-family: var(--mono); }
.vide { padding: 2px 8px; border-radius: 6px; background: var(--att-f); color: var(--att); }
</style>
