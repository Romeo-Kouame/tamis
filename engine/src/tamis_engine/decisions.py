"""Décisions (F7) : textes standards et niveau de confiance calculé.

Aucun nombre n'est écrit en dur : chacun vient d'une Figure du constat.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from tamis_engine.analysis import NEAR_CERTAIN, Analysis, Finding, FindingKind, Measure, Role, Time
from tamis_engine.columns import plain_name
from tamis_engine.wording import BAD, GOOD, RESULT, number, words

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
    mixed: bool = False  # une autre mesure dit l'inverse : ne pas trancher sur celle-ci seule
    # Sens espéré dans les fichiers suivants : 1 hausse, -1 baisse. None : rien à suivre.
    follow: int | None = None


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

    def rank(pair: tuple[Finding, Decision]) -> tuple[int, int, int, int, float, str]:
        finding, decision = pair
        names = [finding.measure.label, finding.measure.value or "", finding.segment or ""]
        names += [part.label for part in (finding.other, finding.dimension) if part]
        related = len(wanted & words(" ".join(names)))
        level = list(Confidence).index(decision.confidence)
        result = not RESULT.search(plain_name(finding.measure.label))
        return level, decision.mixed, -related, result, -abs(finding.effect), finding.id

    pairs = [
        (f, _decision(f, quality, analysis.time, _opposite(f, analysis.findings)))
        for f in analysis.findings
    ]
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


def _opposite(finding: Finding, findings: Sequence[Finding]) -> Finding | None:
    """Le constat qui dit l'inverse du même groupe : moins d'unités, mais un plus gros montant."""
    good = favorable(finding)
    if finding.kind is not FindingKind.COMPARISON or good is None:
        return None
    others = [
        f
        for f in findings
        if f.kind is FindingKind.COMPARISON
        and (f.dimension, f.segment) == (finding.dimension, finding.segment)
        and favorable(f) is (not good)
    ]
    return min(
        others,
        key=lambda f: (not RESULT.search(plain_name(f.measure.label)), -abs(f.effect), f.id),
        default=None,
    )


def _decision(
    finding: Finding, quality: int, time: Time | None, opposite: Finding | None
) -> Decision:
    level, reasons = confidence(finding, quality)
    match finding.kind:
        case FindingKind.COMPARISON:
            title, evidence, action = _comparison(finding, opposite)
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
        mixed=opposite is not None,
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


def _plain(label: str) -> str:
    """Un nom de colonne dans une phrase : « Marge » devient marge, « CA » reste CA."""
    return label if label[1:2].isupper() else label[:1].lower() + label[1:]


def _of(name: str) -> str:
    return f"d'{name}" if plain_name(name)[:1] in tuple("aeiou") else f"de {name}"


def _subject(measure: Measure) -> str:
    if measure.role is not Role.RATE:
        return _plain(measure.label)
    return f"part de « {measure.value or 'Oui'} » ({_plain(measure.label)})"


def _segment(f: Finding) -> str:
    """Un nom parle seul. Un code, un nombre ou « Oui » a besoin de sa colonne."""
    assert f.dimension is not None and f.segment is not None  # noqa: S101
    clear = len(f.segment) > 3 and f.segment[0].isalpha()
    return f.segment if clear else f"{f.dimension.label} « {f.segment} »"


def _comparison(f: Finding, opposite: Finding | None) -> tuple[str, str, str]:
    where, about = _segment(f), _subject(f.measure)
    above = f["gap"].value > 0
    if f.measure.role is Role.RATE:
        title = f"{where} : {f['mean'].text} de « {f.measure.value or 'Oui'} »"
        if f.measure.value is None:
            title += f" ({_plain(f.measure.label)})"
        title += f", contre {f['rest'].text} ailleurs"
    elif f["mean"].value < 0 < f["rest"].value:  # changer de signe dit plus qu'un écart
        title = f"{where} est en négatif : {f['mean'].text} {_of(about)} par ligne, en moyenne"
    else:
        size = next((x.text for x in f.figures if x.id == "percent"), f["gap"].text.lstrip("−"))
        title = f"{where} : {size} {_of(about)} en {'plus' if above else 'moins'} par ligne"
    evidence = (
        f"{f['mean'].text} sur {f['rows'].text} lignes, contre {f['rest'].text} sur"
        f" {f['rest_rows'].text} autres lignes. L'écart réel se situe très probablement entre"
        f" {f['low'].text} et {f['high'].text}."
    )
    good = favorable(f)
    if opposite:
        side = "moins bien" if good else "mieux"
        action = (
            f"Ne décidez pas sur ce seul chiffre : « {f.segment} » fait {side} que le reste"
            f" pour « {opposite.measure.label} »."
        )
    elif good:
        action = f"Cherchez ce qui réussit pour « {f.segment} », puis testez-le ailleurs."
    elif good is False:
        action = f"Examinez « {f.segment} » en priorité : c'est là que l'écart est défavorable."
    else:
        action = f"Vérifiez ce qui distingue « {f.segment} » avant de décider."
    return title, evidence, action


def _correlation(f: Finding) -> tuple[str, str, str]:
    assert f.other is not None  # noqa: S101
    a, b = f.measure.label, _plain(f.other.label)
    title = f"{a} et {b} " + ("augmentent ensemble" if f.effect > 0 else "vont en sens contraire")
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
    start, end = f["start"].label.removeprefix("Tendance en "), f["end"].label.removeprefix(
        "Tendance en "
    )  # fmt: skip
    title = f"{_subject(f.measure)} en {'hausse' if up else 'baisse'}{size}, de {start} à {end}"
    title = title[0].upper() + title[1:]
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
