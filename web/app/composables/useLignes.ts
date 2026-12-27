/* Un clic sur un chiffre ouvre les lignes qui l'expliquent. « null » : ce résultat ne les montre pas (partagé, ou trop ancien). */
import type { InjectionKey } from 'vue'

const CLE: InjectionKey<((d: DemandeLignes) => void) | null> = Symbol('lignes')
export const fournirLignes = (ouvrir: ((d: DemandeLignes) => void) | null) => provide(CLE, ouvrir)
export const useLignes = () => inject(CLE, null)
