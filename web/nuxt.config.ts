const api = process.env.NUXT_PUBLIC_FILES_URL ?? 'http://127.0.0.1:18080'
const analyse = process.env.NUXT_PUBLIC_ANALYSE_URL ?? 'http://127.0.0.1:8000'
const prive = { ssr: false, headers: { 'X-Robots-Tag': 'noindex' } }

const entetes = {
  'Content-Security-Policy': `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ${api} ${analyse}; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`,
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
}

export default defineNuxtConfig({
  modules: ['@nuxt/eslint'],
  css: ['~/assets/main.css'],
  compatibilityDate: '2026-12-01',
  telemetry: false,
  experimental: { viewTransition: true },
  runtimeConfig: {
    apiUrl: 'http://127.0.0.1:18080',
    relaySecret: '',
    sessionPassword: '',
    // Relais vers l'API d'analyse : le secret ne quitte jamais le serveur.
    analyseUrl: analyse,
    analyseSecret: '',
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
    '/demo': { prerender: true },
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
