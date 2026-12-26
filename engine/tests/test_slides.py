"""La présentation s'ouvre, dit la même chose que l'analyse, et n'exécute rien."""

import io
import math
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from pptx import Presentation
from tamis_engine import pipeline
from tamis_engine.cleaning import Decision as Answer
from tamis_engine.filters import aggregate, shown
from tamis_engine.pipeline import complete, prepare
from tamis_engine.slides import write_slides

DATASETS = Path(__file__).parents[2] / "datasets"
FILES = [
    "demo.csv", "ventes.csv", "consultations.xlsx", "notes.csv", "recoltes.csv", "livraisons.csv",
]  # fmt: skip


def analyse(
    source: Path, folder: Path, monkeypatch: pytest.MonkeyPatch, objective: str = ""
) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    """La présentation relue, et les deux documents dont elle est tirée."""
    seen: list[Any] = []

    def spy(path: Path, *documents: Any) -> None:
        seen.extend(documents)
        write_slides(path, *documents)

    monkeypatch.setattr(pipeline, "write_slides", spy)
    prepared = prepare(source, folder)
    answers = {c.id: Answer(True) for c in prepared.corrections if not c.safe}
    complete(folder, prepared, answers, name=source.name, objective=objective)
    return Presentation(folder / "slides.pptx"), *seen


def charts(deck: Any) -> list[Any]:
    return [s.chart for slide in deck.slides for s in slide.shapes if s.has_chart]


@pytest.mark.parametrize("name", FILES)
def test_every_decision_has_its_page(
    tmp_path: Path, name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    deck, result, _ = analyse(DATASETS / name, tmp_path, monkeypatch, "Que faut-il arrêter ?")
    titles = [slide.shapes.title.text_frame.text for slide in deck.slides]
    assert all(titles)
    assert titles[:2] == ["Que faut-il arrêter ?", "L'essentiel"]
    decisions = result["decisions"]
    assert titles[2 : 2 + len(decisions)] == [d.title for d in decisions]
    for slide, decision in zip(list(deck.slides)[2:], decisions, strict=False):
        text = " ".join(s.text_frame.text for s in slide.shapes if s.has_text_frame)
        assert decision.evidence in text and decision.action in text
        assert decision.reasons[0] in slide.notes_slide.notes_text_frame.text
    for slide in deck.slides:  # rien ne sort de la page
        for shape in slide.shapes:
            assert shape.left >= 0 and shape.left + shape.width <= deck.slide_width
            assert shape.top >= 0 and shape.top + shape.height <= deck.slide_height


def test_bars_repeat_the_cube(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    deck, result, cube = analyse(DATASETS / "demo.csv", tmp_path, monkeypatch)
    decision = result["decisions"][0]
    assert decision.filter.value == "Savon parfumé"
    chart = next(s.chart for s in deck.slides[2].shapes if s.has_chart)
    drawn = dict(zip(chart.plots[0].categories, chart.plots[0].series[0].values, strict=True))
    dimension = next(d for d in cube["dimensions"] if d["id"] == decision.filter.dimension)
    groups = aggregate(cube, decision.filter.measure, dimension["id"])
    for i, value in enumerate(dimension["values"]):
        expected = shown("mean", groups[i])
        assert expected is not None and math.isclose(drawn[value["label"]], expected)
    # La barre la plus basse est négative : elle doit garder sa couleur et tenir dans le cadre.
    assert min(drawn.values()) < 0 and chart.value_axis.minimum_scale < min(drawn.values())
    assert chart._chartSpace.xpath("//c:dPt/c:invertIfNegative/@val") == ["0"]


def test_values_never_become_formulas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "piege.csv"
    shops = ('=HYPERLINK("http://x.test","ici")', "+1+1", "Marché <b>&</b>")
    lines = ["date;boutique;montant"]
    for i in range(240):
        shop = shops[i % 3].replace('"', '""')
        amount = 100 + i % 3 * 400 + i % 7
        lines.append(f'{i % 28 + 1:02d}/{i % 6 + 1:02d}/2025;"{shop}";{amount}')
    text = "\n".join(lines)
    source.write_text(text, encoding="utf-8")
    deck, _, _ = analyse(source, tmp_path, monkeypatch, "Où\x07 <vendre> ?")
    assert deck.slides[0].shapes.title.text_frame.text == "Où  <vendre> ?"
    labels = []
    for chart in charts(deck):
        book = load_workbook(io.BytesIO(chart.part.chart_workbook.xlsx_part.blob))
        cells = [cell for row in book.active.iter_rows() for cell in row if cell.value is not None]
        assert all(cell.data_type != "f" and cell.hyperlink is None for cell in cells)
        labels += [str(cell.value) for cell in cells]
    assert any(label.startswith("=HYPERLINK") for label in labels)
