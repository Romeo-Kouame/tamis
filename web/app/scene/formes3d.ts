/* Une sculpture faite de grains, qui change de forme d'une page à l'autre. Un seul dessin pour tout le site : c'est lui qui se déplace. */
import {
  Color, DirectionalLight, DynamicDrawUsage, Group, HemisphereLight, IcosahedronGeometry, InstancedMesh, MeshStandardMaterial, PerspectiveCamera, Raycaster, Scene, Vector2,
  Vector3, WebGLRenderer, Plane,
} from 'three'
import { type Forme, remplir } from '~/utils/formes'
import { souffler } from '~/utils/volume'

const DUREE = 1.5
const douce = (u: number) => u < 0.5 ? 4 * u ** 3 : 1 - (2 - 2 * u) ** 3 / 2

export async function creerFormes(calme: boolean, perdu: () => void) {
  const petit = matchMedia('(max-width: 999px)').matches, N = petit ? 620 : 1050
  const toile = document.createElement('canvas')
  const rendu = new WebGLRenderer({ canvas: toile, antialias: true, alpha: true, powerPreference: 'low-power' })
  await souffler()
  const scene = new Scene(), camera = new PerspectiveCamera(28, 1, 1, 100), groupe = new Group()
  const ciel = new HemisphereLight('#ffffff', '#4a55d0', 1.9), soleil = new DirectionalLight('#ffffff', 2.8), contre = new DirectionalLight('#7f8cff', 0)
  soleil.position.set(-8, 12, 14)
  contre.position.set(9, -4, -8)
  if (!petit) {
    rendu.shadowMap.enabled = soleil.castShadow = true
    soleil.shadow.mapSize.setScalar(1024)
    Object.assign(soleil.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8, near: 1, far: 40 })
    soleil.shadow.normalBias = 0.05
  }
  scene.add(ciel, soleil, contre, groupe)
  const grains = new InstancedMesh(new IcosahedronGeometry(0.5, petit ? 1 : 2), new MeshStandardMaterial({ roughness: 0.4 }), N)
  grains.instanceMatrix.setUsage(DynamicDrawUsage)
  grains.frustumCulled = false
  grains.castShadow = grains.receiveShadow = !petit
  groupe.add(grains)

  /* x, y, z, taille : départ, arrivée et place du moment. */
  const de = new Float32Array(N * 4), vers = new Float32Array(N * 4), ici = new Float32Array(N * 4)
  const teinteDe = new Float32Array(N * 3), teinteVers = new Float32Array(N * 3), teinte = new Float32Array(N * 3)
  const alea = Float32Array.from({ length: N }, (_, i) => Math.abs(Math.sin(i * 12.9898) * 43758.5453) % 1)
  // Avant la première forme, les grains sont dispersés, invisibles.
  for (let i = 0; i < N; i++) {
    const a = i * 2.39996, r = 5 + alea[i]! * 5
    ici.set([Math.cos(a) * r, Math.sin(a) * r, (alea[(i * 7) % N]! - 0.5) * 8, 0], i * 4)
  }
  for (let i = 0; i < N; i++) grains.setColorAt(i, new Color('#b4bbff'))

  let forme: Forme | null = null, vif = '#d8f24a', sombre = false, temps = DUREE, avant = 0, demande = 0, ajuster = 0
  const formes = new Map<Forme, ReturnType<typeof remplir>>()
  const penche = new Vector2(), voulu = new Vector2(), doigt = new Vector3(), vise = new Vector2(), viseur = new Raycaster(), face = new Plane(new Vector3(0, 0, 1), 0), touche = new Vector3()
  let force = 0, forceVoulue = 0

  function peindre() {
    const base = new Color(sombre ? '#7683ff' : '#b4bbff'), fort = new Color(vif), c = new Color()
    ciel.intensity = sombre ? 1.05 : 1.9
    contre.intensity = sombre ? 5 : 0
    const points = forme && formes.get(forme)!.points, n = points ? points.length / 4 : 0
    for (let i = 0; i < N; i++) {
      c.copy(points && i < n && points[i * 4 + 3] === 2 ? fort : base).offsetHSL(0, 0, (alea[i]! - 0.5) * 0.07).toArray(teinteVers, i * 3)
    }
  }
  function partir() {
    de.set(ici)
    teinteDe.set(teinte)
    temps = calme ? DUREE : 0
    demander()
  }
  function placer() {
    const m = grains.instanceMatrix.array as Float32Array, c = grains.instanceColor!.array as Float32Array
    for (let i = 0; i < N; i++) {
      const j = i * 4, d = alea[i]! * 0.35, k = douce(Math.min(1, Math.max(0, (temps / DUREE - d) / 0.65))), arc = Math.sin(k * Math.PI)
      const a = alea[(i * 13) % N]! * Math.PI * 2
      // Entre deux formes, chaque grain s'écarte un peu : le nuage respire avant de se refermer.
      let x = de[j]! + (vers[j]! - de[j]!) * k + Math.cos(a) * arc * 1.5
      let y = de[j + 1]! + (vers[j + 1]! - de[j + 1]!) * k + Math.sin(a) * arc * 1.5
      let z = de[j + 2]! + (vers[j + 2]! - de[j + 2]!) * k + arc * (alea[(i * 5) % N]! - 0.3) * 4
      const taille = de[j + 3]! + (vers[j + 3]! - de[j + 3]!) * k
      ici.set([x, y, z, taille], j)
      if (force > 0.002) {
        const dx = x - doigt.x, dy = y - doigt.y, loin = Math.hypot(dx, dy), p = Math.max(0, 1 - loin / 2.3) ** 2 * force
        x += dx / (loin || 1) * p * 1.1
        y += dy / (loin || 1) * p * 1.1
        z += p * (1.2 + alea[i]! * 1.6)
      }
      const q = i * 16
      m[q] = m[q + 5] = m[q + 10] = taille
      m[q + 15] = 1
      m[q + 12] = x
      m[q + 13] = y
      m[q + 14] = z
      for (let n = i * 3; n < i * 3 + 3; n++) c[n] = teinte[n] = teinteDe[n]! + (teinteVers[n]! - teinteDe[n]!) * k
    }
    grains.instanceMatrix.needsUpdate = grains.instanceColor!.needsUpdate = true
    const tour = 1 - douce(Math.min(1, temps / DUREE))
    groupe.rotation.set(0.12 + penche.y * 0.22, -0.5 + penche.x * 0.55 - tour * 1.5, 0)
  }
  function image(t: number) {
    demande = 0
    if (!toile.isConnected) {
      avant = 0
      return
    }
    const dt = avant ? Math.min(0.05, (t - avant) / 1000) : 0
    avant = t
    temps = Math.min(DUREE, temps + dt)
    penche.lerp(voulu, 1 - Math.exp(-dt * 5))
    if (penche.distanceTo(voulu) < 0.002) penche.copy(voulu)
    force += (forceVoulue - force) * (1 - Math.exp(-dt * 7))
    if (Math.abs(force - forceVoulue) < 0.004) force = forceVoulue
    placer()
    rendu.render(scene, camera)
    if (temps < DUREE || force !== forceVoulue || !penche.equals(voulu)) demander()
    else avant = 0
  }
  const demander = () => {
    if (!demande) demande = requestAnimationFrame(image)
  }
  function recaler() {
    const l = toile.clientWidth, h = toile.clientHeight
    if (!l || !h) return
    rendu.setPixelRatio(Math.min(devicePixelRatio, petit ? 1.5 : 2))
    rendu.setSize(l, h, false)
    camera.aspect = l / h
    camera.position.z = 11.6 / (2 * Math.tan(camera.fov * Math.PI / 360) * Math.min(1, camera.aspect))
    camera.updateProjectionMatrix()
    demander()
  }
  const taille = new ResizeObserver(() => {
    cancelAnimationFrame(ajuster)
    ajuster = requestAnimationFrame(recaler)
  })
  taille.observe(toile)
  toile.addEventListener('webglcontextlost', perdu, { once: true })
  await souffler()

  return {
    toile,
    /** Change de forme, depuis la place exacte de chaque grain. */
    prendre(f: Forme, accent: string, nuit: boolean) {
      if (f === forme && accent === vif && nuit === sombre) return demander()
      const nouvelle = f !== forme
      forme = f
      vif = accent
      sombre = nuit
      if (!formes.has(f)) formes.set(f, remplir(f, N))
      const premiere = !teinte[2]
      peindre()
      if (premiere) teinte.set(teinteVers)
      const { points, pas } = formes.get(f)!, n = points.length / 4
      for (let i = 0; i < N; i++) {
        // Les grains en trop attendent, invisibles, sur un grain de la forme.
        const j = (i < n ? i : (i * 7) % n) * 4
        vers.set([points[j]!, points[j + 1]!, points[j + 2]!, i < n ? pas * 0.98 : 0], i * 4)
      }
      if (nouvelle) partir()
      else {
        teinteDe.set(teinteVers)
        demander()
      }
    },
    /** x et y de -1 à 1 depuis le centre du dessin. */
    pointer(x: number, y: number) {
      if (calme) return
      voulu.set(Math.max(-1.4, Math.min(1.4, x)), Math.max(-1.4, Math.min(1.4, y)))
      viseur.setFromCamera(vise.set(x, -y), camera)
      if (viseur.ray.intersectPlane(face, touche)) doigt.copy(groupe.worldToLocal(touche))
      forceVoulue = Math.abs(x) < 1.1 && Math.abs(y) < 1.1 ? 1 : 0
      demander()
    },
    quitter() {
      voulu.set(0, 0)
      forceVoulue = 0
      demander()
    },
  }
}
