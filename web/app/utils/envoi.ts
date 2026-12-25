/* Règles d'envoi, identiques à celles du serveur, qui les vérifie de nouveau. */
export const MAX_OCTETS = 10 * 1024 * 1024

/** Message de refus, ou vide si le fichier peut partir. */
export function refusFichier(f: { name: string, size: number }): string {
  if (/\.xls$/i.test(f.name)) return 'Ancien format Excel. Enregistrez le classeur au format .xlsx, puis réessayez.'
  if (!/\.(csv|xlsx)$/i.test(f.name)) return 'Format non accepté. Choisissez un fichier CSV ou .xlsx.'
  if (!f.size) return 'Ce fichier est vide.'
  if (f.size > MAX_OCTETS) return 'Fichier trop lourd : 10 Mo au maximum.'
  return ''
}

/** Un fichier lâché sur la page des analyses attend ici l'ouverture du formulaire. Navigateur seulement. */
export const depose: { fichier?: File } = {}
