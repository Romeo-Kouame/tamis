/* Résultats réels du moteur sur des données fictives, écrits par scripts/demo.py. */
import apercuJson from '~/data/preview.json'
import correctionsJson from '~/data/corrections.json'
import cubeJson from '~/data/cube.json'
import fichiersJson from '~/data/fichiers.json'
import resultatJson from '~/data/result.json'
import type { Cube } from './cube'
import { type Apercu, propre, type Propositions, type Resultat } from './types'

export const cubeDemo = cubeJson as unknown as Cube
export const resultatDemo = propre<Resultat>(resultatJson)
export const propositionsDemo = propre<Propositions>(correctionsJson)
export const apercuDemo = apercuJson as unknown as Apercu
export const fichiersDemo = fichiersJson as Record<string, number>
