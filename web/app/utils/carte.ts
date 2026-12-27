/* Reconnaître les villes, les régions et les districts de Côte d'Ivoire dans une colonne du fichier. */
import type { Dimension } from './cube.ts'

export interface Region { nom: string, district: string, x: number, y: number, d: string }
export type Lieu = [nom: string, x: number, y: number]
export interface Geo {
  largeur: number, hauteur: number, regions: Region[], villes: Lieu[]
  abidjan: { largeur: number, hauteur: number, d: string, communes: Lieu[] }
}
export type Genre = 'villes' | 'regions' | 'districts'
export interface Place { i: number, nom: string, x: number, y: number, regions?: number[] }
export interface Reperage {
  genre: Genre
  /** Sur la carte du pays. */
  pays: Place[]
  /** Les communes d'Abidjan, dans le gros plan. */
  communes: Place[]
  inconnus: number[]
}

/** « San-Pédro », « san pedro » et « SAN PEDRO » sont le même lieu. */
export const aplatir = (t: string) => t.normalize('NFD').toLowerCase().replace(/[^a-z0-9]/g, '')
const SURNOMS: Record<string, string> = { abj: 'abidjan', yakro: 'yamoussoukro', yop: 'yopougon', bassam: 'grandbassam', ferke: 'ferkessedougou', sanpedroville: 'sanpedro', portbouetcommune: 'portbouet' }
/** Retire ce qui entoure un nom : « Commune de Cocody », « Région du Poro ». */
const cle = (t: string) => {
  const n = aplatir(t.replace(/^\s*(ville|commune|r[ée]gion|district|d[ée]partement)( autonome)?( d[eu]s?| de la| d['’])?\s*/i, ''))
  return SURNOMS[n] ?? n
}

/** La meilleure lecture d'une colonne, ou null si moins de deux lieux, ou moins de la moitié des valeurs, sont reconnus. */
export function reconnaitreLieux(geo: Geo, d: Dimension): Reperage | null {
  const noms = d.values.map(v => v.label).slice(0, d.others ? -1 : undefined), cles = noms.map(cle)
  const villes = new Map(geo.villes.map(v => [aplatir(v[0]), v])), communes = new Map(geo.abidjan.communes.map(v => [aplatir(v[0]), v]))
  const regions = new Map(geo.regions.map((r, i) => [aplatir(r.nom), i]))
  const districts = Map.groupBy(geo.regions.map((r, i) => ({ r, i })), x => aplatir(x.r.district))
  const compter = (connait: (c: string) => boolean) => cles.filter(connait).length
  const scores: [Genre, number][] = [
    ['villes', compter(c => villes.has(c) || communes.has(c))], ['regions', compter(c => regions.has(c))], ['districts', compter(c => districts.has(c))],
  ]
  // À égalité, une ville : « Abidjan » et « San-Pédro » sont aussi des noms de région.
  const [genre, trouves] = scores.reduce((a, b) => b[1] > a[1] ? b : a)
  if (trouves < 2 || trouves < noms.length / 2) return null
  const pays: Place[] = [], quartiers: Place[] = [], inconnus: number[] = d.others ? [d.values.length - 1] : []
  cles.forEach((c, i) => {
    const nom = noms[i]!
    if (genre === 'villes') {
      const v = villes.get(c), q = communes.get(c)
      if (v) pays.push({ i, nom, x: v[1], y: v[2] })
      else if (q) quartiers.push({ i, nom, x: q[1], y: q[2] })
      else inconnus.push(i)
      return
    }
    const rangs = genre === 'regions' ? (regions.has(c) ? [regions.get(c)!] : []) : districts.get(c)?.map(x => x.i) ?? []
    if (!rangs.length) return void inconnus.push(i)
    const milieu = (k: 'x' | 'y') => rangs.reduce((s, r) => s + geo.regions[r]![k], 0) / rangs.length
    pays.push({ i, nom, x: milieu('x'), y: milieu('y'), regions: rangs })
  })
  return { genre, pays, communes: quartiers, inconnus: inconnus.sort((a, b) => a - b) }
}
