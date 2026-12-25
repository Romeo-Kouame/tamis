"""Décisions (F7) : textes standards et niveau de confiance calculé.

Aucun nombre n'est écrit en dur : chacun vient d'une Figure du constat.
"""

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum

from tamis_engine.analysis import NEAR_CERTAIN, Analysis, Finding, FindingKind, Measure, Role, Time
from tamis_engine.columns import plain_name
from tamis_engine.wording import BAD, GOOD, number, words

MAX_DECISIONS = 8
# Varier les sujets : dix corrélations à la suite n'aident pas à décider.
MAX_PER_KIND = {
    FindingKind.COMPARISON: 5,
    FindingKind.CORRELATION: 2,
    FindingKind.TREND: 2,
    FindingKind.ANOMALY: 2,
}


class Confidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


CONFIDENCE_NAMES = {
    Confidence.HIGH: "élevée",
    Confidence.MEDIUM: "moyenne",
    Confidence.LOW: "faible",
}


@dataclass(frozen=True)
class Filter:
    """Sélection du tableau de bord qui montre la preuve."""

    measure: str
    dimension: str | None = None
    value: str | None = None
    period: tuple[str, str] | None = None


@dataclass(frozen=True)
class Decision:
    id: str
    finding: str
    title: str  # le constat
    evidence: str
    action: str
    confidence: Confidence
    reasons: tuple[str, ...]  # ce qui fixe le niveau de confiance
    filter: Filter
    explanation: str | None = None  # ajoutée après coup, jamais par le moteur


@dataclass(frozen=True)
class Conclusion:
    decisions: tuple[Decision, ...]
    message: str | None  # rempli si les données ne permettent pas de conclure
    answer: str | None = None  # réponse à l'objectif, ajoutée après coup

    @property
    def explained(self) -> bool:
        return bool(self.answer) or any(d.explanation for d in self.decisions)


def decide(analysis: Analysis, quality: int, objective: str = "") -> Conclusion:
    wanted = words(objective)

    def rank(pair: tuple[Finding, Decision]) -> tuple[int, int, float, str]:
        finding, decision = pair
        names = [finding.measure.label, finding.measure.value or "", finding.segment or ""]
        names += [part.label for part in (finding.other, finding.dimension) if part]
        related = len(wanted & words(" ".join(names)))
        level = list(Confidence).index(decision.confidence)
        return level, -related, -abs(finding.effect), finding.id

    pairs = [(f, _decision(f, quality, analysis.time)) for f in analysis.findings]
    kinds, segments = Counter[FindingKind](), set[tuple[str, str | None]]()
    kept: list[Decision] = []
    for finding, decision in sorted(pairs, key=rank):
        segment = (finding.dimension.id, finding.segment) if finding.dimension else None
        if kinds[finding.kind] == MAX_PER_KIND[finding.kind] or segment in segments:
            continue
        kinds[finding.kind] += 1
        if segment:
            segments.add(segment)
        kept.append(decision)
    decisions = tuple(kept[:MAX_DECISIONS])
    message = None
    if not any(d.confidence is not Confidence.LOW for d in decisions):
        if analysis.tests:
            tests = number(analysis.tests)
            message = (
                "Les données ne permettent pas de conclure. Comparaisons, liens et tendances"
                f" testés : {tests}. Aucun ne se distingue nettement du hasard."
                if not decisions
                else "Les données ne permettent pas de conclure. Voici seulement des pistes."
            )
        else:
            message = (
                "Les données ne permettent pas de conclure : trop peu de lignes ou de colonnes"
                " comparables."
            )
    return Conclusion(decisions, message)


def confidence(finding: Finding, quality: int) -> tuple[Confidence, tuple[str, ...]]:
    """Règles du TRD, section 6.5. Jamais l'avis de l'IA."""
    if finding.kind is FindingKind.ANOMALY:
        return Confidence.LOW, ("Un écart isolé reste une piste à vérifier.",)
    reasons = [
        f"Qualité des données : {number(quality)} sur 100.",
        f"Lignes utilisées : {number(finding.rows)}.",
        "Écart d'ampleur au moins moyenne." if finding.strong else "Écart de faible ampleur.",
    ]
    sure = finding.q is not None and finding.q < NEAR_CERTAIN
    reasons.append(
        "Le hasard est quasiment exclu." if sure else "Le hasard est peu probable, mais possible."
    )
    if finding.unchecked:
        reasons.append("Des valeurs inhabituelles n'ont pas été vérifiées.")
    if quality < 60 or finding.rows < 30:
        return Confidence.LOW, tuple(reasons)
    solid = finding.strong and sure and not finding.unchecked
    if quality >= 85 and finding.rows >= 200 and solid:
        return Confidence.HIGH, tuple(reasons)
    return Confidence.MEDIUM, tuple(reasons)


def _decision(finding: Finding, quality: int, time: Time | None) -> Decision:
    level, reasons = confidence(finding, quality)
    match finding.kind:
        case FindingKind.COMPARISON:
            title, evidence, action = _comparison(finding)
        case FindingKind.CORRELATION:
            title, evidence, action = _correlation(finding)
        case FindingKind.TREND:
            title, evidence, action = _trend(finding, time)
        case FindingKind.ANOMALY:
            title, evidence, action = _anomaly(finding)
    return Decision(
        f"decision-{finding.id}",
        finding.id,
        title,
        evidence,
        action,
        level,
        reasons,
        Filter(
            finding.measure.id,
            finding.dimension.id if finding.dimension else None,
            finding.segment,
            finding.period,
        ),
    )


def _tone(measure: Measure) -> int:
    """1 : plus haut est souhaitable ; -1 : plus bas est souhaitable ; 0 : on ne sait pas."""
    name = plain_name(f"{measure.label} {measure.value or ''}")
    return -1 if BAD.search(name) else 1 if GOOD.search(name) else 0


def favorable(finding: Finding) -> bool | None:
    """Vrai ou faux si le nom de la mesure le dit ; None si on ne sait pas."""
    if finding.kind is FindingKind.CORRELATION:
        return None
    up = finding.effect > 0
    if finding.kind is FindingKind.COMPARISON:
        up = finding["gap"].value > 0
    tone = _tone(finding.measure) * (1 if up else -1)
    return None if tone == 0 else tone > 0


def _subject(measure: Measure) -> str:
    if measure.role is not Role.RATE:
        return f"« {measure.label} »"
    return f"part de « {measure.value or 'Oui'} » ({measure.label})"


def _comparison(f: Finding) -> tuple[str, str, str]:
    assert f.dimension is not None  # noqa: S101
    where = f"{f.dimension.label} « {f.segment} »"
    above = f["gap"].value > 0
    side = "au-dessus" if above else "au-dessous"
    size = next((x.text for x in f.figures if x.id == "percent"), f["gap"].text)
    average = "" if f.measure.role is Role.RATE else ", en moyenne par ligne,"
    title = f"{where} : {_subject(f.measure)}{average} {size} {side} du reste"
    if f["mean"].value < 0 < f["rest"].value:  # changer de signe dit plus qu'un écart
        title = (
            f"{where} : {_subject(f.measure)} négative, {f['mean'].text} en moyenne par ligne,"
            f" contre {f['rest'].text} pour le reste"
        )
    evidence = (
        f"{f['mean'].text} sur {f['rows'].text} lignes, contre {f['rest'].text} sur"
        f" {f['rest_rows'].text} autres lignes. L'écart réel se situe très probablement entre"
        f" {f['low'].text} et {f['high'].text}."
    )
    good = favorable(f)
    if good:
        action = f"Cherchez ce qui réussit pour « {f.segment} », puis testez-le ailleurs."
    elif good is False:
        action = f"Examinez « {f.segment} » en priorité : c'est là que l'écart est défavorable."
    else:
        action = f"Vérifiez ce qui distingue « {f.segment} » avant de décider."
    return title, evidence, action


def _correlation(f: Finding) -> tuple[str, str, str]:
    assert f.other is not None  # noqa: S101
    a, b = f.measure.label, f.other.label
    title = (
        f"« {a} » et « {b} » augmentent ensemble"
        if f.effect > 0
        else f"Quand « {a} » augmente, « {b} » a tendance à baisser"
    )
    evidence = (
        f"Corrélation de {f['pearson'].text} (Pearson) et {f['spearman'].text} (Spearman) sur"
        f" {f['rows'].text} lignes. L'échelle va de −1 à 1 ; 0 veut dire aucun lien."
    )
    action = (
        "Un lien n'est pas une cause : faites un essai sur une petite partie avant d'agir sur"
        " l'un pour changer l'autre."
    )
    return title, evidence, action


def _trend(f: Finding, time: Time | None) -> tuple[str, str, str]:
    assert time is not None and f.period is not None  # noqa: S101
    up = f.effect > 0
    size = next((f" de {x.text}" for x in f.figures if x.id == "percent"), "")
    names = {"day": "jour", "week": "semaine", "month": "mois", "year": "année"}
    how = "total" if f.measure.role is Role.SUM else "moyenne"
    if f.measure.role is Role.RATE:
        how = "part"
    title = f"{_subject(f.measure)} : {'hausse' if up else 'baisse'}{size} sur la période"
    title = title[0].upper() + title[1:]
    start, end = f["start"].label.removeprefix("Tendance en "), f["end"].label.removeprefix(
        "Tendance en "
    )  # fmt: skip
    evidence = (
        f"Par {names[time.unit]} ({how}), la tendance passe de {f['start'].text} ({start}) à"
        f" {f['end'].text} ({end}), sur {f['periods'].text} périodes."
    )
    good = favorable(f)
    if good is False:
        action = "Cherchez ce qui a changé sur cette période et corrigez-le en premier."
    elif good:
        action = "Identifiez ce qui porte cette évolution pour la prolonger."
    else:
        action = "Tenez compte de cette évolution dans vos prévisions."
    return title, evidence, f"{action} Vérifiez aussi qu'il ne s'agit pas d'un effet de saison."


def _anomaly(f: Finding) -> tuple[str, str, str]:
    above = f["value"].value > f["expected"].value
    title = (
        f"{f['value'].label[0].upper()}{f['value'].label[1:]} : {_subject(f.measure)} très"
        f" {'au-dessus' if above else 'au-dessous'} de la tendance"
    )
    evidence = f"{f['value'].text}, alors que la tendance donne {f['expected'].text}."
    action = "Vérifiez s'il s'agit d'un événement réel, d'une saisie manquante ou d'une erreur."
    return title, evidence, action
