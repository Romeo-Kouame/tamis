/* Un grain, une ligne : place chaque ligne gardée par le moteur dans quatre dispositions successives. */
import type { Cube } from './cube.ts'

export interface Grain { produit: number, mois: number }
export interface Groupe3D { produit: number, mois: number | null, lignes: number, x: number, z: number, demi: number, haut: number }
/** Position et taille : quatre nombres par grain. */
export type Disposition = Float32Array

export const SOL = -20
export const RAYON_TAMIS = 11
const PAS = 0.93

/** Suite pseudo-aléatoire fixe : la scène est la même à chaque visite. */
export function hasard(graine: number) {
  let s = graine
  return () => (s = s * 16807 % 2147483647) / 2147483647
}

/** Une entrée par ligne propre, avec son vrai produit et son vrai mois. */
export function grainsDe(cube: Cube): Grain[] {
  const { t, d, n } = cube.cells
  const place = cube.dimensions.findIndex(x => x.label === 'Produit')
  const grains: Grain[] = []
  for (let i = 0; i < n.length; i++) {
    const mois = t[i]!, produit = d[place]![i]!
    if (mois === null) continue
    for (let k = 0; k < n[i]!; k++) grains.push({ produit, mois })
  }
  return grains
}

/** Le tas posé sur la maille, couche par couche, puis la chute sous la maille. Les doublons, en fin de liste, restent dessus. */
export function verser(propres: number, doublons: number) {
  const total = propres + doublons, r = hasard(11), sites: [number, number, number, number][] = []
  for (let couche = 0; sites.length < total; couche++) {
    const rayon = Math.max(1.2, 10.2 - couche * 0.95), y = 0.62 + couche * 0.84
    for (let j = Math.ceil(-rayon / 0.88); j * 0.88 <= rayon; j++) {
      for (let i = Math.ceil(-rayon); i <= rayon; i++) {
        const x = i + (j + couche) % 2 * 0.5, z = j * 0.88
        if (Math.hypot(x, z) <= rayon - r() * 1.3) sites.push([x + (r() - 0.5) * 0.3, couche ? y + (r() - 0.5) * 0.3 : y, z + (r() - 0.5) * 0.3, 0.66 + r() * 0.42])
      }
    }
  }
  sites.length = total
  // Les doublons prennent des places de la première couche, réparties sur la maille.
  const bas = sites.findIndex(s => s[1] > 1), pris = new Set<number>()
  for (let k = 0; k < doublons; k++) pris.add(Math.floor((k + 0.5) * bas / doublons))
  const ordre = [...sites.filter((_, i) => !pris.has(i)), ...[...pris].map(i => sites[i]!)]
  const tas = new Float32Array(total * 4), chute = new Float32Array(total * 4)
  ordre.forEach(([x, y, z, taille], i) => {
    tas.set([x, y, z, taille], i * 4)
    chute.set(i < propres ? [x * 0.8, -2.5 - r() * 14, z * 0.8, 0.86] : [x, 0.62, z, 1.05], i * 4)
  })
  return { tas, chute }
}

/** Empile les grains de chaque groupe en tours carrées. */
function empiler(grains: Grain[], cle: (g: Grain) => string, centre: (g: Grain) => [number, number], cote: number, doublons: number) {
  const place = new Float32Array((grains.length + doublons) * 4), compte = new Map<string, number>()
  grains.forEach((g, i) => {
    const c = cle(g), k = compte.get(c) ?? 0, [x, z] = centre(g)
    compte.set(c, k + 1)
    const col = k % cote, rang = Math.floor(k / cote) % cote, etage = Math.floor(k / cote ** 2)
    place.set([x + (col - (cote - 1) / 2) * PAS, SOL + 0.46 + etage * 0.86, z + ((cote - 1) / 2 - rang) * PAS, 0.9], i * 4)
  })
  // Les doublons retirés ne vont dans aucune tour : taille nulle, au-dessus de la scène.
  for (let i = grains.length; i < grains.length + doublons; i++) place.set([0, 22, 0, 0], i * 4)
  return { place, compte }
}

export function ranger(grains: Grain[], produits: number, mois: number, devant: number, doublons: number) {
  const xProduit = (p: number) => (p - (produits - 1) / 2) * 6.3
  const rangs = [...Array(produits).keys()].sort((a, b) => +(a === devant) - +(b === devant))
  const zProduit = (p: number) => (rangs.indexOf(p) - (produits - 1) / 2) * 3.5
  const xMois = (m: number) => (m - (mois - 1) / 2) * 2.9
  const a = empiler(grains, g => `${g.produit}`, g => [xProduit(g.produit), 0], 5, doublons)
  const b = empiler(grains, g => `${g.produit}-${g.mois}`, g => [xMois(g.mois), zProduit(g.produit)], 2, doublons)
  const parProduit: Groupe3D[] = [], parMois: Groupe3D[] = []
  for (let p = 0; p < produits; p++) {
    const lignes = a.compte.get(`${p}`) ?? 0
    parProduit.push({ produit: p, mois: null, lignes, x: xProduit(p), z: 0, demi: 2.4, haut: Math.ceil(lignes / 25) * 0.86 })
    for (let m = 0; m < mois; m++) {
      const n = b.compte.get(`${p}-${m}`) ?? 0
      parMois.push({ produit: p, mois: m, lignes: n, x: xMois(m), z: zProduit(p), demi: 1, haut: Math.ceil(n / 4) * 0.86 })
    }
  }
  return { produits: a.place, mois: b.place, parProduit, parMois }
}

/** Avancement de la scène selon le défilement : elle se transforme entre deux textes et se pose quand un texte est au centre. */
export function avancer(part: number, etapes: number): number {
  const p = Math.min(1, Math.max(0, part)) * (etapes - 1), i = Math.min(etapes - 2, Math.floor(p))
  const u = Math.min(1, Math.max(0, (p - i - 0.18) / 0.64))
  return i + u * u * (3 - 2 * u)
}
