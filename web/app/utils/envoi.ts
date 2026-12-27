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

/** Plusieurs fichiers se réunissent en un seul tableau. */
export const MAX_FICHIERS = 12
/** Ajoute des fichiers à ceux déjà choisis. Au premier refus, rien ne change. */
export function ajouterFichiers<T extends { name: string, size: number, lastModified?: number }>(deja: T[], nouveaux: T[]): { fichiers: T[], refus: string } {
  const memes = (a: T, b: T) => a.name === b.name && a.size === b.size && a.lastModified === b.lastModified
  const fichiers = [...deja]
  for (const f of nouveaux) {
    const refus = refusFichier(f)
    if (refus) return { fichiers: deja, refus: nouveaux.length + deja.length > 1 ? `« ${f.name} » : ${refus}` : refus }
    if (!fichiers.some(x => memes(x, f))) fichiers.push(f)
  }
  if (fichiers.length > MAX_FICHIERS) return { fichiers: deja, refus: `${MAX_FICHIERS} fichiers au maximum par analyse.` }
  if (fichiers.reduce((s, f) => s + f.size, 0) > MAX_OCTETS) return { fichiers: deja, refus: 'Ces fichiers sont trop lourds ensemble : 10 Mo au maximum en tout.' }
  return { fichiers, refus: '' }
}

/** Des fichiers lâchés sur la page des analyses attendent ici l'ouverture du formulaire. Navigateur seulement. */
export const depose: { fichiers?: File[] } = {}

/** Un tableau copié depuis un tableur : ses cellules sont séparées par des tabulations. Rien si le texte n'en est pas un. */
export function fichierColle(texte: string): File | undefined {
  const lignes = texte.trim().split(/\r?\n/)
  const separe = [/\t/, /;/, /,/].some(s => lignes.length > 1 && lignes.filter(l => s.test(l)).length > lignes.length / 2)
  return separe ? new File([texte.trim() + '\n'], 'tableau-colle.csv', { type: 'text/csv' }) : undefined
}

/** Un tableau lu ailleurs par le serveur devient un fichier, sous le nom qu'il lui a donné. */
export const enFichier = async (r: Response, nom: string) => new File([await r.blob()], /filename="([^"]+)"/.exec(r.headers.get('content-disposition') ?? '')?.[1] ?? nom, { type: 'text/csv' })

/** Le lien d'une feuille Google Sheets, sous ses formes de partage. Le serveur le vérifie de nouveau. */
export const estFeuille = (lien: string) => /^https:\/\/docs\.google\.com\/spreadsheets\/(u\/\d+\/)?d\/(e\/)?[\w-]{20,}/.test(lien.trim())
