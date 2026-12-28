<script setup lang="ts">
/* Mon compte, rangé comme des réglages de téléphone : le profil en haut, les rubriques à gauche, une ligne par réglage.
   Ce qui ne se rattrape pas est seul, tout en bas. */
import { BookOpen, ChartNoAxesColumn, ChevronRight, CircleHelp, CirclePlay, Compass, Cookie, FileClock, KeyRound, Leaf, Mail, MailCheck, Palette, ShieldCheck, Target, Timer, TriangleAlert } from '@lucide/vue'

definePageMeta({ layout: 'prive' })
useSeoMeta({ title: 'Mon compte', robots: 'noindex' })
const compte = useCompte(), { appeler } = useApi(), sombre = useSombre()
const acces = ref<Acces>()
async function choisirMails(quoi: 'mail_notices' | 'mail_jobs', oui: boolean) {
  acces.value![quoi] = oui
  try {
    await appeler('notices/mail', { method: 'POST', body: { [quoi === 'mail_jobs' ? 'jobs' : 'mail']: oui } })
  }
  catch (e) {
    acces.value![quoi] = !oui
    souci.value = texteErreur(e)
  }
}
const { actif: economie, basculer: changerEconomie } = useEconomie()
const { ouvert: cookies, choix } = useCookies(), { sortie, souci, quitter } = useSortie()
const reste = computed(() => compte.value?.daily_quota ? Math.max(0, compte.value.daily_quota - compte.value.used_today) : null)
const RUBRIQUES = computed(() => [
  ...(reste.value === null ? [] : [{ id: 'utilisation', nom: 'Utilisation', icone: ChartNoAxesColumn }]),
  { id: 'connexion', nom: 'Connexion', icone: KeyRound },
  { id: 'preferences', nom: 'Préférences', icone: Palette },
  { id: 'donnees', nom: 'Vos données', icone: ShieldCheck },
  { id: 'aide', nom: 'Aide', icone: CircleHelp },
  ...(compte.value?.kind === 'account' ? [{ id: 'danger', nom: 'Zone dangereuse', icone: TriangleAlert }] : []),
])
/* La rubrique lue est marquée dans la liste. */
const lue = ref(''), corps = useTemplateRef('corps')
const ici = computed(() => lue.value || RUBRIQUES.value[0]!.id)
function suivre() {
  const parties = [...corps.value?.querySelectorAll('section') ?? []]
  const auBout = innerHeight + scrollY >= document.documentElement.scrollHeight - 4
  lue.value = (auBout ? parties.at(-1) : parties.findLast(s => s.getBoundingClientRect().top < innerHeight * 0.4))?.id ?? ''
}
/* Le compte gardé en mémoire date de l'ouverture du site : le nombre d'analyses a pu changer. */
onMounted(async () => {
  addEventListener('scroll', suivre, { passive: true })
  try {
    acces.value = await appeler<Acces>('entry')
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  compte.value = await appeler<Compte>('me').catch(() => compte.value)
})
onBeforeUnmount(() => removeEventListener('scroll', suivre))
const confirmation = useTemplateRef('confirmation')
async function supprimer() {
  await appeler('me', { method: 'DELETE' })
  retenir(null)
  await navigateTo('/', { replace: true })
  compte.value = null
}
</script>

<template>
  <div v-if="compte" class="w page">
    <div class="profil">
      <div class="couverture" aria-hidden="true" />
      <span class="avatar" aria-hidden="true">{{ initiale(compte) }}</span>
      <div class="qui">
        <h1>Mon compte</h1>
        <p class="muet adresse">{{ compte.email }}</p>
      </div>
    </div>

    <nav class="sommaire" aria-label="Rubriques du compte">
      <a v-for="r in RUBRIQUES" :key="r.id" :href="`#${r.id}`" :class="{ ici: r.id === ici, rouge: r.id === 'danger' }"><component :is="r.icone" :size="21" :stroke-width="1.75" aria-hidden="true" />{{ r.nom }}</a>
    </nav>

    <div ref="corps" class="corps">
      <section v-if="reste !== null" id="utilisation" aria-labelledby="titre-utilisation">
        <h2 id="titre-utilisation">Utilisation</h2>
        <div class="reglages jour">
          <p class="gros"><strong>{{ reste ? `Il vous reste ${compter(reste, 'analyse')} aujourd'hui` : 'Vos analyses du jour sont faites' }}</strong></p>
          <p v-if="compte.daily_quota! <= 20" class="jauge" aria-hidden="true"><i v-for="i in compte.daily_quota!" :key="i" :class="{ pris: i <= compte.used_today }" /></p>
          <p v-else class="barre" aria-hidden="true"><i :style="{ transform: `scaleX(${Math.min(1, compte.used_today / compte.daily_quota!)})` }" /></p>
          <p class="muet">{{ compte.used_today }} sur {{ compte.daily_quota }}. Le compteur repart chaque nuit, à minuit UTC : l'heure d'Abidjan.</p>
        </div>
      </section>

      <section id="connexion" aria-labelledby="titre-connexion">
        <h2 id="titre-connexion">Connexion</h2>
        <ReglagesConnexion v-model="acces" :sortie="sortie" @quitter="quitter" @souci="t => souci = t" />
      </section>

      <section id="preferences" aria-labelledby="titre-preferences">
        <h2 id="titre-preferences">Préférences</h2>
        <div class="reglages">
          <div class="reglage"><Palette :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Apparence</strong><span>{{ sombre ? 'Thème sombre' : 'Thème clair' }}</span></p><BoutonTheme /></div>
          <label v-if="compte.kind === 'account'" class="reglage"><Mail :size="22" :stroke-width="1.75" aria-hidden="true" /><span class="texte"><strong>Avis par e-mail</strong><span>Si votre nombre d'analyses change. L'avis reste toujours visible dans votre espace.</span></span><input type="checkbox" :checked="acces?.mail_notices ?? true" :disabled="!acces" @change="choisirMails('mail_notices', ($event.target as HTMLInputElement).checked)"></label>
          <label v-if="compte.email" class="reglage"><MailCheck :size="22" :stroke-width="1.75" aria-hidden="true" /><span class="texte"><strong>E-mails sur mes analyses</strong><span>Quand l'une est prête, et deux jours avant qu'elle soit effacée. Le nom du fichier n'y est jamais.</span></span><input type="checkbox" :checked="acces?.mail_jobs ?? false" :disabled="!acces" @change="choisirMails('mail_jobs', ($event.target as HTMLInputElement).checked)"></label>
          <label class="reglage"><Leaf :size="22" :stroke-width="1.75" aria-hidden="true" /><span class="texte"><strong>Économie de données</strong><span>Sans dessin 3D, ni animation, ni police à charger. La page se recharge pour l'appliquer.</span></span><input type="checkbox" :checked="economie" @change="changerEconomie"></label>
          <BoutonInstaller reglage />
          <button class="reglage" type="button" @click="cookies = true"><Cookie :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Cookies</strong><span>Mesure des visites {{ choix === 'oui' ? 'acceptée' : choix === 'non' ? 'refusée' : 'sans réponse' }}</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></button>
        </div>
      </section>

      <section id="donnees" aria-labelledby="titre-donnees">
        <h2 id="titre-donnees">Vos données</h2>
        <div class="reglages">
          <NuxtLink class="reglage" to="/analyses"><FileClock :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Fichiers et résultats</strong><span>Gardés 7 jours. Vous pouvez les effacer avant, depuis vos analyses.</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></NuxtLink>
          <NuxtLink class="reglage" to="/suivi"><Target :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Décisions suivies</strong><span>Votre note, le nom du groupe et ses moyennes, gardés un an après leur dernière mesure.</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></NuxtLink>
          <div class="reglage"><Mail :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Adresse e-mail</strong><span>Elle sert à vous reconnaître, à recevoir vos codes et vos avis, rien d'autre.</span></p></div>
          <div v-if="compte.kind === 'account'" class="reglage"><Timer :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Compte oublié</strong><span>Sans visite pendant un an, il est supprimé.</span></p></div>
          <NuxtLink class="reglage" to="/confidentialite#compte"><ShieldCheck :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Politique de confidentialité</strong><span>Tout ce que <b>Tamis</b> garde, et pourquoi</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></NuxtLink>
        </div>
      </section>

      <section id="aide" aria-labelledby="titre-aide">
        <h2 id="titre-aide">Aide</h2>
        <div class="reglages">
          <NuxtLink class="reglage" to="/analyses?visite=1"><Compass :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Visite guidée</strong><span>Revoir où se trouvent les commandes principales</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></NuxtLink>
          <NuxtLink class="reglage" to="/demo"><CirclePlay :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Démo</strong><span>Une analyse complète, expliquée étape par étape</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></NuxtLink>
          <NuxtLink class="reglage" to="/documentation"><BookOpen :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Documentation</strong><span>Se servir de <b>Tamis</b> depuis un programme, et ses limites</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></NuxtLink>
          <NuxtLink class="reglage" to="/contact"><Mail :size="22" :stroke-width="1.75" aria-hidden="true" /><p><strong>Écrire à l'auteur</strong><span>Un problème, une idée</span></p><ChevronRight class="fleche" :size="20" aria-hidden="true" /></NuxtLink>
        </div>
      </section>

      <section v-if="compte.kind === 'account'" id="danger" class="danger" aria-labelledby="titre-danger">
        <h2 id="titre-danger">Zone dangereuse</h2>
        <div class="reglages">
          <div class="reglage">
            <p><strong>Supprimer mon compte</strong><span>Votre adresse, vos analyses et vos fichiers disparaissent aussitôt. Les liens de partage s'arrêtent. Rien ne peut être récupéré.</span></p>
            <button class="btn danger" type="button" @click="confirmation?.ouvrir()">Supprimer mon compte</button>
          </div>
        </div>
      </section>
    </div>
    <AvisErreur v-model="souci" />
    <ConfirmerAction ref="confirmation" titre="Supprimer votre compte ?" texte="Vos analyses et vos fichiers sont effacés avec lui. Cette action est définitive." action="Supprimer" mot="supprimer" :faire="supprimer" />
  </div>
</template>

<style scoped>
.page { display: grid; gap: 28px; max-width: 1080px; padding-block: clamp(16px, 2vw, 28px) 72px; }
/* --- Le profil : une couverture, et la pastille posée à cheval sur son bord --- */
.profil { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: start; gap: 0 22px; }
.couverture { grid-column: 1 / -1; height: clamp(96px, 10vw, 148px); border-radius: 22px; background: radial-gradient(circle, #ffffff3d 1.6px, transparent 2px) 0 0 / 18px 18px, radial-gradient(60% 150% at 82% 0, var(--lueur), transparent 76%), linear-gradient(120deg, #2a349f, #161b52); }
.avatar { display: grid; place-items: center; width: 112px; height: 112px; margin: -52px 0 0 24px; border: 5px solid var(--fond); border-radius: 50%; background: #d3d8ff; color: #1d2580; font: 800 50px/1 var(--titres); }
.qui { display: grid; gap: 2px; padding-top: 14px; }
h1 { font-size: clamp(27px, 2.6vw, 36px); }
.adresse { overflow-wrap: anywhere; text-align: left; hyphens: none; }
/* --- Les rubriques --- */
.sommaire { display: none; }
.corps { display: grid; gap: 32px; }
section { display: grid; gap: 12px; scroll-margin-top: 8px; }
h2 { padding-left: 4px; font-size: 21px; font-weight: 700; letter-spacing: -.01em; }
.jour { display: grid; justify-items: start; gap: 16px; padding: 22px; }
.jour p { text-align: left; }
.gros { font-size: 20px; line-height: 1.3; }
/* Un grain par analyse du jour. */
.reglage input { width: 24px; height: 24px; accent-color: var(--action); cursor: pointer; }
.reglage:has(input) { cursor: pointer; }
.jauge { display: flex; flex-wrap: wrap; gap: 10px; }
.barre { width: min(420px, 100%); height: 12px; overflow: hidden; border-radius: 6px; background: var(--trait); }
.barre i { display: block; height: 100%; background: var(--action); transform-origin: left; }
.jauge i { width: 28px; height: 28px; border: 2px solid var(--action); border-radius: 50%; }
.jauge .pris { background: var(--action); }
/* --- Ce qui ne se rattrape pas --- */
section.danger { margin-top: 20px; }
.danger h2 { color: var(--err); }
.danger .reglages { border-color: var(--err); }
.danger .reglage { grid-template-columns: minmax(0, 1fr) auto; }
@media (min-width: 960px) {
  .page { grid-template-columns: 236px minmax(0, 1fr); align-items: start; gap: 34px 48px; }
  .profil { grid-column: 1 / -1; }
  .sommaire { position: sticky; top: calc(var(--nav) + 24px); display: grid; gap: 2px; }
  .sommaire a { display: flex; align-items: center; gap: 13px; min-height: 46px; padding: 0 14px; border-radius: 12px; color: var(--encre); font-weight: 500; text-decoration: none; transition: background .15s; }
  .sommaire a:hover { background: var(--brume); }
  .sommaire .ici { background: var(--marque); font-weight: 650; }
  .sommaire .rouge { color: var(--err); }
}
@media (max-width: 600px) {
  .profil { gap: 0 14px; }
  .avatar { width: 88px; height: 88px; margin: -40px 0 0 12px; font-size: 38px; }
  .reglage { gap: 14px; padding-inline: 16px; }
  .danger .reglage { grid-template-columns: minmax(0, 1fr); padding-block: 18px; }
}
</style>
