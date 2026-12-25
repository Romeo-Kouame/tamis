<script setup lang="ts">
import { KeyRound } from '@lucide/vue'

definePageMeta({ layout: 'prive' })
useSeoMeta({ title: 'Clés API', robots: 'noindex' })
const { appeler } = useApi()
const cles = ref<Cle[]>(), souci = ref('')
async function charger() {
  souci.value = ''
  try {
    cles.value = await appeler<Cle[]>('keys')
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
}
onMounted(charger)
const actives = computed(() => cles.value?.filter(c => !c.revoked_at) ?? [])
const revoquees = computed(() => cles.value?.filter(c => c.revoked_at) ?? [])

/* Création : la clé complète n'est gardée que le temps de la fenêtre. */
const fenetre = useTemplateRef('fenetre')
const nom = ref(''), quota = ref(20), neuve = ref(''), occupe = ref(false), refus = ref('')
function ouvrir() {
  nom.value = ''
  quota.value = 20
  neuve.value = refus.value = ''
  fenetre.value?.ouvrir()
}
async function creer() {
  if (occupe.value) return
  occupe.value = true
  refus.value = ''
  try {
    neuve.value = (await appeler<Cle & { key: string }>('keys', { method: 'POST', body: { name: nom.value.trim(), daily_quota: quota.value } })).key
    await charger()
  }
  catch (e) {
    refus.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
const visee = ref<Cle>()
const confirmation = useTemplateRef('confirmation')
async function demander(c: Cle) {
  visee.value = c
  await nextTick()
  confirmation.value?.ouvrir()
}
async function revoquer() {
  await appeler(`keys/${visee.value!.id}`, { method: 'DELETE' })
  await charger()
}
</script>

<template>
  <div class="w page">
    <div class="tete une">
      <div>
        <h1>Clés API</h1>
        <p class="muet"><mark>Une clé par personne</mark> ou par projet. Chacune ne voit que ses propres analyses.</p>
        <button v-if="actives.length" class="btn principal" type="button" @click="ouvrir">Créer une clé</button>
      </div>
      <div class="dessin"><SculptureGrains forme="cle" accent="#ffffff" /></div>
    </div>

    <div v-if="souci" class="avis erreur" role="alert">{{ souci }} <button class="lien" type="button" @click="charger">Réessayer</button></div>
    <div v-else-if="!cles" role="status"><span class="cache">Chargement des clés</span><div v-for="i in 3" :key="i" class="squelette ligne" /></div>
    <div v-else-if="!actives.length" class="rien">
      <KeyRound :size="40" :stroke-width="1.5" aria-hidden="true" />
      <h2>Aucune clé active</h2>
      <p>Une clé permet à un ami, ou à un autre de vos projets, d'envoyer des fichiers à Tamis sans passer par ce site.</p>
      <button class="btn principal" type="button" @click="ouvrir">Créer une clé</button>
    </div>
    <ul v-else class="liste">
      <li v-for="c in actives" :key="c.id">
        <div><h2>{{ c.name }}</h2><p class="muet petit"><code>{{ c.prefix }}…</code>, créée le {{ dateLongue(c.created_at) }}</p></div>
        <p class="num"><strong>{{ c.used_today }}</strong> sur {{ c.daily_quota }} aujourd'hui<span class="jauge" aria-hidden="true"><i :style="{ transform: `scaleX(${Math.min(1, c.used_today / c.daily_quota)})` }" /></span></p>
        <p class="muet petit">{{ c.last_used_at ? `Utilisée le ${dateHeure(c.last_used_at)}` : 'Jamais utilisée' }}</p>
        <button class="btn" type="button" @click="demander(c)">Révoquer<span class="cache"> la clé {{ c.name }}</span></button>
      </li>
    </ul>
    <details v-if="revoquees.length">
      <summary>{{ compter(revoquees.length, 'clé révoquée', 'clés révoquées') }}</summary>
      <ul class="liste"><li v-for="c in revoquees" :key="c.id" class="vieille"><span>{{ c.name }}</span><span class="muet petit"><code>{{ c.prefix }}…</code>, révoquée le {{ dateLongue(c.revoked_at!) }}</span></li></ul>
    </details>

    <FenetreModale ref="fenetre" :titre="neuve ? 'Copiez la clé maintenant' : 'Créer une clé'" :verrou="occupe || !!neuve" @fermee="neuve = ''">
      <form v-if="!neuve" class="forme" @submit.prevent="creer">
        <label class="champ">Nom<input v-model="nom" type="text" required maxlength="60" autocomplete="off" placeholder="Awa, ou Mon application"><span class="aide">Pour la reconnaître dans la liste.</span></label>
        <label class="champ">Analyses par jour<input v-model.number="quota" type="number" required min="1" max="1000" inputmode="numeric"></label>
        <p v-if="refus" class="avis erreur" role="alert">{{ refus }}</p>
        <div class="rang fin">
          <button class="btn" type="button" :disabled="occupe" @click="fenetre?.fermer()">Annuler</button>
          <button class="btn principal" type="submit" :disabled="occupe || !nom.trim()">{{ occupe ? 'Création…' : 'Créer la clé' }}</button>
        </div>
      </form>
      <div v-else class="forme">
        <p>Elle ne sera plus jamais affichée. Si elle est perdue, révoquez-la et créez-en une autre.</p>
        <p class="secret"><code>{{ neuve }}</code><BoutonCopier :texte="neuve" nom="Copier la clé" /></p>
        <div class="rang fin"><button class="btn principal" type="button" @click="fenetre?.fermer()">J'ai copié la clé</button></div>
      </div>
    </FenetreModale>
    <ConfirmerAction ref="confirmation" :titre="`Révoquer la clé « ${visee?.name} » ?`" texte="Les programmes qui l'utilisent seront refusés aussitôt. Cette action est définitive." action="Révoquer" :faire="revoquer" />
  </div>
</template>

<style scoped>
.page { display: grid; gap: 32px; padding-block: clamp(32px, 5vw, 64px) 96px; }
@media (min-width: 1000px) { .page { padding-top: 0; } .tete { grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); padding-block: 24px 42px; } }
.tete { display: grid; align-items: center; gap: 20px; }
.tete > div:first-child { display: grid; justify-items: start; gap: 18px; }
.liste { margin: 0; padding: 0; list-style: none; }
.liste li { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr) minmax(0, 1fr) auto; gap: 12px 32px; align-items: center; padding-block: 20px; border-top: 1px solid var(--trait); }
.liste h2 { font-size: 21px; line-height: 1.25; letter-spacing: -.01em; overflow-wrap: anywhere; }
.liste .vieille { grid-template-columns: minmax(0, 1fr) auto; }
code { font-family: var(--mono); }
.jauge { display: block; height: 6px; margin-top: 6px; overflow: hidden; border-radius: 3px; background: var(--trait); }
.jauge i { display: block; height: 100%; background: var(--s1); transform-origin: left; }
.ligne { height: 72px; margin-top: 12px; }
.rien { display: grid; justify-items: start; gap: 16px; padding: clamp(28px, 5vw, 56px); border-radius: 18px; background: var(--brume); }
.rien svg { color: var(--action); }
.rien p { max-width: 52ch; }
summary { min-height: 44px; cursor: pointer; color: var(--gris); }
.forme { display: grid; gap: 18px; }
.fin { justify-content: flex-end; }
.secret { display: grid; justify-items: start; gap: 6px; padding: 16px 16px 8px; border-radius: 12px; background: var(--brume); }
.secret code { overflow-wrap: anywhere; font-size: 17px; }
@media (max-width: 820px) { .liste li, .liste .vieille { grid-template-columns: minmax(0, 1fr); } }
</style>
