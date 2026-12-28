<script setup lang="ts">
import type { Commentaire } from '~/components/CommentairesAnalyse.vue'

/* Un résultat ouvert par un lien. Le jeton est après « # » : le navigateur ne l'envoie jamais dans une adresse. */
useSeoMeta({ title: 'Résultat partagé', robots: 'noindex' })
interface Partagee { name: string, expires_at: string, result: Resultat, cube: Cube, comments: Commentaire[] | null }
const route = useRoute(), { appeler, patienter } = useApi()
const vue = shallowRef<Partagee>(), souci = ref(''), perdu = ref(false), dort = ref(false), commentaires = ref<Commentaire[] | null>(null)
async function ouvrir() {
  vue.value = undefined
  souci.value = ''
  perdu.value = false
  try {
    const r = await patienter(() => appeler<Partagee>('shared', { method: 'POST', body: { token: route.hash.slice(1, 101) } }), oui => dort.value = oui)
    vue.value = { ...r, result: propre<Resultat>(r.result) }
    commentaires.value = r.comments
  }
  catch (e) {
    if (e instanceof ErreurApi && e.status === 404) perdu.value = true
    else souci.value = texteErreur(e)
  }
}
onMounted(ouvrir)
watch(() => route.hash, ouvrir)
const forme = computed<Forme>(() => ({ tableau: 'barres', comprendre: 'question', simulation: 'balance', qualite: 'bouclier' } as Record<string, Forme>)[String(route.query.vue)] ?? 'coche')
</script>

<template>
  <div class="w page">
    <div v-if="perdu || souci" class="panne" role="alert">
      <h1>{{ perdu ? 'Ce lien ne fonctionne plus' : 'Résultat impossible à ouvrir' }}</h1>
      <p>{{ perdu ? 'Il a expiré, a été coupé, ou n\'a pas été copié en entier. Demandez un nouveau lien à la personne qui vous l\'a envoyé.' : souci }}</p>
      <div class="rang"><button v-if="souci" class="btn principal" type="button" @click="ouvrir">Réessayer</button><NuxtLink class="btn" to="/demo">Voir la démo</NuxtLink></div>
    </div>
    <div v-else-if="!vue" class="panne" role="status">
      <h1 class="cache">Résultat partagé</h1>
      <p>{{ dort ? 'Démarrage du serveur… Il s\'endort quand personne ne l\'utilise.' : 'Ouverture du résultat…' }}</p>
      <div class="squelette" style="height: 54px; width: min(560px, 90%)" /><div class="squelette" style="height: 320px; width: 100%" />
    </div>
    <template v-else>
      <div class="une">
        <div class="haut">
          <TitreLie :texte="vue.result.objective || 'Ce que disent ces données'" />
          <div class="cote"><div class="dessin"><SculptureGrains :forme="forme" /></div><FaitsPage :faits="faitsDe(vue.result)" /></div>
          <p class="muet">{{ vue.name }}, {{ nombre(vue.result.rows) }} lignes après nettoyage. {{ lier(direAssemblage(vue.result.source.assembled)) }} Résultat partagé en <mark>lecture seule</mark>, jusqu'au {{ dateHeure(vue.expires_at) }}.</p>
        </div>
      </div>
      <ResultatAnalyse :resultat="vue.result" :cube="vue.cube" :fichiers="[]" />
      <CommentairesAnalyse v-if="commentaires" v-model="commentaires" :jeton="route.hash.slice(1, 101)" />
      <p class="pied">Tamis nettoie un fichier, l'analyse et recommande, en montrant chaque preuve. <NuxtLink to="/etude-de-cas">Voir comment</NuxtLink></p>
    </template>
  </div>
</template>

<style scoped>
.page { display: grid; gap: 28px; padding-block: 20px 72px; }
.haut { display: grid; gap: 12px; }
.haut h1 { max-width: 22ch; overflow-wrap: anywhere; }
.panne { display: grid; justify-items: start; gap: 20px; padding-block: clamp(24px, 6vw, 80px); }
.panne p { max-width: 62ch; font-size: 18px; }
.pied { padding-top: 16px; border-top: 1px solid var(--trait); }
@media (min-width: 1000px) {
  .page { padding-top: 0; }
  .une { padding-block: 24px 48px; }
  .haut { grid-template-columns: minmax(0, 1fr) auto; gap: 18px 64px; align-items: center; align-content: center; }
  .cote { grid-area: 1 / 2 / span 2; display: grid; justify-items: center; gap: 12px; }
  .cote .dessin { width: min(38vw, 520px); height: clamp(230px, 19vw, 300px); }
  .haut h1 { max-width: 16ch; }
}
</style>
