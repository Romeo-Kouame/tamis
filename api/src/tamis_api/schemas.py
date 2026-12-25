"""Formes des requêtes et des réponses. Elles alimentent aussi la documentation interactive."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

JobStatus = Literal["queued", "running", "awaiting_review", "completed", "failed", "expired"]
Step = Literal["import", "diagnose", "propose", "clean", "analyze", "decide", "export"]
Waiting = Literal["sheet", "types", "corrections"]
FileType = Literal["csv", "parquet", "pdf", "journal"]
Type = Literal["number", "date", "boolean", "category", "identifier", "text"]


def _clean(text: str) -> str:
    """PostgreSQL refuse le caractère nul et les demi-caractères Unicode."""
    text = text.encode("utf-8", "ignore").decode()
    return "".join(c for c in text if c.isprintable() or c in "\n\t").strip()


Text = Annotated[str, AfterValidator(_clean)]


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
    sheet: Annotated[Text | None, Field(max_length=100, description="Feuille Excel à lire.")] = None


class SourceFile(BaseModel):
    name: str
    format: Literal["csv", "xlsx"]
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
    error: Failure | None = Field(default=None, description="Cause de l'échec si `failed`.")
    created_at: datetime
    finished_at: datetime | None
    expires_at: datetime | None = Field(description="Date de suppression des fichiers.")


class JobPage(BaseModel):
    items: list[Job]
    next: str | None = Field(description="À repasser dans `cursor` pour la page suivante.")


# --- Réponses de validation ---


class SheetAnswer(Input):
    kind: Literal["sheet"]
    sheet: str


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


class CorrectionAnswer(Input):
    accept: bool
    method: str | None = Field(default=None, description="Absente : la première proposée.")


class CorrectionsAnswer(Input):
    kind: Literal["corrections"]
    corrections: dict[str, CorrectionAnswer] = Field(
        default_factory=dict,
        description="Une réponse pour chaque correction dont `safe` vaut `false`.",
    )


Answer = Annotated[SheetAnswer | TypesAnswer | CorrectionsAnswer, Field(discriminator="kind")]


# --- Tableau de bord filtré ---


class Query(Input):
    measure: str = Field(description="`rows`, ou l'`id` d'une mesure du tableau de bord.")
    by: str | None = Field(
        default=None, description="`period`, l'`id` d'une dimension, ou rien pour le total."
    )
    filters: dict[str, list[str | None]] = Field(
        default_factory=dict,
        description="Valeurs gardées par dimension. `null` désigne les cases vides.",
    )
    start: str | None = Field(default=None, description="Première période, telle que listée.")
    end: str | None = Field(default=None, description="Dernière période, incluse.")


class QueryRow(BaseModel):
    key: str | None = Field(description="Période ou valeur. `null` : case vide.")
    rows: int
    value: float | None = Field(description="Total, moyenne ou part, selon la mesure.")


class QueryResult(BaseModel):
    measure: str
    role: Literal["sum", "mean", "rate"]
    items: list[QueryRow]


# --- Clés et session ---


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
    kind: Literal["owner", "key"]
    name: str
    daily_quota: int | None = Field(description="`null` : sans limite.")
    used_today: int


class Login(Input):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class FileTokenRequest(Input):
    job_id: UUID | None = Field(default=None, description="Absent : jeton d'envoi.")
    type: FileType | None = Field(default=None, description="Fichier à télécharger.")


class FileToken(BaseModel):
    token: str
    expires_at: datetime


class Backup(BaseModel):
    bytes: int
    kept: int


class Purge(BaseModel):
    expired: int
    orphans: int
    rows: int
    failures: int


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str = Field(description="À transmettre en cas de problème.")
    fields: list[dict[str, Any]] | None = None


class ErrorBody(BaseModel):
    error: ErrorDetail
