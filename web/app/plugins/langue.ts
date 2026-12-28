import { cle, estAnglais, versAnglais } from '~/langue/perimetre'

/* Un mot de code n'a pas de traduction : « file », « 401 », « GET …/result ». */
const CODE = /^([a-z_]+|\d.*|(GET|POST) .*)$/

/* La langue vient de l'adresse. Le dictionnaire anglais ne se charge que sous /en ; en français, un texte traverse sans changer. */
export default defineNuxtPlugin(() => {
  const en = ref(false)
  let mots: Record<string, string> = {}
  /** « {n} » dans un texte est remplacé par la valeur de ce nom. */
  function t(texte: string, valeurs: Record<string, string | number> = {}) {
    let rendu = texte
    if (en.value) {
      const mot = mots[cle(texte)]
      // Le site anglais est écrit une fois pour toutes, à la construction : un oubli l'arrête au lieu de passer en ligne.
      if (mot === undefined && import.meta.prerender && !CODE.test(cle(texte))) throw new Error(`Texte sans traduction : ${cle(texte)}`)
      // L'anglais ne met pas d'espace devant une ponctuation, ni à l'intérieur des guillemets.
      if (mot !== undefined) rendu = (/^[,.:;?!”]/.test(mot) ? '' : /^\s*/.exec(texte)![0]) + mot + (mot.endsWith('“') ? '' : /\s*$/.exec(texte)![0])
    }
    return rendu.replace(/\{(\w+)\}/g, (tout, nom: string) => nom in valeurs ? String(valeurs[nom]) : tout)
  }
  const l = (lien: string) => en.value ? versAnglais(lien) : lien
  addRouteMiddleware('langue', async (to) => {
    const anglais = estAnglais(to.path)
    if (anglais) mots = (await import('~/langue/en')).default
    en.value = anglais
    parler(anglais ? 'en' : 'fr')
  }, { global: true })
  return { provide: { t, l, en } }
})
