<script setup lang="ts">
/* Ce qui marche en ce moment, demandé à chaque partie, et les contrôles automatiques des trente derniers jours. */
import { CircleAlert, CircleCheck, CircleDashed, CircleMinus } from '@lucide/vue'

const { t, en } = useLangue()
useSeoMeta({ title: t('État du service'), description: t('Le site, le serveur d\'analyse, la base de données et l\'intelligence artificielle de Tamis répondent-ils en ce moment ?') })
type Sante = 'ok' | 'reveil' | 'panne' | 'arret' | 'inconnu'
interface Etat { a: string, duree: number, api: Sante, base: Sante, ia: Sante, courrier: Sante, dernier: string | null, jours: { day: string, checks: number, site: number, api: number, base: number }[] }
const etat = ref<Etat>(), souci = ref(false), occupe = ref(false)
let minuteur: ReturnType<typeof setTimeout> | undefined, essais = 0
async function lire() {
  clearTimeout(minuteur)
  if (occupe.value) return
  occupe.value = true
  try {
    etat.value = await $fetch<Etat>('/api/etat', { retry: 0, timeout: 20_000 })
    souci.value = false
  }
  catch {
    souci.value = true
  }
  occupe.value = false
  // Le serveur dort quand personne ne l'utilise ; cette page vient de le réveiller et regarde encore.
  if (etat.value?.api === 'reveil' && essais++ < 8) minuteur = setTimeout(lire, 8000)
}
onMounted(lire)
onBeforeUnmount(() => clearTimeout(minuteur))

const MOTS: Record<Sante, string> = { ok: 'En service', reveil: 'Se réveille', panne: 'En panne', arret: 'Arrêté', inconnu: 'En attente du serveur' }
const SIGNES = { ok: CircleCheck, reveil: CircleDashed, panne: CircleAlert, arret: CircleMinus, inconnu: CircleDashed }
const parties = computed(() => {
  const e = etat.value
  if (!e) return []
  // Neuf essais et toujours rien : ce n'est plus un réveil.
  const api = e.api === 'reveil' && essais > 8 ? 'panne' : e.api
  return [
    { nom: 'Site', quoi: 'Les pages, la démo et l\'essai en direct', sante: 'ok' as Sante },
    { nom: 'Serveur d\'analyse', quoi: api === 'reveil' ? 'Il s\'endort quand personne ne l\'utilise et se réveille en moins d\'une minute' : 'Lit, nettoie et analyse les fichiers', sante: api },
    { nom: 'Base de données', quoi: 'Comptes, réglages et suivi des analyses', sante: e.base },
    { nom: 'Intelligence artificielle', quoi: 'Reformule les explications. Sans elle, chaque analyse marche avec des textes tout prêts', sante: e.ia },
    { nom: 'Envoi des e-mails', quoi: 'Codes de connexion et avis', sante: e.courrier },
  ]
})
const bilan = computed(() => parties.value.some(p => p.sante === 'panne') ? 'Une partie ne répond pas' : parties.value.some(p => p.sante === 'reveil') ? 'Le serveur se réveille' : 'Tout fonctionne')

/* Trente jours, y compris ceux sans contrôle : un trou se montre, il ne se cache pas. */
const jours = computed(() => {
  if (!etat.value) return []
  const vus = new Map(etat.value.jours.map(j => [j.day, j])), fin = Date.parse(etat.value.a)
  return [...Array(30).keys()].map((i) => {
    const jour = new Date(fin - (29 - i) * 864e5).toISOString().slice(0, 10), j = vus.get(jour)
    const rate = j ? Math.max(j.checks - j.site, j.checks - j.api, j.checks - j.base) : 0
    return { jour, sorte: !j ? 'vide' : rate ? 'rate' : 'bon', dit: `${dateLongue(`${jour}T12:00:00Z`)}${en.value ? '' : '\u00a0'}: ${!j ? t('aucun contrôle') : rate ? t('{n} contrôles ratés sur {total}', { n: rate, total: j.checks }) : t('{n} contrôles réussis', { n: j.checks })}` }
  })
})
const total = computed(() => (etat.value?.jours ?? []).reduce((s, j) => ({ faits: s.faits + j.checks, bons: s.bons + Math.min(j.site, j.api, j.base) }), { faits: 0, bons: 0 }))
</script>

<template>
  <div class="w page">
    <div class="une">
      <div class="mots">
        <h1>État du service</h1>
        <p v-if="etat" role="status"><strong>{{ t(bilan) }}.</strong> Vérifié le {{ dateHeure(etat.a) }}.</p>
        <p v-else-if="souci">Le site n'a pas pu interroger ses serveurs. Vérifiez votre connexion.</p>
        <p v-else role="status">Chaque partie est interrogée en ce moment…</p>
        <button class="btn" type="button" :disabled="occupe" @click="lire">{{ occupe ? t('Vérification…') : t('Vérifier de nouveau') }}</button>
      </div>
      <div class="dessin"><SculptureGrains forme="bouclier" /></div>
    </div>

    <section aria-labelledby="titre-parties">
      <h2 id="titre-parties">En ce moment</h2>
      <ul v-if="etat" class="reglages">
        <li v-for="p in parties" :key="p.nom" class="reglage" :class="p.sante"><component :is="SIGNES[p.sante]" :size="24" :stroke-width="2" aria-hidden="true" /><p><strong>{{ t(p.nom) }}</strong><span>{{ t(p.quoi) }}</span></p><b>{{ t(MOTS[p.sante]) }}</b></li>
      </ul>
      <div v-for="i in souci ? 0 : etat ? 0 : 5" :key="i" class="squelette ligne" />
    </section>

    <section v-if="etat" aria-labelledby="titre-jours">
      <h2 id="titre-jours">Les 30 derniers jours</h2>
      <template v-if="total.faits">
        <p>{{ total.bons === total.faits ? t('Les {n} contrôles ont tous réussi', { n: nombre(total.faits) }) : t('{n} contrôles réussis sur {total}', { n: nombre(total.bons), total: nombre(total.faits) }) }}. Un programme extérieur en fait deux par jour : le site, le serveur et la base doivent répondre tous les trois.</p>
        <ol class="jours"><li v-for="j in jours" :key="j.jour" :class="j.sorte" :title="lier(j.dit)"><span class="cache">{{ j.dit }}</span></li></ol>
        <p class="legende petit muet"><span class="bon"><i />Réussi</span><span class="rate"><i />Raté</span><span class="vide"><i />Aucun contrôle</span></p>
      </template>
      <p v-else class="avis">Aucun contrôle n'est encore enregistré. Deux ont lieu chaque jour : les premiers carrés arriveront bientôt.</p>
      <p>Un problème que cette page ne montre pas ? <NuxtLink to="/contact">Écrivez à l'auteur</NuxtLink>.</p>
    </section>
  </div>
</template>

<style scoped>
.page { display: grid; gap: 44px; padding-block: 24px 96px; }
.une, .mots { display: grid; gap: 18px; justify-items: start; }
.une > .dessin { width: 100%; }
.mots p { font-size: 18px; }
section { display: grid; gap: 18px; }
h2 { font-size: clamp(24px, 2.2vw, 34px); }
section > p { max-width: 72ch; }
.reglages { margin: 0; padding: 0; list-style: none; }
.reglage b { font-weight: 650; text-align: right; }
.reglage :is(svg, b) { color: var(--gris); }
.ok > :is(svg, b) { color: var(--ok); }
.reveil > :is(svg, b) { color: var(--att); }
.panne > :is(svg, b) { color: var(--err); }
.ligne { height: 74px; }
.jours { display: grid; grid-template-columns: repeat(30, minmax(0, 1fr)); gap: 4px; }
.jours li { height: 46px; border-radius: 5px; }
.bon, .rate, .vide { --teinte: var(--ok); }
.rate { --teinte: var(--err); }
.jours li, .legende i { background: var(--teinte); }
/* Un jour raté se distingue aussi sans la couleur : il est plus court. */
.jours .rate { height: 26px; align-self: end; }
.jours .vide, .legende .vide i { background: none; box-shadow: inset 0 0 0 1.5px var(--champ); }
.legende { display: flex; flex-wrap: wrap; gap: 8px 22px; }
.legende span { display: inline-flex; align-items: center; gap: 8px; }
.legende i { width: 14px; height: 14px; border-radius: 4px; }
@media (min-width: 1000px) { .page { padding-top: 0; } .une { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: center; padding-block: 24px 42px; } }
@media (max-width: 600px) { .jours { grid-template-columns: repeat(15, minmax(0, 1fr)); } .jours li { height: 34px; } .jours .rate { height: 20px; } .reglage { grid-template-columns: 24px minmax(0, 1fr); } .reglage b { grid-column: 2; text-align: left; } }
</style>
