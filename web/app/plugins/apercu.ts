import { InferSeoMetaPlugin } from '@unhead/vue/plugins'

/* Le titre et la description de chaque page servent aussi à l'aperçu d'un lien partagé (WhatsApp, LinkedIn…). */
export default defineNuxtPlugin(() => {
  injectHead().use(InferSeoMetaPlugin({ twitterCard: false }))
})
