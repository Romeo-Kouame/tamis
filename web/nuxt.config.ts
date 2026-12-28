import { fileURLToPath } from 'node:url'
import { transformations } from './app/langue/compilateur.ts'
import { PAGES_EN } from './app/langue/perimetre.ts'

const api = process.env.NUXT_PUBLIC_FILES_URL ?? 'http://127.0.0.1:18080'
const analyse = process.env.NUXT_PUBLIC_ANALYSE_URL ?? 'http://127.0.0.1:8000'
const prive = { ssr: false, headers: { 'X-Robots-Tag': 'noindex' } }

const entetes = {
  'Content-Security-Policy': `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' ${api} ${analyse}; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`,
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(self), geolocation=()',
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
    // Sous /en, les mêmes pages, en anglais.
    'pages:extend'(pages) {
      for (const p of Object.values(PAGES_EN)) pages.push({ name: p.en.slice(1).replaceAll('/', '-'), path: p.en, file: fileURLToPath(new URL(`./app/pages/${p.fichier}`, import.meta.url)) })
    },
    // Ces fichiers répètent un style déjà dans la page ; le script les demande lui-même en changeant d'écran.
    'build:manifest'(manifeste) {
      for (const part of Object.values(manifeste)) if (!part.isEntry) part.css = []
    },
  },
  // Une page à la fois : la langue des nombres est un réglage commun à toutes les pages en cours d'écriture.
  nitro: { prerender: { concurrency: 1 } },
  vite: { vue: { template: { compilerOptions: { nodeTransforms: transformations() as never } } } },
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
    ...Object.fromEntries(Object.values(PAGES_EN).map(p => [p.en, { prerender: true }])),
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
    '/etat': { prerender: true },
    // Le navigateur relit ce programme à chaque visite : une correction arrive tout de suite.
    '/sw.js': { headers: { 'Cache-Control': 'no-cache' } },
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
      link: [{ rel: 'icon', type: 'image/svg+xml', href: '/favicon.svg' }, { rel: 'manifest', href: '/application.webmanifest' }, { rel: 'apple-touch-icon', href: '/icone-apple.png' }],
      meta: [{ name: 'theme-color', content: '#2a349f', media: '(prefers-color-scheme: light)' }, { name: 'theme-color', content: '#080a1c', media: '(prefers-color-scheme: dark)' }],
      // Avant l'affichage : pas d'éclair de l'autre thème, et rien de lourd ne part en mode économie.
      script: [{ innerHTML: 'try{const t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t;const e=localStorage.getItem("economie");if(e=="1"||e!="0"&&navigator.connection&&navigator.connection.saveData)document.documentElement.dataset.economie=1}catch{}' }],
    },
  },
})
