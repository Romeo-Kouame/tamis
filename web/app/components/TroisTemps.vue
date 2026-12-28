<script setup lang="ts">
/* Avant la première analyse : les trois moments du parcours, illustrés par de vraies valeurs de la démo. */
const COLONNES = [0, 1, 2, 7]
const lignes = apercuDemo.sample.filter(l => l.row >= 10 && l.row <= 14)
const corrections = propositionsDemo.corrections.flatMap(c => ['merge-1-1', 'merge-2-1', 'invalid-4'].includes(c.id)
  ? [{ id: c.id, avant: c.examples[0]!.value!, apres: c.examples[0]!.suggestion, lignes: c.count }]
  : [])
const fautes = new Set(propositionsDemo.corrections.filter(c => c.id.startsWith('merge')).flatMap(c => c.examples.map(e => e.value)))
const decision = resultatDemo.decisions[0]!
const racine = useTemplateRef('racine'), vu = ref(false)
onMounted(() => {
  const oeil = new IntersectionObserver(([e]) => {
    if (!e!.isIntersecting) return
    vu.value = true
    oeil.disconnect()
  }, { threshold: 0.25 })
  oeil.observe(racine.value!)
  onBeforeUnmount(() => oeil.disconnect())
})
</script>

<template>
  <section ref="racine" class="w temps" :class="{ vu }">
    <h2>De votre fichier à la décision</h2>
    <ol>
      <li>
        <div class="image">
          <table>
            <caption class="cache">Cinq lignes du fichier de démonstration</caption>
            <thead><tr><th v-for="c in COLONNES" :key="c" scope="col">{{ apercuDemo.columns[c]!.name }}</th></tr></thead>
            <tbody><tr v-for="l in lignes" :key="l.row"><td v-for="c in COLONNES" :key="c"><span :class="{ faute: fautes.has(l.cells[c]!) }">{{ l.cells[c] }}</span></td></tr></tbody>
          </table>
        </div>
        <h3>Vous donnez un fichier</h3>
        <p>Un CSV ou un classeur Excel, tel quel, avec la question qui vous préoccupe. Tamis reconnaît les dates, les nombres et les catégories, puis repère les écritures qui se contredisent.</p>
      </li>
      <li>
        <div class="image">
          <dl>
            <div v-for="(c, i) in corrections" :key="c.id" :style="{ '--n': i }">
              <dt><del>{{ c.avant }}</del></dt>
              <dd><strong :class="{ vide: !c.apres }">{{ c.apres ?? 'vide' }}</strong><span class="muet petit">{{ compter(c.lignes, 'ligne') }}</span></dd>
            </div>
          </dl>
        </div>
        <h3>Vous validez les corrections</h3>
        <p>Chaque changement risqué attend votre accord, avec sa raison et le nombre de lignes touchées. Rien n'est modifié en silence, et le journal garde la trace de tout.</p>
      </li>
      <li>
        <div class="image preuve">
          <p>{{ decision.title }}</p>
          <MiniPreuve :cube="cubeDemo" :resultat="resultatDemo" :decision="decision" />
        </div>
        <h3>Vous lisez la décision</h3>
        <p>Chaque recommandation montre ses chiffres et son niveau de confiance. Vous l'ouvrez dans le tableau de bord, vous la vérifiez, puis vous emportez le rapport et les données propres.</p>
      </li>
    </ol>
    <p class="muet petit">Ces valeurs viennent de la démo, une boutique fictive.</p>
  </section>
</template>

<style scoped>
.temps { display: grid; gap: clamp(32px, 4vw, 56px); padding-block: clamp(56px, 7vw, 112px); }
h2 { font-size: clamp(28px, 3vw, 48px); }
ol { display: grid; grid-template-columns: 1.3fr .95fr 1.1fr; gap: 48px clamp(36px, 4.5vw, 80px); counter-reset: temps; }
li { counter-increment: temps; display: grid; grid-template-rows: auto auto 1fr; align-content: start; gap: 14px; }
h3 { display: flex; align-items: baseline; gap: 12px; margin-top: 10px; font-size: 24px; }
h3::before { content: counter(temps); font-weight: 800; color: var(--action); }
li > p { color: var(--gris); }
.image { display: grid; align-items: end; height: 250px; padding-bottom: 20px; border-bottom: 2px solid var(--action); }
table { width: 100%; border-collapse: collapse; font: 14px/1.3 var(--mono); }
th { padding: 0 14px 12px 0; font: 600 14px/1.3 var(--texte); text-align: left; color: var(--gris); }
td { padding: 13px 14px 13px 0; border-top: 1px solid var(--trait); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
:is(th, td):last-child { padding-right: 0; text-align: right; }
.faute { background: linear-gradient(var(--s2), var(--s2)) 0 100% / 0 3px no-repeat; transition: background-size .5s var(--sortie) .2s; }
.vu .faute { background-size: 100% 3px; }
dl { display: grid; gap: 18px; }
dl div { display: grid; gap: 2px; }
del { position: relative; color: var(--gris); text-decoration: none; font-family: var(--mono); font-size: 15px; }
del::after { content: ""; position: absolute; left: -2px; right: -2px; top: 52%; height: 2px; background: var(--s2); transform: scaleX(0); transform-origin: left; transition: transform .4s var(--sortie) calc(.35s + var(--n) * .16s); }
.vu del::after { transform: none; }
dd { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
dd strong { font: 700 24px/1.2 var(--titres); opacity: 0; transform: translateX(-14px); transition: opacity .3s calc(.5s + var(--n) * .16s), transform .5s var(--sortie) calc(.5s + var(--n) * .16s); }
.vu dd strong { opacity: 1; transform: none; }
dd .vide { color: var(--gris); }
.preuve { gap: 16px; align-content: end; }
.preuve > p { font-weight: 600; text-align: left; }
.preuve :deep(svg) { height: 118px; width: 100%; }
.preuve :deep(rect) { transform-box: fill-box; transform-origin: bottom; transform: scaleY(0); transition: transform .6s var(--sortie) calc(.4s + var(--n) * 60ms); }
.vu .preuve :deep(rect) { transform: none; }
@media (max-width: 1100px) { ol { grid-template-columns: minmax(0, 1fr); max-width: 620px; } .image { height: auto; } }
/* Avec le menu du propriétaire, la table manque aussi de place sur un petit ordinateur. */
@media (max-width: 480px), (min-width: 1101px) and (max-width: 1400px) { :is(th, td):first-child { display: none; } }
@media (max-width: 360px) { table { font-size: 13px; } :is(th, td) { padding-right: 6px; } }
</style>
