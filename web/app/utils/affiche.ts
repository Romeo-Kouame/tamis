/* Un graphique dessiné en image, à coller dans un document ou à envoyer. Toujours en clair : une image se lit partout, même imprimée. */
import { graduer } from './cube.ts'
import { nombre } from './nombres.ts'

export interface Affiche {
  forme: 'barres' | 'courbe' | 'colonnes' | 'parts'
  /** Un nom et une valeur par barre ou par point ; null : pas de valeur à cet endroit. */
  noms: string[], valeurs: (number | null)[], ecrire: (v: number) => string
  /** Les barres choisies par un filtre. Vide : toutes se valent. */
  vises?: number[]
  /** Une moyenne ne se lit pas forcément depuis zéro. */
  depuisZero?: boolean
  /** Plusieurs séries : « noms » garde l'axe, « valeurs » ne sert plus. La teinte est un rang de la palette ; −1 : gris. */
  series?: { nom: string, valeurs: (number | null)[], teinte: number }[], empile?: boolean
  /** D'où viennent les chiffres : fichier et filtres. Une image voyage sans sa page. */
  source: string
}
export const LARGEUR = 1600, HAUTEUR = 900, MAX_BARRES = 12
const COULEURS = { fond: '#ffffff', encre: '#14173a', gris: '#565a78', trait: '#dcdeee', serie: '#3a45c9', pale: '#b4b9ec', citron: '#d8f24a' }
/** Les six séries, comme --s1 à --s6 sur fond clair. Validées pour les daltoniens : ne pas en changer l'ordre. */
const PALETTE = ['#3a45c9', '#eb6834', '#109b74', '#b0368f', '#a88400', '#338fbf']
const teinter = (t: number) => PALETTE[t % PALETTE.length] ?? '#8085a6'
const TITRES = '"Tamis Titres"', TEXTE = '"Atkinson Hyperlegible Next Variable"'
const MARGE = 80

/** Les plus grandes barres d'abord. Au-delà de la limite, celles qu'un filtre vise restent. */
export function garder(a: Affiche) {
  const barres = a.noms.flatMap((nom, i) => a.valeurs[i] == null ? [] : [{ nom, valeur: a.valeurs[i]!, vise: !!a.vises?.includes(i) }])
  const retenues = new Set([...barres].sort((x, y) => Number(y.vise) - Number(x.vise) || Math.abs(y.valeur) - Math.abs(x.valeur)).slice(0, MAX_BARRES))
  return barres.filter(b => retenues.has(b)).sort((x, y) => y.valeur - x.valeur)
}

/** Coupe un texte à la largeur donnée. */
export function couper(texte: string, large: number, mesurer: (t: string) => number) {
  if (mesurer(texte) <= large) return texte
  let fin = texte.length
  while (fin && mesurer(`${texte.slice(0, fin).trimEnd()}…`) > large) fin--
  return `${texte.slice(0, fin).trimEnd()}…`
}

export function dessinerAffiche(x: CanvasRenderingContext2D, titre: string, detail: string, a: Affiche) {
  const mesurer = (t: string) => x.measureText(t).width
  const ecrire = (t: string, px: number, py: number, police: string, couleur: string, large = LARGEUR, sens: CanvasTextAlign = 'left') => {
    x.font = police
    x.fillStyle = couleur
    x.textAlign = sens
    x.fillText(couper(t, large, mesurer), px, py)
  }
  const petit = `26px ${TEXTE}, sans-serif`
  x.fillStyle = COULEURS.fond
  x.fillRect(0, 0, LARGEUR, HAUTEUR)
  x.textBaseline = 'alphabetic'
  ecrire(titre, MARGE, 112, `700 50px ${TITRES}, sans-serif`, COULEURS.encre, LARGEUR - 2 * MARGE)
  const zone = { x: MARGE, y: 220, l: LARGEUR - 2 * MARGE, h: 550 }

  if (a.forme === 'parts' || a.series) {
    ecrire(detail, MARGE, 160, `30px ${TEXTE}, sans-serif`, COULEURS.gris, zone.l)
    if (a.forme === 'parts') dessinerParts(x, a, zone, ecrire)
    else dessinerSeries(x, a as Affiche & Required<Pick<Affiche, 'series'>>, zone, ecrire, mesurer)
  }
  else if (a.forme === 'barres') {
    const barres = garder(a), total = a.valeurs.filter(v => v !== null).length
    const dit = barres.length < total ? `${detail}. Les ${barres.length} plus grandes valeurs sur ${total}.` : detail
    ecrire(dit, MARGE, 160, `30px ${TEXTE}, sans-serif`, COULEURS.gris, zone.l)
    x.font = petit
    const cote = Math.min(420, Math.max(...barres.map(b => mesurer(b.nom)))) + 24
    const chiffre = Math.max(...barres.map(b => mesurer(a.ecrire(b.valeur)))) + 16
    const bas = Math.min(0, ...barres.map(b => b.valeur)), haut = Math.max(0, ...barres.map(b => b.valeur))
    const debut = zone.x + cote + (bas < 0 ? chiffre : 0), long = zone.x + zone.l - (haut > 0 ? chiffre : 0) - debut
    const px = (v: number) => debut + (v - bas) / ((haut - bas) || 1) * long
    const pas = Math.min(92, zone.h / barres.length), epais = Math.min(52, pas * 0.68)
    barres.forEach((b, i) => {
      const milieu = zone.y + pas * i + pas / 2, [de, a_] = [px(Math.min(0, b.valeur)), px(Math.max(0, b.valeur))]
      ecrire(b.nom, zone.x, milieu + 9, petit, COULEURS.encre, cote - 24)
      x.fillStyle = a.vises?.length && !b.vise ? COULEURS.pale : COULEURS.serie
      x.beginPath()
      x.roundRect(de, milieu - epais / 2, Math.max(2, a_ - de), epais, b.valeur < 0 ? [6, 0, 0, 6] : [0, 6, 6, 0])
      x.fill()
      ecrire(a.ecrire(b.valeur), b.valeur < 0 ? de - 12 : a_ + 12, milieu + 9, `600 26px ${TEXTE}, sans-serif`, COULEURS.encre, chiffre, b.valeur < 0 ? 'right' : 'left')
    })
    x.fillStyle = COULEURS.gris
    x.fillRect(px(0) - 1, zone.y, 2, pas * barres.length)
  }
  else {
    ecrire(detail, MARGE, 160, `30px ${TEXTE}, sans-serif`, COULEURS.gris, zone.l)
    const vraies = a.valeurs.filter(v => v !== null), zero = a.depuisZero !== false
    const crans = vraies.length ? graduer(zero ? Math.min(0, ...vraies) : Math.min(...vraies), zero ? Math.max(0, ...vraies) : Math.max(...vraies)) : [0, 1]
    x.font = petit
    const cote = Math.max(...crans.map(c => mesurer(a.ecrire(c)))) + 20, bas = zone.y + zone.h - 50, haut = zone.y + 10
    const large = zone.l - cote - 20, n = a.noms.length
    const py = (v: number) => bas - (v - crans[0]!) / ((crans.at(-1)! - crans[0]!) || 1) * (bas - haut)
    const px = (i: number) => zone.x + cote + (a.forme === 'courbe' ? i / Math.max(1, n - 1) : (i + 0.5) / n) * large
    for (const c of crans) {
      x.fillStyle = c === 0 ? COULEURS.gris : COULEURS.trait
      x.fillRect(zone.x + cote, py(c) - 1, large, 2)
      ecrire(a.ecrire(c), zone.x + cote - 20, py(c) + 9, petit, COULEURS.gris, cote, 'right')
    }
    // Un nom sur deux, sur trois… : assez de place pour ne jamais se chevaucher.
    const saut = Math.ceil(n * (Math.max(...a.noms.map(mesurer)) + 30) / large)
    a.noms.forEach((nom, i) => i % saut === 0 && ecrire(nom, px(i), bas + 44, petit, COULEURS.gris, large, i === 0 && a.forme === 'courbe' ? 'left' : 'center'))
    if (a.forme === 'colonnes') {
      const l = Math.max(2, large / n - 6)
      a.valeurs.forEach((v, i) => {
        if (v === null) return
        x.fillStyle = COULEURS.serie
        x.fillRect(px(i) - l / 2, Math.min(py(v), py(0)), l, Math.abs(py(v) - py(0)))
      })
    }
    else {
      x.strokeStyle = COULEURS.serie
      x.lineWidth = 5
      x.lineJoin = x.lineCap = 'round'
      x.beginPath()
      a.valeurs.forEach((v, i) => v !== null && (a.valeurs[i - 1] == null ? x.moveTo(px(i), py(v)) : x.lineTo(px(i), py(v))))
      x.stroke()
      x.fillStyle = COULEURS.serie
      a.valeurs.forEach((v, i) => {
        // Une valeur isolée n'a pas de trait : son point la montre.
        if (v === null || (n > 40 && (a.valeurs[i - 1] != null || a.valeurs[i + 1] != null))) return
        x.beginPath()
        x.arc(px(i), py(v), 8, 0, 7)
        x.fill()
      })
    }
  }

  // Les neuf grains du logo, et d'où viennent les chiffres.
  for (let i = 0; i < 9; i++) {
    x.fillStyle = i === 4 ? COULEURS.citron : COULEURS.serie
    x.beginPath()
    x.arc(MARGE + 7 + i % 3 * 17, 825 + Math.floor(i / 3) * 17, 7, 0, 7)
    x.fill()
  }
  ecrire('Tamis', MARGE + 68, 851, `700 32px ${TITRES}, sans-serif`, COULEURS.encre)
  ecrire(a.source, LARGEUR - MARGE, 850, petit, COULEURS.gris, LARGEUR - 2 * MARGE - 240, 'right')
}

type Ecrire = (t: string, px: number, py: number, police: string, couleur: string, large?: number, sens?: CanvasTextAlign) => void
interface Zone { x: number, y: number, l: number, h: number }
const PETIT = `26px ${TEXTE}, sans-serif`

/** Un anneau, et chaque part nommée à côté avec son poids. */
function dessinerParts(x: CanvasRenderingContext2D, a: Affiche, zone: Zone, ecrire: Ecrire) {
  const parts = a.noms.flatMap((nom, i) => (a.valeurs[i] ?? 0) > 0 ? [{ nom, v: a.valeurs[i]! }] : [])
  const total = parts.reduce((s, p) => s + p.v, 0), rayon = zone.h / 2 - 10, cx = zone.x + rayon + 60, cy = zone.y + zone.h / 2
  let ici = -Math.PI / 2
  parts.forEach((p, i) => {
    const fin = ici + p.v / total * 2 * Math.PI
    x.strokeStyle = teinter(i)
    x.lineWidth = rayon * 0.42
    x.beginPath()
    x.arc(cx, cy, rayon * 0.79, ici + 0.008, fin - 0.008)
    x.stroke()
    ici = fin
    const py = cy + (i - (parts.length - 1) / 2) * 74, debut = cx + rayon + 110
    x.fillStyle = teinter(i)
    x.fillRect(debut, py - 16, 30, 30)
    ecrire(p.nom, debut + 52, py + 9, PETIT, COULEURS.encre, 400)
    ecrire(`${nombre(Math.round(p.v / total * 1000) / 10)}\u00a0%`, debut + 600, py + 9, `600 26px ${TEXTE}, sans-serif`, COULEURS.encre, 140, 'right')
    ecrire(a.ecrire(p.v), LARGEUR - MARGE, py + 9, PETIT, COULEURS.gris, 240, 'right')
  })
}

/** Plusieurs séries, avec leur légende. Empilées quand elles se partagent un total, côte à côte sinon. */
function dessinerSeries(x: CanvasRenderingContext2D, a: Affiche & Required<Pick<Affiche, 'series'>>, zone: Zone, ecrire: Ecrire, mesurer: (t: string) => number) {
  const { series, empile } = a, n = a.noms.length
  x.font = PETIT
  const place = Math.min(zone.l / series.length, 330)
  let cx = zone.x
  for (const s of series) {
    x.fillStyle = teinter(s.teinte)
    x.fillRect(cx, zone.y - 20, 24, 24)
    x.font = PETIT
    const nom = couper(s.nom, place - 60, mesurer)
    ecrire(nom, cx + 36, zone.y + 1, PETIT, COULEURS.encre, place - 60)
    cx += Math.min(place, 36 + mesurer(nom) + 34)
  }
  const cumul = a.noms.map((_, k) => series.reduce((s, y) => s + (y.valeurs[k] ?? 0), 0))
  const toutes = empile ? cumul : series.flatMap(s => s.valeurs.filter(v => v !== null))
  const crans = graduer(Math.min(0, ...toutes), Math.max(0, ...toutes))
  x.font = PETIT
  const etendue = (crans.at(-1)! - crans[0]!) || 1, bas = zone.y + zone.h - 50, haut = zone.y + 50, epais = series.length
  if (a.forme === 'barres') {
    const cote = Math.min(420, Math.max(...a.noms.map(mesurer))) + 24, long = zone.l - cote - 60, montre = Math.min(n, MAX_BARRES)
    const px = (v: number) => zone.x + cote + (v - crans[0]!) / etendue * long, pas = (bas - haut) / montre
    for (const c of crans) {
      x.fillStyle = c === 0 ? COULEURS.gris : COULEURS.trait
      x.fillRect(px(c) - 1, haut, 2, bas - haut)
      ecrire(a.ecrire(c), px(c), bas + 40, PETIT, COULEURS.gris, 200, 'center')
    }
    a.noms.slice(0, montre).forEach((nom, k) => {
      ecrire(nom, zone.x, haut + pas * (k + 0.5) + 9, PETIT, COULEURS.encre, cote - 24)
      let pose = 0
      series.forEach((s, i) => {
        const v = s.valeurs[k]
        if (v == null) return
        const de = empile ? pose : Math.min(0, v), a_ = empile ? pose += v : Math.max(0, v), h = pas * 0.72 / (empile ? 1 : epais)
        x.fillStyle = teinter(s.teinte)
        x.fillRect(px(de), haut + pas * (k + 0.14) + (empile ? 0 : i * h), Math.max(2, px(a_) - px(de) - 2), h - (empile ? 0 : 2))
      })
    })
    return
  }
  const cote = Math.max(...crans.map(c => mesurer(a.ecrire(c)))) + 20, large = zone.l - cote - 20
  const py = (v: number) => bas - (v - crans[0]!) / etendue * (bas - haut)
  const px = (i: number) => zone.x + cote + (a.forme === 'courbe' ? i / Math.max(1, n - 1) : (i + 0.5) / n) * large
  for (const c of crans) {
    x.fillStyle = c === 0 ? COULEURS.gris : COULEURS.trait
    x.fillRect(zone.x + cote, py(c) - 1, large, 2)
    ecrire(a.ecrire(c), zone.x + cote - 20, py(c) + 9, PETIT, COULEURS.gris, cote, 'right')
  }
  const saut = Math.ceil(n * (Math.max(...a.noms.map(mesurer)) + 30) / large)
  a.noms.forEach((nom, i) => i % saut === 0 && ecrire(nom, px(i), bas + 44, PETIT, COULEURS.gris, large, i === 0 && a.forme === 'courbe' ? 'left' : 'center'))
  if (a.forme === 'courbe') {
    x.lineWidth = 5
    x.lineJoin = x.lineCap = 'round'
    for (const s of series) {
      x.strokeStyle = x.fillStyle = teinter(s.teinte)
      x.beginPath()
      s.valeurs.forEach((v, i) => v !== null && (s.valeurs[i - 1] == null ? x.moveTo(px(i), py(v)) : x.lineTo(px(i), py(v))))
      x.stroke()
      s.valeurs.forEach((v, i) => {
        if (v === null || s.valeurs[i - 1] != null || s.valeurs[i + 1] != null) return
        x.beginPath()
        x.arc(px(i), py(v), 8, 0, 7)
        x.fill()
      })
    }
    return
  }
  const l = large / n * 0.76
  a.noms.forEach((_, k) => {
    let pose = 0
    series.forEach((s, i) => {
      const v = s.valeurs[k]
      if (!v) return
      const de = empile ? pose : Math.min(0, v), a_ = empile ? pose += v : Math.max(0, v), bande = l / (empile ? 1 : epais)
      x.fillStyle = teinter(s.teinte)
      x.fillRect(px(k) - l / 2 + (empile ? 0 : i * bande), py(a_), Math.max(1, bande - (empile ? 0 : 1)), Math.max(1, py(de) - py(a_) - (empile ? 2 : 0)))
    })
  })
}

const nomFichier = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60)

/** Dessine puis télécharge l'image. */
export async function telechargerAffiche(titre: string, detail: string, a: Affiche) {
  // Une police pas encore lue serait remplacée par celle du système.
  await Promise.all([document.fonts.load(`700 50px ${TITRES}`), document.fonts.load(`26px ${TEXTE}`), document.fonts.load(`600 26px ${TEXTE}`)])
  const toile = Object.assign(document.createElement('canvas'), { width: LARGEUR, height: HAUTEUR })
  dessinerAffiche(toile.getContext('2d')!, titre, detail, a)
  const image = await new Promise<Blob | null>(fini => toile.toBlob(fini, 'image/png'))
  if (!image) throw new Error('image')
  const href = URL.createObjectURL(image)
  Object.assign(document.createElement('a'), { href, download: `tamis-${nomFichier(titre)}.png` }).click()
  setTimeout(() => URL.revokeObjectURL(href), 10_000)
}

/** Fichier, filtres et nombre de lignes, en une ligne. */
export const sourceDe = (fichier: string, filtres: string[], lignes: number) =>
  `${fichier}, ${nombre(lignes)}\u00a0lignes${filtres.length ? `. ${filtres.join(', ')}` : ''}`
