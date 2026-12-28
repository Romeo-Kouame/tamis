/* Installer Tamis comme une application. Le navigateur dit quand c'est possible ; sur iPhone, seul le menu Partager le permet. */
interface Invite extends Event { prompt: () => Promise<void>, userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }> }
let invite: Invite | null = null
const possible = () => useState<'non' | 'bouton' | 'iphone'>('installer', () => 'non')

/** À l'ouverture du site, une seule fois. */
export function guetterInstallation() {
  const etat = possible()
  if (matchMedia('(display-mode: standalone)').matches) return
  if (/iPhone|iPad/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)) etat.value = 'iphone'
  addEventListener('beforeinstallprompt', (e) => {
    // Aucune invitation ne surgit d'elle-même : elle attend dans Mon compte et en bas de page.
    e.preventDefault()
    invite = e as Invite
    etat.value = 'bouton'
  })
  addEventListener('appinstalled', () => etat.value = 'non')
}
export function useInstaller() {
  const etat = possible()
  return {
    etat,
    async installer() {
      await invite?.prompt()
      if ((await invite?.userChoice)?.outcome === 'accepted') etat.value = 'non'
    },
  }
}
