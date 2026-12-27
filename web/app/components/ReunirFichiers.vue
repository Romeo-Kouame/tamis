<script setup lang="ts">
/* Plusieurs tableaux, un seul résultat. Le serveur a essayé chaque façon sur les vraies lignes : on montre ce que chacune donne. */
import { Link2, Rows3 } from '@lucide/vue'

const { plan, occupe } = defineProps<{ plan: Plan, occupe: boolean }>()
const emit = defineEmits<{ choisir: [{ mode: 'stack' | 'join', option?: string }] }>()
const conseil = plan.recommended === 'join' ? plan.join[0]!.id : plan.recommended === 'stack' ? 'stack' : ''
const choix = ref(conseil)
const nommer = (i: number) => plan.files[i]!.name
const communes = computed(() => (plan.stack?.columns ?? []).filter(c => c.files.length === plan.files.length).length)
const partielles = computed(() => (plan.stack?.columns ?? []).filter(c => c.files.length < plan.files.length).map(c => c.name))
const enumerer = (t: string[], max = 4) => t.slice(0, max).map(n => `« ${n} »`).join(', ') + (t.length > max ? ` et ${t.length - max} de plus` : '')
const direCroisement = (c: Croisement) => [
  `${compter(c.matched, 'ligne')} sur ${nombre(c.rows)} ${c.matched > 1 ? 'trouvent' : 'trouve'} leur correspondance${c.examples.length ? `, comme ${enumerer(c.examples, 2)}` : ''}.`,
  c.matched < c.rows ? 'Les autres restent, avec des cases vides.' : '',
  c.unused ? `${compter(c.unused, 'ligne')} de ${nommer(c.other)} ne ${c.unused > 1 ? 'servent' : 'sert'} à personne.` : '',
].filter(Boolean).join(' ')
</script>

<template>
  <form @submit.prevent="emit('choisir', choix === 'stack' ? { mode: 'stack' } : { mode: 'join', option: choix })">
    <ul class="recus" aria-label="Tableaux reçus">
      <li v-for="(f, i) in plan.files" :key="i"><strong>{{ f.name }}</strong><span class="muet petit num">{{ compter(f.rows, 'ligne') }}, {{ compter(f.columns.length, 'colonne') }}{{ f.sheet && f.sheet !== f.name ? `, feuille ${f.sheet}` : '' }}</span></li>
    </ul>
    <fieldset>
      <legend class="cache">Comment les réunir</legend>
      <label v-if="plan.stack" :class="{ pris: choix === 'stack' }">
        <input v-model="choix" type="radio" name="reunir" value="stack"><Rows3 :size="26" :stroke-width="1.75" aria-hidden="true" />
        <span>
          <strong>Mettre les lignes bout à bout<em v-if="plan.recommended === 'stack'">Conseillé</em></strong>
          <span>Pour des fichiers du même modèle, un par mois par exemple. Vous obtenez {{ compter(plan.stack.rows, 'ligne') }}, avec une colonne «&nbsp;Fichier&nbsp;» qui dit d'où vient chacune.</span>
          <span class="muet petit">{{ compter(communes, 'colonne commune', 'colonnes communes') }}.{{ partielles.length ? ` Pas dans tous les fichiers : ${lier(enumerer(partielles))}. Les cases absentes resteront vides.` : '' }}</span>
        </span>
      </label>
      <label v-for="(c, i) in plan.join" :key="c.id" :class="{ pris: choix === c.id }">
        <input v-model="choix" type="radio" name="reunir" :value="c.id"><Link2 :size="26" :stroke-width="1.75" aria-hidden="true" />
        <span>
          <strong>Compléter {{ nommer(c.main) }} avec {{ nommer(c.other) }}<em v-if="plan.recommended === 'join' && !i">Conseillé</em></strong>
          <span>{{ lier(c.same_name ? `Relier par la colonne « ${c.main_column} », et ajouter ${enumerer(c.added)}.` : `Relier « ${c.main_column} » à « ${c.other_column} », et ajouter ${enumerer(c.added)}.`) }}</span>
          <span class="muet petit">{{ lier(direCroisement(c)) }}</span>
        </span>
      </label>
    </fieldset>
    <p v-if="plan.files.length > 2 && plan.join.length" class="muet">Un croisement réunit deux tableaux à la fois : les autres seraient laissés de côté.</p>
    <button class="btn principal" type="submit" :disabled="!choix || occupe">{{ occupe ? 'Envoi…' : 'Réunir et continuer' }}</button>
  </form>
</template>

<style scoped>
form { display: grid; justify-items: start; gap: 28px; }
.recus { display: flex; flex-wrap: wrap; gap: 8px 28px; margin: 0; padding: 0; list-style: none; }
.recus li { display: grid; text-align: left; overflow-wrap: anywhere; }
fieldset { display: grid; gap: 12px; width: min(860px, 100%); margin: 0; padding: 0; border: 0; }
label { display: grid; grid-template-columns: 20px 26px minmax(0, 1fr); gap: 16px; padding: 18px 20px; border-radius: 14px; box-shadow: inset 0 0 0 1px var(--champ); cursor: pointer; transition: box-shadow .2s, background .2s; }
label > span { display: grid; gap: 4px; overflow-wrap: anywhere; }
label strong { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; font-size: 19px; line-height: 1.3; }
em { padding: 2px 10px; border-radius: 99px; background: var(--ok-f); color: var(--ok); font-size: 14px; font-style: normal; }
label svg { color: var(--action); }
.pris { background: var(--brume); box-shadow: inset 0 0 0 2px var(--action); }
input { width: 20px; height: 20px; margin: 3px 0 0; accent-color: var(--action); }
@media (max-width: 480px) { label { grid-template-columns: 20px minmax(0, 1fr); padding: 16px; } label svg { display: none; } }
</style>
