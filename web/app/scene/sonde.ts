/* Cet appareil sait-il dessiner en volume ? La question réveille la carte graphique : posée ici, elle ne fige pas la page. */
let oui = false
try {
  oui = !!new OffscreenCanvas(1, 1).getContext('webgl2')
}
catch { /* Pas de volume : la réponse reste non. */ }
postMessage(oui)
