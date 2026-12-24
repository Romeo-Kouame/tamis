<script setup lang="ts">
/* Six ventes fictives suivies du fichier brut à la conclusion. Tous les totaux affichés sont ceux de ces lignes. */
const fcfa = (n: number) => n.toLocaleString('fr-FR').replace('-', '−').replace(/\u202f/g, '\u00a0')

const ETAPES = [
  { nom: 'Cadrer', texte: 'Vous posez une question. Toute l\'analyse cherchera à y répondre.' },
  { nom: 'Importer', texte: 'Vous déposez un fichier CSV ou Excel. Le type de chaque colonne est détecté, et vous pouvez le corriger.' },
  { nom: 'Diagnostiquer', texte: 'Quatre problèmes dans ces six ventes : une date écrite autrement, deux noms de ville à unifier et une ligne en double.' },
  { nom: 'Nettoyer', texte: 'Vous acceptez ou refusez chaque correction à risque. Ici, garder le doublon gonflerait la marge du riz de 60\u00a0%.' },
  { nom: 'Analyser', texte: 'Les ventes sont regroupées par produit. Chaque total garde le lien vers ses lignes.' },
  { nom: 'Visualiser', texte: 'Les totaux deviennent des graphiques que l\'on filtre en cliquant dessus.' },
  { nom: 'Décider', texte: 'Chaque conseil affiche son niveau de confiance. Avec deux ventes seulement, Tamis propose une piste, pas une certitude.' },
  { nom: 'Exporter', texte: 'Vous repartez avec les données propres, le rapport et la liste de toutes les corrections.' },
]
/* y : position dans l'ordre du fichier. g, z : groupe de produit et position une fois regroupé. */
const VENTES = [
  { date: '03/04/2025', ville: 'ABJ', propre: { ville: 'Abidjan' }, produit: 'Riz 25 kg', marge: 6100, y: 0, g: 0, z: 0 },
  { date: '2025-04-03', ville: 'Abidjan', propre: { date: '03/04/2025' }, produit: 'Savon parfumé', marge: -400, y: 1, g: 2, z: 3.8 },
  { date: '04/04/2025', ville: 'Bouaké', propre: {}, produit: 'Riz 25 kg', marge: 9150, y: 2, g: 0, z: 1 },
  { date: '04/04/2025', ville: 'Bouaké', propre: {}, double: true, produit: 'Riz 25 kg', marge: 9150, y: 3, g: 0, z: 1 },
  { date: '05/04/2025', ville: 'abidjan', propre: { ville: 'Abidjan' }, produit: 'Savon parfumé', marge: -600, y: 4, g: 2, z: 4.8 },
  { date: '05/04/2025', ville: 'Korhogo', propre: {}, produit: 'Café', marge: 4560, y: 5, g: 1, z: 2.4 },
] as { date: string, ville: string, propre: { date?: string, ville?: string }, double?: boolean, produit: string, marge: number, y: number, g: number, z: number }[]
const GROUPES = ['Riz 25 kg', 'Café', 'Savon parfumé'].map((nom, g) => ({
  nom,
  y: [0.1, 2.1, 4.1][g]!,
  total: VENTES.filter(v => v.g === g && !v.double).reduce((s, v) => s + v.marge, 0),
}))
const MAX = Math.max(...GROUPES.map(g => g.total))
const TITRES = ['', '6 ventes importées', '4 problèmes trouvés', '5 ventes propres', 'Ventes regroupées par produit', 'Marge par produit, en FCFA', '', '3 fichiers prêts']

const etape = ref(0)
const rang = (v: typeof VENTES[number]) => {
  if (etape.value < 1) return v.y - 1.2
  if (etape.value < 3) return v.y
  if (etape.value === 3) return v.y > 3 ? v.y - 1 : v.y
  if (etape.value === 4) return v.z
  return GROUPES[v.g]!.y + .4
}

const racine = useTemplateRef('racine')
onMounted(() => {
  const etroit = matchMedia('(max-width: 820px)')
  let vue: IntersectionObserver | undefined
  // Une étape devient active quand elle atteint la zone de lecture : le milieu, ou sous la scène sur mobile.
  const suivre = () => {
    vue?.disconnect()
    vue = new IntersectionObserver((entrees) => {
      for (const e of entrees) if (e.isIntersecting) etape.value = Number((e.target as HTMLElement).dataset.i)
    }, { rootMargin: etroit.matches ? '-78% 0px -21% 0px' : '-50% 0px -49% 0px' })
    racine.value?.querySelectorAll('[data-i]').forEach(li => vue!.observe(li))
  }
  suivre()
  etroit.addEventListener('change', suivre)
  onBeforeUnmount(() => {
    vue?.disconnect()
    etroit.removeEventListener('change', suivre)
  })
})
</script>

<template>
  <section ref="racine" class="suivi w">
    <h2>Suivez six ventes, du fichier à la conclusion</h2>
    <div class="cols">
      <ol>
        <li v-for="(e, i) in ETAPES" :key="e.nom" :data-i="i" :class="{ actif: etape === i, passe: etape > i }">
          <h3>{{ i + 1 }}. {{ e.nom }}</h3>
          <p>{{ e.texte }}</p>
        </li>
      </ol>

      <!-- Illustration : son contenu est déjà raconté par la liste des étapes. -->
      <div class="colonne" aria-hidden="true">
        <div class="scene" :data-etape="etape">
          <p class="question">Quel produit dois-je arrêter ?</p>
          <div class="zone">
            <Transition name="titre" mode="out-in">
              <p :key="TITRES[etape]" class="titre">{{ TITRES[etape] }}</p>
            </Transition>
            <div class="lignes num">
              <div
                v-for="v in VENTES" :key="v.y" class="ligne"
                :class="{ visible: etape >= 1 && etape <= 4 && !(v.double && etape >= 3), jetee: v.double && etape >= 3, suspecte: v.double && etape === 2 }"
                :style="{ '--y': rang(v), '--n': v.y }"
              >
                <span v-for="c in (['date', 'ville'] as const)" :key="c" class="cel" :class="{ faux: v.propre[c] && etape === 2, corrige: v.propre[c] && etape === 3 }">
                  <Transition name="mot" mode="out-in"><span :key="String(etape >= 3)">{{ etape >= 3 ? v.propre[c] ?? v[c] : v[c] }}</span></Transition>
                </span>
                <span>{{ v.produit }}</span>
                <span class="marge">{{ fcfa(v.marge) }}</span>
              </div>
              <div v-for="(g, i) in GROUPES" :key="g.nom" class="barre" :class="{ visible: etape === 5 }" :style="{ '--y': g.y, '--n': i }">
                <span>{{ g.nom }}</span><b>{{ fcfa(g.total) }}</b>
                <i :class="{ perte: g.total < 0 }" :style="{ width: `${Math.abs(g.total) / MAX * 92}%`, left: `${6.5 + Math.min(0, g.total) / MAX * 92}%` }" />
              </div>
            </div>
            <div class="piste" :class="{ visible: etape === 6 }">
              <span class="confiance"><i /><i /><i /> Confiance faible</span>
              <strong>Piste : le savon parfumé se vend à perte</strong>
              <p>1 000 FCFA de marge perdue sur 2 ventes. C'est trop peu pour conclure : ajoutez des mois de ventes avant de l'arrêter.</p>
            </div>
            <div class="fichiers" :class="{ visible: etape === 7 }">
              <p v-for="(f, i) in [['Données propres', 'CSV'], ['Rapport', 'PDF'], ['Journal des corrections', 'CSV']]" :key="f[0]" :style="{ '--n': i }">
                <strong>{{ f[0] }}</strong><span>{{ f[1] }}</span>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.suivi { padding-block: clamp(56px, 8vw, 104px) 40px; scroll-margin-top: 0; }
.suivi > h2 { max-width: 20ch; }
.cols { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr); gap: 72px; }
li { min-height: 58vh; display: grid; align-content: center; gap: 8px; color: var(--gris); transition: color .3s; position: relative; padding-left: 28px; }
li:last-child { margin-bottom: 14vh; }
li::before, li::after { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px; background: var(--trait); }
li::after { background: var(--action); transform: scaleY(0); transform-origin: top; transition: transform .5s var(--sortie); }
li.actif::after { transform: scaleY(.5); }
li.passe::after { transform: none; }
li h3 { transition: color .3s; }
li.actif, li.actif h3 { color: var(--encre); }
li p { max-width: 40ch; font-size: 18px; }

.scene { --h: 46px; position: sticky; top: calc(50vh - 220px); height: 440px; padding: 28px; border-radius: 18px; background: var(--brume); overflow: clip; }
.question { font-size: 32px; font-weight: 700; line-height: 1.15; letter-spacing: -.02em; transform: translateY(150px); transform-origin: left top; transition: transform .6s var(--sortie), color .4s; }
.scene:not([data-etape="0"]) .question { transform: scale(.5); color: var(--gris); }
.zone { position: relative; margin-top: -4px; transition: opacity .3s; }
.scene[data-etape="0"] .zone { opacity: 0; }
.titre { font-size: 20px; font-weight: 700; min-height: 1.6em; }
.lignes { position: relative; height: calc(var(--h) * 6); margin-top: 8px; }
.ligne, .barre { position: absolute; inset: 0 0 auto; transform: translateY(calc(var(--y) * var(--h))); opacity: 0; transition: transform .65s var(--sortie) calc(var(--n) * 35ms), opacity .3s calc(var(--n) * 35ms); }
.ligne { display: grid; grid-template-columns: 1.15fr 1fr 1.35fr .8fr; gap: 8px; align-items: center; height: calc(var(--h) - 6px); padding-inline: 8px; border-radius: 8px; background: var(--surface); font-size: 15px; white-space: nowrap; }
.visible { opacity: 1; }
.ligne.jetee { transform: translate(60%, calc(3 * var(--h))) rotate(6deg); }
.ligne.suspecte { background: var(--att-f); color: var(--att); }
.marge { text-align: right; font-weight: 600; }
.cel { justify-self: start; padding: 2px 6px; margin-left: -6px; border-radius: 6px; transition: background .3s, color .3s; }
.cel > span { display: inline-block; }
.faux { background: var(--att-f); color: var(--att); text-decoration: underline wavy 1px; text-underline-offset: 4px; }
.corrige { background: var(--ok-f); color: var(--ok); font-weight: 600; }
.barre { display: grid; grid-template-columns: 1fr auto; gap: 8px; padding-bottom: 28px; }
.barre i { position: absolute; bottom: 0; height: 18px; background: var(--s1); border-radius: 0 4px 4px 0; transform: scaleX(0); transform-origin: left; transition: transform .7s var(--sortie) calc(.12s + var(--n) * 70ms); }
.barre i.perte { background: var(--s2); border-radius: 4px 0 0 4px; transform-origin: right; }
.barre.visible i { transform: none; }
.piste, .fichiers { position: absolute; inset: 0; opacity: 0; transform: translateY(24px); transition: transform .5s var(--sortie), opacity .3s; }
.piste.visible, .fichiers.visible { transform: none; opacity: 1; }
.piste { display: grid; gap: 14px; align-content: center; justify-items: start; }
.piste strong { font-size: 30px; line-height: 1.12; letter-spacing: -.02em; text-wrap: balance; }
.confiance { display: inline-flex; align-items: center; gap: 4px; font-size: 14px; font-weight: 600; color: var(--gris); }
.confiance i { width: 8px; height: 8px; border: 1.5px solid currentColor; border-radius: 50%; }
.confiance i:first-child { background: currentColor; }
.confiance i:last-of-type { margin-right: 6px; }
.fichiers { top: 44px; display: grid; gap: 10px; align-content: start; }
.fichiers p { display: flex; justify-content: space-between; gap: 16px; padding: 18px 20px; border-radius: 10px; background: var(--surface); transform: translateY(calc(20px * (var(--n) + 1))); transition: transform .5s var(--sortie) calc(var(--n) * 60ms); }
.fichiers.visible p { transform: none; }
.fichiers span { color: var(--gris); }
.mot-enter-active, .mot-leave-active, .titre-enter-active, .titre-leave-active { transition: transform .2s var(--sortie), opacity .16s; }
.mot-enter-from, .titre-enter-from { transform: translateY(-8px); opacity: 0; }
.mot-leave-to, .titre-leave-to { transform: translateY(8px); opacity: 0; }

@media (max-width: 820px) {
  .cols { display: flex; flex-direction: column-reverse; gap: 0; }
  .colonne { position: sticky; top: 0; z-index: 2; margin-top: 24px; padding-block: 12px 16px; background: var(--fond); }
  .scene { --h: 35px; position: static; height: 318px; padding: 16px; }
  .question { font-size: 21px; white-space: nowrap; transform: translateY(110px); }
  .scene:not([data-etape="0"]) .question { transform: scale(.67); }
  .titre { font-size: 17px; }
  .lignes { margin-top: 2px; }
  .ligne { font-size: 13px; gap: 4px; padding-inline: 6px; grid-template-columns: 1.35fr .95fr 1.3fr .7fr; }
  .barre { padding-bottom: 20px; font-size: 14px; }
  .barre i { height: 13px; }
  .piste { gap: 10px; }
  .piste strong { font-size: 22px; }
  .fichiers p { padding: 12px 14px; }
  li { min-height: 46vh; }
  li:last-child { margin-bottom: 0; }
  li p { font-size: 17px; }
}
</style>
