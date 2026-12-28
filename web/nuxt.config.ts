const api = process.env.NUXT_PUBLIC_FILES_URL ?? 'http://127.0.0.1:18080'
const analyse = process.env.NUXT_PUBLIC_ANALYSE_URL ?? 'http://127.0.0.1:8000'
const prive = { ssr: false, headers: { 'X-Robots-Tag': 'noindex' } }

const entetes = {
  'Content-Security-Policy': `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ${api} ${analyse}; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`,
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(self), geolocation=()',
}

/* Typographie française : dans les textes des pages, un signe double ne passe jamais seul à la ligne. */
const TEXTE = 2 // type d'un texte pour le compilateur de Vue
interface Noeud { type: number, tag?: string, content?: unknown, children?: Noeud[], loc?: unknown }
const insecable = (noeud: Noeud) => {
  if (noeud.type === TEXTE && typeof noeud.content === 'string') noeud.content = noeud.content.replace(/ (?=[:;?!»])|(?<=«) /g, '\u00a0')
}

/* Dans une phrase, le nom du projet est en gras. Les titres et le logo le sont déjà ; un texte calculé passe par TexteTamis. */
const ELEMENT = 1
const nommer = (noeud: Noeud) => {
  if (noeud.type !== ELEMENT || !/^(p|li|legend|summary)$/.test(noeud.tag!)) return
  noeud.children = noeud.children!.flatMap((enfant) => {
    if (enfant.type !== TEXTE || typeof enfant.content !== 'string' || enfant.content.trim() === 'Tamis') return [enfant]
    const { loc } = enfant
    return enfant.content.split(/\b(Tamis)\b(?! Titres)/).map((content, i) => i % 2
      ? { type: ELEMENT, ns: 0, tag: 'b', tagType: 0, props: [], children: [{ type: TEXTE, content, loc }], loc }
      : { type: TEXTE, content, loc }).filter(n => n.type === ELEMENT || n.content)
  })
}

export default defineNuxtConfig({
  modules: ['@nuxt/eslint'],
  css: ['~/assets/main.css'],
  compatibilityDate: '2026-12-01',
  telemetry: false,
  experimental: { viewTransition: true },
  // Tout le style est dans la page : le premier affichage n'attend aucun autre fichier.
  features: { inlineStyles: true },
  hooks: {
    // Ces fichiers répètent un style déjà dans la page ; le script les demande lui-même en changeant d'écran.
    'build:manifest'(manifeste) {
      for (const part of Object.values(manifeste)) if (!part.isEntry) part.css = []
    },
  },
  vite: { vue: { template: { compilerOptions: { nodeTransforms: [nommer, insecable] as never } } } },
  runtimeConfig: {
    apiUrl: 'http://127.0.0.1:18080',
    relaySecret: '',
    sessionPassword: '',
    // Relais vers l'API d'analyse : le secret ne quitte jamais le serveur.
    analyseUrl: analyse,
    analyseSecret: '',
    // La boîte qui envoie les codes de connexion. Réglée chez Vercel : NUXT_COURRIER_ADRESSE et NUXT_COURRIER_MOT_DE_PASSE.
    courrier: { hote: 'smtp.gmail.com', port: 465, adresse: '', motDePasse: '' },
    // L'adresse de ce site, pour le lien des e-mails et le retour de Google. Elle ne vient jamais de la demande d'un visiteur.
    site: 'https://tamis-mocha.vercel.app',
    // Connexion par Google, cachée tant que NUXT_GOOGLE_ID et NUXT_GOOGLE_SECRET ne sont pas réglés chez Vercel.
    google: { id: '', secret: '', autorisation: 'https://accounts.google.com/o/oauth2/v2/auth', jeton: 'https://oauth2.googleapis.com/token' },
    public: { filesUrl: api, analyseUrl: analyse },
  },
  routeRules: {
    '/**': { headers: process.env.NODE_ENV === 'production' ? entetes : {} },
    '/': { prerender: true },
    '/essai': { prerender: true },
    '/documentation': { prerender: true },
    '/connexion': prive,
    '/analyses/**': prive,
    '/cles': prive,
    '/messages': prive,
    '/tableau-de-bord': prive,
    '/comptes': prive,
    '/compte': prive,
    '/comparer': prive,
    '/suivi': prive,
    '/partage': prive,
    '/etude-de-cas': { prerender: true },
    '/demander-une-cle': { prerender: true },
    '/demander-une-cle/merci': { prerender: true },
    '/demo': { prerender: true },
    '/contact': { prerender: true },
    '/contact/merci': { prerender: true },
    '/desinscription': { prerender: true },
    '/mentions-legales': { prerender: true },
    '/confidentialite': { prerender: true },
    '/conditions': { prerender: true },
  },
  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
      titleTemplate: '%s | Tamis',
      link: [{ rel: 'icon', type: 'image/svg+xml', href: '/favicon.svg' }],
      // Avant l'affichage, pour éviter un éclair de l'autre thème.
      script: [{ innerHTML: 'try{const t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}catch{}' }],
    },
  },
})
