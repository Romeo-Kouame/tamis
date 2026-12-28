<script setup lang="ts">
/* Un deuxième verrou pour l'espace du propriétaire : après le mot de passe, le code qui change toutes les trente secondes sur son téléphone. */
import { ShieldCheck, Smartphone } from '@lucide/vue'

const emit = defineEmits<{ dit: [string] }>()
const { appeler } = useApi(), compte = useCompte()
const etat = ref<{ confirmed_at: string | null, spares: number }>()
const pas = ref<'mot' | 'scan' | 'secours' | 'arret'>('mot')
const motDePasse = ref(''), code = ref(''), secret = ref(''), dessin = ref(''), codes = ref<string[]>([]), gardes = ref(false), occupe = ref(false), souci = ref('')
const fenetre = useTemplateRef('fenetre'), taille = ref(0)
const TITRES = { mot: 'Activer la double vérification', scan: 'Reliez votre téléphone', secours: 'Gardez ces codes de secours', arret: 'Arrêter la double vérification' }
const lire = async () => etat.value = await appeler<{ confirmed_at: string | null, spares: number }>('second-factor').catch(() => undefined)
onMounted(lire)
function ouvrir() {
  pas.value = etat.value?.confirmed_at ? 'arret' : 'mot'
  motDePasse.value = code.value = secret.value = souci.value = ''
  codes.value = []
  gardes.value = false
  fenetre.value?.ouvrir()
}
async function suivre() {
  if (occupe.value) return
  occupe.value = true
  souci.value = ''
  try {
    if (pas.value === 'mot') {
      const r = await appeler<{ secret: string, uri: string }>('second-factor/start', { method: 'POST', body: { password: motDePasse.value } })
      // Le dessin se fait ici : le secret ne passe par aucun service extérieur.
      const { encode } = await import('uqr'), { data, size } = encode(r.uri, { border: 2 })
      dessin.value = data.flatMap((ligne, y) => ligne.map((plein, x) => plein ? `M${x} ${y}h1v1h-1z` : '')).join('')
      taille.value = size
      secret.value = r.secret.match(/.{1,4}/g)!.join(' ')
      motDePasse.value = ''
      pas.value = 'scan'
    }
    else if (pas.value === 'scan') {
      codes.value = (await appeler<{ codes: string[] }>('second-factor/confirm', { method: 'POST', body: { code: code.value.replace(/\s/g, '') } })).codes
      secret.value = dessin.value = code.value = ''
      pas.value = 'secours'
      await lire()
    }
    else if (pas.value === 'arret') {
      await appeler('second-factor/stop', { method: 'POST', body: { password: motDePasse.value, code: code.value.trim() } })
      await lire()
      emit('dit', 'La double vérification est arrêtée.')
      fenetre.value?.fermer()
    }
    else {
      emit('dit', 'La double vérification est active. Vos autres appareils sont déconnectés.')
      fenetre.value?.fermer()
    }
  }
  catch (e) {
    souci.value = texteErreur(e)
    code.value = ''
  }
  finally {
    occupe.value = false
  }
}
</script>

<template>
  <div class="reglage">
    <ShieldCheck :size="22" :stroke-width="1.75" aria-hidden="true" />
    <p><strong>Double vérification</strong><span>{{ !etat ? 'Lecture…' : etat.confirmed_at ? `Active depuis le ${dateLongue(etat.confirmed_at)}. ${compter(etat.spares, 'code de secours restant', 'codes de secours restants')}.` : 'Après votre mot de passe, un code de votre téléphone. Un mot de passe volé ne suffit plus.' }}</span></p>
    <button class="btn" type="button" :disabled="!etat" @click="ouvrir">{{ etat?.confirmed_at ? 'Arrêter' : 'Activer' }}<span class="cache"> la double vérification</span></button>
    <!-- Hors du réglage : ses mots gardent leur place dans la phrase. -->
    <Teleport to="body"><FenetreModale ref="fenetre" :titre="TITRES[pas]" :verrou="occupe || pas === 'secours'">
      <form @submit.prevent="suivre">
        <input class="cache" type="email" name="email" :value="compte?.email" autocomplete="username" readonly tabindex="-1" aria-hidden="true">
        <template v-if="pas === 'mot'">
          <p>Installez d'abord une application de codes sur votre téléphone, par exemple Google Authenticator, Microsoft Authenticator ou Aegis. Elles sont gratuites.</p>
          <ChampMotDePasse v-model="motDePasse" nom="Votre mot de passe" />
        </template>
        <template v-else-if="pas === 'scan'">
          <p>Dans l'application, ajoutez un compte et visez ce dessin. Sur ce même téléphone ? Recopiez plutôt la clé.</p>
          <svg class="qr" :viewBox="`0 0 ${taille} ${taille}`" role="img" aria-label="Code à scanner avec l'application de codes" shape-rendering="crispEdges"><path :d="dessin" /></svg>
          <p class="secret"><code>{{ secret }}</code><BoutonCopier :texte="secret.replaceAll(' ', '')" nom="Copier la clé" /></p>
          <label class="champ">Les 6 chiffres affichés par l'application<input v-model="code" class="num" type="text" inputmode="numeric" autocomplete="one-time-code" pattern="\s*(\d\s*){6}" title="Les 6 chiffres de l'application" required maxlength="12"></label>
        </template>
        <template v-else-if="pas === 'secours'">
          <p>Téléphone perdu ou cassé ? Chacun de ces codes ouvre votre espace <mark>une seule fois</mark>. Ils ne seront plus affichés : recopiez-les sur papier ou dans un gestionnaire de mots de passe.</p>
          <ol class="codes secret"><li v-for="c in codes" :key="c"><code>{{ c }}</code></li></ol>
          <BoutonCopier :texte="codes.join('\n')" nom="Copier les 8 codes" />
          <label class="accord"><input v-model="gardes" type="checkbox" required><span>Je les ai gardés ailleurs que sur ce téléphone</span></label>
        </template>
        <template v-else>
          <p>Votre mot de passe suffira de nouveau pour entrer.</p>
          <ChampMotDePasse v-model="motDePasse" nom="Votre mot de passe" />
          <label class="champ">Code du téléphone, ou code de secours<input v-model="code" class="num" type="text" autocomplete="one-time-code" required minlength="6" maxlength="20"></label>
        </template>
        <AvisErreur v-model="souci" />
        <div class="rang fin">
          <button v-if="pas !== 'secours'" class="btn" type="button" :disabled="occupe" @click="fenetre?.fermer()">Annuler</button>
          <button class="btn" :class="pas === 'arret' ? 'danger' : 'principal'" type="submit" :disabled="occupe"><Smartphone v-if="pas === 'scan'" :size="19" aria-hidden="true" />{{ occupe ? 'Un instant…' : { mot: 'Continuer', scan: 'Vérifier et activer', secours: 'J\'ai terminé', arret: 'Arrêter' }[pas] }}</button>
        </div>
      </form>
    </FenetreModale></Teleport>
  </div>
</template>

<style scoped>
form { display: grid; gap: 18px; }
form p { display: block; text-align: left; }
.qr { width: min(240px, 70vw); justify-self: center; border-radius: 12px; background: #fff; fill: #14173a; }
.secret { display: grid; justify-items: start; gap: 4px; padding: 12px 16px; border-radius: 12px; background: var(--brume); overflow-wrap: anywhere; }
form p.secret { display: grid; }
code { font-family: var(--mono); font-size: 17px; }
.codes { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 20px; }
.fin { justify-content: flex-end; }
@media (max-width: 600px) { .reglage { grid-template-columns: 24px minmax(0, 1fr); } .reglage > .btn { grid-column: 2; justify-self: start; } }
</style>
