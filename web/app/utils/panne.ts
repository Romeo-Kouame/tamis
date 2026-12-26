/* Ce qu'une erreur du navigateur dit au propriétaire : la panne et l'endroit, jamais le visiteur ni ses fichiers.
   Le serveur masque encore ce qui ressemble à une donnée. */
const SANS_INTERET = /ResizeObserver|^Script error|Failed to fetch|NetworkError|Load failed|network connection|imported module|module script|abort/i

/** Le texte de l'erreur, ou rien si elle vient d'une extension, du réseau ou d'un refus normal du serveur. */
export function utile(e: unknown): string {
  if (!(e instanceof Error) || e.name === 'ErreurApi' || e.name === 'FetchError' || 'status' in e) return ''
  if (/-extension:\/\//.test(e.stack ?? '')) return ''
  const texte = `${e.name}: ${e.message}`
  return SANS_INTERET.test(texte) ? '' : texte.slice(0, 1000)
}

/** Le modèle de la page, sans l'identifiant qu'elle affiche : « /analyses/[id] ». */
export const modeleDePage = (chemin: string | undefined) => {
  const m = (chemin ?? '').toLowerCase().replace(/:([a-z]+)(\(.*?\))?[*+?]?/g, '[$1]')
  return /^\/[a-z0-9/[\]-]{0,79}$/.test(m) ? m : '/inconnue'
}

/** Navigateur et système, sans le reste de la signature, qui aiderait à reconnaître quelqu'un. */
export function navigateur(ua: string) {
  const [nom, version] = ([['Edge', /Edg\w*\/(\d+)/], ['Opera', /OPR\/(\d+)/], ['Samsung Internet', /SamsungBrowser\/(\d+)/], ['Firefox', /(?:Firefox|FxiOS)\/(\d+)/], ['Chrome', /(?:Chrome|CriOS)\/(\d+)/], ['Safari', /Version\/(\d+).*Safari/]] as const)
    .flatMap(([n, r]) => r.exec(ua) ? [[n, r.exec(ua)![1]!]] : [])[0] ?? ['Autre', '']
  // Android se dit aussi Linux, et l'iPhone Mac OS : le plus précis d'abord.
  const systeme = ['Android', 'iPhone', 'iPad', 'Windows', 'Mac OS', 'Linux'].find(s => ua.includes(s)) ?? ''
  return [[nom, version].filter(Boolean).join(' '), systeme.replace('Mac OS', 'Mac')].filter(Boolean).join(', ')
}
