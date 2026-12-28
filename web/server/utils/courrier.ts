import type { H3Event } from 'h3'
import { createTransport } from 'nodemailer'

const reglages = (event: H3Event) => useRuntimeConfig(event).courrier
/** Sans boîte d'envoi réglée, les comptes restent fermés et la connexion garde le mot de passe seul. */
export const courrierPret = (event: H3Event) => !!reglages(event).adresse && !!reglages(event).motDePasse

function ouvrirBoite(event: H3Event) {
  const { hote, port, adresse, motDePasse } = reglages(event), local = hote === '127.0.0.1'
  return createTransport({
    host: hote, port: Number(port), secure: Number(port) === 465, requireTLS: !local, ignoreTLS: local,
    // Google affiche le mot de passe d'application en quatre groupes : les espaces n'en font pas partie.
    auth: { user: adresse, pass: String(motDePasse).replace(/\s/g, '') },
    connectionTimeout: 8000, greetingTimeout: 8000, socketTimeout: 12_000,
  })
}
const adresses = (event: H3Event, a: string) => ({ from: { name: 'Tamis', address: reglages(event).adresse }, to: { name: '', address: a } })
const p = (t: string) => `<p style="margin:0 0 14px;font-size:16px;line-height:1.5;color:#3b3f63">${t.replace(/\bTamis\b/g, '<b>Tamis</b>')}</p>`
const page = (titre: string, corps: string) => `<div style="max-width:480px;margin:0 auto;padding:32px 24px;font-family:Arial,sans-serif"><p style="margin:0 0 20px;font-size:20px;font-weight:700;color:#14173a">${titre}</p>${corps}</div>`
const bouton = (lien: string, texte: string) => `<p style="margin:0 0 24px;text-align:center"><a href="${lien.replace(/&/g, '&amp;')}" style="display:inline-block;padding:14px 28px;border-radius:12px;background:#2a34a0;font-size:17px;font-weight:700;color:#ffffff;text-decoration:none">${texte}</a></p>`
const grand = (texte: string, espace = 0) => `<p style="margin:0 0 24px;padding:18px;border-radius:12px;background:#eceefc;font-size:34px;font-weight:700;letter-spacing:${espace}px;text-align:center;color:#2a34a0">${texte}</p>`

export async function envoyerCode(event: H3Event, a: string, code: string) {
  // Le code est après le dièse : il n'est envoyé à aucun serveur, ni écrit dans un journal, quand on suit le lien.
  const lien = `${useRuntimeConfig(event).site}/connexion#${new URLSearchParams({ email: a, code })}`
  const phrases = [
    'Ils sont valables 10 minutes et ne servent qu\'une fois.',
    'Ne les donnez à personne : Tamis ne vous demandera jamais ce code ailleurs que sur sa page de connexion.',
    'Vous n\'avez rien demandé ? Ignorez ce message : sans ce code, rien ne se passe. Votre compte ne change pas.',
  ]
  await ouvrirBoite(event).sendMail({
    ...adresses(event, a),
    subject: `${code} est votre code Tamis`,
    text: `Votre code Tamis : ${code}\n\nOu ouvrez votre espace avec ce lien : ${lien}\n\n${phrases.join('\n\n')}\n`,
    // Du visiteur, seule son adresse entre dans ce message, encodée dans le lien.
    html: page('Votre code pour ouvrir Tamis', grand(code, 8) + bouton(lien, 'Ouvrir mon espace') + phrases.map(p).join('')),
  })
}

const pied = (raison: string, lien: string, texte: string) => `<p style="margin:0;font-size:14px;line-height:1.5;color:#6a6e92">${raison.replace(/\bTamis\b/g, '<b>Tamis</b>')} <a href="${lien.replace(/&/g, '&amp;')}" style="color:#2a34a0">${texte}</a>.</p>`

/** Le propriétaire a changé le nombre d'analyses d'un compte. Rien d'autre que deux nombres. */
export async function envoyerQuota(event: H3Event, a: string, avant: number, apres: number) {
  const { site } = useRuntimeConfig(event), analyses = `${apres} analyse${apres > 1 ? 's' : ''}`
  const phrases = [
    `Vous pouvez maintenant lancer ${analyses} par jour sur Tamis. Avant, c'était ${avant}.`,
    'Vous n\'avez rien à faire : c\'est déjà actif.',
  ]
  const lien = `${site}/analyses/nouvelle`, fin = `${site}/compte#preferences`
  await ouvrirBoite(event).sendMail({
    ...adresses(event, a),
    subject: `Vous avez maintenant ${analyses} par jour sur Tamis`,
    text: `${phrases.join('\n\n')}\n\nLancer une analyse : ${lien}\n\nNe plus recevoir ces messages : ${fin}\n`,
    html: page('Votre nombre d\'analyses a changé', grand(`${analyses} par jour`) + phrases.map(p).join('') + bouton(lien, 'Lancer une analyse')
      + pied('Vous recevez ce message parce que vous avez un compte sur Tamis.', fin, 'Ne plus recevoir ces messages')),
  })
}

/** Ce que l'API demande d'envoyer à une personne qui l'a accepté. Le nom de son fichier n'y est jamais. */
export interface Lettre { kind: 'ready' | 'failed' | 'expiry' | 'schedule', email: string, job: string | null, count: number | null, due: string | null }
export function redigerLettre({ kind, job, count, due }: Lettre, site: string) {
  const analyse = job ? `${site}/analyses/${job}` : `${site}/analyses`
  if (kind === 'ready') return {
    objet: 'Votre analyse est prête', titre: 'Votre analyse est prête',
    phrases: ['Les décisions, leurs preuves et le tableau de bord vous attendent sur Tamis.', 'Vos fichiers sont effacés au bout de 7 jours : téléchargez avant ce que vous voulez garder.'],
    lien: analyse, action: 'Voir le résultat',
  }
  if (kind === 'failed') return {
    objet: 'Votre analyse s\'est arrêtée', titre: 'Votre analyse n\'a pas abouti',
    phrases: ['Tamis n\'a pas pu aller au bout. La page de l\'analyse dit ce qui a manqué et ce que vous pouvez faire.'],
    lien: analyse, action: 'Voir ce qui a manqué',
  }
  if (kind === 'schedule') return {
    objet: 'Votre analyse de la semaine n\'a pas pu se faire', titre: 'La feuille n\'a pas pu être lue',
    phrases: ['Tamis relit chaque semaine une feuille que vous avez choisie. Cette fois, il n\'y est pas arrivé.', 'Vérifiez qu\'elle existe toujours et qu\'elle est ouverte à toute personne disposant du lien.'],
    lien: `${site}/analyses#planifiees`, action: 'Voir mes analyses planifiées',
  }
  const plusieurs = (count ?? 1) > 1, combien = plusieurs ? `${count} analyses` : 'Une analyse'
  const jour = due ? new Date(due).toLocaleDateString('fr-FR', { timeZone: 'Africa/Abidjan', weekday: 'long', day: 'numeric', month: 'long' }) : 'bientôt'
  return {
    objet: `${combien} bientôt effacée${plusieurs ? 's' : ''}`, titre: `${combien} bientôt effacée${plusieurs ? 's' : ''}`,
    phrases: [`Tamis garde vos fichiers 7 jours. ${plusieurs ? 'Les premiers partent' : 'Ceux-là partent'} ${due ? `le ${jour}` : jour}.`, 'Un rapport ou un tableau nettoyé vous sert encore ? Téléchargez-le avant.'],
    lien: `${site}/analyses`, action: 'Ouvrir mes analyses',
  }
}
export async function envoyerLettre(event: H3Event, lettre: Lettre) {
  const { site } = useRuntimeConfig(event), { objet, titre, phrases, lien, action } = redigerLettre(lettre, site)
  const fin = `${site}/compte#preferences`
  await ouvrirBoite(event).sendMail({
    ...adresses(event, lettre.email),
    subject: `Tamis : ${objet.charAt(0).toLowerCase()}${objet.slice(1)}`,
    text: `${phrases.join('\n\n')}\n\n${action} : ${lien}\n\nNe plus recevoir ces messages : ${fin}\n`,
    html: page(titre, phrases.map(p).join('') + bouton(lien, action) + pied('Vous recevez ce message parce que vous avez demandé à être prévenu de vos analyses.', fin, 'Ne plus recevoir ces messages')),
  })
}

/** Le texte du propriétaire est écrit tel quel : aucune balise ne passe. Une adresse web y devient un lien. */
const sur = (t: string) => t.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!)
export function redigerAnnonce(texte: string) {
  return texte.split(/\n{2,}/).map(bloc => p(sur(bloc.trim()).replace(/\n/g, '<br>').replace(/https:\/\/[^\s<]+[^\s<.,;:!?)]/g, u => `<a href="${u}" style="color:#2a34a0">${u}</a>`))).join('')
}
export async function envoyerAnnonce(event: H3Event, a: string, objet: string, texte: string) {
  const { site } = useRuntimeConfig(event)
  // L'adresse est après le dièse : elle n'entre dans aucun journal.
  const fin = `${site}/desinscription#${new URLSearchParams({ email: a })}`
  await ouvrirBoite(event).sendMail({
    ...adresses(event, a),
    subject: objet,
    list: { unsubscribe: { url: `${site}/desinscription`, comment: 'Se désinscrire' } },
    text: `${texte}\n\nNe plus recevoir les nouvelles : ${fin}\n`,
    html: page(sur(objet), redigerAnnonce(texte) + pied('Vous recevez ce message parce que vous vous êtes inscrit aux nouvelles de Tamis.', fin, 'Me désinscrire')),
  })
}
