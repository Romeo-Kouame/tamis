/* Dire en une phrase de quels fichiers vient un résultat, et ce que la réunion a laissé de côté. */
import { compter, nombre } from './nombres.ts'
import type { Assemblage } from './types.ts'

export function direAssemblage(a: Assemblage | null | undefined): string {
  if (!a) return ''
  if (a.mode === 'stack') return `${compter(a.files.length, 'tableau', 'tableaux')} mis bout à bout.`
  const lien = `« ${a.files[0]} » complété par « ${a.files[1]} »`
  if (a.rows === undefined || a.matched === undefined) return `${lien}.`
  const manque = a.rows - a.matched
  return manque ? `${lien} : ${compter(manque, 'ligne')} sur ${nombre(a.rows)} sans correspondance.` : `${lien} : chaque ligne a trouvé sa correspondance.`
}
