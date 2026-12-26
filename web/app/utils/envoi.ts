/* Règles d'envoi, identiques à celles du serveur, qui les vérifie de nouveau. */
export const MAX_OCTETS = 10 * 1024 * 1024

export const ACCEPTES = '.csv,.tsv,.txt,.xlsx,.ods,.json'

/** Message de refus, ou vide si le fichier peut partir. */
export function refusFichier(f: { name: string, size: number }): string {
  if (/\.xls$/i.test(f.name)) return 'Ancien format Excel. Enregistrez le classeur au format .xlsx, puis réessayez.'
  if (!/\.(csv|tsv|txt|xlsx|ods|json)$/i.test(f.name)) return 'Format non accepté. Choisissez un fichier Excel (.xlsx), CSV, TSV, ODS ou JSON.'
  if (!f.size) return 'Ce fichier est vide.'
  if (f.size > MAX_OCTETS) return 'Fichier trop lourd : 10 Mo au maximum.'
  return ''
}

/** Un fichier lâché sur la page des analyses attend ici l'ouverture du formulaire. Navigateur seulement. */
export const depose: { fichier?: File } = {}

/** Un tableau copié depuis un tableur : ses cellules sont séparées par des tabulations. Rien si le texte n'en est pas un. */
export function fichierColle(texte: string): File | undefined {
  const lignes = texte.trim().split(/\r?\n/)
  const separe = [/\t/, /;/, /,/].some(s => lignes.length > 1 && lignes.filter(l => s.test(l)).length > lignes.length / 2)
  return separe ? new File([texte.trim() + '\n'], 'tableau-colle.csv', { type: 'text/csv' }) : undefined
}

/** Le lien d'une feuille Google Sheets, sous ses formes de partage. Le serveur le vérifie de nouveau. */
export const estFeuille = (lien: string) => /^https:\/\/docs\.google\.com\/spreadsheets\/(u\/\d+\/)?d\/(e\/)?[\w-]{20,}/.test(lien.trim())
