/* Trois mesures en volume. La scène s'ouvre exactement sur le nuage à plat, puis la profondeur se déplie.
   De face, de dessus et de côté, la perspective disparaît : chaque vue redevient un graphique à plat, juste. Ne dessine que quand quelque chose bouge. */
import {
  BufferAttribute, BufferGeometry, Color, DirectionalLight, DynamicDrawUsage, HemisphereLight, IcosahedronGeometry, InstancedMesh,
  LineBasicMaterial, LineSegments, Matrix4, MeshStandardMaterial, PerspectiveCamera, Scene, Vector3, WebGLRenderer,
} from 'three'

/** Place de 0 à 1 sur chaque mesure ; « garde » est faux hors de la sélection, « vide » vrai s'il manque une valeur. */
export interface Point { x: number, y: number, z: number, perte: boolean, garde: boolean, vide: boolean }
export type VuePlate = 'volume' | 'face' | 'dessus' | 'cote'
export type Axe = 'x' | 'y' | 'z'
export interface Options {
  toile: HTMLCanvasElement
  /** Pour chaque axe : le nom, la plus petite et la plus grande graduation, posés dans l'image en vrai texte. */
  noms: Record<Axe, HTMLElement[]>
  taille: number
  calme: boolean
  /** Après chaque image : l'orientation, et la place du point lu. */
  image: (vue: VuePlate | null, lu: { x: number, y: number } | null) => void
}

export const ANGLES: Record<VuePlate, [number, number]> = { volume: [0.62, 0.36], face: [0, 0], dessus: [0, Math.PI / 2], cote: [Math.PI / 2, 0] }
const DUREE = 1700
const douce = (k: number) => k < 0.5 ? 4 * k ** 3 : 1 - (2 - 2 * k) ** 3 / 2
const TRAITS = 5

export function creerNuage(o: Options) {
  const rendu = new WebGLRenderer({ canvas: o.toile, antialias: true, alpha: true, powerPreference: 'low-power' })
  const scene = new Scene(), camera = new PerspectiveCamera(20, 1, 1, 100)
  const soleil = new DirectionalLight('#ffffff', 1.7)
  scene.add(new HemisphereLight('#ffffff', '#9aa3e8', 2.3), soleil)

  const couleurs = { s1: new Color(), s2: new Color(), surface: new Color(), trait: new Color(), encre: new Color() }
  const lireCouleurs = () => {
    const ctx = document.createElement('canvas').getContext('2d')!
    for (const [nom, c] of Object.entries(couleurs)) {
      o.toile.style.color = `var(--${nom === 'surface' ? 'fond' : nom})`
      ctx.fillStyle = getComputedStyle(o.toile).color
      c.set(String(ctx.fillStyle))
    }
  }

  let points: Point[] = [], grains: InstancedMesh | undefined
  let vu = new Float32Array(0), but = vu, depart = vu // x, y, z, taille, rouge, vert, bleu
  const PAS = 7
  const boule = new IcosahedronGeometry(0.5, 2), matiere = new MeshStandardMaterial({ roughness: 0.55 })

  /* Trois parois quadrillées, puis les trois traits qui mènent du point lu à ses valeurs. */
  const grille = new LineSegments(new BufferGeometry(), new LineBasicMaterial({ transparent: true }))
  grille.geometry.setAttribute('position', new BufferAttribute(new Float32Array(3 * 2 * (TRAITS + 1) * 6), 3))
  const guide = new LineSegments(new BufferGeometry(), new LineBasicMaterial())
  guide.geometry.setAttribute('position', new BufferAttribute(new Float32Array(18), 3))
  grille.frustumCulled = guide.frustumCulled = false
  scene.add(grille, guide)

  let l = 1, h = 1, lacet = 0, tangage = 0, pli = 0 // pli : 0 à plat, 1 en volume
  let cible: VuePlate | null = null
  let demande = 0, arrete = false, actif: number | null = null
  /* Deux mouvements indépendants : la caméra et les points. Chacun repart de l'état affiché. */
  let camera0 = [0, 0, 0], camera1 = [0, 0, 0], debutCamera = -1, debutPoints = -1, dureePoints = 1100
  let fini: (() => void) | undefined
  const dims = new Vector3(), m4 = new Matrix4(), v3 = new Vector3(), w3 = new Vector3()

  const place = (i: number, dans: Vector3) => dans.set((vu[i * PAS]! - 0.5) * dims.x, (vu[i * PAS + 1]! - 0.5) * dims.y, (0.5 - vu[i * PAS + 2]!) * dims.z)
  const ecran = (v: Vector3) => {
    v.project(camera)
    return { x: (v.x + 1) / 2 * l, y: (1 - v.y) / 2 * h }
  }

  function parois(sx: number, sz: number) {
    const p = grille.geometry.attributes.position as BufferAttribute, { x, y, z } = dims
    let n = 0
    const trait = (a: number[], b: number[]) => {
      p.setXYZ(n++, a[0]!, a[1]!, a[2]!)
      p.setXYZ(n++, b[0]!, b[1]!, b[2]!)
    }
    for (let i = 0; i <= TRAITS; i++) {
      const k = i / TRAITS - 0.5
      trait([k * x, -y / 2, -z / 2], [k * x, -y / 2, z / 2])
      trait([-x / 2, -y / 2, k * z], [x / 2, -y / 2, k * z])
      trait([k * x, -y / 2, -sz * z / 2], [k * x, y / 2, -sz * z / 2])
      trait([-x / 2, k * y, -sz * z / 2], [x / 2, k * y, -sz * z / 2])
      trait([-sx * x / 2, -y / 2, k * z], [-sx * x / 2, y / 2, k * z])
      trait([-sx * x / 2, k * y, -z / 2], [-sx * x / 2, k * y, z / 2])
    }
    p.needsUpdate = true
    // Le quadrillage à plat est déjà dans la page : celui du volume n'apparaît qu'avec la profondeur.
    grille.material.opacity = pli
    grille.material.color.copy(couleurs.trait)
  }

  function etiqueter(sx: number, sz: number) {
    const { x, y, z } = dims, centre = ecran(v3.set(0, 0, 0))
    const bords: Record<Axe, [Vector3, Vector3]> = {
      x: [new Vector3(-x / 2, -y / 2, sz * z / 2), new Vector3(x / 2, -y / 2, sz * z / 2)],
      z: [new Vector3(sx * x / 2, -y / 2, z / 2), new Vector3(sx * x / 2, -y / 2, -z / 2)],
      y: [new Vector3(-sx * x / 2, -y / 2, sz * z / 2), new Vector3(-sx * x / 2, y / 2, sz * z / 2)],
    }
    for (const axe of ['x', 'y', 'z'] as const) {
      const [a, b] = bords[axe].map(p => ecran(p)) as [{ x: number, y: number }, { x: number, y: number }]
      const long = Math.hypot(b.x - a.x, b.y - a.y) || 1, mx = (a.x + b.x) / 2 - centre.x, my = (a.y + b.y) / 2 - centre.y
      // Vers l'extérieur du volume, perpendiculairement au bord.
      let nx = -(b.y - a.y) / long, ny = (b.x - a.x) / long
      if (nx * mx + ny * my < 0) [nx, ny] = [-nx, -ny]
      const force = pli * Math.min(1, Math.max(0, (long - 40) / 50)) // un axe vu par le bout s'efface
      o.noms[axe].forEach((el, i) => {
        const p = i === 0 ? { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 } : i === 1 ? { x: a.x + (b.x - a.x) * 0.06, y: a.y + (b.y - a.y) * 0.06 } : { x: a.x + (b.x - a.x) * 0.94, y: a.y + (b.y - a.y) * 0.94 }
        const loin = i ? 6 : 26
        el.style.opacity = String(force)
        el.style.transform = `translate(${p.x + nx * loin}px, ${p.y + ny * loin}px) translate(${(nx * 50 - 50).toFixed(1)}%, ${(ny * 50 - 50).toFixed(1)}%)`
      })
    }
  }

  function dessiner() {
    const cote = Math.min(l * 0.6, h * 0.84)
    dims.set(l + (cote - l) * pli, h + (h * 0.56 - h) * pli, cote * pli)
    // La perspective n'existe qu'en biais : de face, de dessus et de côté, les distances sont exactes.
    const biais = Math.min(1, Math.hypot(Math.sin(2 * lacet) * Math.cos(tangage), Math.sin(2 * tangage)))
    camera.fov = 1 + 25 * biais * pli
    const loin = h / 2 / Math.tan(camera.fov * Math.PI / 360)
    camera.near = Math.max(1, loin - l - h)
    camera.far = loin + l + h
    camera.position.set(Math.sin(lacet) * Math.cos(tangage), Math.sin(tangage), Math.cos(lacet) * Math.cos(tangage)).multiplyScalar(loin)
    // Vue de dessus, « haut » serait indéfini : la profondeur monte dans l'image.
    camera.up.set(-Math.sin(lacet) * Math.sin(tangage), Math.cos(tangage), -Math.cos(lacet) * Math.sin(tangage))
    camera.lookAt(0, 0, 0)
    camera.zoom = 1
    camera.clearViewOffset()
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()
    // Le volume remplit l'espace, quel que soit l'angle, et laisse la place des noms autour.
    let [gauche, droite, haut, bas] = [Infinity, -Infinity, Infinity, -Infinity]
    for (let i = 0; i < 8; i++) {
      const c = ecran(v3.set((i & 1 ? 0.5 : -0.5) * dims.x, (i & 2 ? 0.5 : -0.5) * dims.y, (i & 4 ? 0.5 : -0.5) * dims.z))
      gauche = Math.min(gauche, c.x)
      droite = Math.max(droite, c.x)
      haut = Math.min(haut, c.y)
      bas = Math.max(bas, c.y)
    }
    // Sur téléphone, le plus long nom décide, et la colonne des graduations à plat, vide ici, sert aussi.
    const petit = l < 560, nomLong = petit ? Math.max(...Object.values(o.noms).map(n => n[0]!.offsetWidth)) : 0
    const marge = petit ? Math.max(92, 2 * nomLong - 12) : 170, zoom = 1 + (Math.min((l - marge) / (droite - gauche), (h - 96) / (bas - haut)) - 1) * pli
    camera.zoom = zoom
    camera.setViewOffset(l, h, ((gauche + droite) / 2 - l / 2) * zoom * pli + (petit ? 19 : 0) * pli, ((haut + bas) / 2 - h / 2) * zoom * pli + 18 * pli, l, h)
    camera.updateProjectionMatrix()
    soleil.position.copy(camera.position).normalize().add(v3.set(-0.5, 0.9, 0))

    const sx = Math.sin(lacet) >= 0 ? 1 : -1, sz = Math.cos(lacet) >= 0 ? 1 : -1
    if (grains) {
      const c = grains.instanceColor!.array as Float32Array
      for (let i = 0; i < points.length; i++) {
        place(i, v3)
        const t = vu[i * PAS + 3]! * o.taille / camera.zoom * (1 + 0.25 * pli) * (i === actif ? 1.7 : 1)
        grains.setMatrixAt(i, m4.makeScale(t, t, t).setPosition(v3))
        for (let n = 0; n < 3; n++) c[i * 3 + n] = vu[i * PAS + 4 + n]!
      }
      grains.instanceMatrix.needsUpdate = grains.instanceColor!.needsUpdate = true
    }
    parois(sx, sz)
    let lu: { x: number, y: number } | null = null
    guide.visible = actif !== null && actif < points.length
    if (guide.visible) {
      const p = guide.geometry.attributes.position as BufferAttribute
      place(actif!, v3)
      ;[[v3.x, -dims.y / 2, v3.z], [-sx * dims.x / 2, v3.y, v3.z], [v3.x, v3.y, -sz * dims.z / 2]].forEach((b, i) => {
        p.setXYZ(i * 2, v3.x, v3.y, v3.z)
        p.setXYZ(i * 2 + 1, b[0]!, b[1]!, b[2]!)
      })
      p.needsUpdate = true
      guide.material.color.copy(couleurs.encre)
      lu = ecran(w3.copy(v3))
    }
    etiqueter(sx, sz)
    rendu.render(scene, camera)
    o.image(debutCamera < 0 ? cible : null, lu)
  }

  function image(t: number) {
    demande = 0
    if (arrete) return
    if (debutCamera >= 0) {
      debutCamera ||= t
      const k = o.calme ? 1 : Math.min(1, (t - debutCamera) / DUREE), e = douce(k)
      ;[lacet, tangage, pli] = camera0.map((v, i) => v + (camera1[i]! - v) * e) as [number, number, number]
      if (k === 1) debutCamera = -1
    }
    if (debutPoints >= 0) {
      debutPoints ||= t
      const k = o.calme ? 1 : Math.min(1, (t - debutPoints) / dureePoints), e = douce(k)
      for (let i = 0; i < vu.length; i++) vu[i] = depart[i]! + (but[i]! - depart[i]!) * e
      if (k === 1) debutPoints = -1
    }
    dessiner()
    if (debutCamera >= 0 || debutPoints >= 0) demander()
    if (debutCamera < 0) {
      fini?.()
      fini = undefined
    }
  }
  const demander = () => {
    if (!demande && !arrete) demande = requestAnimationFrame(image)
  }
  function viser(suite: [number, number, number]) {
    camera0 = [lacet, tangage, pli]
    // Le chemin le plus court autour du volume.
    const tour = 2 * Math.PI, ecart = ((suite[0] - lacet) % tour + tour * 1.5) % tour - Math.PI
    camera1 = [lacet + ecart, suite[1], suite[2]]
    debutCamera = 0
    demander()
  }
  const calculer = () => {
    but = new Float32Array(points.length * PAS)
    const c = new Color()
    points.forEach((p, i) => {
      c.copy(p.perte ? couleurs.s2 : couleurs.s1)
      if (!p.garde) c.lerp(couleurs.surface, 0.84)
      but.set([p.x, p.y, p.z, p.vide ? 0 : p.garde ? 1 : 0.6, c.r, c.g, c.b], i * PAS)
    })
  }

  lireCouleurs()
  return {
    placer(suite: Point[]) {
      const neuf = suite.length !== points.length
      points = suite
      calculer()
      if (neuf) {
        if (grains) {
          scene.remove(grains)
          grains.dispose()
        }
        grains = new InstancedMesh(boule, matiere, points.length)
        grains.instanceMatrix.setUsage(DynamicDrawUsage)
        grains.setColorAt(0, new Color())
        grains.frustumCulled = false
        scene.add(grains)
        vu = but.slice()
      }
      else {
        depart = vu.slice()
        debutPoints = 0
        dureePoints = 1100
      }
      demander()
    },
    dimensionner(large: number, haut: number) {
      l = large || 1
      h = haut || 1
      rendu.setPixelRatio(Math.min(2, devicePixelRatio || 1))
      rendu.setSize(l, h, false)
      camera.aspect = l / h
      demander()
    },
    /** Une orientation précise. La première déplie la profondeur. */
    orienter(v: VuePlate) {
      cible = v
      viser([...ANGLES[v], 1])
    },
    /** Referme la profondeur et revient au nuage à plat. */
    fermer: () => new Promise<void>((suite) => {
      cible = null
      fini = suite
      viser([0, 0, 0])
    }),
    tourner(dx: number, dy: number) {
      cible = null
      debutCamera = -1
      pli = 1
      lacet += dx
      tangage = Math.min(Math.PI / 2, Math.max(0, tangage + dy))
      demander()
    },
    pivoter(angle: number) {
      cible = null
      viser([lacet + angle, Math.min(0.6, Math.max(0.25, tangage)), 1])
    },
    survoler(i: number | null) {
      if (i === actif) return
      actif = i
      demander()
    },
    /** Le point gardé le plus proche du pointeur. */
    trouver(x: number, y: number, marge: number): number | null {
      let mieux = marge, trouve: number | null = null
      points.forEach((p, i) => {
        if (!p.garde || p.vide) return
        const e = ecran(place(i, v3)), d = Math.hypot(e.x - x, e.y - y)
        if (d < mieux) [mieux, trouve] = [d, i]
      })
      return trouve
    },
    recolorer() {
      lireCouleurs()
      calculer()
      vu = but.slice()
      debutPoints = -1
      demander()
    },
    detruire() {
      arrete = true
      cancelAnimationFrame(demande)
      fini?.()
      grains?.dispose()
      boule.dispose()
      matiere.dispose()
      for (const x of [grille, guide]) {
        x.geometry.dispose()
        x.material.dispose()
      }
      rendu.dispose()
    },
  }
}
