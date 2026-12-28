/* L'essentiel d'une analyse sur une seule image, à envoyer dans une conversation WhatsApp. Dessinée ici : rien ne part vers un serveur. */
import { couper } from './affiche.ts'
import { nombre } from './nombres.ts'
import { SITE } from './site.ts'
import type { Resultat } from './types.ts'

export const IMAGE = { l: 1080, h: 1350 }
const TITRES = '"Tamis Titres", sans-serif', TEXTE = '"Atkinson Hyperlegible Next Variable", sans-serif'
const NIVEAU = { high: ['Confiance élevée', '#d8f24a'], medium: ['Confiance moyenne', '#aab1ff'], low: ['Confiance faible', '#8d95d6'] } as const

/** Coupe un texte en lignes. La dernière finit par « … » s'il en reste. */
export function couperEnLignes(texte: string, large: number, max: number, mesurer: (t: string) => number): string[] {
  const lignes: string[] = []
  let reste = texte.split(/[ \n]+/).filter(Boolean)
  while (reste.length && lignes.length < max) {
    let n = 1
    while (n < reste.length && mesurer(reste.slice(0, n + 1).join(' ')) <= large) n++
    const derniere = lignes.length === max - 1
    lignes.push(couper((derniere ? reste : reste.slice(0, n)).join(' '), large, mesurer))
    reste = derniere ? [] : reste.slice(n)
  }
  return lignes
}

export function dessinerResume(x: CanvasRenderingContext2D, res: Resultat, adresse: string) {
  const M = 72, large = IMAGE.l - 2 * M
  const mesurer = (t: string) => x.measureText(t).width
  const police = (p: string, c: string) => {
    x.font = p
    x.fillStyle = c
  }
  /** Écrit un paragraphe et rend la hauteur atteinte. */
  const ecrire = (t: string, px: number, py: number, l: number, max: number, pas: number) => {
    const lignes = couperEnLignes(t, l, max, mesurer)
    lignes.forEach((ligne, i) => x.fillText(ligne, px, py + i * pas))
    return py + lignes.length * pas
  }
  x.fillStyle = '#1f2780'
  x.fillRect(0, 0, IMAGE.l, IMAGE.h)
  const lueur = x.createRadialGradient(900, 80, 0, 900, 80, 900)
  lueur.addColorStop(0, '#4a57d6')
  lueur.addColorStop(1, '#4a57d600')
  x.fillStyle = lueur
  x.fillRect(0, 0, IMAGE.l, IMAGE.h)
  x.textAlign = 'left'
  x.textBaseline = 'alphabetic'
  // Les neuf grains du logo.
  for (let i = 0; i < 9; i++) {
    x.fillStyle = i === 4 ? '#d8f24a' : '#fff'
    x.beginPath()
    x.arc(M + 9 + i % 3 * 22, 74 + Math.floor(i / 3) * 22, 9, 0, 7)
    x.fill()
  }
  police(`700 42px ${TITRES}`, '#fff')
  x.fillText('Tamis', M + 86, 111)

  police(`800 62px ${TITRES}`, '#fff')
  let y = ecrire(res.objective || 'Ce que disent ces données', M, 226, large, 3, 68) - 26
  police(`30px ${TEXTE}`, '#d3d8ff')
  y = ecrire(`${nombre(res.rows)} lignes propres, qualité ${nombre(res.quality.after.score)} sur 100`, M, y + 22, large, 1, 40)

  const decisions = res.decisions.slice(0, 3), bas = IMAGE.h - 128
  if (!decisions.length) {
    police(`600 40px ${TEXTE}`, '#fff')
    ecrire(res.message ?? 'Aucune décision assez sûre dans ces données.', M, y + 70, large, 8, 54)
  }
  const ecart = 22, haut = y + 8, h = Math.min(300, (bas - haut - ecart * (decisions.length - 1)) / Math.max(1, decisions.length))
  decisions.forEach((d, i) => {
    const py = haut + i * (h + ecart), [mot, teinte] = NIVEAU[d.confidence], lignes = h > 250 ? 2 : 1
    x.fillStyle = '#ffffff1c'
    x.beginPath()
    x.roundRect(M, py, large, h, 26)
    x.fill()
    police(`700 38px ${TITRES}`, '#fff')
    const suite = ecrire(d.title, M + 34, py + 58, large - 68, 2, 44)
    police(`28px ${TEXTE}`, '#e6e8ff')
    ecrire(d.evidence, M + 34, suite + 6, large - 68, lignes + (suite - py < 110 ? 1 : 0), 37)
    x.fillStyle = teinte
    x.beginPath()
    x.arc(M + 44, py + h - 34, 9, 0, 7)
    x.fill()
    police(`600 25px ${TEXTE}`, '#fff')
    x.fillText(mot, M + 66, py + h - 25)
  })
  police(`26px ${TEXTE}`, '#d3d8ff')
  const plus = res.decisions.length - decisions.length
  x.fillText(couper(`${plus > 0 ? `Et ${plus} ${plus > 1 ? 'autres décisions' : 'autre décision'}. ` : ''}Source : ${res.source.name}`, large, mesurer), M, IMAGE.h - 78)
  police(`600 26px ${TEXTE}`, '#fff')
  x.fillText(`Analysé avec Tamis, ${adresse}`, M, IMAGE.h - 40)
}

/** L'image, prête à être montrée, partagée ou enregistrée. */
export async function creerResume(res: Resultat): Promise<File> {
  await Promise.all([`800 62px ${TITRES}`, `28px ${TEXTE}`, `600 26px ${TEXTE}`].map(p => document.fonts.load(p)))
  const toile = Object.assign(document.createElement('canvas'), { width: IMAGE.l, height: IMAGE.h })
  dessinerResume(toile.getContext('2d')!, res, SITE.replace('https://', ''))
  const image = await new Promise<Blob | null>(fini => toile.toBlob(fini, 'image/png'))
  if (!image) throw new Error('image')
  return new File([image], 'tamis-resume.png', { type: 'image/png' })
}
