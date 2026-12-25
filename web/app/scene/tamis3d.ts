/* Le tamis en volume. Chargé à part, seulement si le navigateur sait l'afficher. Ne dessine que quand quelque chose bouge. */
import {
  Box3, BoxGeometry, Color, CylinderGeometry, DirectionalLight, DoubleSide, DynamicDrawUsage, Group, HemisphereLight,
  IcosahedronGeometry, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial, PerspectiveCamera,
  PlaneGeometry, type Ray, Raycaster, Scene, ShadowMaterial, TorusGeometry, Vector2, Vector3, WebGLRenderer,
} from 'three'
import { type Grain, type Groupe3D, RAYON_TAMIS, ranger, SOL, verser } from '~/utils/grains'
import { souffler } from '~/utils/volume'

export interface Options {
  toile: HTMLCanvasElement
  etiquettes: HTMLElement
  grains: Grain[]
  doublons: number
  produits: string[]
  mois: string[]
  /** Produit placé au premier rang de la dernière vue. */
  devant: number
  /** Vrai si la marge du groupe est négative. */
  negatif: (produit: number, mois: number) => boolean
  calme: boolean
  /** Texte à côté de la scène ; sinon il est au-dessus. */
  cote: () => boolean
  /** Bas du texte de chaque étape, en part de la hauteur de l'image. */
  basTexte: () => number[]
  affichee: () => void
  echec: () => void
}

/** Point visé, direction de la caméra, largeur et hauteur à faire tenir dans l'image. */
const VUES = [
  { vise: [0, 1.5, 0], dir: [0, 0.5, 1], l: 25, h: 15 },
  { vise: [0, -6.5, 0], dir: [0.3, 0.52, 1], l: 27, h: 25 },
  { vise: [0, -15.5, 0], dir: [0.24, 0.34, 1], l: 40, h: 16 },
  { vise: [0, -17.5, 0.5], dir: [-0.46, 0.8, 1], l: 45, h: 25 },
] as const
const INTRO = 2.8
/** Plus petit, plus lent : une étape se déroule en deux secondes environ, même si le lecteur défile d'un coup. */
const RAPPEL = 2.7

/** Se construit par étapes, en rendant la main entre chacune : la page reste utilisable pendant ce temps. */
export async function creerScene(o: Options) {
  const rendu = new WebGLRenderer({ canvas: o.toile, antialias: true, alpha: true, powerPreference: 'low-power' })
  const petit = matchMedia('(max-width: 899px)').matches
  let finesse = Math.min(devicePixelRatio, petit ? 1.5 : 2)
  rendu.shadowMap.enabled = true
  await souffler()

  const scene = new Scene(), camera = new PerspectiveCamera(30, 1, 1, 400)
  scene.add(new HemisphereLight('#ffffff', '#5a66d8', 2.1))
  const soleil = new DirectionalLight('#ffffff', 2.6)
  soleil.position.set(-14, 34, 20)
  soleil.target.position.set(0, -12, 0)
  soleil.castShadow = true
  soleil.shadow.mapSize.setScalar(petit ? 1024 : 2048)
  Object.assign(soleil.shadow.camera, { left: -26, right: 26, top: 26, bottom: -26, near: 1, far: 90 })
  soleil.shadow.normalBias = 0.06
  scene.add(soleil, soleil.target)

  const sol = new Mesh(new PlaneGeometry(160, 160), new ShadowMaterial({ color: '#080c3a', opacity: 0.42 }))
  sol.rotation.x = -Math.PI / 2
  sol.position.y = SOL
  sol.receiveShadow = true
  scene.add(sol)

  /* Le tamis : un cercle de métal clair et une maille faite de fils. */
  const tamis = new Group()
  const metal = new MeshStandardMaterial({ color: '#c6cbff', roughness: 0.35, metalness: 0.15, side: DoubleSide, transparent: true })
  const cercle = new Mesh(new CylinderGeometry(RAYON_TAMIS, RAYON_TAMIS, 1.9, 96, 1, true), metal)
  cercle.position.y = 0.25
  const bords = [1.2, -0.7].map((y) => {
    const bord = new Mesh(new TorusGeometry(RAYON_TAMIS, 0.17, 10, 96), metal)
    bord.rotation.x = Math.PI / 2
    bord.position.y = y
    return bord
  })
  const pas = 1.28, moitie = Math.floor(RAYON_TAMIS / pas), fils = new InstancedMesh(new BoxGeometry(1, 0.09, 0.09), metal, (moitie * 2 + 1) * 2)
  const m4 = new Matrix4(), tourne = new Matrix4().makeRotationY(Math.PI / 2)
  for (let i = -moitie, k = 0; i <= moitie; i++) {
    const long = 2 * Math.sqrt(RAYON_TAMIS ** 2 - (i * pas) ** 2)
    m4.makeScale(long, 1, 1).setPosition(0, 0, i * pas)
    fils.setMatrixAt(k++, m4)
    fils.setMatrixAt(k++, m4.premultiply(tourne))
  }
  tamis.add(cercle, ...bords, fils)
  scene.add(tamis)
  await souffler()

  /* Les grains. */
  const { tas, chute } = verser(o.grains.length, o.doublons)
  await souffler()
  const range = ranger(o.grains, o.produits.length, o.mois.length, o.devant, o.doublons)
  await souffler()
  const poses = [tas, chute, range.produits, range.mois], total = tas.length / 4
  const grains = new InstancedMesh(new IcosahedronGeometry(0.5, petit ? 2 : 3), new MeshStandardMaterial({ roughness: 0.42 }), total)
  grains.instanceMatrix.setUsage(DynamicDrawUsage)
  grains.castShadow = grains.receiveShadow = true
  grains.frustumCulled = false
  scene.add(grains)
  await souffler()

  const BRUT = new Color('#7f89e6'), PROPRE = new Color('#b4bbff'), ECARTE = new Color('#ff8a4c')
  const teintes = [0, 1, 2, 3].map(() => new Float32Array(total * 3))
  const retard = new Float32Array(total), alea = new Float32Array(total)
  for (let i = 0; i < total; i++) {
    const g = o.grains[i], r = Math.abs(Math.sin(i * 12.9898) * 43758.5453) % 1
    alea[i] = r
    retard[i] = Math.min(1, tas[i * 4 + 1]! / 7 * 0.7 + r * 0.3)
    const teinte = [BRUT, g ? PROPRE : ECARTE, g ? PROPRE : ECARTE, !g || o.negatif(g.produit, g.mois) ? ECARTE : PROPRE]
    teinte.forEach((c, e) => (e ? c : c.clone().offsetHSL(0, 0, (r - 0.5) * 0.14)).toArray(teintes[e]!, i * 3))
  }
  const couleur = new Color()
  for (let i = 0; i < total; i++) grains.setColorAt(i, couleur.fromArray(teintes[0]!, i * 3))

  /* Noms posés dans l'image, en vrai texte. */
  const noms: { el: HTMLElement, ou: Vector3, etape: number, ancre: string }[] = []
  const nommer = (texte: string, ou: Vector3, etape: number, ancre: string, classe = '') => {
    const el = document.createElement('span')
    el.textContent = texte
    el.className = classe
    o.etiquettes.append(el)
    noms.push({ el, ou, etape, ancre })
  }
  // Sur téléphone, le premier mot suffit et évite que les noms se chevauchent.
  const nom = (p: number) => petit ? o.produits[p]!.split(' ')[0]! : o.produits[p]!
  for (const g of range.parProduit) nommer(nom(g.produit), new Vector3(g.x, SOL, 3.6), 2, '-50%, 0')
  for (const g of range.parMois) {
    if (g.mois === 0) nommer(nom(g.produit), new Vector3(g.x - 1.8, SOL, g.z), 3, '-100%, -50%', g.produit === o.devant ? 'fort' : '')
    if (g.produit === o.devant) nommer(o.mois[g.mois!]!, new Vector3(g.x, SOL, g.z + 2.2), 3, '-50%, 0', g.mois! % 11 ? 'secondaire' : '')
  }

  let largeur = 1, hauteur = 1, cible = 0, p = 0, elan = 0, avant = 0, demande = 0, arrete = false, pret = false
  let intro = o.calme ? INTRO : 0, lentes = 0, mesurees = 0
  const penche = new Vector2(), voulu = new Vector2()
  const a = new Vector3(), b = new Vector3(), pos = new Vector3(), vise = new Vector3()
  const douce = (u: number) => u * u * (3 - 2 * u)

  let cote = false, bas: number[] = []
  /* Haut et bas de la place libre sous le texte. Au premier écran, le menu pousse l'image vers le bas. */
  const zone = (e: number): [number, number] => {
    // Sur un écran très court, la scène dépasse en bas plutôt que de passer sous le texte.
    const debut = (bas[e] ?? 0.45) + 0.02
    return [debut, Math.max(debut + 0.3, e ? 0.96 : 0.88)]
  }
  function cadrer(e: number, dans: Vector3) {
    const v = VUES[e]!, tan = Math.tan(camera.fov * Math.PI / 360)
    // Le texte occupe une partie de l'image : seul le reste compte pour cadrer.
    const libreL = cote ? 0.54 : 0.94, libreH = cote ? 0.86 : zone(e)[1] - zone(e)[0]
    const recul = Math.max(v.h / (2 * tan * libreH), v.l / (2 * tan * libreL * largeur / hauteur))
    return dans.set(v.dir[0], v.dir[1], v.dir[2]).normalize().multiplyScalar(recul)
  }

  /* Le groupe sous le pointeur s'éclaire. */
  let vif: Groupe3D | null = null
  const eclaire = (i: number) => {
    const g = o.grains[i]
    return !!vif && !!g && g.produit === vif.produit && (vif.mois === null || vif.mois === g.mois)
  }
  function placer() {
    const s = Math.min(2, Math.floor(p)), u = p - s, de = poses[s]!, vers = poses[s + 1]!, c0 = teintes[s]!, c1 = teintes[s + 1]!
    const m = grains.instanceMatrix.array as Float32Array, c = grains.instanceColor!.array as Float32Array
    // Le geste du tamiseur : le tamis va et vient pendant que les grains passent, et s'arrête avec eux.
    const secousse = s === 0 ? Math.sin(u * Math.PI) * Math.sin(u * 34) * 0.75 : 0
    tamis.position.x = secousse
    tamis.rotation.z = -secousse * 0.02
    for (let i = 0; i < total; i++) {
      const j = i * 4, d = s === 0 ? retard[i]! : alea[i]!, k = douce(Math.min(1, Math.max(0, (u * 2.1 - d * 1.1))))
      let naissance = 1
      let y = de[j + 1]! + (vers[j + 1]! - de[j + 1]!) * k
      if (s === 2) y += Math.sin(k * Math.PI) * (2 + d * 5)
      if (intro < INTRO && s === 0) {
        const t = Math.min(1, Math.max(0, (intro - retard[i]! * 1.6) / 1.2))
        // Sur téléphone, les grains naissent juste au-dessus du tamis : ils ne passent pas derrière le texte.
        y += (petit ? 3 : 24) * (1 - t * t)
        if (petit) naissance = Math.min(1, t * 3)
      }
      const taille = (de[j + 3]! + (vers[j + 3]! - de[j + 3]!) * k) * naissance, q = i * 16
      m[q] = m[q + 5] = m[q + 10] = taille
      m[q + 12] = de[j]! + (vers[j]! - de[j]!) * k + secousse * (o.grains[i] ? 1 - k : 1)
      m[q + 13] = y
      m[q + 14] = de[j + 2]! + (vers[j + 2]! - de[j + 2]!) * k
      const blanc = vif && eclaire(i) ? 0.6 : 0
      for (let n = i * 3; n < i * 3 + 3; n++) {
        const base = c0[n]! + (c1[n]! - c0[n]!) * k
        c[n] = base + (1 - base) * blanc
      }
    }
    grains.instanceMatrix.needsUpdate = grains.instanceColor!.needsUpdate = true

    const leve = Math.min(1, Math.max(0, (p - 1) * 1.6))
    tamis.position.y = leve * 9
    metal.opacity = 1 - leve
    tamis.visible = leve < 1

    cadrer(s, a)
    cadrer(s + 1, b)
    const e = douce(u)
    if (!cote) {
      const [z0, z1] = [zone(s), zone(s + 1)], milieu = (z0[0] + z0[1]) / 2 * (1 - e) + (z1[0] + z1[1]) / 2 * e
      camera.setViewOffset(largeur, hauteur, 0, (0.5 - milieu) * hauteur, largeur, hauteur)
    }
    pos.lerpVectors(a, b, e)
    vise.set(0, VUES[s]!.vise[1] + (VUES[s + 1]!.vise[1] - VUES[s]!.vise[1]) * e, 0)
    const cos = Math.cos(penche.x * 0.1), sin = Math.sin(penche.x * 0.1)
    camera.position.set(pos.x * cos + pos.z * sin, pos.y * (1 - penche.y * 0.12), pos.z * cos - pos.x * sin).add(vise)
    camera.lookAt(vise)
    camera.updateMatrixWorld()
    for (const n of noms) {
      const force = Math.max(0, 1 - Math.abs(p - n.etape) * 5)
      n.el.style.opacity = String(force)
      if (!force) continue
      a.copy(n.ou).project(camera)
      n.el.style.transform = `translate(${(a.x + 1) / 2 * largeur}px, ${(1 - a.y) / 2 * hauteur}px) translate(${n.ancre})`
    }
  }

  function image(t: number) {
    demande = 0
    if (arrete) return
    const brut = (t - avant) / 1000, dt = Math.min(0.05, brut)
    const suite = avant > 0
    avant = t
    if (suite) intro = Math.min(INTRO, intro + dt)
    // Ressort sans rebond : départ et arrivée doux, vitesse limitée quel que soit le défilement.
    const ecart = p - cible, pousse = (elan + RAPPEL * ecart) * dt, frein = Math.exp(-RAPPEL * dt)
    elan = (elan - RAPPEL * pousse) * frein
    p = o.calme ? cible : Math.min(3, Math.max(0, cible + (ecart + pousse) * frein))
    if (Math.abs(cible - p) < 0.0008 && Math.abs(elan) < 0.004) {
      p = cible
      elan = 0
    }
    penche.lerp(voulu, 1 - Math.exp(-dt * 5))
    if (penche.distanceTo(voulu) < 0.002) penche.copy(voulu)
    placer()
    rendu.render(scene, camera)
    // Appareil lent : moins de points, puis plus d'ombres.
    if (suite && brut < 0.5) {
      mesurees++
      if (brut > 0.03) lentes++
      if (mesurees === 24) {
        if (lentes > 12) alleger()
        mesurees = lentes = 0
      }
    }
    if (p !== cible || intro < INTRO || !penche.equals(voulu)) demander()
    else avant = 0
  }
  const demander = () => {
    if (pret && !demande && !arrete) demande = requestAnimationFrame(image)
  }
  function alleger() {
    if (finesse > 1) finesse = Math.max(1, finesse * 0.7)
    else if (soleil.castShadow) soleil.castShadow = false
    rendu.setPixelRatio(finesse)
  }
  function recaler() {
    largeur = o.toile.clientWidth || 1
    hauteur = o.toile.clientHeight || 1
    rendu.setPixelRatio(finesse)
    rendu.setSize(largeur, hauteur, false)
    camera.aspect = largeur / hauteur
    // Le sujet se décale pour laisser la place au texte : à droite sur grand écran, en bas sur téléphone.
    cote = o.cote()
    bas = o.basTexte()
    if (cote) camera.setViewOffset(largeur, hauteur, -largeur * 0.235, 0, largeur, hauteur)
    camera.updateProjectionMatrix()
    demander()
  }

  /* Survol : quel groupe de lignes est sous le pointeur ? */
  const viseur = new Raycaster(), boite = new Box3(), touche = new Vector3()
  function pointer(x: number, y: number): Groupe3D | null {
    const avantLui = vif
    vif = viserGroupe(x, y)
    if (vif !== avantLui) demander()
    return vif
  }
  function viserGroupe(x: number, y: number): Groupe3D | null {
    const e = Math.round(p)
    if (e < 2 || Math.abs(p - e) > 0.05) return null
    viseur.setFromCamera(new Vector2(x / largeur * 2 - 1, 1 - y / hauteur * 2), camera)
    const rayon: Ray = viseur.ray
    let proche: Groupe3D | null = null, loin = Infinity
    for (const g of e === 2 ? range.parProduit : range.parMois) {
      boite.min.set(g.x - g.demi, SOL, g.z - g.demi)
      boite.max.set(g.x + g.demi, SOL + g.haut, g.z + g.demi)
      const la = rayon.intersectBox(boite, touche)
      if (la && la.distanceTo(rayon.origin) < loin) {
        loin = la.distanceTo(rayon.origin)
        proche = g
      }
    }
    return proche
  }

  await souffler()
  recaler()
  placer()
  await souffler()
  // Les programmes graphiques se préparent sans bloquer la page.
  const patience = new Promise(suite => setTimeout(suite, 4000))
  Promise.race([rendu.compileAsync(scene, camera), patience]).then(async () => {
    // La première image est la plus lourde : elle se dessine en trois fois, avant d'être montrée.
    const parties = [sol, tamis, grains]
    parties.forEach(x => x.visible = false)
    for (const x of parties) {
      await souffler()
      if (arrete) return
      x.visible = true
      rendu.render(scene, camera)
    }
    await souffler()
    if (arrete) return
    pret = true
    demander()
    o.affichee()
  }).catch(o.echec)
  return {
    aller(e: number) {
      const voulue = o.calme ? Math.round(e) : e
      if (voulue === cible) return
      cible = voulue
      if (e > 0.1) intro = INTRO
      vif = null
      demander()
    },
    pencher(x: number, y: number) {
      if (o.calme) return
      voulu.set(x, y)
      demander()
    },
    pointer,
    quitter() {
      if (vif) demander()
      vif = null
    },
    recaler,
    detruire() {
      arrete = true
      cancelAnimationFrame(demande)
      scene.traverse((x) => {
        if (x instanceof Mesh) {
          x.geometry.dispose()
          x.material.dispose()
        }
        if (x instanceof InstancedMesh) x.dispose()
      })
      soleil.dispose()
      rendu.dispose()
      o.etiquettes.replaceChildren()
    },
  }
}
