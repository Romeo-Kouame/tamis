<script setup lang="ts">
/* Une histoire complète sur le jeu de démonstration : tous les nombres sont lus dans ses résultats. */
const { t } = useLangue()
useSeoMeta({
  title: t('Étude de cas : le savon qui coûtait un million'),
  description: t('Un commerce fictif, 1 234 ventes et une question. Comment Tamis nettoie le fichier, trouve le produit qui perd de l\'argent et le prouve.'),
})
const FORMES_SECTIONS: Forme[] = ['fichier', 'entonnoir', 'barres', 'coche', 'balance', 'code']
const haut = useTemplateRef('haut'), corps = useTemplateRef('corps'), rang = ref(0), enHaut = ref(true)
const suivre = () => {
  enHaut.value = !matchMedia('(min-width: 1000px) and (min-height: 600px)').matches || !haut.value || haut.value.getBoundingClientRect().bottom > 90
  const sections = [...corps.value?.children ?? []]
  rang.value = Math.max(0, sections.findLastIndex(s => s.getBoundingClientRect().top < innerHeight * 0.45))
}
onMounted(() => {
  addEventListener('scroll', suivre, { passive: true })
  suivre()
})
onBeforeUnmount(() => removeEventListener('scroll', suivre))

const VIDE: Choix = { valeurs: {}, periode: null }
const total = (id: string) => valeurDe('sum', regrouper(cubeDemo, id, null, VIDE).get(null))!
const decision = resultatDemo.decisions[0]!, retard = resultatDemo.decisions.find(d => d.filter.value === 'Korhogo')!
const produit = cubeDemo.dimensions.find(d => d.id === decision.filter.dimension)!
const mesures = { montant: cubeDemo.measures.find(m => m.label === 'Montant')!, marge: cubeDemo.measures.find(m => m.label === 'Marge')! }
const place = produit.values.findIndex(v => v.label === decision.filter.value)
const par = (m: Mesure) => regrouper(cubeDemo, m.id, produit.id, VIDE)
const savon = { montant: par(mesures.montant).get(place)!.somme, marge: par(mesures.marge).get(place)!.somme, lignes: par(mesures.marge).get(place)!.lignes }
const sans = total(mesures.marge.id) - savon.marge

const flux = resultatDemo.cleaning!.flow, retirees = flux.removed.reduce((s, r) => s + r.count, 0)
const journal = resultatDemo.corrections.journal
const APPLIQUEES = ['duplicates', ...journal.filter(j => /écriture/.test(j.title)).map(j => j.id)].map(id => journal.find(j => j.id === id)!)
const refusees = journal.filter(j => j.status === 'refused')

const vue = ref<'montant' | 'marge'>('montant'), garde = ref<number[]>([place])
const barres = computed(() => [...par(mesures[vue.value])].flatMap(([i, g]) => i === null || i === produit.empty ? [] : [{ i, nom: t(produit.values[i]!.label), valeur: g.somme }]))
const basculer = (i: number) => garde.value = garde.value.includes(i) ? garde.value.filter(x => x !== i) : [...garde.value, i]
const CHOIX = [
  ['Le code calcule, l\'IA explique', 'L\'IA ne reçoit ni ligne ni chiffre. Elle rédige avec des repères, que le code remplace par les valeurs calculées. Une phrase où elle écrirait un chiffre est rejetée.'],
  ['Un assistant qui cite ses sources', 'La bulle « Une question ? » cherche d\'abord dans la documentation, par mots et par sens, puis une IA rédige à partir des passages trouvés. C\'est un RAG. Sur 32 questions jamais utilisées pour le régler, la bonne source est trouvée plus de 9 fois sur 10.'],
  ['Aucune conclusion sans test', t('{n} comparaisons ont été testées ici. Plus on teste, plus le hasard trouve des coïncidences : le seuil est corrigé en conséquence.', { n: resultatDemo.tests })],
  ['Chacun chez soi', 'La base de données elle-même refuse de montrer l\'analyse d\'un autre, même si le code se trompait.'],
  ['Un petit serveur suffit', '500 Mo de mémoire en tout. Chaque analyse tourne dans un processus séparé, avec sa limite de mémoire et de temps.'],
  ['Vérifié à chaque changement', 'Plus de 200 tests automatiques, dont des parcours complets dans un vrai navigateur, avant chaque mise en ligne.'],
] as const
</script>

<template>
  <div class="w etude">
    <header class="une">
      <div class="mots">
        <h1>Le savon qui coûtait un million</h1>
        <p>Un commerce, {{ nombre(flux.received) }} ventes, une question. Voici ce que Tamis en a fait, étape par étape. <mark>Le commerce et ses ventes sont fictifs</mark> ; les calculs sont ceux du vrai moteur.</p>
      </div>
      <div ref="haut" class="dessin"><SculptureGrains forme="barres" :actif="enHaut" /></div>
    </header>

    <div class="marge" aria-hidden="true"><div class="colle"><SculptureGrains :forme="FORMES_SECTIONS[rang]!" :actif="!enHaut" /></div></div>

    <div ref="corps" class="corps">
      <section>
        <h2>Un fichier ordinaire, une vraie question</h2>
        <p>Ce commerce vend six produits dans cinq villes. Son fichier contient un an de ventes, saisies par plusieurs personnes. Sa question : «&nbsp;<mark>{{ t(resultatDemo.objective) }}</mark>&nbsp;»</p>
        <p>À l'œil, rien ne choque. Pourtant, Abidjan y est écrite de trois façons, les dates suivent deux formats et des ventes figurent deux fois. Un total fait dans un tableur serait faux, sans que rien ne le signale.</p>
      </section>

      <section>
        <h2>Nettoyer sans rien cacher</h2>
        <p>Tamis propose, le propriétaire décide. Il a accepté ces corrections :</p>
        <ul class="faites"><li v-for="j in APPLIQUEES" :key="j.id"><strong class="num">{{ nombre(j.count) }}</strong><span>{{ t(j.title) }}</span></li></ul>
        <p>Il en a <mark>refusé {{ refusees.length }}</mark>. Des ventes très élevées étaient réelles, et une quantité absente vaut mieux qu'une quantité inventée. Au bout du compte, {{ nombre(flux.received) }} lignes reçues, {{ retirees }} retirées, {{ nombre(resultatDemo.rows) }} analysées.</p>
      </section>

      <section>
        <h2>Le chiffre d'affaires rassure, la marge alerte</h2>
        <p>Le savon parfumé rapporte {{ nombre(savon.montant, 'fcfa') }} de ventes. Rangez maintenant les mêmes produits par marge.</p>
        <div class="bascule" role="group" aria-label="Mesure affichée">
          <button v-for="(m, id) in mesures" :key="id" class="btn" :class="{ principal: vue === id }" type="button" :aria-pressed="vue === id" @click="vue = id">{{ t(m.label) }}</button>
        </div>
        <CadreGraphique balise="h3" :titre="t(`${mesures[vue].label} par produit`)" detail="Total sur l'année, en FCFA" :entetes="[t('Produit'), t(mesures[vue].label)]" :lignes="() => [...barres].sort((a, b) => b.valeur - a.valeur).map(b => [b.nom, nombre(b.valeur, 'fcfa')])">
          <GrapheBarres :barres="barres" :choix="garde" :ecrire="v => nombre(v, 'fcfa')" @basculer="basculer" />
        </CadreGraphique>
      </section>

      <section>
        <h2>Une décision, et de quoi la vérifier</h2>
        <blockquote>
          <p class="constat">{{ t(decision.title) }}</p>
          <p>{{ t(decision.evidence) }}</p>
          <NiveauConfiance :niveau="decision.confidence" />
        </blockquote>
        <p>Sur l'année, le savon a coûté <mark>{{ nombre(-savon.marge, 'fcfa') }}</mark>. Sans lui, à ventes égales par ailleurs, la marge serait passée de {{ nombre(total(mesures.marge.id), 'fcfa') }} à {{ nombre(sans, 'fcfa') }}.</p>
        <NuxtLink class="btn" to="/demo?vue=decisions">Lire toutes les décisions</NuxtLink>
      </section>

      <section>
        <h2>Ce que Tamis ne dit pas</h2>
        <p>Il ne dit pas pourquoi le savon perd de l'argent : prix trop bas, achat trop cher ou promotion. Il ne sait pas non plus si ce savon fait venir des clients qui achètent autre chose. <mark>La décision reste humaine.</mark></p>
        <p>Il signale aussi ce qu'on ne lui demandait pas. {{ t(retard.title) }}. Rien à voir avec le savon, mais cela mérite un appel au livreur.</p>
      </section>

      <section>
        <h2>Comment c'est construit</h2>
        <p>Python, DuckDB et FastAPI pour l'analyse, PostgreSQL pour la base, Nuxt et Vue pour ce site. Six choix comptent plus que les outils :</p>
        <ListeTermes :lignes="CHOIX" />
        <div class="rang"><NuxtLink class="btn principal" to="/demo">Ouvrir la démo</NuxtLink><NuxtLink class="btn" to="/demander-une-cle">Demander une clé</NuxtLink></div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.etude { display: grid; gap: 48px; padding-block: 24px 96px; }
header { display: grid; gap: 18px; }
.mots { display: grid; gap: 22px; }
.mots p { max-width: 54ch; font-size: 18px; }
.marge { display: none; }
.corps { display: grid; gap: clamp(64px, 9vw, 120px); }
section { display: grid; justify-items: start; gap: 20px; }
section h2 { font-size: clamp(28px, 3vw, 48px); max-width: 18ch; }
section > p { max-width: 68ch; font-size: clamp(17px, 1.1vw, 19px); }
.faites { display: grid; gap: 0; width: 100%; margin: 0; padding: 0; list-style: none; }
.faites li { display: grid; grid-template-columns: 76px minmax(0, 1fr); gap: 20px; align-items: baseline; padding-block: 14px; border-bottom: 1px solid var(--trait); text-align: left; }
.faites strong { font: 800 34px/1 var(--titres); text-align: right; }
.bascule { display: flex; gap: 8px; }
.bascule .btn { width: auto; }
section :deep(.cadre), section :deep(dl) { width: 100%; }
section :deep(.cadre) { display: block; }
blockquote { display: grid; justify-items: start; gap: 14px; margin: 0; padding: clamp(20px, 3vw, 40px); border-radius: 20px; background: var(--brume); }
.constat { font: 700 clamp(20px, 1.8vw, 28px)/1.25 var(--titres); letter-spacing: -.01em; text-align: left; }
@media (min-width: 1000px) {
  .etude { grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr); gap: 72px clamp(48px, 6vw, 112px); padding-top: 0; }
  header { grid-column: 1 / -1; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); align-items: center; padding-block: 24px 42px; }
  .corps { grid-column: 1 / -1; }
}
/* Le dessin accompagne la lecture et change de forme à chaque étape. */
@media (min-width: 1000px) and (min-height: 600px) {
  .marge { display: block; }
  .colle { position: sticky; top: calc(var(--nav) + 24px); height: min(560px, 100svh - var(--nav) - 48px); border-radius: 24px; background: radial-gradient(75% 70% at 50% 48%, var(--lueur), transparent 78%), var(--indigo); }
  .corps { grid-column: 2; padding-block: 24px 80px; }
}
</style>
