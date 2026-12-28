/* Une fausse boîte d'envoi : le strict nécessaire du protocole SMTP. Aucun message ne sort. */
import { createServer, type Server } from 'node:net'

export function tenirBoite(messages: string[]): Server {
  return createServer((prise) => {
    let texte = '', corps = false
    prise.write('220 essai\r\n')
    prise.on('error', () => {})
    prise.on('data', (d) => {
      texte += d.toString()
      if (corps) {
        if (!texte.endsWith('\r\n.\r\n')) return
        messages.push(texte)
        corps = false
        texte = ''
        return void prise.write('250 recu\r\n')
      }
      for (let fin = texte.indexOf('\r\n'); fin >= 0 && !corps; fin = texte.indexOf('\r\n')) {
        const ordre = texte.slice(0, fin).toUpperCase()
        texte = texte.slice(fin + 2)
        if (ordre.startsWith('EHLO')) prise.write('250-essai\r\n250 AUTH PLAIN\r\n')
        else if (ordre.startsWith('AUTH')) prise.write('235 ok\r\n')
        else if (ordre === 'DATA') {
          corps = true
          prise.write('354 ok\r\n')
        }
        else if (ordre === 'QUIT') prise.end('221 fin\r\n')
        else prise.write('250 ok\r\n')
      }
    })
  }).listen(2525, '127.0.0.1')
}
/** Le texte lisible d'un message, une fois les accents et les longues lignes remis en place. */
export function lireMessage(brut: string) {
  const plat = brut.replace(/=\r\n/g, '')
  const octets = plat.replace(/=([0-9A-F]{2})/g, (_, h: string) => String.fromCharCode(Number.parseInt(h, 16)))
  return Buffer.from(octets, 'latin1').toString('utf8')
}
