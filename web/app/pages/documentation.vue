<script setup lang="ts">
const { t } = useLangue()
useSeoMeta({
  title: t('Documentation de l\'API'),
  description: t('Envoyer un fichier à Tamis depuis un programme, suivre l\'analyse, valider les corrections et lire les décisions. Exemples en curl et en Python.'),
})
const SOMMAIRE = [['commencer', 'Commencer'], ['envoyer', 'Envoyer un fichier'], ['suivre', 'Suivre l\'analyse'], ['lire', 'Lire le résultat'], ['valider', 'Valider les corrections'], ['ia', 'Ce que l\'IA reçoit'], ['limites', 'Limites'], ['erreurs', 'Erreurs']] as const
/* Le dessin quitte le haut de page, suit la lecture et prend une forme par section. */
const FORMES_SECTIONS: Forme[] = ['cle', 'depot', 'chrono', 'barres', 'coche', 'bouclier', 'balance', 'question']
const haut = useTemplateRef('haut'), corps = useTemplateRef('corps'), rang = ref(0), enHaut = ref(true)
const suivre = () => {
  const large = matchMedia('(min-width: 1000px) and (min-height: 700px)').matches
  enHaut.value = !large || !haut.value || haut.value.getBoundingClientRect().bottom > 90
  const sections = [...corps.value?.children ?? []]
  const fin = innerHeight + scrollY > document.documentElement.scrollHeight - 40
  rang.value = fin ? sections.length - 1 : Math.max(0, sections.findLastIndex(s => s.getBoundingClientRect().top < innerHeight * 0.35))
}
onMounted(() => {
  addEventListener('scroll', suivre, { passive: true })
  suivre()
})
onBeforeUnmount(() => removeEventListener('scroll', suivre))
const AUTORISATION = '-H "Authorization: Bearer $TAMIS_CLE"'

const PYTHON = `curl -O ${SITE}/exemple_api.py
export TAMIS_CLE="tamis_…"
python exemple_api.py ventes.csv "Quels produits dois-je arrêter ?"`
const ENVOI = `curl ${API}/v1/jobs \\
  ${AUTORISATION} \\
  -H "Idempotency-Key: ventes-janvier" \\
  -F file=@ventes.csv \\
  -F objective="Quels produits dois-je arrêter ?" \\
  -F mode=auto`
const SUIVI = `curl ${API}/v1/jobs/ID \\
  ${AUTORISATION}`
const RESULTAT = `curl ${API}/v1/jobs/ID/result \\
  ${AUTORISATION}

curl ${API}/v1/jobs/ID/files/pdf \\
  ${AUTORISATION} -o rapport.pdf`
const REPONSE = `curl ${API}/v1/jobs/ID/decisions \\
  ${AUTORISATION} \\
  -H "Content-Type: application/json" \\
  -d '{"kind": "corrections", "corrections": {
        "duplicates": {"accept": true},
        "fill-4": {"accept": true, "method": "median"},
        "outliers-6": {"accept": false}}}'`
const ERREUR = `{"error": {
  "code": "quota_reached",
  "message": "Vous avez utilisé vos 20 analyses du jour.",
  "request_id": "9f2c41d07ab35e68"
}}`

const CHAMPS = [
  ['file', 'Obligatoire. CSV, .xlsx, .ods ou .json, 10 Mo au maximum. Répétez-le pour réunir plusieurs fichiers : 12 au plus, 10 Mo en tout.'],
  ['objective', 'Ce que vous cherchez à savoir, en 500 caractères au maximum.'],
  ['mode', 'review (par défaut) : vous validez les corrections. auto : seules les corrections sans risque sont appliquées.'],
  ['sheet', 'Feuille du classeur à lire. Sans elle, auto prend la première feuille remplie et review vous demande.'],
  ['ai', 'true (par défaut) : une IA peut rédiger les explications. false : textes standards.'],
] as const
const ETATS = [
  ['queued', 'En attente. position donne la place dans la file.'],
  ['running', 'En cours. step donne l\'étape.'],
  ['awaiting_review', 'Votre réponse est attendue. waiting_for dit laquelle.'],
  ['completed', 'Terminée.'],
  ['failed', 'Échec. error donne la cause.'],
  ['expired', 'Fichiers inaccessibles, 7 jours après l\'envoi.'],
] as const
const LECTURES = [
  ['GET …/result', 'Décisions, preuves, niveau de confiance, qualité avant et après.'],
  ['GET …/dashboard', 'Sommes et effectifs par période et par catégorie, à filtrer vous-même. forecast donne la suite probable, avec un bas et un haut.'],
  ['POST …/query', 'Les mêmes chiffres, filtrés par le serveur.'],
  ['POST …/rows', 'Les lignes derrière un chiffre, et ce chiffre recalculé dessus : {"measure": "m3", "filters": {"d1": ["Bouaké"]}}.'],
  ['POST …/questions', 'Une question en français : {"question": "Quelle ville vend le plus ?"}. La réponse vient du calcul, ou dit ce qui manque.'],
  ['POST …/compare', 'L\'écart avec une autre de vos analyses : {"before": "ID"}.'],
  ['POST …/share', 'Un lien de lecture pour 1, 3 ou 7 jours : {"days": 3}. DELETE au même endroit le coupe.'],
  ['POST …/rerun', 'Refaire l\'analyse avec d\'autres réponses, sans renvoyer le fichier : {"corrections": {…}, "computed": [{"name": "Marge", "formula": "[Montant] - [Coût]"}]}.'],
  ['GET …/files/csv', 'Données propres pour Excel. Aussi : parquet, pdf et journal.'],
] as const
const QUESTIONS = [
  ['sheet', 'Le classeur a plusieurs feuilles. Leurs noms sont dans preview. Répondez {"kind": "sheet", "sheet": "Ventes 2025"}, ou {"kind": "sheet", "all": true} pour les réunir.'],
  ['assembly', 'Vous avez envoyé plusieurs fichiers. preview montre chaque façon de les réunir. Répondez {"kind": "assembly", "mode": "stack"} pour les mettre bout à bout, ou {"kind": "assembly", "mode": "join", "option": "ID"} pour les croiser.'],
  ['types', 'Vérifiez les types détectés dans preview. Si tout est juste, répondez {"kind": "types"}. Sinon, citez dans columns ce que vous changez, et dans sensitive la liste des colonnes personnelles. computed ajoute des colonnes calculées.'],
  ['corrections', 'Lisez corrections. Répondez à chaque correction dont safe vaut false ; les autres sont appliquées d\'office.'],
] as const
const LIMITES = [
  ['Analyses', '20 par jour et par clé, remises à zéro à minuit UTC. Un fichier refusé à l\'envoi ne compte pas.'],
  ['Requêtes', '60 par minute.'],
  ['File d\'attente', '5 analyses, tous clients confondus.'],
  ['Durée', '4 minutes par analyse.'],
  ['Envoi', '10 Mo en tout, 200 colonnes, 3 millions de cellules.'],
  ['Conservation', '7 jours. DELETE /v1/jobs/ID efface tout immédiatement.'],
] as const
const ERREURS = [
  ['401', 'Vérifiez la clé.'],
  ['404', 'L\'identifiant est faux, ou l\'analyse appartient à une autre clé.'],
  ['409', 'Relisez l\'état de l\'analyse.'],
  ['410', 'Renvoyez le fichier : il a expiré.'],
  ['413, 415', 'Fichier trop lourd, ou format non accepté.'],
  ['422', 'Corrigez ce que cite fields.'],
  ['429', 'Attendez la durée, en secondes, de l\'en-tête Retry-After.'],
  ['502, 503', 'Le serveur se réveille : réessayez après 5 secondes.'],
] as const
</script>

<template>
  <div class="w doc">
    <header class="une">
      <div class="mots">
        <h1>Un fichier, une question, trois appels</h1>
        <p>Envoyez un <mark>CSV</mark> ou un <mark>classeur Excel</mark> depuis votre programme. Tamis nettoie les données, les analyse, puis renvoie des décisions <mark>avec leurs preuves</mark>.</p>
      </div>
      <div ref="haut" class="dessin"><SculptureGrains forme="code" :actif="enHaut" /></div>
    </header>
    <nav aria-label="Sommaire">
      <div class="colle">
        <ul>
          <i class="marqueur" :style="{ transform: `translateY(${rang * 44}px)` }" aria-hidden="true" />
          <li v-for="([id, nom], i) in SOMMAIRE" :key="id"><a :href="`#${id}`" :aria-current="rang === i ? 'location' : undefined">{{ t(nom) }}</a></li>
        </ul>
        <div class="petit-dessin"><SculptureGrains :forme="FORMES_SECTIONS[rang]!" :actif="!enHaut" /></div>
      </div>
    </nav>
    <div ref="corps" class="corps">
      <section id="commencer">
        <h2>Commencer</h2>
        <p>Il vous faut <mark>une clé, gratuite</mark>, qui commence par <code>tamis_</code>. L'auteur la donne à la main : <NuxtLink to="/demander-une-cle">faites votre demande ici</NuxtLink>. Gardez-la dans une variable d'environnement, <mark>jamais dans votre code</mark>. Si elle fuit, demandez sa révocation.</p>
        <p><mark>Ce script fait tout</mark> : envoi, suivi, résultat et rapport PDF. Il ne demande aucune installation en dehors de Python.</p>
        <BlocCode titre="Python, en une minute" :code="PYTHON" />
        <p>Sous Windows (PowerShell), remplacez la deuxième ligne par <code>$env:TAMIS_CLE = "tamis_…"</code>. Vous pouvez aussi essayer chaque appel dans la <a :href="`${API}/docs`">documentation interactive</a> ; elle met quelques secondes à s'ouvrir si le serveur dort.</p>
      </section>

      <section id="envoyer">
        <h2>Envoyer un fichier</h2>
        <BlocCode titre="Envoi avec curl" :code="ENVOI" />
        <ListeTermes :lignes="CHAMPS" />
        <p>La réponse contient un <code>id</code>, à reprendre dans les appels suivants. Si la connexion coupe, renvoyez la même demande avec la même <code>Idempotency-Key</code> : <mark>aucune deuxième analyse</mark> n'est créée.</p>
      </section>

      <section id="suivre">
        <h2>Suivre l'analyse</h2>
        <p>Demandez l'état <mark>toutes les 2 à 5 secondes</mark>.</p>
        <BlocCode titre="Suivi" :code="SUIVI" />
        <ListeTermes :lignes="ETATS" />
      </section>

      <section id="lire">
        <h2>Lire le résultat</h2>
        <BlocCode titre="Décisions et rapport" :code="RESULTAT" />
        <ListeTermes :lignes="LECTURES" />
        <p>Chaque décision donne un constat (<code>title</code>), les chiffres qui le prouvent (<code>evidence</code>), une action possible (<code>action</code>) et un niveau de confiance (<code>confidence</code>) avec ses raisons. <mark>Si aucune conclusion n'est fiable</mark>, <code>message</code> l'explique.</p>
      </section>

      <section id="valider">
        <h2>Valider les corrections</h2>
        <p>En mode <code>review</code>, l'analyse s'arrête à chaque question. Répondez avec <code>POST /v1/jobs/ID/decisions</code>, puis reprenez le suivi.</p>
        <ListeTermes :lignes="QUESTIONS" />
        <BlocCode titre="Répondre aux corrections" :code="REPONSE" />
      </section>

      <section id="ia">
        <h2>Ce que l'IA reçoit</h2>
        <p>Votre objectif, le nom des colonnes non sensibles et les constats, sans aucun chiffre ni nom de catégorie. <mark>Vos lignes de données ne partent jamais.</mark> Les chiffres sont les mêmes avec ou sans IA.</p>
        <p>N'écrivez pas de donnée personnelle dans <code>objective</code>. Pour ne rien envoyer du tout, utilisez <code>ai=false</code>.</p>
      </section>

      <section id="limites">
        <h2>Limites</h2>
        <ListeTermes :lignes="LIMITES" />
        <p><code>GET /v1/me</code> donne votre consommation du jour. <mark>Le serveur s'endort</mark> quand personne ne l'utilise : le premier appel peut prendre quelques secondes.</p>
      </section>

      <section id="erreurs">
        <h2>Erreurs</h2>
        <BlocCode titre="Toutes les erreurs ont cette forme" :code="ERREUR" />
        <ListeTermes :lignes="ERREURS" />
        <p>En cas de problème, transmettez le <code>request_id</code>, <mark>jamais votre clé ni votre fichier</mark>.</p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.doc { display: grid; grid-template-columns: 210px minmax(0, 1fr); gap: 40px 72px; padding-block: clamp(40px, 6vw, 80px); }
header { grid-column: 1 / -1; display: grid; gap: 18px; }
.mots { display: grid; gap: 22px; }
header h1 { max-width: 15ch; }
header p { max-width: 60ch; font-size: 18px; }
.colle { position: sticky; top: calc(var(--nav) + 20px); display: grid; gap: 20px; }
nav ul { position: relative; margin: 0; padding: 0; list-style: none; }
.marqueur { position: absolute; inset: 0 0 auto; height: 44px; border-radius: 10px; background: var(--marque); transition: transform .45s var(--sortie); }
.petit-dessin { display: none; }
nav li { text-align: left; }
nav a { position: relative; display: flex; align-items: center; min-height: 44px; padding: 0 12px; color: var(--encre); text-decoration: none; border-radius: 10px; transition: color .15s, background .15s; }
nav a:hover { color: var(--action); }
nav [aria-current] { font-weight: 650; }
.corps { display: grid; gap: 72px; }
section { display: grid; gap: 20px; scroll-margin-top: 0; }
section h2 { font-size: clamp(26px, 3vw, 36px); }
section > p { max-width: 68ch; }
code { padding: 1px 6px; border-radius: 5px; background: var(--brume); font-family: var(--mono); font-size: .94em; overflow-wrap: anywhere; }
@media (min-width: 1000px) {
  .doc { padding-top: 0; }
  header { grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 32px 72px; align-items: center; padding-block: 24px 42px; margin-bottom: 24px; }
}
@media (min-width: 1000px) and (min-height: 700px) {
  .petit-dessin { display: block; height: 180px; border-radius: 18px; background: radial-gradient(75% 90% at 50% 45%, var(--lueur), transparent 78%), var(--indigo); }
}
/* Grand écran : l'explication à gauche, l'exemple à droite, qui reste en vue pendant la lecture. */
@media (min-width: 1600px) {
  .doc { grid-template-columns: 180px minmax(0, 1fr); }
  section:has(> figure) { grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr); column-gap: 48px; align-items: start; }
  section h2 { grid-column: 1 / -1; }
  section > figure { grid-area: 2 / 2 / span 3; position: sticky; top: calc(var(--nav) + 24px); }
  section:has(> figure) > :not(h2, figure) { grid-column: 1; }
}
@media (max-width: 820px) {
  .doc { grid-template-columns: minmax(0, 1fr); }
  .marqueur { display: none; }
  nav ul { position: static; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 20px; border-block: 1px solid var(--trait); }
}
</style>
