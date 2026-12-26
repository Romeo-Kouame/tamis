/* Les sculptures des pages : une silhouette remplie de grains. Chaque forme dit seulement si un point est dedans. */

/** 0 : dehors, 1 : grain ordinaire, 2 : grain mis en valeur. */
type Dedans = (x: number, y: number, z: number) => 0 | 1 | 2

const trait = (x: number, y: number, ax: number, ay: number, bx: number, by: number) => {
  const dx = bx - ax, dy = by - ay, k = Math.min(1, Math.max(0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
  return Math.hypot(x - ax - dx * k, y - ay - dy * k)
}
const coche = (x: number, y: number, t: number) => Math.min(trait(x, y, -1.7 * t, 0, -0.5 * t, -1.3 * t), trait(x, y, -0.5 * t, -1.3 * t, 1.9 * t, 1.5 * t))
const plat = (z: number, e = 0.8) => Math.abs(z) < e

export const FORMES = {
  /** Documentation : le signe du code. */
  code: (x, y, z) => {
    if (!plat(z)) return 0
    if (trait(x, y, -0.95, -3.3, 0.95, 3.3) < 0.55) return 2
    const c = Math.abs(x)
    return Math.min(trait(c, y, 2.5, 2.9, 5, 0), trait(c, y, 5, 0, 2.5, -2.9)) < 0.62 ? 1 : 0
  },
  /** Fichier : une feuille au coin plié, avec ses lignes en creux. */
  fichier: (x, y, z) => {
    if (!plat(z, 0.6) || Math.abs(x) > 3.3 || Math.abs(y) > 4.4 || x + y > 5.9) return 0
    const ligne = y < 2 && y > -3.7 && Math.abs(x) < 2.4 && (y + 3.7) % 1.45 < 0.6
    return ligne ? (z > 0 ? 2 : 1) : 1
  },
  /** Corrections : un entonnoir, et ce qui en sort. */
  entonnoir: (x, y, z) => {
    const r = Math.hypot(x, z)
    if (y > -0.6 && y < 4) return Math.abs(r - (0.85 + (y + 0.6) * 0.78)) < 0.42 ? 1 : 0
    if (y > -2.4 && y <= -0.6) return r < 0.95 && r > 0.35 ? 1 : 0
    return y > -4.8 && y < -2.9 && r < 0.6 ? 2 : 0
  },
  /** Résultat : des barres qui montent. */
  barres: (x, y, z) => {
    const i = Math.round((x + 3.9) / 2.6)
    if (i < 0 || i > 3 || Math.abs(x + 3.9 - i * 2.6) > 0.85 || !plat(z, 0.85) || y < -4.2) return 0
    return y < -4.2 + [2.6, 4.2, 5.8, 8.4][i]! ? (i === 3 ? 2 : 1) : 0
  },
  /** Essai en direct : un chronomètre. */
  chrono: (x, y, z) => {
    if (!plat(z, 0.75)) return 0
    const r = Math.hypot(x, y + 0.7)
    if (Math.min(trait(x, y, 0, -0.7, 0, 1.4), trait(x, y, 0, -0.7, 1.5, -0.2)) < 0.42) return 2
    if (r < 3.9 && r > 3) return 1
    if (Math.abs(x) < 0.5 && y > 3.1 && y < 4.4) return 1
    return Math.abs(x) < 1.25 && y >= 4.2 && y < 4.95 ? 1 : 0
  },
  /** Confidentialité : un bouclier. */
  bouclier: (x, y, z) => {
    if (y > 4 || y < -4.8 || !plat(z)) return 0
    const l = y > 0 ? 3.7 : 3.7 * Math.sqrt(1 - (y / 4.8) ** 2)
    if (Math.abs(x) > l || y > 4 - 0.5 * Math.sin(Math.min(1, Math.abs(x) / 3.7) * Math.PI)) return 0
    return coche(x, y - 0.1, 1.05) < 0.55 ? 2 : 1
  },
  /** Connexion : un cadenas. */
  cadenas: (x, y, z) => {
    if (y > 0.4) {
      const r = Math.hypot(x, Math.max(0, y - 1.6))
      return r < 2.45 && r > 1.45 && plat(z, 0.55) ? 1 : 0
    }
    if (Math.abs(x) > 3.3 || y < -4.6 || !plat(z, 1.1)) return 0
    return Math.hypot(x, y + 1.6) < 0.75 || trait(x, y, 0, -1.6, 0, -3) < 0.38 ? 2 : 1
  },
  /** Clés API : une clé. */
  cle: (x, y, z) => {
    const c = Math.cos(0.62), s = Math.sin(0.62), a = x * c + y * s, b = y * c - x * s
    if (!plat(z, 0.65)) return 0
    const r = Math.hypot(a + 3, b)
    if (r < 2.3) return r > 1.05 ? 1 : 0
    if (a > -1 && a < 5.2 && Math.abs(b) < 0.5) return 1
    return b < 0 && b > -1.9 && ((a > 2.3 && a < 3.2) || (a > 4.2 && a < 5.2)) ? 2 : 0
  },
  /** Conditions : une balance. */
  balance: (x, y, z) => {
    const c = Math.abs(x), r = Math.hypot(c - 3.6, y + 0.4, z)
    if (y < -0.4 && r < 1.65) return r > 0.95 ? 1 : 2
    if (!plat(z, 0.5)) return 0
    if (c < 0.42 && y > -4.2 && y < 4.2) return 1
    if (y <= -4 && y > -4.8 && c < 2.2) return 1
    if (Math.abs(y - 3.3) < 0.4 && c < 4) return 1
    return Math.min(trait(c, y, 3.6, 3.2, 2.2, -0.4), trait(c, y, 3.6, 3.2, 5, -0.4)) < 0.2 ? 1 : 0
  },
  /** Nouvelle analyse : un fichier qui se dépose. */
  depot: (x, y, z) => {
    const c = Math.abs(x)
    if (!plat(z, 0.9)) return 0
    if ((y > -0.2 && y < 4.4 && c < 0.95) || (y <= -0.2 && y > -2.6 && c < (y + 2.6) * 1.15)) return 2
    return c < 4.6 && ((y < -3.7 && y > -4.7) || (c > 3.6 && y <= -3.7 + 2.2 && y > -4.7)) ? 1 : 0
  },
  /** Mentions légales : une carte de visite. */
  carte: (x, y, z) => {
    if (!plat(z, 0.6) || Math.abs(x) > 4.8 || Math.abs(y) > 3.2) return 0
    if (Math.hypot(x + 2.5, y - 0.75) < 0.95 || (y < -0.6 && y > -1.9 && Math.hypot((x + 2.5) / 1.6, (y + 1.9) / 1.3) < 1)) return 2
    return x > 0 && x < 4 && Math.abs(y) < 2 && (y + 2) % 1.4 < 0.55 ? 2 : 1
  },
  /** Validation : une coche dans un anneau. */
  coche: (x, y, z) => {
    if (!plat(z)) return 0
    if (coche(x + 0.1, y - 0.1, 1.1) < 0.6) return 2
    const r = Math.hypot(x, y)
    return r < 4.4 && r > 3.5 ? 1 : 0
  },
  /** Contact : une enveloppe. */
  lettre: (x, y, z) => {
    if (!plat(z, 0.7) || Math.abs(x) > 4.8 || Math.abs(y) > 3.3) return 0
    const c = Math.abs(x)
    return trait(c, y, 0, -0.5, 4.9, 3.3) < 0.42 ? 2 : 1
  },
  /** Question. */
  question: (x, y, z) => {
    if (!plat(z)) return 0
    if (Math.hypot(x, y + 4) < 0.8) return 2
    const r = Math.hypot(x, y - 2)
    if (r < 2.6 && r > 1.5 && !(x < 0 && y < 2 && y < 2 + x * 0.2) && !(y < 0.4 && x < 0.3)) return 1
    return Math.abs(x) < 0.55 && y < 0.6 && y > -2.4 ? 1 : 0
  },
} satisfies Record<string, Dedans>
export type Forme = keyof typeof FORMES

const BORD = 5.6

/** Range au plus « max » grains en quinconce dans la forme : x, y, z et rang (1 ou 2) pour chacun, de gauche à droite. */
export function remplir(forme: Forme, max: number): { points: Float32Array, pas: number } {
  const dedans: Dedans = FORMES[forme]
  const semer = (pas: number, garder?: number[][]) => {
    let n = 0
    const h = pas * 0.866, rangs = Math.ceil(BORD / h), couches = Math.ceil(2.4 * 2 / pas)
    for (let k = -couches; k <= couches; k++) {
      for (let j = -rangs; j <= rangs; j++) {
        for (let x = -BORD - (j & 1 ? pas / 2 : 0); x <= BORD; x += pas) {
          const y = j * h, z = k * pas * 0.82, quoi = dedans(x, y, z)
          if (quoi) {
            n++
            garder?.push([x, y, z, quoi])
          }
        }
      }
    }
    return n
  }
  // Le pas le plus fin qui respecte le nombre de grains, trouvé par dichotomie.
  let fin = 0.2, large = 1.2
  for (let i = 0; i < 11; i++) {
    const pas = (fin + large) / 2
    if (semer(pas) > max) fin = pas
    else large = pas
  }
  const tout: number[][] = []
  semer(large, tout)
  tout.sort((a, b) => a[0]! - b[0]! || a[1]! - b[1]!)
  return { points: Float32Array.from(tout.flat()), pas: large }
}
