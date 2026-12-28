<script setup lang="ts">
/* Les mots laissés sous un résultat partagé. Qui a le lien écrit avec un nom de son choix ; qui partage répond et peut effacer. */
import { MessageCircle, Send, Trash2 } from '@lucide/vue'

export interface Commentaire { id: string, author: string | null, body: string, created_at: string }
const { jeton = '', analyse = '' } = defineProps<{ jeton?: string, analyse?: string }>()
const liste = defineModel<Commentaire[]>({ required: true })
const { appeler, patienter } = useApi()
const nom = ref(''), texte = ref(''), piege = ref(''), occupe = ref(false), souci = ref(''), dit = ref(''), id = useId()
async function agir(action: () => Promise<Commentaire[]>, fait: string) {
  if (occupe.value) return
  occupe.value = true
  souci.value = dit.value = ''
  try {
    liste.value = await patienter(action, () => {})
    dit.value = fait
    return true
  }
  catch (e) {
    souci.value = e instanceof ErreurApi && e.status === 422 ? 'Écrivez votre nom et un message de moins de 1 000 caractères.' : texteErreur(e)
  }
  finally {
    occupe.value = false
  }
}
async function envoyer() {
  const body = texte.value.trim()
  const fait = await agir(() => analyse
    ? appeler<Commentaire[]>(`jobs/${analyse}/comments`, { method: 'POST', body: { body } })
    : appeler<Commentaire[]>('shared/comments', { method: 'POST', body: { token: jeton, name: nom.value.trim(), body, website: piege.value } }), analyse ? 'Votre réponse est publiée.' : 'Merci, votre commentaire est publié.')
  if (fait) texte.value = ''
}
const effacer = (c: Commentaire) => agir(() => appeler<Commentaire[]>(`jobs/${analyse}/comments/${c.id}`, { method: 'DELETE' }), 'Commentaire effacé.')
</script>

<template>
  <section id="commentaires" class="commentaires" :aria-labelledby="id">
    <h2 :id="id"><MessageCircle :size="28" :stroke-width="1.75" aria-hidden="true" />{{ liste.length ? compter(liste.length, 'commentaire') : 'Commentaires' }}</h2>
    <p v-if="!liste.length" class="muet">{{ analyse ? 'Personne n\'a encore écrit.' : 'Une remarque, une question sur ces chiffres ? Écrivez le premier commentaire.' }}</p>
    <TransitionGroup v-else name="mot" tag="ol">
      <li v-for="c in liste" :key="c.id" :class="{ moi: !c.author }">
        <p class="qui"><strong>{{ c.author ?? (analyse ? 'Vous' : 'La personne qui partage') }}</strong><span class="muet petit">{{ dateHeure(c.created_at) }}</span></p>
        <p class="corps">{{ c.body }}</p>
        <button v-if="analyse" class="effacer" type="button" :disabled="occupe" :aria-label="`Effacer le commentaire de ${c.author ?? 'vous'}, ${dateHeure(c.created_at)}`" @click="effacer(c)"><Trash2 :size="18" :stroke-width="1.75" aria-hidden="true" /></button>
      </li>
    </TransitionGroup>
    <form @submit.prevent="envoyer">
      <label v-if="!analyse" class="champ">Votre nom<input v-model="nom" type="text" name="name" autocomplete="given-name" required maxlength="60"></label>
      <label class="champ">{{ analyse ? 'Votre réponse' : 'Votre commentaire' }}<textarea v-model="texte" name="body" rows="3" required maxlength="1000" /></label>
      <label class="piege" aria-hidden="true">Site web<input v-model="piege" type="text" name="website" tabindex="-1" autocomplete="off"></label>
      <p class="petit muet">Visible par toutes les personnes qui ont le lien. Il disparaît avec l'analyse, au bout de 7 jours.</p>
      <AvisErreur v-model="souci" />
      <div class="rang"><button class="btn principal envoi" type="submit" :disabled="occupe || !texte.trim()"><Send :size="19" :stroke-width="1.75" aria-hidden="true" />{{ occupe ? 'Envoi…' : analyse ? 'Répondre' : 'Publier' }}</button><p role="status">{{ dit }}</p></div>
    </form>
  </section>
</template>

<style scoped>
.commentaires { display: grid; gap: 20px; padding: clamp(20px, 2.6vw, 36px); border-radius: 18px; background: var(--brume); }
h2 { display: flex; align-items: center; gap: 12px; font-size: clamp(22px, 2vw, 30px); }
h2 svg { flex: none; color: var(--action); }
p { text-align: left; }
ol { display: grid; gap: 10px; max-width: 78ch; }
li { position: relative; display: grid; gap: 4px; padding: 14px 58px 14px 18px; border-radius: 4px 16px 16px; background: var(--surface); }
.moi { border-radius: 16px 4px 16px 16px; box-shadow: inset 0 0 0 1.5px var(--action); }
.qui { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 12px; }
.corps { white-space: pre-line; overflow-wrap: anywhere; hyphens: manual; }
.effacer { position: absolute; top: 6px; right: 6px; display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 10px; background: none; color: var(--gris); cursor: pointer; }
.effacer:hover { background: var(--err-f); color: var(--err); }
form { display: grid; gap: 14px; max-width: 78ch; }
.mot-enter-active { transition: opacity .3s, transform .4s var(--sortie); }
.mot-enter-from { opacity: 0; transform: translateY(12px); }
</style>
