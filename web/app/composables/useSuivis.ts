/* Les décisions suivies de la personne connectée. Vidées avant chaque lecture : la liste d'un autre compte ne reste jamais à l'écran. */
export function useSuivis() {
  const { appeler } = useApi()
  const suivis = useState<Suivi[] | null>('suivis', () => null)
  async function charger() {
    suivis.value = null
    suivis.value = propre<Suivi[]>(await appeler('followups'))
  }
  return { suivis, charger }
}
