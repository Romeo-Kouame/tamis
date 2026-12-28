/** Les petits formulaires du site : un seul envoi à la fois, le réveil du serveur, et un message prêt en cas d'échec. */
export function useEnvoi(chemin: string, invalide: string) {
  const { appeler, patienter } = useApi(), { t, en } = useLangue()
  const occupe = ref(false), dort = ref(false), souci = ref('')
  /** Vrai si le serveur a tout reçu. */
  async function envoyer(body: object): Promise<boolean> {
    if (occupe.value) return false
    occupe.value = true
    souci.value = ''
    try {
      await patienter(() => appeler(chemin, { method: 'POST', body }), oui => dort.value = oui)
      return true
    }
    catch (e) {
      souci.value = e instanceof ErreurApi && e.status === 422 ? t(invalide) : en.value ? t('L\'envoi n\'a pas abouti. Réessayez dans un instant.') : texteErreur(e)
      return false
    }
    finally {
      occupe.value = false
    }
  }
  return { occupe, dort, souci, envoyer }
}
