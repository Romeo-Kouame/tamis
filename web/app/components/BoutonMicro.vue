<script setup lang="ts">
/* Dicter au lieu d'écrire. Le navigateur transforme la voix en texte ; Tamis ne reçoit que ce texte, une fois envoyé.
   Sans cette fonction dans le navigateur, le bouton n'existe pas. */
import { Mic, Square } from '@lucide/vue'

interface Ecoute { lang: string, interimResults: boolean, onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void, onerror: (e: { error: string }) => void, onend: () => void, start: () => void, stop: () => void, abort: () => void }
const texte = defineModel<string>({ required: true })
const { max = 300 } = defineProps<{ max?: number, disabled?: boolean }>()
const emit = defineEmits<{ fini: [] }>()
const SOUCIS: Record<string, string> = {
  'not-allowed': 'Le micro est refusé. Autorisez-le dans les réglages du navigateur, ou écrivez votre question.',
  'service-not-allowed': 'Ce navigateur ne permet pas la dictée. Écrivez votre question.',
  'no-speech': 'Rien n\'a été entendu. Réessayez, ou écrivez votre question.',
  'audio-capture': 'Aucun micro trouvé. Écrivez votre question.',
  'network': 'La dictée a besoin d\'Internet. Réessayez, ou écrivez votre question.',
}
const possible = ref(false), actif = ref(false), souci = ref('')
const moteur = () => {
  const f = window as unknown as Record<string, (new () => Ecoute) | undefined>
  return f.SpeechRecognition ?? f.webkitSpeechRecognition
}
onMounted(() => possible.value = !!moteur())
let ecoute: Ecoute | undefined
/** Arrête sans rien écrire de plus : la question vient de partir, ou le panneau se ferme. */
function couper() {
  const e = ecoute
  ecoute = undefined
  actif.value = false
  e?.abort()
}
function dicter() {
  if (actif.value) return ecoute?.stop()
  souci.value = ''
  const e = new (moteur()!)(), avant = texte.value.trim()
  e.lang = 'fr-FR'
  e.interimResults = true
  e.onresult = ({ results }) => {
    if (e !== ecoute) return
    const dit = Array.from(results, r => r[0]!.transcript).join(' ').replace(/\s+/g, ' ').trim()
    texte.value = (avant ? `${avant} ${dit}` : dit.charAt(0).toUpperCase() + dit.slice(1)).slice(0, max)
  }
  e.onerror = ({ error }) => {
    if (e === ecoute && error !== 'aborted') souci.value = SOUCIS[error] ?? 'La dictée s\'est arrêtée. Réessayez, ou écrivez votre question.'
  }
  e.onend = () => {
    if (e !== ecoute) return
    ecoute = undefined
    actif.value = false
    emit('fini')
  }
  ecoute = e
  actif.value = true
  try {
    e.start()
  }
  catch {
    couper()
    souci.value = 'La dictée n\'a pas démarré. Écrivez votre question.'
  }
}
onBeforeUnmount(couper)
defineExpose({ couper })
</script>

<template>
  <template v-if="possible">
    <button class="micro" :class="{ actif }" type="button" :disabled="disabled" :aria-pressed="actif" :aria-label="actif ? 'Arrêter la dictée' : 'Dicter la question'" :title="actif ? 'Arrêter la dictée' : 'Dicter la question'" @click="dicter"><component :is="actif ? Square : Mic" :size="21" :stroke-width="actif ? 2.5 : 1.9" aria-hidden="true" /></button>
    <p class="dictee petit" role="status"><template v-if="actif">Parlez, le texte s'écrit. Votre navigateur peut envoyer votre voix à son éditeur pour la transcrire. Tamis n'en reçoit que le texte.</template><template v-else>{{ souci }}</template></p>
  </template>
</template>

<style scoped>
.micro { display: grid; place-items: center; flex: none; width: 48px; min-height: 48px; padding: 0; border: 1px solid var(--champ); border-radius: 10px; background: none; color: var(--action); cursor: pointer; transition: background .15s; }
.micro:hover:enabled { background: var(--brume); }
.micro:disabled { color: var(--gris); cursor: default; }
/* L'anneau ne bat que pendant l'écoute : on sait que le micro est ouvert. */
.actif, .actif:hover:enabled { border-color: transparent; background: var(--citron); color: var(--sur-citron); animation: ecoute 1.4s infinite; }
@keyframes ecoute { from { box-shadow: 0 0 0 0 var(--action); } to { box-shadow: 0 0 0 9px transparent; } }
.dictee { order: 9; flex: 1 0 100%; color: var(--gris); text-align: left; }
.dictee:empty { display: none; }
@media (prefers-reduced-motion: reduce) { .actif, .actif:hover:enabled { animation: none; box-shadow: 0 0 0 3px var(--action); } }
</style>
