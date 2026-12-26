/* Des questions faites avec les colonnes du fichier choisi. Tout se passe dans le navigateur : rien n'est envoyé.
   Un fichier qui se lit mal ne donne simplement aucune proposition ; le serveur, lui, le lira en entier. */

const DEBUT = 256 * 1024 // de quoi lire quelques centaines de lignes
export const RANGS = 300

export type Ligne = string[]
/** Ce qu'on a pu lire du fichier. « tout » : aucune ligne n'a été laissée de côté. */
export interface Debut { lignes: Ligne[], feuilles: number, tout: boolean }

export function lireCsv(texte: string): Ligne[] {
  const tete = texte.slice(0, texte.search(/[\r\n]/) + 1 || undefined)
  const separateur = [';', ',', '\t', '|'].map(s => [s, tete.split(s).length] as const).sort((a, b) => b[1] - a[1])[0]![0]
  const lignes: Ligne[] = []
  let ligne: Ligne = [], cellule = '', cite = false
  for (let i = 0; i < texte.length && lignes.length <= RANGS; i++) {
    const c = texte[i]!
    if (cite) {
      if (c !== '"') cellule += c
      else if (texte[i + 1] === '"') cellule += texte[++i]
      else cite = false
    }
    else if (c === '"' && !cellule) cite = true
    else if (c === separateur || c === '\n') {
      ligne.push(cellule.trim())
      cellule = ''
      if (c === '\n') {
        if (ligne.some(Boolean)) lignes.push(ligne)
        ligne = []
      }
    }
    else if (c !== '\r') cellule += c
  }
  // Une dernière ligne coupée au milieu du fichier est ignorée ; seule, elle compte.
  if (!lignes.length && (cellule || ligne.length)) lignes.push([...ligne, cellule.trim()])
  return lignes
}

const decoder = (octets: ArrayBuffer | Uint8Array<ArrayBuffer>) => {
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(octets, { stream: true })
  }
  catch {
    return new TextDecoder('windows-1252').decode(octets)
  }
}

/** Le début d'un fichier rangé dans un .xlsx, qui est une archive zip. */
async function sortir(f: Blob, position: number, taille: number, compresse: boolean): Promise<string> {
  const entete = new DataView(await f.slice(position, position + 30).arrayBuffer())
  const debut = position + 30 + entete.getUint16(26, true) + entete.getUint16(28, true)
  const brut = f.slice(debut, debut + taille).stream()
  const lecteur = (compresse ? brut.pipeThrough(new DecompressionStream('deflate-raw')) : brut).getReader()
  const texte = new TextDecoder()
  let sortie = ''
  // On s'arrête tôt : une archive piégée ne peut pas remplir la mémoire.
  while (sortie.length < 8 * DEBUT) {
    const { done, value } = await lecteur.read()
    if (done) break
    sortie += texte.decode(value, { stream: true })
  }
  void lecteur.cancel().catch(() => {})
  return sortie
}
const ENTITES: Record<string, string> = { amp: '&', lt: '<', gt: '>', quot: '"', apos: '\'' }
const clair = (texte: string) => texte
  .replace(/&(?:#(\d+)|#x([\da-f]+)|(\w+));/gi, (tout, d, h, nom) => d ? String.fromCodePoint(+d) : h ? String.fromCodePoint(parseInt(h, 16)) : ENTITES[nom] ?? tout)
const texteDe = (xml: string) => clair([...xml.matchAll(/<t(?:\s[^>]*)?>([^<]*)<\/t>/g)].map(m => m[1]).join(''))

/** Les fichiers rangés dans l'archive, à lire à la demande. */
async function ouvrirArchive(f: Blob): Promise<Map<string, () => Promise<string>>> {
  const fichiers = new Map<string, () => Promise<string>>()
  const fin = new DataView(await f.slice(-66_000).arrayBuffer())
  let p = fin.byteLength - 22
  while (p >= 0 && fin.getUint32(p, true) !== 0x06054B50) p--
  if (p < 0) return fichiers
  const table = new DataView(await f.slice(fin.getUint32(p + 16, true), fin.getUint32(p + 16, true) + fin.getUint32(p + 12, true)).arrayBuffer())
  for (let i = 0; i + 46 <= table.byteLength && table.getUint32(i, true) === 0x02014B50;) {
    const l = table.getUint16(i + 28, true), position = table.getUint32(i + 42, true), taille = table.getUint32(i + 20, true), methode = table.getUint16(i + 10, true)
    fichiers.set(new TextDecoder().decode(new Uint8Array(table.buffer, i + 46, l)), () => sortir(f, position, taille, methode === 8))
    i += 46 + l + table.getUint16(i + 30, true) + table.getUint16(i + 32, true)
  }
  return fichiers
}

export const lireXlsx = async (f: Blob) => (await lireClasseur(f)).lignes
async function lireClasseur(f: Blob): Promise<Debut> {
  const fichiers = await ouvrirArchive(f)
  const feuilles = [...fichiers.keys()].filter(n => /^xl\/worksheets\/[^/]+\.xml$/.test(n))
  // Plusieurs feuilles : on ne sait pas encore laquelle sera choisie.
  if (feuilles.length !== 1) return { lignes: [], feuilles: feuilles.length, tout: false }
  const [feuille, mots] = await Promise.all([fichiers.get(feuilles[0]!)!(), fichiers.get('xl/sharedStrings.xml')?.() ?? ''])
  const partages = [...mots.matchAll(/<si>(.*?)<\/si>/gs)].map(m => texteDe(m[1]!))
  const lignes: Ligne[] = []
  for (const [, contenu] of feuille.matchAll(/<row\b[^>]*>(.*?)<\/row>/gs)) {
    const ligne: Ligne = []
    for (const [, attributs, dedans = ''] of contenu!.matchAll(/<c\b([^>]*?)(?:\/>|>(.*?)<\/c>)/gs)) {
      const lettres = /\br="([A-Z]+)/.exec(attributs!)?.[1]
      const colonne = lettres ? [...lettres].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0) - 1 : ligne.length
      const v = /<v>([^<]*)<\/v>/.exec(dedans)?.[1] ?? ''
      while (ligne.length < colonne && ligne.length < 200) ligne.push('')
      ligne[colonne] = (/\bt="s"/.test(attributs!) ? partages[+v] ?? '' : /\bt="inlineStr"/.test(attributs!) ? texteDe(dedans) : v).trim()
    }
    if (ligne.some(Boolean)) lignes.push(ligne)
    if (lignes.length > RANGS) break
  }
  return { lignes, feuilles: 1, tout: lignes.length <= RANGS && feuille.includes('</sheetData>') }
}

/** Un classeur LibreOffice : une ligne ou une cellule peut s'y dire répétée. */
async function lireOds(f: Blob): Promise<Debut> {
  const contenu = await (await ouvrirArchive(f)).get('content.xml')?.() ?? ''
  const feuilles = contenu.match(/<table:table[ >]/g)?.length ?? 0
  if (feuilles !== 1) return { lignes: [], feuilles, tout: false }
  const fois = (attributs: string, quoi: string) => Math.min(RANGS, +(new RegExp(`number-${quoi}-repeated="(\\d+)"`).exec(attributs)?.[1] ?? 1))
  const lignes: Ligne[] = []
  for (const [, attributs, dedans = ''] of contenu.matchAll(/<table:table-row\b([^>]*?)(?:\/>|>(.*?)<\/table:table-row>)/gs)) {
    const ligne: Ligne = []
    for (const [, a, texte = ''] of dedans.matchAll(/<table:(?:covered-)?table-cell\b([^>]*?)(?:\/>|>(.*?)<\/table:(?:covered-)?table-cell>)/gs)) {
      const v = /office:(?:date-)?value="([^"]*)"/.exec(a!)?.[1] ?? clair([...texte.matchAll(/<text:p[^>]*>(.*?)<\/text:p>/gs)].map(m => m[1]!.replace(/<[^>]+>/g, '')).join(' '))
      if (v || ligne.length < 200) ligne.push(...Array<string>(fois(a!, 'columns')).fill(v.trim()))
    }
    if (ligne.some(Boolean)) lignes.push(...Array.from({ length: fois(attributs!, 'rows') }, () => ligne))
    if (lignes.length > RANGS) break
  }
  return { lignes: lignes.slice(0, RANGS + 1), feuilles, tout: lignes.length <= RANGS && contenu.includes('</table:table>') }
}

/** Une liste d'objets ou de lignes, seule ou rangée sous une clé. */
export function lireJson(texte: string): Ligne[] {
  const lu = JSON.parse(texte) as unknown
  const liste = Array.isArray(lu) ? lu : Object.values(lu as object).find(v => Array.isArray(v) && v[0] && typeof v[0] === 'object') as unknown[] | undefined ?? []
  const dire = (v: unknown) => v === null || v === undefined ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v)
  const debut = liste.slice(0, RANGS)
  if (Array.isArray(debut[0])) return (debut as unknown[][]).map(l => l.map(dire))
  const objets = debut as Record<string, unknown>[], noms = [...new Set(objets.flatMap(o => Object.keys(o)))]
  return [noms, ...objets.map(o => noms.map(n => dire(o[n])))]
}

/** Le début du fichier choisi, quel que soit son format. */
export async function lireDebut(f: File): Promise<Debut> {
  if (/\.xlsx$/i.test(f.name)) return lireClasseur(f)
  if (/\.ods$/i.test(f.name)) return lireOds(f)
  if (/\.json$/i.test(f.name)) {
    const lignes = lireJson(await f.text())
    return { lignes, feuilles: 1, tout: lignes.length <= RANGS }
  }
  const lignes = lireCsv(decoder(await f.slice(0, DEBUT).arrayBuffer()).replace(/^\uFEFF/, ''))
  return { lignes, feuilles: 1, tout: f.size <= DEBUT && lignes.length <= RANGS }
}

export const simple = (t: string) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
export const NOMBRE = /^[-+]?\d[\d\s\u00a0\u202f]*([.,]\d+)?\s*(%|\p{Sc}|fcfa|f|cfa|kg|g|l|km|m|h)?$/iu
export const DATE = /^(\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}[/.-]\d{1,2}([/.-]\d{1,2})?)([ T].*)?$/
export const PERSONNEL = /\b(nom|prenoms?|e-?mail|mail|courriel|tel|telephone|phone|mobile|contact|adresse|naissance|name|address)\b/
const NUMERO = /\b(id|n|no|num|numero|code|ref|reference|matricule|annee|year|mois|jour|siret|cp)\b/
const TEMPS = /\b(date|jour|mois|annee|periode|semaine)\b/
/* Ce qu'une personne regarde d'abord : l'argent, puis le reste. */
const COMPTE = [/marge|benefice|profit|resultat/, /montant|ventes?\b|chiffre|total|\bca\b|recette|revenu/, /cout|depense|charge/, /quantite|volume|nombre|\bqte\b/, /note|score|prix|duree|retard/]
const importance = (nom: string) => (COMPTE.findIndex(r => r.test(nom)) + 1) || 9

export interface Vue { nombres: string[], categories: string[], date: boolean }

/** Ce que contiennent les colonnes, d'après les premières lignes. */
export function observer([entete = [], ...lignes]: Ligne[]): Vue {
  const vue: Vue = { nombres: [], categories: [], date: false }
  if (lignes.length < 3) return vue
  entete.forEach((nom, i) => {
    const cle = simple(nom).replace(/[_\W]+/g, ' ')
    const valeurs = lignes.map(l => l[i] ?? '').filter(Boolean), part = (r: RegExp) => valeurs.filter(v => r.test(v)).length / valeurs.length
    if (!nom || nom.length > 40 || !valeurs.length || PERSONNEL.test(cle)) return
    // Excel range les dates sous forme de nombres : le nom de la colonne les trahit.
    if (part(DATE) > 0.7 || (TEMPS.test(cle) && part(NOMBRE) > 0.7)) vue.date = true
    else if (NUMERO.test(cle)) return
    else if (part(NOMBRE) > 0.7) vue.nombres.push(nom)
    else {
      const distinctes = new Set(valeurs.map(simple)).size
      if (distinctes > 1 && distinctes <= Math.min(40, valeurs.length / 2)) vue.categories.push(nom)
    }
  })
  vue.nombres.sort((a, b) => importance(simple(a)) - importance(simple(b)))
  return vue
}

/** Quatre questions au plus. Chacune cite la colonne par son nom exact : c'est ainsi que Tamis place la réponse en premier. */
export function proposer({ nombres: [n, autre], categories: [c, seconde], date }: Vue): string[] {
  return [
    n && c && `Quelles valeurs de « ${c} » font baisser « ${n} » ?`,
    n && date && `Comment évolue « ${n} » dans le temps ?`,
    n && (seconde ?? c) && `Où « ${n} » est-il le plus élevé, selon « ${seconde ?? c} » ?`,
    n && autre && `Y a-t-il un lien entre « ${n} » et « ${autre} » ?`,
    !n && c && `Quelles valeurs de « ${c} » reviennent le plus souvent ?`,
  ].filter(q => !!q) as string[]
}

export async function questionsPour(f: File): Promise<string[]> {
  try {
    return proposer(observer((await lireDebut(f)).lignes))
  }
  catch {
    return []
  }
}
