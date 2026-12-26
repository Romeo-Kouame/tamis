import type { H3Event } from 'h3'
import { createTransport } from 'nodemailer'

const reglages = (event: H3Event) => useRuntimeConfig(event).courrier
/** Sans boîte d'envoi réglée, les comptes restent fermés et la connexion garde le mot de passe seul. */
export const courrierPret = (event: H3Event) => !!reglages(event).adresse && !!reglages(event).motDePasse

export async function envoyerCode(event: H3Event, a: string, code: string) {
  const { hote, port, adresse, motDePasse } = reglages(event), local = hote === '127.0.0.1'
  const transport = createTransport({
    host: hote, port: Number(port), secure: Number(port) === 465, requireTLS: !local, ignoreTLS: local,
    // Google affiche le mot de passe d'application en quatre groupes : les espaces n'en font pas partie.
    auth: { user: adresse, pass: String(motDePasse).replace(/\s/g, '') },
    connectionTimeout: 8000, greetingTimeout: 8000, socketTimeout: 12_000,
  })
  const phrases = [
    'Il est valable 10 minutes et ne sert qu\'une fois.',
    'Ne le donnez à personne : Tamis ne vous le demandera jamais autrement que sur sa page de connexion.',
    'Vous n\'avez rien demandé ? Ignorez ce message : sans ce code, rien ne se passe. Tamis n\'écrit à cette adresse que lorsqu\'un code est demandé.',
  ]
  const p = (t: string) => `<p style="margin:0 0 14px;font-size:16px;line-height:1.5;color:#3b3f63">${t.replace(/\bTamis\b/g, '<b>Tamis</b>')}</p>`
  await transport.sendMail({
    from: { name: 'Tamis', address: adresse }, to: { name: '', address: a },
    subject: `${code} est votre code Tamis`,
    text: `Votre code Tamis : ${code}\n\n${phrases.join('\n\n')}\n`,
    // Le code vient du serveur : six chiffres. Aucun texte saisi par un visiteur n'entre dans ce message.
    html: `<div style="max-width:480px;margin:0 auto;padding:32px 24px;font-family:Arial,sans-serif"><p style="margin:0 0 20px;font-size:20px;font-weight:700;color:#14173a">Votre code pour ouvrir Tamis</p><p style="margin:0 0 24px;padding:18px;border-radius:12px;background:#eceefc;font-size:34px;font-weight:700;letter-spacing:8px;text-align:center;color:#2a34a0">${code}</p>${phrases.map(p).join('')}</div>`,
  })
}
