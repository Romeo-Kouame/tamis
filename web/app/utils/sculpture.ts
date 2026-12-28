let promesse: Promise<Awaited<ReturnType<typeof import('~/scene/formes3d')['creerFormes']>> | null> | undefined

/** Le dessin partagé par toutes les pages, préparé quand le navigateur est libre. Null si la 3D n'est pas possible. */
export const sculpture = () => promesse ??= (async () => {
  await new Promise(suite => 'requestIdleCallback' in window ? requestIdleCallback(suite, { timeout: 1200 }) : setTimeout(suite, 150))
  if (!await volumePossible()) return null
  try {
    const { creerFormes } = await import('~/scene/formes3d')
    return await creerFormes(matchMedia('(prefers-reduced-motion: reduce)').matches, () => promesse = undefined)
  }
  catch {
    return null
  }
})()
