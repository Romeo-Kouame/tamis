"""Formes des requêtes et des réponses. Elles alimentent aussi la documentation interactive."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field

JobStatus = Literal["queued", "running", "awaiting_review", "completed", "failed", "expired"]
Step = Literal["import", "diagnose", "propose", "clean", "analyze", "decide", "export"]
Waiting = Literal["sheet", "assembly", "types", "corrections"]
FileType = Literal["csv", "parquet", "pdf", "pptx", "journal"]
Type = Literal["number", "date", "boolean", "category", "identifier", "text"]


def _clean(text: str) -> str:
    """PostgreSQL refuse le caractère nul et les demi-caractères Unicode."""
    text = text.encode("utf-8", "ignore").decode()
    return "".join(c for c in text if c.isprintable() or c in "\n\t").strip()


Text = Annotated[str, AfterValidator(_clean)]
Email = Annotated[Text, Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Trap = Annotated[str, Field(max_length=200)]  # piège : seul un robot le remplit


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Tâches ---


class JobOptions(Input):
    objective: Annotated[
        Text,
        Field(max_length=500, description="Ce que vous cherchez à savoir."),
    ] = ""
    mode: Annotated[
        Literal["review", "auto"],
        Field(
            description="`review` : vous validez les corrections. `auto` : seules les corrections"
            " sans risque sont appliquées, sans pause."
        ),
    ] = "review"
    ai: Annotated[
        bool, Field(description="Autorise l'explication des résultats par une IA externe.")
    ] = True
    sheet: Annotated[
        Text | None, Field(max_length=100, description="Feuille du classeur à lire.")
    ] = None


class SourceFile(BaseModel):
    name: str
    format: Literal["csv", "xlsx", "ods", "json"]
    bytes: int


class QualityScores(BaseModel):
    before: int | None = Field(description="Sur 100, avant nettoyage.")
    after: int | None = Field(description="Sur 100, après nettoyage.")


class Failure(BaseModel):
    code: str
    message: str


class Job(BaseModel):
    id: UUID
    status: JobStatus
    step: Step = Field(description="Étape en cours, ou dernière étape faite.")
    waiting_for: Waiting | None = Field(description="Réponse attendue si `awaiting_review`.")
    position: int | None = Field(
        default=None, description="Place dans la file si `queued` : 1 est la prochaine."
    )
    mode: Literal["review", "auto"]
    objective: str
    ai: bool
    file: SourceFile
    rows: int | None
    quality: QualityScores
    error: Failure | None = Field(
        default=None,
        description="Cause de l'échec si `failed`. Avec `completed` : la dernière relance a"
        " échoué, le résultat précédent est gardé.",
    )
    reruns: int = Field(default=0, description="Nombre de relances, 10 au plus.")
    created_at: datetime
    finished_at: datetime | None
    expires_at: datetime | None = Field(description="Date de suppression des fichiers.")


class JobPage(BaseModel):
    items: list[Job]
    next: str | None = Field(description="À repasser dans `cursor` pour la page suivante.")


class PostgresColumn(BaseModel):
    name: str
    type: str


class PostgresTable(BaseModel):
    model_config = ConfigDict(protected_namespaces=(), populate_by_name=True)

    schema_name: str = Field(alias="schema")
    name: str
    view: bool
    rows: int = Field(description="Estimation de PostgreSQL. 0 : inconnue.")
    columns: list[PostgresColumn]


class PostgresTables(BaseModel):
    tables: list[PostgresTable]
    more: bool = Field(description="Il y a d'autres tables que celles-ci.")
    can_write: bool = Field(
        description="Ce compte peut modifier la base. Tamis ne le fait pas, mais un compte limité"
        " à la lecture serait plus sûr."
    )


# --- Réponses de validation ---


class SheetAnswer(Input):
    kind: Literal["sheet"]
    sheet: str | None = None
    all: bool = Field(
        default=False, description="Réunir toutes les feuilles, au lieu d'en choisir une."
    )


class AssemblyAnswer(Input):
    kind: Literal["assembly"]
    mode: Literal["stack", "join"] = Field(
        description="`stack` : mettre bout à bout. `join` : croiser par une colonne commune."
    )
    option: str | None = Field(
        default=None, max_length=40, description="Pour `join` : l'`id` d'un croisement proposé."
    )


class ComputedColumn(Input):
    name: Annotated[Text, Field(min_length=1, max_length=60, examples=["Marge"])]
    formula: Annotated[
        Text, Field(min_length=1, max_length=300, examples=["(Prix - Coût) * Quantité"])
    ]
    total: bool | None = Field(
        default=None,
        description="`true` si ses valeurs s'additionnent, `false` si elles se moyennent."
        " Absent : deviné d'après la formule.",
    )


ComputedColumns = Annotated[
    list[ComputedColumn],
    Field(default_factory=list, max_length=5, description="Colonnes calculées à ajouter."),
]


class FormulaCheck(Input):
    columns: dict[str, Type] = Field(
        default_factory=dict, description="Types changés mais pas encore validés."
    )
    computed: Annotated[list[ComputedColumn], Field(min_length=1, max_length=5)]


class CheckedFormula(BaseModel):
    name: str
    message: str | None = Field(default=None, description="Raison du refus, s'il y en a une.")
    at: int = Field(default=0, description="Place du problème dans la formule.")
    kind: str | None = Field(default=None, description="`number`, `boolean` ou `category`.")
    total: bool | None = None
    unit: str | None = None
    examples: list[list[Any]] = Field(
        default_factory=list, description="Numéro de ligne et valeur calculée."
    )


class TypesAnswer(Input):
    kind: Literal["types"]
    columns: dict[str, Type] = Field(
        default_factory=dict,
        description="Seulement les colonnes dont le type est à changer.",
    )
    sensitive: list[str] | None = Field(
        default=None,
        description="Liste complète des colonnes personnelles. Absente : la détection est gardée.",
    )
    computed: ComputedColumns
    remember: bool = Field(
        default=False,
        description="Retenir ces réponses pour vos prochains fichiers du même modèle.",
    )


class CorrectionAnswer(Input):
    accept: bool
    method: str | None = Field(default=None, description="Absente : la première proposée.")


class CorrectionsAnswer(Input):
    kind: Literal["corrections"]
    corrections: dict[str, CorrectionAnswer] = Field(
        default_factory=dict,
        description="Une réponse pour chaque correction dont `safe` vaut `false`.",
    )
    remember: bool = Field(
        default=False,
        description="Retenir ces réponses pour vos prochains fichiers du même modèle.",
    )


class Rerun(Input):
    corrections: dict[str, CorrectionAnswer] = Field(
        default_factory=dict,
        description="Une réponse pour chaque correction dont `safe` vaut `false`.",
    )
    computed: ComputedColumns


class Recipe(BaseModel):
    id: UUID
    file_name: str = Field(description="Le fichier sur lequel ces choix ont été faits.")
    updated_at: datetime
    columns: dict[str, Type] = Field(
        default_factory=dict, description="Types à changer par rapport à la détection."
    )
    sensitive: list[str] = Field(
        default_factory=list, description="Colonnes personnelles à ajouter à la détection."
    )
    corrections: dict[str, CorrectionAnswer] = Field(
        default_factory=dict, description="Réponses des corrections déjà rencontrées."
    )
    computed: list[ComputedColumn] = Field(
        default_factory=list, description="Colonnes calculées qui conviennent à ce fichier."
    )


Answer = Annotated[
    SheetAnswer | AssemblyAnswer | TypesAnswer | CorrectionsAnswer, Field(discriminator="kind")
]


# --- Tableau de bord filtré ---


class Selection(Input):
    measure: str = Field(description="`rows`, ou l'`id` d'une mesure du tableau de bord.")
    filters: dict[str, Annotated[list[str | None], Field(max_length=100)]] = Field(
        default_factory=dict,
        description="Valeurs gardées par dimension. `null` désigne les cases vides.",
    )
    start: str | None = Field(default=None, description="Première période, telle que listée.")
    end: str | None = Field(default=None, description="Dernière période, incluse.")


class Query(Selection):
    by: str | None = Field(
        default=None, description="`period`, l'`id` d'une dimension, ou rien pour le total."
    )


class RowsQuery(Selection):
    measure: str = Field(default="rows", description="La mesure à recalculer sur ces lignes.")
    from_day: date | None = Field(default=None, description="Premier jour, inclus.")
    to_day: date | None = Field(default=None, description="Dernier jour, inclus.")
    weekday: int | None = Field(default=None, ge=0, le=6, description="0 pour lundi.")
    hour: int | None = Field(default=None, ge=0, le=23)
    order: Literal["file", "high", "low"] = Field(
        default="file", description="Ordre du fichier, ou mesure la plus haute ou la plus basse."
    )
    offset: int = Field(default=0, ge=0, le=10_000_000)
    limit: int = Field(default=50, ge=1, le=200)


class RowsPage(BaseModel):
    total: int = Field(description="Lignes de la sélection.")
    filled: int = Field(description="Parmi elles, celles où la mesure n'est pas vide.")
    value: float | None = Field(description="La mesure, calculée sur toutes ces lignes.")
    columns: list[dict[str, Any]]
    hidden: list[str] = Field(description="Colonnes personnelles, jamais montrées ici.")
    rows: list[list[Any]] = Field(description="Numéro dans le fichier, puis une case par colonne.")


class QueryRow(BaseModel):
    key: str | None = Field(description="Période ou valeur. `null` : case vide.")
    rows: int
    value: float | None = Field(description="Total, moyenne ou part, selon la mesure.")


class QueryResult(BaseModel):
    measure: str
    role: Literal["sum", "mean", "rate"]
    items: list[QueryRow]


# --- Questions, comparaison, partage ---


class ResultQuestion(Input):
    question: Annotated[
        Text, Field(min_length=2, max_length=300, examples=["Quelle ville vend le plus ?"])
    ]


class ResultItem(BaseModel):
    label: str | None = Field(description="Valeur ou période. `null` : le total.")
    place: int | None
    rows: int
    value: float


class ResultAnswer(BaseModel):
    status: Literal["answered", "unknown"] = Field(
        description="`unknown` : `answer` dit pourquoi, `suggestions` propose des questions."
    )
    answer: str
    basis: str | None = Field(default=None, description="Lignes et période utilisées.")
    measure: str | None = None
    by: str | None = None
    order: str | None = None
    filters: dict[str, list[int]] = Field(default_factory=dict)
    between: tuple[int, int] | None = None
    items: list[ResultItem] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    ai: bool = Field(default=False, description="Une IA a aidé à lire la question.")
    suggestions: list[str] = Field(default_factory=list)


class CompareWith(Input):
    before: UUID = Field(description="L'analyse qui sert de référence.")


class NewFollowup(Input):
    job_id: UUID
    decision: str = Field(max_length=100, description="Le champ `id` d'une décision du résultat.")
    note: Annotated[
        Text, Field(min_length=1, max_length=500, description="Ce que vous avez décidé.")
    ]
    since: date | None = Field(
        default=None,
        ge=date(2000, 1, 1),
        le=date(2100, 1, 1),
        description="Premier jour d'effet. Par défaut, aujourd'hui.",
    )
    direction: Literal[-1, 1] | None = Field(
        default=None,
        description="`1` si vous espérez une hausse, `-1` une baisse. Par défaut, la valeur de"
        " `follow` dans la décision.",
    )


class Checked(BaseModel):
    job_id: UUID
    at: datetime
    state: Literal["better", "worse", "stable", "few", "gone", "early"] = Field(
        description="`better` ou `worse` : va dans le sens espéré ou dans l'autre. `stable` : pas"
        " de changement net. `few` : trop peu de lignes. `gone` : groupe disparu. `early` : pas"
        " encore de lignes d'après la décision."
    )
    title: str
    text: str
    notes: list[str]
    shared: bool = Field(description="Le reste du fichier a bougé dans les mêmes proportions.")
    rows: int
    start: date | None
    end: date | None
    before: float
    after: float | None
    rest_before: float | None
    rest_after: float | None
    before_text: str
    after_text: str | None
    rest_before_text: str | None
    rest_after_text: str | None


class Followup(BaseModel):
    id: UUID
    job_id: UUID
    decision: str
    title: str
    note: str
    since: date
    direction: int
    dimension: str
    segment: str
    text: str = Field(description="Le chiffre de départ.")
    created_at: datetime
    checks: list[Checked]


class NewGoal(Input):
    measure: Annotated[
        Text, Field(min_length=1, max_length=100, description="Le nom de la colonne visée.")
    ]
    value: Annotated[Text, Field(max_length=100)] | None = Field(
        default=None, description="Le statut suivi, si la mesure est une part."
    )
    per: Literal["file", "day", "week", "month", "year"] = Field(
        default="month", description="Durée visée. `file` : sur tout le fichier."
    )
    direction: Literal[-1, 1] = Field(
        default=1, description="`1` : au moins ce chiffre. `-1` : au plus."
    )
    target: float = Field(
        ge=-1e15, le=1e15, allow_inf_nan=False, description="Une part s'écrit de 0 à 1."
    )


class Goal(BaseModel):
    id: UUID
    measure: str
    value: str | None
    per: str
    direction: int
    target: float
    created_at: datetime


class NewShare(Input):
    days: Literal[1, 3, 7] = 3
    comments: bool = Field(default=False, description="Qui a le lien peut laisser un mot.")


class Share(BaseModel):
    created_at: datetime
    expires_at: datetime = Field(description="Jamais après la suppression des fichiers.")
    comments: bool = False


class CreatedShare(Share):
    url: str = Field(description="Lien complet. Il ne sera plus jamais affiché.")


class SharedToken(Input):
    token: str = Field(max_length=100)


class Reply(Input):
    body: Annotated[Text, Field(min_length=1, max_length=1000)]


class NewComment(Reply, SharedToken):
    name: Annotated[Text, Field(min_length=1, max_length=60)]
    website: Trap = ""


class Comment(BaseModel):
    id: UUID
    author: str | None = Field(description="`null` : la personne qui partage.")
    body: str
    created_at: datetime


# --- Planifications ---


class NewSchedule(Input):
    name: Annotated[Text, Field(min_length=1, max_length=60)]
    url: Annotated[str, Field(max_length=2000)]
    objective: Annotated[Text, Field(max_length=500)] = ""
    ai: bool = True
    weekday: Annotated[int, Field(ge=1, le=7, description="1 : lundi.")] = 1
    consent: Literal[True]


class Pause(Input):
    paused: bool


class Schedule(BaseModel):
    id: UUID
    name: str
    objective: str | None
    ai: bool
    weekday: int
    next_run: date
    last_error: str | None
    paused: Literal["asked", "failures", "away"] | None
    created_at: datetime
    last_job: UUID | None
    last_run: datetime | None


class ScheduleRun(BaseModel):
    started: int
    failed: int
    waiting: int = Field(description="Dues, mais la file est pleine : à rappeler.")


# --- Clés et session ---


class KeyRequest(Input):
    name: Annotated[Text, Field(min_length=1, max_length=60)]
    email: Email
    reason: Annotated[Text, Field(min_length=10, max_length=500)]
    consent: Literal[True]
    website: Trap = ""


class ReceivedRequest(BaseModel):
    id: UUID
    name: str
    email: str
    reason: str
    created_at: datetime


class Message(Input):
    name: Annotated[Text, Field(min_length=1, max_length=60)]
    email: Email
    body: Annotated[Text, Field(min_length=10, max_length=2000)]
    consent: Literal[True]
    website: Trap = ""


class ReceivedMessage(BaseModel):
    id: UUID
    name: str
    email: str
    body: str
    created_at: datetime


class BrowserError(Input):
    message: Annotated[Text, Field(min_length=1, max_length=1000)]
    place: str = Field(default="", pattern=r"^[A-Za-z0-9_-]{0,60}$", description="Composant.")
    page: str = Field(pattern=r"^/[a-z0-9/\[\]-]{0,79}$", description="Modèle de page.")
    browser: str = Field(default="", pattern=r"^[A-Za-z0-9 .,]{0,60}$")


class SeenError(BaseModel):
    id: UUID
    message: str
    place: str
    page: str
    browser: str
    times: int
    first_seen: datetime
    last_seen: datetime


class Vote(Input):
    useful: bool
    passage: str = Field(min_length=1, max_length=160, description="Première source citée.")


class SentQuestion(Input):
    question: Annotated[Text, Field(min_length=2, max_length=300)]
    reason: Literal["unknown", "useless"]


class OpenQuestion(BaseModel):
    id: UUID
    question: str
    reason: str = Field(description="`unknown` : sans réponse ; `useless` : réponse pas utile.")
    created_at: datetime


class VotedPassage(BaseModel):
    title: str
    place: str
    useful: int
    useless: int


class AssistantReport(BaseModel):
    days: int
    answered: int = Field(description="Réponses rédigées par l'IA.")
    unknown: int = Field(description="Questions dont la documentation ne parle pas.")
    passages: int = Field(description="Questions posées pendant que l'IA ne répondait pas.")
    useful: int
    useless: int
    weak: list[VotedPassage] = Field(description="Passages jugés pas utiles, le pire d'abord.")
    questions: list[OpenQuestion]


class Subscription(Input):
    email: Email
    consent: Literal[True]
    website: Trap = ""


class Unsubscription(Input):
    email: Email


class NewMailing(Input):
    subject: Annotated[Text, Field(min_length=3, max_length=120, pattern=r"^[^\n]+$")]
    body: Annotated[Text, Field(min_length=10, max_length=5000)]


class Mailing(BaseModel):
    id: UUID
    subject: str
    body: str
    created_at: datetime
    sent: int
    failed: int
    finished_at: datetime | None
    left: int = Field(description="Inscrits qui ne l'ont pas encore reçue.")


class MailingBatch(BaseModel):
    subject: str
    body: str
    emails: list[str]
    left: int
    tomorrow: bool = Field(description="La limite du jour est atteinte.")


class MailingReport(Input):
    sent: Annotated[int, Field(ge=0, le=100)]
    failed: Annotated[int, Field(ge=0, le=100)]


class Check(Input):
    at: AwareDatetime
    site: bool
    api: bool
    base: bool


class Checks(Input):
    checks: Annotated[list[Check], Field(max_length=100)]


class StatusDay(BaseModel):
    day: date
    checks: int
    site: int
    api: int
    base: int


class ServiceState(BaseModel):
    ai: bool
    last: datetime | None
    days: list[StatusDay]


class Subscriber(BaseModel):
    email: str
    created_at: datetime


class NewKey(Input):
    name: Annotated[Text, Field(min_length=1, max_length=60)]
    daily_quota: Annotated[int, Field(ge=1, le=1000, description="Analyses par jour.")] = 20


class KeyChange(Input):
    name: Annotated[Text, Field(min_length=1, max_length=60)] | None = None
    daily_quota: Annotated[int, Field(ge=1, le=1000)] | None = None


class Key(BaseModel):
    id: UUID
    name: str
    prefix: str = Field(description="Début de la clé, pour la reconnaître.")
    daily_quota: int
    used_today: int
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class CreatedKey(Key):
    key: str = Field(description="Clé complète. Elle ne sera plus jamais affichée.")


class Me(BaseModel):
    kind: str = Field(description="`key`, `account` ou `owner`.")
    name: str
    email: str | None = Field(description="Vide pour une clé.")
    daily_quota: int | None = Field(description="`null` : sans limite.")
    used_today: int


class CodeRequest(Input):
    email: Email


class IssuedCode(BaseModel):
    email: str
    code: str | None


class CodeAnswer(Input):
    email: Email
    code: Annotated[Text, Field(pattern=r"^[0-9]{6}$")]
    consent: bool = False
    remember: bool = False


class GoogleAnswer(Input):
    email: Email
    consent: bool = False
    remember: bool = False


class NewPasskey(Input):
    credential: dict[str, Any]
    name: Annotated[Text, Field(min_length=1, max_length=60)]


class PasskeyLogin(Input):
    credential: dict[str, Any]
    remember: bool = False


class Passkey(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    last_used_at: datetime | None


class Entry(BaseModel):
    passkeys: list[Passkey]
    other_sessions: int
    has_password: bool
    mail_notices: bool
    mail_jobs: bool


class Account(BaseModel):
    id: UUID
    email: str
    daily_quota: int
    used_today: int
    created_at: datetime
    last_used_at: datetime | None
    blocked: bool


class Accounts(BaseModel):
    used_today: int = Field(description="Analyses du jour, tous comptes réunis.")
    daily_limit: int
    accounts: list[Account]


class Block(Input):
    blocked: bool


class Login(Input):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)
    remember: bool = Field(default=False, description="Rester connecté. Comptes seulement.")


class SecondNeeded(BaseModel):
    ticket: str = Field(description="À rendre avec le code du téléphone, sous 5 minutes.")


class SecondStep(Input):
    ticket: str = Field(max_length=100)
    code: str = Field(min_length=6, max_length=20)


class FactorCode(Input):
    code: str = Field(min_length=6, max_length=20)


class PasswordOnly(Input):
    password: str = Field(max_length=200)


class StopFactor(PasswordOnly, FactorCode):
    pass


class FactorState(BaseModel):
    confirmed_at: datetime | None
    spares: int = Field(description="Codes de secours restants.")


class FactorSecret(BaseModel):
    secret: str
    uri: str


class SpareCodes(BaseModel):
    codes: list[str]


class NewPassword(Input):
    password: str = Field(min_length=10, max_length=200)
    current: str | None = Field(default=None, max_length=200)


class NewQuota(Input):
    daily_quota: Annotated[int, Field(ge=1, le=100)]


class QuotaChange(BaseModel):
    email: str
    before: int
    after: int
    mail: bool = Field(description="Le compte accepte d'être prévenu par e-mail.")


class Notice(BaseModel):
    id: UUID
    kind: str
    before: int | None
    after: int | None
    job_id: UUID | None
    due: datetime | None
    detail: str | None
    created_at: datetime
    read: bool


class MailChoice(Input):
    mail: bool | None = Field(default=None, description="Nombre d'analyses par jour.")
    jobs: bool | None = Field(default=None, description="Analyse prête, ou bientôt effacée.")


class FileTokenRequest(Input):
    job_id: UUID | None = Field(default=None, description="Absent : jeton d'envoi.")
    type: FileType | None = Field(default=None, description="Fichier à télécharger.")


class FileToken(BaseModel):
    token: str
    expires_at: datetime


class Backup(BaseModel):
    bytes: int
    kept: int


# --- Tableau de bord ---

# Une liste fermée : le site n'envoie jamais l'adresse d'où vient le visiteur.
Source = Literal[
    "whatsapp", "linkedin", "facebook", "instagram", "x", "tiktok", "telegram", "email", "cv",
    "search", "ai", "github", "other", "direct",
]  # fmt: skip


class NewVisit(Input):
    source: Source = "direct"


class VisitSource(BaseModel):
    source: str
    visits: int


class Figure(BaseModel):
    now: int
    before: int | None = Field(description="Période précédente ; `null` si elle est incomplète.")


class OverviewDay(BaseModel):
    day: date
    visits: int
    jobs: int
    keys: int
    accounts: int
    requests: int
    own_jobs: int


class ToDo(BaseModel):
    key_requests: int
    messages: int
    errors: int
    questions: int = Field(description="Transmises depuis l'assistant.")


class Funnel(BaseModel):
    visits: int
    asked: int = Field(description="Demandes de clé et comptes ouverts.")
    granted: int = Field(description="Clés données et comptes ouverts.")
    active: int = Field(description="Clés et comptes qui ont lancé au moins une analyse.")


class Health(BaseModel):
    completed: int
    failed: int
    waiting: int = Field(description="En attente d'une réponse.")
    seconds: float | None = Field(description="Durée médiane du calcul final.")


class AiQuota(BaseModel):
    calls: int
    max_calls: int
    tokens: int
    max_tokens: int


class OwnerCard(BaseModel):
    created_at: datetime
    connected_at: datetime | None = Field(description="Dernière connexion encore ouverte.")


class Overview(BaseModel):
    days: int
    since: date = Field(description="Premier jour compté.")
    visits: Figure
    jobs: Figure = Field(description="Analyses des autres, sans celles du propriétaire.")
    keys: Figure
    accounts: Figure
    own_jobs: int
    daily: list[OverviewDay]
    previous: list[OverviewDay] = Field(
        description="Les jours de la période précédente ; vide si elle est incomplète."
    )
    todo: ToDo
    funnel: Funnel
    sources: list[VisitSource] = Field(description="Origine des visites, la plus forte d'abord.")
    sources_since: date | None = Field(description="Premier jour où l'origine est comptée.")
    health: Health
    ai: AiQuota | None = Field(description="Part du quota du jour ; `null` sans IA.")
    owner: OwnerCard


class NewAnnouncement(Input):
    text: Annotated[Text, Field(min_length=1, max_length=160)]
    link: (
        Annotated[str, Field(max_length=300, pattern=r"^(/([^/\\\s]\S*)?|https://[^\s]+)$")] | None
    ) = Field(default=None, description="Une page du site, comme `/demo`, ou une adresse https.")
    starts_at: AwareDatetime | None = Field(default=None, description="Absent : tout de suite.")
    ends_at: AwareDatetime


class Announcement(BaseModel):
    id: UUID
    text: str
    link: str | None
    starts_at: datetime
    ends_at: datetime


class Purge(BaseModel):
    expired: int
    orphans: int
    rows: int
    failures: int
    requests: int = Field(description="Demandes de clé en attente.")
    new_requests: int = Field(description="Celles arrivées depuis la veille.")
    messages: int = Field(description="Messages de contact en attente.")
    new_messages: int = Field(description="Ceux arrivés depuis la veille.")
    errors: int = Field(description="Erreurs du site non effacées.")
    new_errors: int = Field(description="Celles apparues depuis la veille.")


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str = Field(description="À transmettre en cas de problème.")
    fields: list[dict[str, Any]] | None = None


class ErrorBody(BaseModel):
    error: ErrorDetail
