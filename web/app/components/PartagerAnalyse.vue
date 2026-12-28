<script setup lang="ts">
/* Un lien de lecture, à durée limitée. Le lien complet n'est montré qu'une fois : le serveur n'en garde que l'empreinte. */
import { Link2 } from '@lucide/vue'

const { id, expire, colonnes } = defineProps<{ id: string, expire: string | null, colonnes: string[] }>()
const { appeler } = useApi()
const fenetre = useTemplateRef('fenetre')
const actif = ref<Partage | null>(), url = ref(''), jours = ref(3), mots = ref(false), occupe = ref(false), souci = ref('')
const DUREES = [[1, '1 jour'], [3, '3 jours'], [7, '7 jours']] as const

async function faire(action: () => Promise<void>) {
  if (occupe.value) return
  occupe.value = true
  souci.value = ''
  try {
    await action()
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
function ouvrir() {
  url.value = ''
  actif.value = undefined
  fenetre.value?.ouvrir()
  void faire(async () => { actif.value = await appeler<Partage | null>(`jobs/${id}/share`) || null })
}
const creer = () => faire(async () => {
  const r = await appeler<Partage & { url: string }>(`jobs/${id}/share`, { method: 'POST', body: { days: jours.value, comments: mots.value } })
  url.value = r.url
  actif.value = r
})
const couper = () => faire(async () => {
  await appeler(`jobs/${id}/share`, { method: 'DELETE' })
  actif.value = null
  url.value = ''
})
</script>

<template>
  <div>
    <button class="btn" type="button" @click="ouvrir"><Link2 :size="20" :stroke-width="1.75" aria-hidden="true" />Partager</button>
    <!-- Hors de l'aplat sombre : la fenêtre garde les couleurs de la page. -->
    <Teleport to="body">
    <FenetreModale ref="fenetre" titre="Partager ce résultat" :verrou="occupe">
      <p>Toute personne qui a le lien voit les décisions, le tableau de bord avec un échantillon de lignes, la qualité et le nom du fichier. Elle ne peut <mark>ni télécharger les données, ni voir vos autres analyses</mark>. Les colonnes personnelles repérées par Tamis n'y figurent pas.</p>
      <p v-if="colonnes.length" class="avis attente">Les valeurs de {{ colonnes.length > 1 ? 'ces colonnes' : 'cette colonne' }} seront lisibles : <strong>{{ colonnes.join(', ') }}</strong>. Si l'une contient des noms de personnes, ne partagez pas : refaites l'analyse en la marquant « personnelle ».</p>
      <template v-if="url">
        <p class="secret"><code>{{ url }}</code><BoutonCopier :texte="url" nom="Copier le lien" /></p>
        <p>Copiez-le maintenant : il ne sera plus affiché. Il fonctionne jusqu'au {{ dateHeure(actif!.expires_at) }}.</p>
      </template>
      <template v-else>
        <p v-if="actif" class="avis">Un lien est actif jusqu'au {{ dateHeure(actif.expires_at) }}{{ actif.comments ? ', commentaires ouverts' : '' }}. En créer un autre le remplace.</p>
        <fieldset>
          <legend>Durée du lien</legend>
          <label v-for="[n, nom] in DUREES" :key="n" :class="{ pris: jours === n }"><input v-model="jours" type="radio" name="jours" :value="n">{{ nom }}</label>
        </fieldset>
        <label class="mots"><input v-model="mots" type="checkbox"><span><strong>Autoriser les commentaires</strong><span class="muet petit">Qui a le lien peut laisser un mot, visible par les autres. Vous le lisez sous le résultat, vous répondez et vous pouvez l'effacer.</span></span></label>
        <p v-if="expire" class="petit muet">Au plus tard, il s'arrête avec l'analyse, le {{ dateLongue(expire) }}.</p>
      </template>
      <AvisErreur v-model="souci" />
      <div class="rang fin">
        <button v-if="actif" class="btn" type="button" :disabled="occupe" @click="couper">Couper le lien</button>
        <button class="btn" type="button" :disabled="occupe" @click="fenetre?.fermer()">Fermer</button>
        <button v-if="!url" class="btn principal" type="button" :disabled="occupe || actif === undefined" @click="creer">{{ occupe ? 'Un instant…' : 'Créer le lien' }}</button>
      </div>
    </FenetreModale>
    </Teleport>
  </div>
</template>

<style scoped>
.fin { justify-content: flex-end; }
fieldset { display: flex; flex-wrap: wrap; gap: 10px; margin: 0; padding: 0; border: 0; }
legend { margin-bottom: 10px; padding: 0; font-weight: 600; }
label { display: flex; align-items: center; gap: 10px; min-height: 48px; padding: 0 16px; border-radius: 12px; box-shadow: inset 0 0 0 1px var(--champ); cursor: pointer; }
.pris { background: var(--brume); box-shadow: inset 0 0 0 2px var(--action); }
input { width: 20px; height: 20px; margin: 0; accent-color: var(--action); }
.mots { align-items: flex-start; padding-block: 12px; }
.mots input { flex: none; width: 20px; height: 20px; margin-top: 3px; accent-color: var(--action); }
.mots > span { display: grid; gap: 2px; text-align: left; }
.secret { display: grid; justify-items: start; gap: 6px; padding: 16px 16px 8px; border-radius: 12px; background: var(--brume); }
.secret code { overflow-wrap: anywhere; font-family: var(--mono); }
</style>
