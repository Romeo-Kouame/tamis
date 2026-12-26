/* D'où vient une visite : une famille de sites, jamais une adresse. La même liste est vérifiée par l'API (schemas.py). */
export const ORIGINES = {
  whatsapp: 'WhatsApp', linkedin: 'LinkedIn', facebook: 'Facebook', instagram: 'Instagram', x: 'X', tiktok: 'TikTok', telegram: 'Telegram',
  email: 'E-mail', cv: 'CV ou portfolio', search: 'Moteur de recherche', ai: 'Assistant IA', github: 'GitHub',
  other: 'Un autre site', direct: 'Origine inconnue',
} as const
export type Origine = keyof typeof ORIGINES

/* Les applications Android se présentent par leur nom : android-app://com.linkedin.android. La première ligne qui convient l'emporte. */
const SITES: [Origine, RegExp][] = [
  ['whatsapp', /(^|\.)(whatsapp\.(com|net)|wa\.me)$|^com\.whatsapp/], ['linkedin', /(^|\.)(linkedin\.com|lnkd\.in)$|^com\.linkedin\./],
  ['facebook', /(^|\.)(facebook\.com|fb\.me|messenger\.com|m\.me)$|^com\.facebook\./], ['instagram', /(^|\.)instagram\.com$|^com\.instagram\./],
  ['x', /(^|\.)(x\.com|twitter\.com|t\.co)$|^com\.twitter\./], ['tiktok', /(^|\.)tiktok\.com$/], ['telegram', /(^|\.)(t\.me|telegram\.(org|me))$|^org\.telegram\./],
  ['email', /^(mail\.(google|yahoo)\.com|(.+\.)?mail\.yahoo\.com|outlook\.(live|office|office365)\.com|com\.google\.android\.gm)$/],
  ['ai', /(^|\.)(chatgpt\.com|openai\.com|claude\.ai|perplexity\.ai)$|^(gemini\.google\.com|copilot\.microsoft\.com)$/], ['github', /(^|\.)github\.com$/],
  ['search', /^(www\.)?google(\.[a-z]{2,3}){1,2}$|(^|\.)(bing\.com|duckduckgo\.com|ecosia\.org|qwant\.com|search\.yahoo\.com|search\.brave\.com)$|^com\.google\.android\.googlequicksearchbox$/],
]

/** Un lien marqué « ?de=whatsapp » dit d'où l'on vient ; sinon, le site précédent. */
export function origineDe(adresse: string, venant: string): Origine {
  const ici = new URL(adresse), marque = ici.searchParams.get('de')
  if (marque && marque !== 'direct' && Object.hasOwn(ORIGINES, marque)) return marque as Origine
  if (!URL.canParse(venant)) return 'direct'
  const hote = new URL(venant).hostname
  return !hote || hote === ici.hostname ? 'direct' : SITES.find(([, forme]) => forme.test(hote))?.[0] ?? 'other'
}
