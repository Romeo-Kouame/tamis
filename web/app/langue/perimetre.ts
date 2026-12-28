/* La version anglaise : les mêmes pages, sous /en. Le reste du site, la démo et les textes légaux restent en français. */
export const PAGES_EN = {
  '/': { en: '/en', fichier: 'index.vue' },
  '/etude-de-cas': { en: '/en/case-study', fichier: 'etude-de-cas.vue' },
  '/documentation': { en: '/en/docs', fichier: 'documentation.vue' },
  '/contact': { en: '/en/contact', fichier: 'contact/index.vue' },
  '/contact/merci': { en: '/en/contact/thanks', fichier: 'contact/merci.vue' },
  '/etat': { en: '/en/status', fichier: 'etat.vue' },
} as const

/* Dans ces fichiers, chaque texte passe par le dictionnaire (voir compilateur.ts). Un oubli arrête la construction du site. */
export const TRADUITS = [
  ...Object.values(PAGES_EN).map(p => `pages/${p.fichier}`),
  ...[
    'AvisErreur', 'BlocCode', 'BoutonCopier', 'BoutonInstaller', 'BoutonTheme', 'CadreGraphique', 'CadreTableau', 'ChoixCookies', 'CompteurVisites', 'EnTete',
    'FaitsPage', 'FormulaireNouvelles', 'ListeTermes', 'NiveauConfiance', 'PiedDePage', 'PreuveVivante', 'RetourHaut', 'SceneTamis', 'VideoTamis',
  ].map(c => `components/${c}.vue`),
  'app.vue',
]

const sansFin = (chemin: string) => chemin.replace(/(.)\/$/, '$1')
const LIENS: Record<string, string> = Object.fromEntries(Object.entries(PAGES_EN).map(([fr, p]) => [fr, p.en]))
const RETOURS: Record<string, string> = Object.fromEntries(Object.entries(PAGES_EN).map(([fr, p]) => [p.en, fr]))
/* Seulement les pages traduites, toutes écrites à la construction : une autre adresse sous /en répond en français, comme toute page introuvable. */
export const estAnglais = (chemin: string) => sansFin(chemin) in RETOURS
/** La même page dans l'autre langue, si elle existe. */
export const jumelle = (chemin: string): string | undefined => (estAnglais(chemin) ? RETOURS : LIENS)[sansFin(chemin)]
/** Le lien d'une page anglaise vers une autre page, anglaise quand elle existe. */
export function versAnglais(lien: string) {
  const [, chemin, suite] = /^([^?#]*)(.*)$/.exec(lien)!
  return (LIENS[chemin!] ?? chemin!) + suite
}
/** La clé d'un texte dans le dictionnaire : ses mots, sans leurs espaces particuliers. */
export const cle = (texte: string) => texte.replace(/[\s\u00a0]+/g, ' ').trim()
