/* La déconnexion, la même dans l'en-tête et dans la barre du propriétaire. */
export function useSortie() {
  const compte = useCompte(), { appeler } = useApi()
  const sortie = ref(false), souci = ref('')
  async function quitter() {
    if (sortie.value) return
    sortie.value = true
    souci.value = ''
    try {
      await appeler('session', { method: 'DELETE' })
      compte.value = null
      await navigateTo('/')
    }
    catch (e) {
      if (compte.value) souci.value = texteErreur(e)
    }
    finally {
      sortie.value = false
    }
  }
  return { sortie, souci, quitter }
}
