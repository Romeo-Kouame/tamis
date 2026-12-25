// Cinq passages de Lighthouse sur une page, puis les valeurs triées : node scripts/vitesse.mjs URL
import { execFileSync } from 'node:child_process'

const url = process.argv[2]
const options = ['--yes', 'lighthouse@12.8.2', url, '--quiet', '--output=json', '--only-categories=performance', '--chrome-flags=--headless=new --no-sandbox']
const passages = Array.from({ length: 5 }, () => JSON.parse(execFileSync('npx', options, { maxBuffer: 1e9, stdio: ['ignore', 'pipe', 'ignore'] })))
const trier = lire => passages.map(lire).sort((a, b) => a - b).join('  ')

console.log(url)
console.log('Note sur 100         ', trier(p => Math.round(p.categories.performance.score * 100)))
console.log('Texte principal (ms) ', trier(p => Math.round(p.audits['largest-contentful-paint'].numericValue)))
console.log('Blocage (ms)         ', trier(p => Math.round(p.audits['total-blocking-time'].numericValue)))
console.log('Décalage             ', trier(p => Number(p.audits['cumulative-layout-shift'].numericValue.toFixed(3))))
