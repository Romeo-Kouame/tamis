"""Présentation PowerPoint (F8). Les graphiques sont de vrais graphiques, modifiables."""

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from pptx import Presentation
from pptx.chart import xlsx
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from xlsxwriter import Workbook

from tamis_engine.cleaning import JournalEntry, Status
from tamis_engine.decisions import CONFIDENCE_NAMES, Confidence, Decision, Filter
from tamis_engine.diagnosis import Quality
from tamis_engine.filters import aggregate, shown
from tamis_engine.wording import number, period_name


def _plain_workbook(file: Any, _: dict[str, Any]) -> Workbook:
    """Chaque graphique contient un petit classeur. Une valeur du fichier qui commence par « = »
    doit y rester un texte : ni formule, ni lien."""
    options = {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    return Workbook(file, options)


xlsx.Workbook = _plain_workbook

INK, GREY = RGBColor(0x14, 0x17, 0x3A), RGBColor(0x56, 0x5A, 0x78)
INDIGO, SERIES = RGBColor(0x2A, 0x34, 0x9F), RGBColor(0x3A, 0x45, 0xC9)
PALE, LEMON = RGBColor(0xB4, 0xB9, 0xEC), RGBColor(0xD8, 0xF2, 0x4A)
WHITE, RULE = RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xDC, 0xDE, 0xEE)
FONT = "Calibri"  # présente avec PowerPoint ; les polices du site ne le sont pas
MAX_BARS, MAX_POINTS = 12, 400
LEFT, WIDTH = 0.75, 11.83  # en pouces, sur une page de 13,33 par 7,5
TITLE_ONLY = 5


@dataclass(frozen=True)
class Chart:
    """Des barres, une courbe ou des points, avec la valeur dont parle la décision."""

    legend: str
    labels: tuple[str, ...] = ()
    values: tuple[float | None, ...] = ()
    points: tuple[tuple[float, float], ...] = ()
    axes: tuple[str, str] = ("", "")
    focus: int | None = None
    percent: bool = False
    line: bool = False


def write_slides(path: Path, result: dict[str, Any], cube: dict[str, Any]) -> None:
    """result est le document de export.result_document, avant son passage en JSON."""
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    deck.core_properties.title = _title(result)[:200]
    deck.core_properties.author = "Tamis"
    deck.core_properties.language = "fr-FR"
    _cover(deck, result)
    _summary(deck, result)
    for decision in result["decisions"]:
        _decision(deck, decision, _proof(decision, result, cube))
    for title, chart in _overview(result, cube):
        slide = _page(deck, title)
        _draw(slide, chart, LEFT, 1.75, WIDTH, 5.0)
    _quality(deck, result)
    deck.save(str(path))


def restore(document: dict[str, Any]) -> dict[str, Any]:
    """Le document relu de result.json, tel que write_slides l'attend."""
    decisions = [
        {**d, "confidence": Confidence(d["confidence"]), "filter": Filter(**d["filter"])}
        for d in document["decisions"]
    ]
    journal = [{**e, "status": Status(e["status"])} for e in document["corrections"]["journal"]]
    return {
        **document,
        "quality": {when: Quality(**notes) for when, notes in document["quality"].items()},
        "decisions": tuple(Decision(**d) for d in decisions),
        "corrections": {**document["corrections"], "journal": [JournalEntry(**e) for e in journal]},
        "findings": [
            {**f, "figures": [SimpleNamespace(**figure) for figure in f["figures"]]}
            for f in document["findings"]
        ],
    }


def _title(result: dict[str, Any]) -> str:
    return _printable(result["objective"]) or "Ce que disent vos données"


# --- Pages ---


def _page(deck: Any, title: str) -> Any:
    """Le titre reste un vrai titre : plan de la présentation et lecteurs d'écran le retrouvent."""
    slide = deck.slides.add_slide(deck.slide_layouts[TITLE_ONLY])
    size = 30 if len(title) < 60 else 26 if len(title) < 110 else 21
    _place(slide.shapes.title, LEFT, 0.45, WIDTH, 1.1)
    _write(slide.shapes.title, [(title, size, INDIGO, True)], anchor=MSO_ANCHOR.MIDDLE)
    return slide


def _place(shape: Any, left: float, top: float, width: float, height: float) -> None:
    shape.left, shape.top = Inches(left), Inches(top)
    shape.width, shape.height = Inches(width), Inches(height)


type Paragraph = tuple[str, float, RGBColor, bool]


def _write(shape: Any, lines: list[Paragraph], *, anchor: Any = MSO_ANCHOR.TOP) -> None:
    frame = shape.text_frame
    frame.word_wrap, frame.vertical_anchor = True, anchor
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    for i, (text, size, color, bold) in enumerate(lines):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.alignment, paragraph.space_after = 1, Pt(size * 0.55)  # 1 : à gauche
        run = paragraph.add_run()
        run.text = _printable(text)
        run.font.name, run.font.size, run.font.bold = FONT, Pt(size), bold
        run.font.color.rgb = color


def _printable(text: str) -> str:
    """Un caractère de contrôle rendrait le fichier illisible."""
    return "".join(c if c.isprintable() or c in "\u00a0\u202f" else " " for c in text)


def _text(slide: Any, left: float, top: float, width: float, height: float, *lines: Paragraph,
          anchor: Any = MSO_ANCHOR.TOP) -> None:  # fmt: skip
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    _write(box, list(lines), anchor=anchor)


def _shape(slide: Any, kind: Any, left: float, top: float, width: float, height: float,
           color: RGBColor) -> None:  # fmt: skip
    shape = slide.shapes.add_shape(kind, *map(Inches, (left, top, width, height)))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    shape.shadow.inherit = False


def _cover(deck: Any, result: dict[str, Any]) -> None:
    title = _title(result)
    slide = _page(deck, title)
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = INDIGO
    # Les neuf grains du logo. Celui du milieu est retenu.
    for i in range(9):
        color = LEMON if i == 4 else PALE
        _shape(slide, MSO_SHAPE.OVAL, 9.35 + i % 3 * 1.1, 2.2 + i // 3 * 1.1, 0.92, 0.92, color)
    shape = slide.shapes.title
    _place(shape, LEFT, 1.4, 7.9, 3.3)
    size = 44 if len(title) < 50 else 34 if len(title) < 120 else 24 if len(title) < 260 else 17
    run = shape.text_frame.paragraphs[0].runs[0]
    run.font.size, run.font.color.rgb = Pt(size), WHITE
    shape.text_frame.vertical_anchor = MSO_ANCHOR.BOTTOM
    score = result["quality"]["after"].score
    facts = f"{number(result['rows'])} lignes analysées, qualité {number(score)} sur 100"
    _text(
        slide, LEFT, 4.95, 7.9, 1.2,
        (_short(result["source"]["name"], 70), 20, WHITE, True), (facts, 18, PALE, False),
    )  # fmt: skip


def _summary(deck: Any, result: dict[str, Any]) -> None:
    decisions: tuple[Decision, ...] = result["decisions"]
    slide = _page(deck, "L'essentiel")
    top = 1.75
    if lead := result["answer"] or result["message"]:
        height = 0.45 * (1 + len(lead) // 95) + 0.2
        _text(slide, LEFT, top, WIDTH, height, (lead, 20, INK, False))
        top += height + 0.15
    step = min(0.95, (6.9 - top) / max(1, len(decisions)))
    for decision in decisions:
        high = decision.confidence is Confidence.HIGH
        _shape(slide, MSO_SHAPE.OVAL, LEFT, top + 0.08, 0.26, 0.26, SERIES if high else PALE)
        size = 19 if len(decision.title) < 95 else 16
        _text(
            slide, LEFT + 0.55, top, 11.2 if high else 8.6, step, (decision.title, size, INK, True)
        )  # fmt: skip
        if not high:
            _text(slide, 10.4, top + 0.03, 2.2, 0.4, (_level(decision), 15, GREY, False))
        top += step


def _level(decision: Decision) -> str:
    """Sur la page seulement si la confiance n'est pas élevée : sinon, il se répète partout."""
    return f"Confiance {CONFIDENCE_NAMES[decision.confidence]}"


def _decision(deck: Any, decision: Decision, chart: Chart | None) -> None:
    slide = _page(deck, decision.title)
    width = 4.7 if chart else 9.0
    lines: list[Paragraph] = [(decision.evidence, 17, INK, False)]
    if decision.explanation:
        lines.append((decision.explanation, 15, GREY, False))
    size = sum(len(line[0]) for line in lines) / (48 if chart else 95)
    middle = min(4.6, 1.95 + 0.33 * (size + len(lines)))
    _text(slide, LEFT, 1.75, width, middle - 1.75, *lines)
    _shape(slide, MSO_SHAPE.RECTANGLE, LEFT, middle, 0.07, 1.45, LEMON)
    _text(
        slide, LEFT + 0.28, middle, width - 0.28, 1.45,
        ("Ce que Tamis conseille", 13, GREY, False), (decision.action, 17, INDIGO, True),
    )  # fmt: skip
    if decision.confidence is not Confidence.HIGH:
        _text(slide, LEFT, 6.6, width, 0.4, (_level(decision), 14, GREY, False))
    if chart:
        _draw(slide, chart, 5.95, 1.7, 6.7, 5.1)
    slide.notes_slide.notes_text_frame.text = _printable(
        " ".join(
            [
                f"{_level(decision)}.",
                *decision.reasons,
                "Les chiffres sont calculés, jamais estimés.",
            ]
        )
    )


def _quality(deck: Any, result: dict[str, Any]) -> None:
    before, after = result["quality"]["before"], result["quality"]["after"]
    gain = "" if before.score == after.score else f", contre {number(before.score)} avant"
    slide = _page(deck, f"Qualité des données : {number(after.score)} sur 100{gain}")
    names = ("Complétude", "Validité", "Cohérence", "Unicité")
    values = (after.completeness, after.validity, after.consistency, after.uniqueness)
    _draw(slide, Chart("Sur 100, après nettoyage", names, values), LEFT, 1.75, 5.6, 4.6)
    statuses = [entry.status for entry in result["corrections"]["journal"]]
    lines: list[Paragraph] = [("Nettoyage", 18, INDIGO, True)]
    for status, one, many in (
        (Status.APPLIED, "correction appliquée", "corrections appliquées"),
        (Status.REFUSED, "correction refusée", "corrections refusées"),
        (Status.NOT_ANSWERED, "correction en attente d'accord", "corrections en attente d'accord"),
    ):
        if count := statuses.count(status):
            lines.append((f"{number(count)} {one if count == 1 else many}", 16, INK, False))
    if len(lines) == 1:
        lines.append(("Aucune correction n'était nécessaire.", 16, INK, False))
    lines += [
        ("Avant de décider", 18, INDIGO, True),
        ("Une analyse automatique peut se tromper : relisez les preuves.", 16, INK, False),
        ("Deux mesures qui varient ensemble ne prouvent pas une cause.", 16, INK, False),
    ]
    _text(slide, 7.1, 1.9, 5.45, 4.6, *lines)
    slide.notes_slide.notes_text_frame.text = (
        f"{number(result['tests'])} comparaisons, liens et tendances testés. Seuls sont retenus"
        " ceux qui restent significatifs après correction du nombre de tests (Benjamini-Hochberg)."
    )


# --- Quel graphique montrer ---


def _rows() -> dict[str, Any]:
    return {"id": "rows", "label": "Nombre de lignes", "role": "sum", "unit": None, "value": None}


def _measure(cube: dict[str, Any], id_: str) -> dict[str, Any] | None:
    return next((m for m in [_rows(), *cube["measures"]] if m["id"] == id_), None)


def _name(measure: dict[str, Any], detail: str = "") -> str:
    if measure["role"] == "rate":
        return f"Part de « {measure['value'] or 'Oui'} »"
    unit = f", en {measure['unit'].upper()}" if measure["unit"] else ""
    return f"{measure['label']}{detail}{unit}"


def _proof(decision: Decision, result: dict[str, Any], cube: dict[str, Any]) -> Chart | None:
    """La même preuve que la présentation du site (web/app/utils/diapos.ts)."""
    finding = next((f for f in result["findings"] if f["id"] == decision.finding), None)
    if finding and finding["kind"] == "correlation":
        return _cloud(finding, result["dashboard"]["sample"])
    chosen, measure = decision.filter, _measure(cube, decision.filter.measure)
    dimension = next((d for d in cube["dimensions"] if d["id"] == chosen.dimension), None)
    if dimension and measure and measure["id"] != "rows":
        return _bars(cube, measure, dimension, chosen.value, per_row=True)
    if chosen.dimension:  # mesure absente du cube : le constat porte ses deux moyennes
        figures = {f.id: f for f in finding["figures"]} if finding else {}
        here, others = figures.get("mean"), figures.get("rest")
        if not here or not others:
            return None
        labels = (_short(chosen.value or "Ce groupe"), "Les autres")
        return Chart("Moyennes par ligne", labels, (here.value, others.value), focus=0)
    return _curve(cube, measure) if measure else None


def _cloud(finding: dict[str, Any], sample: dict[str, Any] | None) -> Chart | None:
    if not sample or not finding["measure"] or not finding["other"]:
        return None
    places = {m["id"]: i for i, m in enumerate(sample["measures"])}
    x, y = places.get(finding["measure"]["id"]), places.get(finding["other"]["id"])
    if x is None or y is None:
        return None
    pairs = zip(sample["v"][x], sample["v"][y], strict=True)
    points = tuple((a, b) for a, b in pairs if a is not None and b is not None)[:MAX_POINTS]
    names = sample["measures"][x]["label"], sample["measures"][y]["label"]
    drawn = " tirée au hasard" if len(points) < sample["rows"] else ""
    legend = f"{names[1]} selon {names[0]}. Un point est une ligne{drawn}."
    return Chart(legend, points=points, axes=names) if len(points) > 1 else None


def _bars(
    cube: dict[str, Any], measure: dict[str, Any], dimension: dict[str, Any],
    focus: str | None, *, per_row: bool,
) -> Chart | None:  # fmt: skip
    """« per_row » : la moyenne par ligne, celle que compare une décision ; sinon le total."""
    role = "mean" if per_row else measure["role"]
    groups = aggregate(cube, measure["id"], dimension["id"])
    bars = [
        (value["label"], amount)
        for i, value in enumerate(dimension["values"])
        if i in groups and (amount := shown(role, groups[i])) is not None
    ]
    if len(bars) < 2:
        return None
    if len(bars) > MAX_BARS:  # la valeur visée et les plus grandes
        largest = sorted(bars, key=lambda bar: (bar[0] != focus, -abs(bar[1])))[:MAX_BARS]
        bars = [bar for bar in bars if bar in largest]
    bars.sort(key=lambda bar: -bar[1])
    detail = ", moyenne par ligne" if role == "mean" and measure["role"] != "rate" else ""
    names = [label for label, _ in bars]
    return Chart(
        f"{_name(measure, detail)}, selon {dimension['label']}",
        tuple(_short(name) for name in names),
        tuple(amount for _, amount in bars),
        focus=names.index(focus) if focus in names else None,
        percent=measure["role"] == "rate",
    )


def _curve(cube: dict[str, Any], measure: dict[str, Any]) -> Chart | None:
    starts = [dt.date.fromisoformat(p) for p in cube["periods"]]
    if len(starts) < 3:
        return None
    groups = aggregate(cube, measure["id"], "t")
    values = tuple(shown(measure["role"], groups.get(i, (0, 0.0, 0))) for i in range(len(starts)))
    first, last = (period_name(day, cube["period"]) for day in (starts[0], starts[-1]))
    return Chart(
        f"{_name(measure)}, de {first} à {last}",
        tuple(_period(day, cube["period"]) for day in starts),
        values, percent=measure["role"] == "rate", line=True,
    )  # fmt: skip


def _period(day: dt.date, unit: str) -> str:
    return {"year": f"{day:%Y}", "month": f"{day:%m/%Y}"}.get(unit, f"{day:%d/%m/%y}")


def _overview(result: dict[str, Any], cube: dict[str, Any]) -> list[tuple[str, Chart]]:
    """L'évolution de la mesure principale, puis sa répartition la plus parlante."""
    main = cube["measures"][0] if cube["measures"] else _rows()
    pages = []
    if chart := _curve(cube, main):
        pages.append((f"{main['label']} dans le temps", chart))
    if cube["dimensions"]:
        dimension = cube["dimensions"][0]
        if chart := _bars(cube, main, dimension, None, per_row=False):
            pages.append((f"{main['label']} selon {dimension['label']}", chart))
    return pages


def _short(text: str, length: int = 28) -> str:
    text = _printable(text)
    return text if len(text) <= length else text[: length - 1] + "…"


# --- Dessiner ---


def _draw(slide: Any, chart: Chart, left: float, top: float, width: float, height: float) -> None:
    _text(slide, left, top, width, 0.4, (chart.legend, 13, GREY, False))
    box = tuple(map(Inches, (left, top + 0.45, width, height - 0.45)))
    frame = _scatter(slide, chart, box) if chart.points else _categories(slide, chart, box)
    # Lu à voix haute à la place de l'image.
    frame._element.nvGraphicFramePr.cNvPr.set("descr", _printable(f"Graphique. {chart.legend}"))


def _categories(slide: Any, chart: Chart, box: tuple[Emu, ...]) -> Any:
    form = "0.0%" if chart.percent else _format([v for v in chart.values if v is not None])
    data = CategoryChartData(number_format=form)
    data.categories = chart.labels
    data.add_series(_printable(chart.legend), chart.values)
    # Des noms longs se lisent mieux à plat, à côté de barres couchées.
    flat = not chart.line and (len(chart.labels) > 6 or max(map(len, chart.labels)) > 12)
    kind = XL_CHART_TYPE.BAR_CLUSTERED if flat else XL_CHART_TYPE.COLUMN_CLUSTERED
    frame = slide.shapes.add_chart(XL_CHART_TYPE.LINE if chart.line else kind, *box, data)
    drawn = frame.chart
    _dress(drawn)
    drawn.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    drawn.category_axis.has_major_gridlines = False
    drawn.category_axis.reverse_order = flat  # la plus grande barre en haut
    plot, series = drawn.plots[0], drawn.plots[0].series[0]
    if chart.line:
        series.smooth = False
        series.format.line.color.rgb, series.format.line.width = SERIES, Pt(3)
        series.marker.style = 8 if len(chart.values) <= 24 else -4142  # rond, ou aucun
        if len(chart.values) <= 24:
            series.marker.size = 8
            series.marker.format.fill.solid()
            series.marker.format.fill.fore_color.rgb = SERIES
            series.marker.format.line.color.rgb = SERIES
        drawn.value_axis.tick_labels.number_format = form
        drawn.value_axis.tick_labels.number_format_is_linked = False
        return frame
    # Des barres partent de zéro, sinon l'écart entre elles trompe. Sous zéro, une marge laisse la
    # place au chiffre à côté du nom.
    numbers = [value for value in chart.values if value is not None]
    drawn.value_axis.minimum_scale = min(0, *numbers) * 1.35
    if max(numbers) <= 0:
        drawn.value_axis.maximum_scale = 0
    drawn.value_axis.visible = False
    drawn.value_axis.has_major_gridlines = False
    plot.gap_width, plot.has_data_labels = 45, True
    plot.data_labels.font.size, plot.data_labels.font.name = Pt(13), FONT
    plot.data_labels.font.color.rgb = INK
    plot.data_labels.number_format, plot.data_labels.number_format_is_linked = form, False
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    series.invert_if_negative = False
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = SERIES if chart.focus is None else PALE
    if chart.focus is not None:
        point = series.points[chart.focus]
        # Sans cela, PowerPoint dessine en blanc une barre négative mise en avant.
        point.format.fill.solid()
        index = series._element.xpath("c:dPt/c:idx")[0]
        index.addnext(index.makeelement(qn("c:invertIfNegative"), {"val": "0"}))
        point.format.fill.fore_color.rgb = INDIGO
    return frame


def _scatter(slide: Any, chart: Chart, box: tuple[Emu, ...]) -> Any:
    data = XyChartData(number_format="General")
    series = data.add_series(_printable(chart.legend))
    for x, y in chart.points:
        series.add_data_point(x, y)
    frame = slide.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER, *box, data)
    drawn = frame.chart
    _dress(drawn)
    for axis, name, values in (
        (drawn.category_axis, chart.axes[0], [p[0] for p in chart.points]),
        (drawn.value_axis, chart.axes[1], [p[1] for p in chart.points]),
    ):
        axis.has_title = True
        axis.axis_title.text_frame.text = _short(name, 40)
        font = axis.axis_title.text_frame.paragraphs[0].runs[0].font
        font.size, font.bold, font.name, font.color.rgb = Pt(13), False, FONT, GREY
        axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        axis.tick_labels.number_format = _format(values)
        axis.tick_labels.number_format_is_linked = False
    drawn.category_axis.has_major_gridlines = False
    dots = drawn.plots[0].series[0]
    dots.format.line.fill.background()
    dots.marker.style, dots.marker.size = 8, 6
    dots.marker.format.fill.solid()
    dots.marker.format.fill.fore_color.rgb = SERIES
    dots.marker.format.line.fill.background()
    return frame


def _dress(chart: Any) -> None:
    chart.has_legend = chart.has_title = False
    chart.font.size, chart.font.name, chart.font.color.rgb = Pt(12), FONT, GREY
    for axis in (chart.category_axis, chart.value_axis):
        axis.format.line.color.rgb = RULE
    chart.value_axis.major_gridlines.format.line.color.rgb = RULE


def _format(values: list[float]) -> str:
    """Autant de décimales que dans le reste de Tamis."""
    size = max(map(abs, values), default=0)
    if size >= 1000 or all(value == int(value) for value in values):
        return "#,##0"
    return "#,##0.0" if size >= 100 else "0.00" if size >= 1 else "0.000"
