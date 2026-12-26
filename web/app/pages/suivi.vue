<script setup lang="ts">
import { Crosshair } from '@lucide/vue'

definePageMeta({ layout: 'prive' })
useSeoMeta({ title: 'Décisions suivies', robots: 'noindex' })
const { appeler } = useApi(), { suivis, charger } = useSuivis()
const souci = ref('')
async function ouvrir() {
  souci.value = ''
  try {
    await charger()
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
}
onMounted(ouvrir)
const vise = ref<Suivi>(), confirmation = useTemplateRef('confirmation')
async function arreter(s: Suivi) {
  vise.value = s
  await nextTick()
  confirmation.value?.ouvrir()
}
async function effacer() {
  await appeler(`followups/${vise.value!.id}`, { method: 'DELETE' })
  suivis.value = suivis.value!.filter(s => s.id !== vise.value!.id)
}
const toutes = (s: Suivi) => [...s.checks].reverse()
</script>

<template>
  <div class="w page">
    <div class="tete une">
      <div>
        <h1>Décisions suivies</h1>
        <p class="muet">Ce que vous avez décidé, et ce que disent vos fichiers depuis. Chaque nouvelle analyse avec les mêmes colonnes ajoute une mesure.</p>
      </div>
      <div class="dessin"><SculptureGrains forme="balance" accent="#ffffff" /></div>
    </div>

    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="ouvrir">Réessayer</button></div>
    <div v-else-if="!suivis" role="status"><span class="cache">Chargement de vos décisions</span><div v-for="i in 2" :key="i" class="squelette attente" /></div>
    <div v-else-if="!suivis.length" class="rien">
      <Crosshair :size="40" :stroke-width="1.5" aria-hidden="true" />
      <h2>Aucune décision suivie</h2>
      <p>Ouvrez une analyse terminée et choisissez «&nbsp;Suivre cette décision&nbsp;». Le mois suivant, Tamis refera la mesure dans votre nouveau fichier.</p>
      <NuxtLink class="btn principal" to="/analyses">Voir mes analyses</NuxtLink>
    </div>
    <ul v-else>
      <li v-for="s in suivis" :key="s.id">
        <CarteSuivi :suivi="s" balise="h2">
          <details v-if="s.checks.length > 1">
            <summary>Les {{ s.checks.length }} mesures</summary>
            <CadreTableau :nom="`Mesures pour ${s.segment}`">
              <table>
                <thead><tr><th scope="col">Période</th><th scope="col" class="num">{{ s.segment }}</th><th scope="col" class="num">Le reste</th><th scope="col">Lecture</th></tr></thead>
                <tbody><tr v-for="m in toutes(s)" :key="m.job_id"><td>{{ momentDe(m) }}</td><td class="num">{{ m.after_text ?? 'absent' }}</td><td class="num">{{ m.rest_after_text ?? 'absent' }}</td><td>{{ m.title }}</td></tr></tbody>
              </table>
            </CadreTableau>
          </details>
          <button class="lien" type="button" @click="arreter(s)">Arrêter de suivre<span class="cache"> : {{ s.note }}</span></button>
        </CarteSuivi>
      </li>
    </ul>
    <ConfirmerAction ref="confirmation" titre="Arrêter ce suivi ?" :texte="lier(`« ${vise?.note} » et ses mesures seront effacés. Cette action est définitive.`)" action="Effacer le suivi" :faire="effacer" />
  </div>
</template>

<style scoped>
.page { display: grid; gap: 40px; padding-block: clamp(32px, 5vw, 64px) 96px; }
.tete { display: grid; align-items: center; gap: 20px; }
.tete > div:first-child { display: grid; justify-items: start; gap: 18px; }
.tete p { max-width: 60ch; }
@media (min-width: 1000px) { .page { padding-top: 0; } .tete { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); padding-block: 24px 42px; } }
ul { display: grid; gap: 24px; margin: 0; padding: 0; list-style: none; }
details { width: 100%; }
summary { display: flex; align-items: center; min-height: 44px; font-weight: 600; cursor: pointer; }
summary::before { content: "+"; width: 20px; font-weight: 700; }
[open] > summary::before { content: "−"; }
.rien { display: grid; justify-items: start; gap: 16px; padding: clamp(28px, 5vw, 56px); border-radius: 18px; background: var(--brume); }
.rien p { max-width: 62ch; }
.rien svg { color: var(--action); }
.attente { height: 220px; margin-top: 12px; }
</style>
