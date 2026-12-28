<script setup lang="ts">
/* Sans fichier sous la main : coller un tableau, lire une feuille Google ou une base, ou partir d'un exemple. Chacun rend un fichier. */
import { ClipboardPaste, Database, Download, Link2, Table2 } from '@lucide/vue'

const emit = defineEmits<{ fichier: [fichier: File, question?: string] }>()
const { direct } = useApi()
const coller = useTemplateRef('coller'), lien = useTemplateRef('lien'), exemples = useTemplateRef('exemples'), base = useTemplateRef('base')
const ouverte = ref('')
const colle = ref(''), adresse = ref(''), souci = ref(''), occupe = ref(''), dort = ref(false)
function donner(f: File, question?: string) {
  for (const b of [coller, lien, exemples, base]) b.value?.fermer()
  colle.value = adresse.value = ''
  emit('fichier', f, question)
}
function ouvrir(nom: string, b: { ouvrir: () => void } | null) {
  ouverte.value = nom
  souci.value = ''
  b?.ouvrir()
}
function utiliser() {
  const f = fichierColle(colle.value)
  if (f) donner(f)
  else souci.value = 'Ce texte n\'est pas un tableau. Dans votre tableur, sélectionnez les cellules avec leurs titres, copiez-les, puis collez-les ici.'
}
async function lire() {
  if (occupe.value) return
  if (!estFeuille(adresse.value)) return souci.value = 'Collez le lien de partage d\'une feuille Google Sheets. Il commence par https://docs.google.com/spreadsheets/.'
  occupe.value = 'lien'
  souci.value = ''
  try {
    donner(await enFichier(await direct('sheets', { url: adresse.value.trim() }, oui => dort.value = oui), 'google-sheets.csv'))
  }
  catch (e) {
    souci.value = texteErreur(e)
  }
  finally {
    occupe.value = ''
  }
}
async function essayer(id: string) {
  if (occupe.value) return
  occupe.value = id
  souci.value = ''
  try {
    donner(await lireExemple(id), MODELES.find(m => m.id === id)!.question)
  }
  catch {
    if (ouverte.value !== 'exemples') ouvrir('exemples', exemples.value)
    souci.value = 'Cet exemple ne s\'est pas chargé. Vérifiez votre connexion, puis réessayez.'
  }
  finally {
    occupe.value = ''
  }
}
defineExpose({ essayer })
</script>

<template>
  <div class="autres">
    <p class="cache">Sans fichier sous la main</p>
    <button class="btn" type="button" @click="ouvrir('coller', coller)"><ClipboardPaste :size="20" :stroke-width="1.75" aria-hidden="true" />Coller un tableau</button>
    <button class="btn" type="button" @click="ouvrir('lien', lien)"><Link2 :size="20" :stroke-width="1.75" aria-hidden="true" />Lien Google Sheets</button>
    <button class="btn" type="button" @click="ouvrir('exemples', exemples)"><Table2 :size="20" :stroke-width="1.75" aria-hidden="true" />Modèles et exemples</button>
    <button class="btn" type="button" @click="ouvrir('base', base)"><Database :size="20" :stroke-width="1.75" aria-hidden="true" />Base PostgreSQL</button>

    <FenetreModale ref="coller" titre="Coller un tableau" @fermee="ouverte = ''">
      <form class="boite" @submit.prevent="utiliser">
        <label class="champ">Vos cellules, avec les titres<textarea v-model="colle" rows="7" spellcheck="false" placeholder="Dans Excel ou Google Sheets : sélectionnez, copiez, puis collez ici." /></label>
        <AvisErreur v-if="ouverte === 'coller'" v-model="souci" />
        <div class="rang"><button class="btn principal" type="submit" :disabled="!colle.trim()">Utiliser ce tableau</button><button class="btn" type="button" @click="coller?.fermer()">Annuler</button></div>
      </form>
    </FenetreModale>

    <FenetreModale ref="lien" titre="Lire une feuille Google Sheets" @fermee="ouverte = ''">
      <form class="boite" @submit.prevent="lire">
        <label class="champ">Lien de partage<input v-model="adresse" type="url" inputmode="url" autocomplete="off" maxlength="2000" placeholder="https://docs.google.com/spreadsheets/d/…" aria-describedby="aide-lien"><span id="aide-lien" class="aide">La feuille doit être ouverte à « Tous les utilisateurs disposant du lien ». <b>Tamis</b> en prend une copie : elle ne changera pas dans votre compte Google.</span></label>
        <AvisErreur v-if="ouverte === 'lien'" v-model="souci" />
        <div class="rang"><button class="btn principal" type="submit" :disabled="!!occupe || !adresse.trim()">{{ dort ? 'Démarrage du serveur…' : occupe ? 'Lecture…' : 'Lire la feuille' }}</button><button class="btn" type="button" @click="lien?.fermer()">Annuler</button></div>
      </form>
    </FenetreModale>

    <FenetreModale ref="base" titre="Lire une base PostgreSQL" @fermee="ouverte = ''">
      <SourcePostgres v-if="ouverte === 'base'" @fichier="donner" @annuler="base?.fermer()" />
    </FenetreModale>

    <FenetreModale ref="exemples" titre="Modèles et exemples" @fermee="ouverte = ''">
      <p>Un exemple contient des lignes fictives, prêtes à analyser. Un modèle est vide : remplissez-le dans Excel, puis déposez-le ici.</p>
      <ul>
        <li v-for="m in MODELES" :key="m.id">
          <div><h3>{{ m.nom }}</h3><p class="muet">{{ m.contient }}</p></div>
          <div class="rang">
            <button class="btn principal" type="button" :disabled="!!occupe" @click="essayer(m.id)">{{ occupe === m.id ? 'Chargement…' : 'Essayer l\'exemple' }}<span class="cache"> : {{ m.nom }}</span></button>
            <a class="lien" :href="adresseModele(m.id)" download><Download :size="18" :stroke-width="2" aria-hidden="true" />Modèle vide<span class="cache"> : {{ m.nom }}, Excel</span></a>
          </div>
        </li>
      </ul>
      <AvisErreur v-if="ouverte === 'exemples'" v-model="souci" />
      <button class="btn" type="button" @click="exemples?.fermer()">Fermer</button>
    </FenetreModale>
  </div>
</template>

<style scoped>
.autres { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 10px; margin-top: 12px; }
.autres > .btn { gap: 9px; padding-inline: 10px; font-size: 16px; white-space: nowrap; }
.autres :deep(svg) { flex: none; }
.boite { display: grid; gap: 18px; }
.boite textarea { font: 15px/1.5 var(--mono); white-space: pre; overflow: auto; }
ul { display: grid; margin: 0; padding: 0; list-style: none; }
li { display: grid; gap: 12px; padding-block: 18px; border-top: 1px solid var(--trait); text-align: left; }
li p { text-align: left; }
h3 { font-size: 20px; }
@media (max-width: 480px) { .autres { grid-template-columns: minmax(0, 1fr); } .autres > .btn { justify-content: flex-start; padding-inline: 18px; } }
</style>
