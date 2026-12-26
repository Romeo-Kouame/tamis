<script setup lang="ts">
definePageMeta({ layout: 'prive' })
useSeoMeta({ title: 'Mon compte', robots: 'noindex' })
const compte = useCompte(), { appeler } = useApi()
const reste = computed(() => compte.value?.daily_quota ? Math.max(0, compte.value.daily_quota - compte.value.used_today) : null)
/* Le compte gardé en mémoire date de l'ouverture du site : le nombre d'analyses a pu changer. */
onMounted(async () => {
  compte.value = await appeler<Compte>('me').catch(() => compte.value)
})
const confirmation = useTemplateRef('confirmation')
async function supprimer() {
  await appeler('me', { method: 'DELETE' })
  await navigateTo('/', { replace: true })
  compte.value = null
}
</script>

<template>
  <div v-if="compte" class="w page">
    <div class="une">
      <div>
        <h1>Mon compte</h1>
        <p class="muet adresse">{{ compte.email }}</p>
      </div>
      <div class="dessin"><SculptureGrains forme="cadenas" accent="#ffffff" /></div>
    </div>
    <section v-if="reste !== null" aria-labelledby="titre-jour">
      <h2 id="titre-jour">{{ reste ? `Il vous reste ${compter(reste, 'analyse')} aujourd'hui` : 'Vos analyses du jour sont faites' }}</h2>
      <p class="jauge" aria-hidden="true"><i v-for="i in compte.daily_quota!" :key="i" :class="{ pris: i <= compte.used_today }" /></p>
      <p>{{ compte.used_today }} sur {{ compte.daily_quota }}. Le compteur repart chaque nuit, à minuit UTC : l'heure d'Abidjan.</p>
      <div class="rang"><NuxtLink v-if="reste" class="btn principal" to="/analyses/nouvelle">Lancer une analyse</NuxtLink><NuxtLink class="btn" to="/analyses">Voir mes analyses</NuxtLink></div>
    </section>
    <section aria-labelledby="titre-garde">
      <h2 id="titre-garde">Ce que Tamis garde</h2>
      <ul>
        <li><strong>Votre adresse e-mail</strong>, pour vous reconnaître. Elle ne sert pas à vous écrire autre chose que vos codes.</li>
        <li><strong>Vos fichiers et leurs résultats</strong>, 7 jours. Vous pouvez les effacer avant, depuis vos analyses.</li>
        <li><strong>Les décisions que vous suivez</strong>, un an après leur dernière mesure : votre note, le nom du groupe et ses moyennes. <NuxtLink to="/suivi">Les voir ou les effacer</NuxtLink>.</li>
        <li><strong>Un compte oublié</strong> pendant un an est supprimé.</li>
      </ul>
      <p><NuxtLink to="/confidentialite#compte">Lire la politique de confidentialité</NuxtLink></p>
    </section>
    <section v-if="compte.kind === 'account'" class="fin" aria-labelledby="titre-fin">
      <h2 id="titre-fin">Supprimer mon compte</h2>
      <p>Votre adresse, vos analyses et vos fichiers disparaissent aussitôt. Les liens de partage s'arrêtent.</p>
      <button class="btn danger" type="button" @click="confirmation?.ouvrir()">Supprimer mon compte</button>
    </section>
    <ConfirmerAction ref="confirmation" titre="Supprimer votre compte ?" texte="Vos analyses et vos fichiers sont effacés avec lui. Cette action est définitive." action="Supprimer" :faire="supprimer" />
  </div>
</template>

<style scoped>
.page { display: grid; gap: clamp(36px, 5vw, 64px); padding-block: clamp(32px, 5vw, 64px) 96px; }
.une { display: grid; align-items: center; gap: 20px; }
.une > div:first-child { display: grid; gap: 14px; }
.adresse { font-size: 18px; overflow-wrap: anywhere; }
@media (min-width: 1000px) { .page { padding-top: 0; } .une { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); padding-block: 24px 42px; } }
section { display: grid; justify-items: start; gap: 16px; }
h2 { font-size: clamp(24px, 2.4vw, 36px); }
section > p { max-width: 68ch; }
/* Un grain par analyse du jour. */
.jauge { display: flex; gap: 10px; }
.jauge i { width: 28px; height: 28px; border: 2px solid var(--action); border-radius: 50%; }
.jauge .pris { background: var(--action); }
ul { display: grid; gap: 10px; max-width: 68ch; margin: 0; padding-left: 20px; }
.fin { padding: clamp(20px, 3vw, 36px); border-radius: 18px; background: var(--brume); }
</style>
