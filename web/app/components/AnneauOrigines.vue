<script setup lang="ts">
/* D'où viennent les visites : les quatre premières origines, puis le reste. Plus l'origine est forte, plus la teinte est marquée. */
const { sources } = defineProps<{ sources: { source: string, visits: number }[] }>()
const nomDe = (s: string) => ORIGINES[s as Origine] ?? s
const total = computed(() => sources.reduce((t, s) => t + s.visits, 0))
const parts = computed(() => {
  const tout = sources.map(s => ({ nom: nomDe(s.source), n: s.visits }))
  // Une cinquième origine garde son nom ; à partir de six, les plus petites se regroupent.
  const l = tout.length > 5 ? [...tout.slice(0, 4), { nom: `${tout.length - 4} autres origines`, n: tout.slice(4).reduce((t, s) => t + s.n, 0) }] : tout
  let debut = 0
  return l.map((p, i) => {
    const part = p.n / total.value, ici = { ...p, part, debut, teinte: `var(--t${i + 1})` }
    debut += part
    return ici
  })
})
const FAMILLES: [string, string[]][] = [
  ['Réseaux et messages', ['whatsapp', 'linkedin', 'facebook', 'instagram', 'x', 'tiktok', 'telegram', 'email']],
  ['Recherche et IA', ['search', 'ai']],
  ['Ailleurs', ['cv', 'github', 'other', 'direct']],
]
const familles = computed(() => FAMILLES.map(([nom, ids]) => ({ nom, n: sources.filter(s => ids.includes(s.source)).reduce((t, s) => t + s.visits, 0) })))
const R = 41, TOUR = 2 * Math.PI * R, VIDE = 1.1
</script>

<template>
  <div v-if="total" class="origines">
    <div class="haut"><div class="rond">
      <svg viewBox="0 0 100 100" aria-hidden="true"><circle v-for="p in parts" :key="p.nom" cx="50" cy="50" :r="R" :style="{ stroke: p.teinte }" :stroke-dasharray="`${Math.max(.6, p.part * TOUR - (parts.length > 1 ? VIDE : 0))} ${TOUR}`" :stroke-dashoffset="-p.debut * TOUR" /></svg>
      <p><b>{{ nombre(total) }}</b>{{ total > 1 ? 'visites' : 'visite' }}</p>
    </div><ol>
      <li v-for="p in parts" :key="p.nom"><i :style="{ background: p.teinte }" /><span>{{ p.nom }}</span><b class="num">{{ p.part > 0 && p.part < .01 ? '< 1' : nombre(Math.round(p.part * 100)) }}&nbsp;%</b><span class="cache">, {{ compter(p.n, 'visite') }}</span></li>
    </ol></div>
    <dl><div v-for="f in familles" :key="f.nom"><dt>{{ f.nom }}</dt><dd class="num">{{ nombre(f.n) }}</dd></div></dl>
  </div>
  <p v-else class="rien">Aucune visite à montrer pour l'instant. La prochaine s'affichera ici.</p>
</template>

<style scoped>
.origines { --t1: light-dark(#1d2580, #cdd3ff); --t2: light-dark(#3a45c9, #98a4ff); --t3: light-dark(#7580f0, #6a77ee); --t4: light-dark(#a3acf8, #4753c4); --t5: var(--champ); flex: 1; display: grid; align-content: space-between; gap: 18px; container-type: inline-size; }
.haut { display: grid; align-items: center; gap: 18px; }
.rond { position: relative; width: 152px; margin-inline: auto; }
@container (min-width: 330px) { .haut { grid-template-columns: 150px minmax(0, 1fr); } }
@container (min-width: 460px) { .haut { grid-template-columns: 190px minmax(0, 1fr); gap: 30px; } .rond { width: 190px; } }
svg { display: block; transform: rotate(-90deg); }
circle { fill: none; stroke-width: 16; }
.rond p { position: absolute; inset: 0; display: grid; place-content: center; text-align: center; color: var(--gris); font-size: 15px; line-height: 1.3; }
.rond b { color: var(--encre); font: 800 27px/1.1 var(--titres); letter-spacing: -.02em; }
ol { display: grid; gap: 9px; }
li { display: flex; align-items: baseline; gap: 10px; text-align: left; }
li i { flex: none; width: 12px; height: 12px; border-radius: 50%; }
li span { line-height: 1.3; }
li b { flex: none; margin-left: auto; white-space: nowrap; }
dl { display: grid; grid-template-columns: repeat(3, 1fr); padding-top: 14px; border-top: 1px solid var(--trait); }
dl > div { display: grid; grid-template-rows: 1fr auto; gap: 2px; padding-inline: 8px; text-align: center; }
dl > div + div { border-left: 1px solid var(--trait); }
dt { color: var(--gris); font-size: 14px; line-height: 1.25; }
dd { font-size: 21px; font-weight: 700; }
.rien { padding: 18px; border-radius: 12px; background: var(--brume); text-align: left; }
</style>
