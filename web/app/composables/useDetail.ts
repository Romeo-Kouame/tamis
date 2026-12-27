/* Deux niveaux de lecture : l'essentiel, ou tout. Le choix reste dans ce navigateur. */
const CLE = 'tamis-lecture'

export function useDetail() {
  const niveau = useState<'simple' | 'detaille'>('lecture', () => 'simple')
  onMounted(() => {
    try {
      if (localStorage.getItem(CLE) === 'detaille') niveau.value = 'detaille'
    }
    catch { /* Stockage fermé : le choix vaut pour cette visite. */ }
  })
  const choix = computed({
    get: () => niveau.value,
    set(v) {
      niveau.value = v
      try {
        localStorage.setItem(CLE, v)
      }
      catch { /* Même chose. */ }
    },
  })
  return { niveau: choix, detaille: computed(() => niveau.value === 'detaille') }
}
