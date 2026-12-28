/** La langue de la page, et de quoi traduire un texte (t) ou un lien (l) écrit dans un script. */
export function useLangue() {
  const { $t: t, $l: l, $en: en } = useNuxtApp()
  return { t, l, en }
}
