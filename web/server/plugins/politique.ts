import { createHash } from 'node:crypto'

/* Seuls les scripts écrits dans la page à sa construction peuvent s'exécuter : chacun est reconnu à son empreinte.
   Un script glissé dans un nom de colonne ou un texte serait bloqué, même si l'affichage le laissait passer. */
const SCRIPT = /<script(?![^>]*\ssrc=)([^>]*)>([\s\S]*?)<\/script>/g

export default defineNitroPlugin((nitro) => {
  if (import.meta.dev) return
  nitro.hooks.hook('render:html', (page) => {
    const tout = [...page.head, ...page.bodyPrepend, ...page.body, ...page.bodyAppend].join('')
    const empreintes = [...tout.matchAll(SCRIPT)]
      .filter(([, attributs]) => !/type="application\//.test(attributs!)) // des données, jamais exécutées
      .map(([, , texte]) => `'sha256-${createHash('sha256').update(texte!).digest('base64')}'`)
    page.head.unshift(`<meta http-equiv="Content-Security-Policy" content="script-src 'self' ${[...new Set(empreintes)].join(' ')}">`)
  })
})
