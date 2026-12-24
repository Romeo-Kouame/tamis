export default defineNuxtConfig({
  modules: ['@nuxt/eslint'],
  compatibilityDate: '2026-12-01',
  telemetry: false,
  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
      title: 'Tamis',
    },
  },
})
