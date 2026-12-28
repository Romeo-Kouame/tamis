<script setup lang="ts">
import { Users } from '@lucide/vue'

definePageMeta({ layout: 'prive', proprietaire: true })
useSeoMeta({ title: 'Comptes', robots: 'noindex' })
const { appeler } = useApi(), ouverts = useOuverts()
const donnees = ref<Comptes>(), souci = ref(''), refus = ref(''), occupe = ref('')
async function charger() {
  souci.value = ''
  try {
    donnees.value = await appeler<Comptes>('accounts')
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
}
onMounted(charger)
const cherche = ref(''), montres = ref(20)
const trouves = computed(() => donnees.value?.accounts.filter(c => c.email.includes(cherche.value.trim().toLowerCase())) ?? [])
async function bloquer(c: CompteVisiteur) {
  if (occupe.value) return
  occupe.value = c.id
  refus.value = ''
  try {
    await appeler(`accounts/${c.id}/block`, { method: 'POST', body: { blocked: !c.blocked } })
    c.blocked = !c.blocked
  }
  catch (e) {
    refus.value = texteErreur(e)
  }
  finally {
    occupe.value = ''
  }
}
const quota = useTemplateRef('quota'), dit = ref('')
/* Un nombre plus grand que d'habitude relève d'autant la limite commune : le serveur donne la nouvelle. */
async function change(c: CompteVisiteur, apres: number, envoi: 'parti' | 'rate' | 'inutile') {
  c.daily_quota = apres
  dit.value = direEnvoi(c.email, apres, envoi)
  donnees.value = await appeler<Comptes>('accounts').catch(() => donnees.value)
}
const vise = ref<CompteVisiteur>(), confirmation = useTemplateRef('confirmation')
async function viser(c: CompteVisiteur) {
  vise.value = c
  await nextTick()
  confirmation.value?.ouvrir()
}
async function supprimer() {
  await appeler(`accounts/${vise.value!.id}`, { method: 'DELETE' })
  donnees.value!.accounts = donnees.value!.accounts.filter(c => c.id !== vise.value!.id)
}
</script>

<template>
  <div class="w page">
    <div class="tete une">
      <div>
        <h1>Comptes</h1>
        <p class="muet">Les personnes qui ont ouvert un compte avec leur e-mail. Vous choisissez leur nombre d'analyses par jour, et vous voyez combien elles en ont fait, <mark>jamais leurs fichiers</mark> ni leurs résultats.</p>
      </div>
      <div class="dessin"><SculptureGrains forme="cadenas" accent="#ffffff" /></div>
    </div>

    <p v-if="ouverts === false" class="avis attente">Les comptes sont fermés : le site n'a pas encore de boîte d'envoi pour les codes. La marche à suivre est dans la documentation technique, section « Envoi des codes ».</p>
    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger">Réessayer</button></div>
    <div v-else-if="!donnees" role="status"><span class="cache">Chargement des comptes</span><div v-for="i in 3" :key="i" class="squelette ligne" /></div>
    <template v-else>
      <dl class="chiffres">
        <div><dt>Comptes ouverts</dt><dd class="num">{{ nombre(donnees.accounts.length) }}</dd></div>
        <div>
          <dt>Analyses des comptes aujourd'hui</dt>
          <dd class="num">{{ donnees.used_today }} <small>sur {{ donnees.daily_limit }}</small></dd>
          <span class="jauge" aria-hidden="true"><i :style="{ transform: `scaleX(${Math.min(1, donnees.used_today / donnees.daily_limit)})` }" /></span>
        </div>
      </dl>
      <p class="dit" :class="{ avis: dit }" role="status">{{ dit }}</p>
      <AvisErreur v-model="refus" />
      <div v-if="!donnees.accounts.length" class="rien">
        <Users :size="40" :stroke-width="1.5" aria-hidden="true" />
        <h2>Aucun compte pour le moment</h2>
        <p>Un visiteur ouvre le sien depuis la page Connexion, avec son e-mail. Il apparaîtra ici.</p>
      </div>
      <section v-else aria-label="Liste des comptes">
        <label v-if="donnees.accounts.length > 8" class="champ chercher">Chercher une adresse<input v-model="cherche" type="search" autocomplete="off"></label>
        <ul class="liste">
          <li v-for="c in trouves.slice(0, montres)" :key="c.id">
            <div><h2>{{ c.email }}</h2><p class="muet petit">Ouvert le {{ dateLongue(c.created_at) }}{{ c.last_used_at ? `, dernière connexion le ${dateHeure(c.last_used_at)}` : '' }}</p></div>
            <p class="num"><strong>{{ c.used_today }}</strong> sur {{ c.daily_quota }} aujourd'hui <button class="lien" type="button" @click="quota?.ouvrir(c)">Changer<span class="cache"> le nombre d'analyses de {{ c.email }}</span></button><span v-if="c.blocked" class="bloque">Bloqué</span></p>
            <div class="rang"><button class="btn" type="button" :disabled="occupe === c.id" @click="bloquer(c)">{{ c.blocked ? 'Débloquer' : 'Bloquer' }}<span class="cache"> {{ c.email }}</span></button><button class="btn" type="button" @click="viser(c)">Supprimer<span class="cache"> le compte {{ c.email }}</span></button></div>
          </li>
        </ul>
        <p v-if="!trouves.length">Aucune adresse ne contient « {{ cherche }} ».</p>
        <button v-if="trouves.length > montres" class="btn" type="button" @click="montres += 20">Afficher la suite</button>
      </section>
    </template>
    <ChangerQuota ref="quota" @change="change" />
    <ConfirmerAction ref="confirmation" :titre="`Supprimer le compte ${vise?.email} ?`" texte="Son adresse, ses analyses et ses fichiers sont effacés. Cette action est définitive. Pour empêcher la personne de revenir, bloquez plutôt son compte." action="Supprimer" :faire="supprimer" />
  </div>
</template>

<style scoped>
.page { display: grid; gap: 36px; padding-block: clamp(32px, 5vw, 64px) 96px; }
.tete { display: grid; align-items: center; gap: 20px; }
.tete > div:first-child { display: grid; justify-items: start; gap: 18px; }
@media (min-width: 1000px) { .page { padding-top: 0; } .tete { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); padding-block: 24px 42px; } }
.chiffres { display: flex; flex-wrap: wrap; gap: 24px clamp(40px, 8vw, 120px); }
dt { color: var(--gris); }
dd { font: 800 clamp(36px, 4vw, 60px)/1.1 var(--titres); }
small { color: var(--gris); font: 400 18px/1 "Atkinson Hyperlegible Next Variable", sans-serif; }
.jauge { display: block; height: 6px; margin-top: 8px; overflow: hidden; border-radius: 3px; background: var(--trait); }
.jauge i { display: block; height: 100%; background: var(--s1); transform-origin: left; }
section { display: grid; justify-items: start; gap: 20px; }
.chercher { width: min(420px, 100%); }
.liste { width: 100%; margin: 0; padding: 0; list-style: none; }
.liste li { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr) auto; gap: 12px 32px; align-items: center; padding-block: 20px; border-top: 1px solid var(--trait); text-align: left; }
.liste h2 { font-size: 20px; line-height: 1.25; letter-spacing: -.01em; overflow-wrap: anywhere; }
.liste p { text-align: left; }
.dit { text-align: left; }
.dit:empty { display: none; }
.liste .lien { margin-left: 6px; }
.bloque { display: inline-block; margin-left: 12px; padding: 2px 10px; border-radius: 6px; background: var(--err-f); color: var(--err); font-weight: 650; }
.ligne { height: 72px; margin-top: 12px; }
.rien { display: grid; justify-items: start; gap: 16px; padding: clamp(28px, 5vw, 56px); border-radius: 18px; background: var(--brume); }
.rien svg { color: var(--action); }
@media (max-width: 820px) { .liste li { grid-template-columns: minmax(0, 1fr); } }
</style>
