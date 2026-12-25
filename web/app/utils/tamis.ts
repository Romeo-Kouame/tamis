/* Le tamis : des grains en désordre traversent une maille et se rangent en colonnes. */
interface Grain { x: number, y: number, r: number, c: string, carre: boolean, angle: number, v: number, ordre: number }
interface Range { x: number, y: number, dx: number, depart: number, c: string }

const COLONNES = [.3, .42, .36, .55, .5, .7, .62, 1, .8, .58, .46, .34]
const COULEURS = ['#aab1ff', '#7f89ee', '#ffffff', '#5c67d6']
const DUREE = 3.6
const lisse = (k: number) => 1 - (1 - k) ** 3

export function creerTamis(cv: HTMLCanvasElement, mode: 'accueil' | 'progres') {
  const cx = cv.getContext('2d')!
  const calme = matchMedia('(prefers-reduced-motion: reduce)')
  let w = 0, h = 0, maille = 0, pas = 0, raf = 0, debut = 0
  let haut: Grain[] = [], bas: Range[] = []
  let sx = -999, sy = -999, force = 0
  let montre = 0, cible = 0, large = false

  /* Zone du titre, où aucun grain ne doit gêner la lecture. */
  const cache = (x: number) => large && x < Math.max(w * .03, (w - Math.min(1520, Math.max(1160, w * .82))) / 2) + Math.max(590, w * .36)

  function mesurer() {
    w = cv.clientWidth
    h = cv.clientHeight
    if (!w || !h) return false
    const d = Math.min(2, devicePixelRatio || 1)
    cv.width = w * d
    cv.height = h * d
    cx.setTransform(d, 0, 0, d, 0, 0)
    large = mode === 'accueil' && innerWidth >= 900
    maille = large ? h * .69 : h * .42
    pas = w < 600 ? 13 : 18
    let graine = 7
    const alea = () => (graine = graine * 16807 % 2147483647) / 2147483647
    haut = []
    bas = []
    const n = w / (large ? 3.4 : 5)
    for (let i = 0; i < n; i++) {
      const g = { x: alea() * w, y: alea() ** .8 * (maille - 16), r: 2 + alea() * pas * .42, c: COULEURS[Math.floor(alea() * 4)]!, carre: alea() < .3, angle: alea() * 1.5, v: .4 + alea() * .6, ordre: alea() }
      if (!cache(g.x)) haut.push(g)
    }
    const nb = Math.floor(w / pas), rangs = Math.floor((h - maille - 34) / pas), l = nb / 12
    for (let i = 0; i < nb; i++) {
      const b = Math.min(11, Math.floor(i / l))
      if (i - Math.ceil(b * l) >= Math.floor(l) - 1 && l > 2) continue
      const m = Math.max(1, Math.round(COLONNES[b]! * rangs))
      for (let j = 0; j < m; j++)
        bas.push({ x: i * pas + pas / 2, y: h - pas / 2 - j * pas, dx: (alea() - .5) * 90, depart: j / rangs * 1.5 + alea() * .55, c: b === 7 ? '#d8f24a' : '#ffffff' })
    }
    return true
  }

  function rond(x: number, y: number, r: number, c: string) {
    cx.fillStyle = c
    cx.beginPath()
    cx.arc(x, y, r, 0, 7)
    cx.fill()
  }

  function dessiner(t: number, vibre: number) {
    cx.clearRect(0, 0, w, h)
    const p = Math.min(1, t / DUREE)
    for (const g of haut) {
      const k = mode === 'accueil' ? lisse(Math.min(1, t / (1 + g.v))) : 1
      // Pendant un vrai traitement, le dessus du tamis se vide au rythme de la progression.
      const taille = mode === 'progres' ? Math.min(1, Math.max(0, (g.ordre * .95 + .05 - p) * 12)) : 1
      if (!taille) continue
      let x = g.x, y = g.y - (1 - k) * (g.y + 60)
      if (cache(x)) continue
      const dx = x - sx, dy = y - sy, d = Math.hypot(dx, dy) || 1
      if (d < 120 && force > 0) {
        const u = (1 - d / 120) * 46 * force
        x += dx / d * u
        y = Math.min(maille - g.r, y + dy / d * u)
      }
      const r = g.r * taille
      if (g.carre) {
        cx.save()
        cx.translate(x, y)
        cx.rotate(g.angle * k)
        cx.fillStyle = g.c
        cx.fillRect(-r * .8, -r * .7, r * 1.7, r * 1.5)
        cx.restore()
      }
      else rond(x, y, r, g.c)
    }
    for (const g of bas) {
      const e = (t - .35 - g.depart) / .95
      if (e <= 0) continue
      const k = Math.min(1, e)
      rond(g.x + g.dx * (1 - Math.min(1, k * 1.25)) ** 2, maille + 8 + (g.y - maille - 8) * k * k, pas * .37 * (.55 + .45 * Math.min(1, k * 3)), g.c)
    }
    cx.fillStyle = '#14173a'
    cx.fillRect(0, maille, w, 16)
    cx.strokeStyle = '#aab1ff'
    cx.lineWidth = 1.6
    cx.beginPath()
    for (let q = -6; q < w + 10; q += 10) {
      cx.moveTo(q + vibre, maille)
      cx.lineTo(q + 8 + vibre, maille + 16)
      cx.moveTo(q + 8 + vibre, maille)
      cx.lineTo(q + vibre, maille + 16)
    }
    cx.stroke()
  }

  function image(maintenant: number) {
    force = Math.max(0, force - .02)
    let t: number, continuer: boolean, vibre = 0
    if (mode === 'accueil') {
      t = (maintenant - debut) / 1000
      continuer = t < DUREE
      if (t < 2.6) vibre = Math.sin(t * 34) * 1.6 * (1 - t / 2.6)
    }
    else {
      montre += (cible - montre) * .09
      continuer = Math.abs(cible - montre) > .002
      if (!continuer) montre = cible
      else vibre = Math.sin(maintenant * .034) * 1.2
      t = montre * DUREE
    }
    dessiner(t, vibre)
    raf = continuer || force > 0 ? requestAnimationFrame(image) : 0
  }
  const relancer = () => {
    if (!raf && w) raf = requestAnimationFrame(image)
  }
  const arreter = () => {
    cancelAnimationFrame(raf)
    raf = 0
  }

  return {
    jouer() {
      arreter()
      if (!mesurer()) return
      if (calme.matches) return dessiner(99, 0)
      debut = performance.now()
      relancer()
    },
    /* Après un changement de taille : même état, sans rejouer. */
    recaler() {
      arreter()
      if (!mesurer()) return
      debut = -1e6
      dessiner(mode === 'accueil' ? 99 : montre * DUREE, 0)
      if (mode === 'progres') relancer()
    },
    progresser(p: number) {
      cible = p
      if (p === 0) montre = 0
      if (calme.matches) {
        montre = p
        if (w) dessiner(p * DUREE, 0)
      }
      else relancer()
    },
    ecarter(x: number, y: number) {
      if (calme.matches) return
      sx = x
      sy = y
      force = 1
      relancer()
    },
    arreter,
  }
}
