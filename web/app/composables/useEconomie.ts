/** Le mode économie, et de quoi le changer. La page se recharge : c'est la façon sûre de libérer un dessin déjà chargé. */
export function useEconomie() {
  const actif = ref(false)
  onMounted(() => actif.value = economie())
  return {
    actif,
    basculer() {
      choisirEconomie(!actif.value)
      location.reload()
    },
  }
}
