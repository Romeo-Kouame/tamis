/* L'espace du propriétaire : sa barre latérale, et ce qui attend une réponse de sa part. */
type Attente = VueEnsemble['todo']
export const useAttente = () => useState<Attente | null>('attente', () => null)

export function useEspace() {
  const compte = useCompte(), route = useRoute()
  return computed(() => compte.value?.kind === 'owner' && route.meta.layout === 'prive')
}

const CLE = 'tamis-menu'
/** Réduite à ses icônes : par choix, sur un écran étroit, ou devant une analyse, qui a besoin de toute la largeur. */
export function useBarre() {
  const route = useRoute(), choix = useState('barre-reduite', () => false), etroit = useState('barre-etroite', () => false)
  const forcee = computed(() => etroit.value || /^\/analyses\/[0-9a-f-]{36}/.test(route.path))
  const reduite = computed(() => forcee.value || choix.value)
  function basculer() {
    choix.value = !choix.value
    try {
      localStorage.setItem(CLE, choix.value ? 'reduit' : 'ouvert')
    }
    catch { /* stockage refusé : le choix dure le temps de la visite */ }
  }
  function lire() {
    try {
      choix.value = localStorage.getItem(CLE) === 'reduit'
    }
    catch { /* la barre s'ouvre en entier */ }
  }
  return { reduite, forcee, etroit, basculer, lire }
}
