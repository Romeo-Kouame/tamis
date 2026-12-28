"""Rapport PDF (F8). Les graphiques sont dessinés en vectoriel, depuis le cube."""

import datetime as dt
import logging
from pathlib import Path
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from tamis_engine.cleaning import Status
from tamis_engine.decisions import CONFIDENCE_NAMES, Confidence
from tamis_engine.filters import aggregate, shown
from tamis_engine.wording import number, period_name

FONTS = Path(__file__).parent / "fonts"
INK, GREY, RULE = (20, 23, 58), (86, 90, 120), (220, 222, 238)
MIST, INDIGO, SERIES, LEMON = (241, 242, 251), (42, 52, 159), (58, 69, 201), (216, 242, 74)
WIDTH = 174.0
STATUS = {
    Status.APPLIED: "Appliquée",
    Status.REFUSED: "Refusée",
    Status.NOT_ANSWERED: "Non appliquée",
}

logging.getLogger("fontTools").setLevel(logging.ERROR)


class Report(FPDF):
    def __init__(self, title: str) -> None:
        super().__init__(format="A4")
        self.set_margins(18, 18)
        self.set_auto_page_break(True, 20)
        self.set_title(title)
        self.set_lang("fr")
        self.add_font("Tamis", "", FONTS / "regular.ttf")
        self.add_font("Tamis", "B", FONTS / "bold.ttf")
        self.add_page()

    def footer(self) -> None:
        self.set_y(-14)
        self.write_text(f"Tamis – page {self.page_no()}", 8, GREY)

    def write_text(
        self, text: str, size: float = 10, color: tuple[int, int, int] = INK, *,
        bold: bool = False, width: float = WIDTH, indent: float = 0,
    ) -> None:  # fmt: skip
        self.set_font("Tamis", "B" if bold else "", size)
        self.set_text_color(*color)
        self.set_x(self.l_margin + indent)
        self.multi_cell(
            width - indent, size * 0.5, text, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT
        )

    def fit(self, text: str, width: float) -> str:
        """Raccourcit un texte trop long pour sa place."""
        if self.get_string_width(text) <= width:
            return text
        low, high = 0, len(text)  # par moitiés : une valeur peut compter des milliers de lettres
        while low < high:
            middle = (low + high + 1) // 2
            if self.get_string_width(text[:middle] + "…") <= width:
                low = middle
            else:
                high = middle - 1
        return text[:low] + "…"

    def room(self, height: float) -> None:
        if self.get_y() + height > self.h - self.b_margin:
            self.add_page()

    def heading(self, text: str) -> None:
        self.room(30)
        self.ln(7)
        self.write_text(text, 15, INDIGO, bold=True)
        self.ln(2)

    def label(
        self, x: float, y: float, text: str, width: float, align: str = "L", size: float = 8,
        color: tuple[int, int, int] = GREY,
    ) -> None:  # fmt: skip
        self.set_font("Tamis", "", size)
        self.set_text_color(*color)
        self.set_xy(x, y)
        self.cell(width, 4, self.fit(text, width - 2), align=align)


def write_report(path: Path, result: dict[str, Any], cube: dict[str, Any]) -> None:
    """result est le document de export.result_document, avant son passage en JSON."""
    pdf = Report(f"Rapport – {result['source']['name']}")
    pdf.write_text("Rapport d'analyse", 22, INDIGO, bold=True)
    pdf.write_text(result["source"]["name"], 12, GREY)
    if result["objective"]:
        pdf.ln(3)
        pdf.write_text(f"Objectif : {result['objective']}", 11)

    pdf.heading("Décisions")
    if result["message"]:
        pdf.write_text(result["message"], 11)
        pdf.ln(3)
    if result["answer"]:
        pdf.write_text(result["answer"], 11)
        pdf.ln(3)
    for place, decision in enumerate(result["decisions"]):
        pdf.room(38)
        top, page = pdf.get_y(), pdf.page
        highlight = place == 0 and decision.confidence is Confidence.HIGH
        pdf.write_text(decision.title, 12, bold=True, indent=5)
        pdf.ln(1)
        pdf.write_text(decision.evidence, 10, indent=5)
        if decision.explanation:
            pdf.write_text(decision.explanation, 10, indent=5)
        pdf.write_text(decision.action, 10, indent=5, bold=True)
        level = CONFIDENCE_NAMES[decision.confidence]
        reasons = " ".join(decision.reasons)
        pdf.write_text(f"Confiance {level}. {reasons}", 8.5, GREY, indent=5)
        if pdf.page == page:
            pdf.set_fill_color(*(LEMON if highlight else RULE))
            pdf.rect(pdf.l_margin, top, 1.8, pdf.get_y() - top, "F")
        pdf.ln(5)

    pdf.heading("Qualité des données")
    before, after = result["quality"]["before"], result["quality"]["after"]
    pdf.write_text(
        f"{number(after.score)} sur 100 après nettoyage, {number(before.score)} avant."
        f" {number(result['rows'])} lignes analysées.",
        11,
    )
    pdf.ln(2)
    for label, value in (
        ("Complétude", after.completeness), ("Validité", after.validity),
        ("Cohérence", after.consistency), ("Unicité", after.uniqueness),
    ):  # fmt: skip
        y = pdf.get_y()
        pdf.label(18, y, label, 30, color=INK)
        pdf.set_fill_color(*MIST)
        pdf.rect(50, y + 0.5, 100, 3, "F")
        pdf.set_fill_color(*SERIES)
        pdf.rect(50, y + 0.5, value, 3, "F")
        pdf.label(152, y, number(value), 15, color=INK)
        pdf.set_y(y + 6)

    pdf.heading("Graphiques")
    measures = {m["id"]: m for m in cube["measures"]}
    measures["rows"] = {
        "id": "rows",
        "label": "Nombre de lignes",
        "role": "sum",
        "unit": None,
        "value": None,
    }
    for chart in result["dashboard"]["charts"]:
        match chart["type"]:
            case "line":
                _line(pdf, cube, measures[chart["measure"]])
            case "bar":
                _bars(pdf, cube, measures[chart["measure"]], chart["dimension"])
            case "histogram":
                _histogram(pdf, chart)
            case "scatter":
                _scatter(pdf, chart)

    _forecasts(pdf, cube, result["dashboard"]["charts"], measures)

    computed = [c for c in result["columns"] if c.get("formula")]
    if computed:
        pdf.heading("Colonnes calculées")
        for column in computed:
            pdf.room(8)
            pdf.write_text(f"{column['name']} = {column['formula']}", 9)
            pdf.ln(0.8)

    pdf.heading("Corrections")
    if not result["corrections"]["journal"]:
        pdf.write_text("Aucune correction n'était nécessaire.")
    for entry in result["corrections"]["journal"]:
        pdf.room(8)
        y = pdf.get_y()
        pdf.label(18, y, entry.title, 134, size=9, color=INK)
        pdf.label(152, y, STATUS[entry.status], 40, "R", 9)
        pdf.set_draw_color(*RULE)
        pdf.line(18, y + 5.5, 192, y + 5.5)
        pdf.set_y(y + 7)

    if result["skipped"]:
        pdf.heading("Ce qui n'a pas été analysé")
        for item in result["skipped"]:
            pdf.room(8)
            pdf.write_text(f"{item.subject} : {item.reason}", 9)
            pdf.ln(0.8)

    pdf.heading("Méthode")
    pdf.write_text(
        f"Comparaisons, liens et tendances testés : {number(result['tests'])}. Seuls sont retenus"
        " ceux qui restent significatifs après correction du nombre de tests"
        " (Benjamini-Hochberg). Un lien entre deux mesures n'est jamais une preuve de cause."
        f" Version du moteur : {result['engine']}. Empreinte du fichier :"
        f" {result['source']['sha256']}.",
        9, GREY,
    )  # fmt: skip
    pdf.output(str(path))


def _forecasts(
    pdf: Report, cube: dict[str, Any], charts: list[dict[str, Any]], measures: dict[str, Any]
) -> None:
    """La suite probable de la mesure principale, seulement si elle est prévisible."""
    found = cube.get("forecast")
    main = next((measures[c["measure"]] for c in charts if c["type"] == "line"), None)
    if not found or main is None:
        return
    told: dict[str, Any] = next((m for m in found["measures"] if m["id"] == main["id"]), {})
    if "points" not in told:
        return
    pdf.heading("Prévisions")
    pdf.write_text(
        f"{_told(main)}, si rien ne change. La vraie valeur tombe dans la fourchette"
        " environ 8 fois sur 10. Marge mesurée en rejouant le passé du fichier"
        f" ({number(told['tests'])} essais).",
        9, GREY,
    )  # fmt: skip
    pdf.ln(2)
    for start, (value, low, high) in zip(found["ahead"], told["points"], strict=True):
        pdf.room(7)
        y = pdf.get_y()
        name = period_name(dt.date.fromisoformat(start), found["unit"])
        pdf.label(18, y, name, 60, size=10, color=INK)
        pdf.label(78, y, _show(main, value), 40, size=10, color=INK)
        pdf.label(
            118, y, f"entre {_show(main, low)} et {_show(main, high)}", 74,
        )  # fmt: skip
        pdf.set_y(y + 6)


def _told(measure: dict[str, Any]) -> str:
    return f"{measure['label']} ({measure['value']})" if measure["value"] else str(measure["label"])


def _show(measure: dict[str, Any], value: float) -> str:
    return number(round(100 * value, 1), "%") if measure["role"] == "rate" else number(
        value, measure["unit"]
    )  # fmt: skip


def _title(pdf: Report, measure: dict[str, Any], suffix: str, height: float) -> None:
    pdf.room(height + 14)
    pdf.ln(3)
    how = {"sum": "total", "mean": "moyenne", "rate": f"part de « {measure['value'] or 'Oui'} »"}[
        measure["role"]
    ]
    name = measure["label"] if measure["id"] == "rows" else f"{measure['label']} ({how})"
    pdf.write_text(f"{name} {suffix}", 11, bold=True)
    pdf.ln(1.5)


def _line(pdf: Report, cube: dict[str, Any], measure: dict[str, Any]) -> None:
    groups = aggregate(cube, measure["id"], "t")
    starts = [dt.date.fromisoformat(p) for p in cube["periods"]]
    values = [shown(measure["role"], groups.get(i, (0, 0.0, 0))) for i in range(len(starts))]
    known = [v for v in values if v is not None]
    if len(known) < 2:
        return
    names = {"day": "jour", "week": "semaine", "month": "mois", "year": "année"}
    _title(pdf, measure, f"par {names[cube['period']]}", 52)
    low = min(0.0, *known) if measure["role"] != "mean" else min(known)
    high = max(known)
    high = high if high > low else low + 1
    left, top, width, height = 50.0, pdf.get_y() + 2, 140.0, 40.0

    def place(i: int, value: float) -> tuple[float, float]:
        x = left + width * i / max(1, len(values) - 1)
        return x, top + height * (1 - (value - low) / (high - low))

    pdf.set_line_width(0.2)
    pdf.set_draw_color(*RULE)
    for value in (low, (low + high) / 2, high):
        _, y = place(0, value)
        pdf.line(left, y, left + width, y)
        pdf.label(18, y - 2, _show(measure, value), 30, "R")
    pdf.set_draw_color(*SERIES)
    pdf.set_line_width(0.6)
    previous: tuple[float, float] | None = None
    for i, found in enumerate(values):
        here = place(i, found) if found is not None else None
        if previous and here:
            pdf.line(*previous, *here)
        previous = here
    pdf.label(left, top + height + 2, period_name(starts[0], cube["period"]), 60)
    end = period_name(starts[-1], cube["period"])
    pdf.label(left + width - 60, top + height + 2, end, 60, "R")
    pdf.set_y(top + height + 8)


def _bars(pdf: Report, cube: dict[str, Any], measure: dict[str, Any], dimension: str) -> None:
    described = next(d for d in cube["dimensions"] if d["id"] == dimension)
    groups = aggregate(cube, measure["id"], dimension)
    bars = [
        (value["label"], amount)
        for i, value in enumerate(described["values"])
        if i in groups and (amount := shown(measure["role"], groups[i])) is not None
    ]
    if not bars:
        return
    bars.sort(key=lambda bar: -bar[1])
    _title(pdf, measure, f"par {described['label']}", 6.0 * len(bars))
    low, high = min(0.0, *(v for _, v in bars)), max(0.0, *(v for _, v in bars))
    scale = 85 / ((high - low) or 1)
    zero = 70 - low * scale
    pdf.set_fill_color(*SERIES)
    for label, value in bars:
        y = pdf.get_y()
        pdf.label(18, y, label, 50, "R", color=INK)
        pdf.rect(min(zero, zero + value * scale), y + 0.2, max(abs(value) * scale, 0.3), 3.6, "F")
        pdf.label(157, y, _show(measure, value), 35, color=INK)
        pdf.set_y(y + 6)


def _histogram(pdf: Report, chart: dict[str, Any]) -> None:
    bins = chart["bins"]
    pdf.room(52)
    pdf.ln(3)
    pdf.write_text(f"Répartition de {chart['label']} (nombre de lignes)", 11, bold=True)
    top, height, step = pdf.get_y() + 6, 26.0, WIDTH / len(bins)
    most = max(count for _, _, count in bins)
    pdf.set_fill_color(*SERIES)
    for i, (_, _, count) in enumerate(bins):
        size = height * count / most
        if count:
            pdf.rect(18 + i * step, top + height - size, step - 0.6, size, "F")
    pdf.label(18, top - 5, f"Maximum : {number(most)}", 60)
    pdf.label(18, top + height + 1, number(bins[0][0], chart["unit"]), 60)
    pdf.label(132, top + height + 1, number(bins[-1][1], chart["unit"]), 60, "R")
    pdf.set_y(top + height + 7)


def _scatter(pdf: Report, chart: dict[str, Any]) -> None:
    pdf.room(82)
    pdf.ln(3)
    pdf.write_text(f"{chart['y']['label']} selon {chart['x']['label']}", 11, bold=True)
    if chart["sample"]:
        pdf.write_text(f"Échantillon de {number(len(chart['points']))} lignes", 8.5, GREY)
    left, top, width, height = 50.0, pdf.get_y() + 3, 140.0, 55.0
    xs, ys = [p[0] for p in chart["points"]], [p[1] for p in chart["points"]]
    (x0, x1), (y0, y1) = (min(xs), max(xs)), (min(ys), max(ys))
    pdf.set_draw_color(*RULE)
    pdf.set_line_width(0.2)
    pdf.rect(left, top, width, height)
    pdf.set_fill_color(*SERIES)
    for x, y in chart["points"]:
        px = left + width * (x - x0) / ((x1 - x0) or 1)
        py = top + height * (1 - (y - y0) / ((y1 - y0) or 1))
        pdf.ellipse(px - 0.6, py - 0.6, 1.2, 1.2, "F")
    pdf.label(18, top - 1, number(y1, chart["y"]["unit"]), 30, "R")
    pdf.label(18, top + height - 3, number(y0, chart["y"]["unit"]), 30, "R")
    pdf.label(left, top + height + 1, number(x0, chart["x"]["unit"]), 60)
    pdf.label(left + width - 60, top + height + 1, number(x1, chart["x"]["unit"]), 60, "R")
    pdf.set_y(top + height + 7)
