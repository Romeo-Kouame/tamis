/* Ce que le site change dans ses gabarits avant de les compiler : le nom du projet en gras, les espaces insécables, et la traduction. */
import { cle, TRADUITS } from './perimetre.ts'

/* Types de nœuds du compilateur de Vue. */
const RACINE = 0, ELEMENT = 1, TEXTE = 2, EXPRESSION = 4, CALCUL = 5, ATTRIBUT = 6, DIRECTIVE = 7, BRANCHE = 10, BOUCLE = 11
export interface Noeud { type: number, tag?: string, name?: string, content?: unknown, value?: { content: string }, children?: Noeud[], props?: Noeud[], loc?: unknown }
const ATTRIBUTS = /^(aria-label|title|placeholder|alt|titre|nom|detail|explorer)$/
const expression = (content: string, loc: unknown, isStatic = false) => ({ type: EXPRESSION, content, isStatic, constType: isStatic ? 3 : 0, loc })
// Un guillemet seul se traduit aussi : « » devient “ ”.
const aTraduire = (texte: string) => /[\p{L}«»]/u.test(texte) && cle(texte) !== 'Tamis'

/* Dans une phrase, le nom du projet est en gras. Les titres et le logo le sont déjà ; un texte calculé passe par TexteTamis. */
const nommer = (noeud: Noeud) => {
  if (noeud.type !== ELEMENT || !/^(p|li|legend|summary)$/.test(noeud.tag!)) return
  noeud.children = noeud.children!.flatMap((enfant) => {
    if (enfant.type !== TEXTE || typeof enfant.content !== 'string' || enfant.content.trim() === 'Tamis') return [enfant]
    const { loc } = enfant
    return enfant.content.split(/\b(Tamis)\b(?! Titres)/).map((content, i) => i % 2
      ? { type: ELEMENT, ns: 0, tag: 'b', tagType: 0, props: [], children: [{ type: TEXTE, content, loc }], loc } as Noeud
      : { type: TEXTE, content, loc }).filter(n => n.type === ELEMENT || n.content)
  })
}
/* Typographie française : dans les textes des pages, un signe double ne passe jamais seul à la ligne. */
const coller = (texte: string) => texte.replace(/ (?=[:;?!»])|(?<=«) /g, '\u00a0')
const insecable = (noeud: Noeud) => {
  if (noeud.type === TEXTE && typeof noeud.content === 'string') noeud.content = coller(noeud.content)
}

/** Dans les pages traduites, chaque texte devient un appel à $t, chaque lien un appel à $l. En français, rien ne change à l'écran.
    « vu » reçoit chaque texte rencontré : le test s'en sert pour vérifier que le dictionnaire est complet. */
const traduire = (vu?: (texte: string) => void) => (noeud: Noeud, contexte: { filename: string }) => {
  if (!TRADUITS.some(f => contexte.filename.replaceAll('\\', '/').endsWith(`/app/${f}`))) return
  if ([RACINE, ELEMENT, BRANCHE, BOUCLE].includes(noeud.type)) {
    noeud.children?.forEach((enfant, i) => {
      if (enfant.type !== TEXTE || typeof enfant.content !== 'string' || !aTraduire(enfant.content) || /^(script|style|code)$/.test(noeud.tag ?? '')) return
      vu?.(cle(enfant.content))
      noeud.children![i] = { type: CALCUL, content: expression(`$t(${JSON.stringify(coller(enfant.content))})`, enfant.loc), loc: enfant.loc }
    })
  }
  if (noeud.type !== ELEMENT) return
  noeud.props?.forEach((p, i) => {
    if (p.type !== ATTRIBUT || !p.value) return
    const lien = p.name === 'to'
    if (!lien && !(ATTRIBUTS.test(p.name!) && aTraduire(p.value.content))) return
    if (!lien) vu?.(cle(p.value.content))
    noeud.props![i] = {
      type: DIRECTIVE, name: 'bind', loc: p.loc, modifiers: [],
      arg: expression(p.name!, p.loc, true), exp: expression(`_ctx.${lien ? '$l' : '$t'}(${JSON.stringify(p.value.content)})`, p.loc),
    } as unknown as Noeud
  })
}

export const transformations = (vu?: (texte: string) => void) => [nommer, traduire(vu), insecable]
