"""Critère de l'étape 4 : chaque chiffre renvoie à un calcul, et le hasard ne décide de rien."""

import datetime as dt
import io
import json
import os
import random
import re
import subprocess
import sys
import zipfile
from math import isclose
from pathlib import Path
from typing import Any

import duckdb
import pytest
from tamis_engine.analysis import Analysis, Role, Time, analyze
from tamis_engine.cleaning import Cleaned
from tamis_engine.cleaning import Decision as Answer
from tamis_engine.cli import main
from tamis_engine.columns import Column, ColumnType
from tamis_engine.cube import build_cube, dashboard
from tamis_engine.database import connect
from tamis_engine.decisions import Conclusion, Confidence, decide
from tamis_engine.diagnosis import Quality
from tamis_engine.export import _safe
from tamis_engine.export_names import EXPORTS
from tamis_engine.filters import aggregate
from tamis_engine.pipeline import complete, prepare
from tamis_engine.stats import (
    Group,
    benjamini_hochberg,
    correlation_p_value,
    line,
    merge,
    surprises,
    t_p_value,
    t_quantile,
    welch,
)
from tamis_engine.wording import number

DATASETS = Path(__file__).parents[2] / "datasets"
FILES = ["ventes.csv", "consultations.xlsx", "notes.csv", "recoltes.csv", "livraisons.csv"]
SQL_TYPES = {
    ColumnType.NUMBER: "DOUBLE",
    ColumnType.DATE: "DATE",
    ColumnType.BOOLEAN: "BOOLEAN",
}
Table = dict[str, tuple[ColumnType, list[Any]]]


def query(text: str) -> tuple[Any, ...]:
    """Première ligne, par une connexion séparée de celle du moteur et des autres tests."""
    with duckdb.connect() as db:
        return db.execute(text).fetchall()[0]


def study(
    folder: Path, table: Table, objective: str = "", score: int = 95
) -> tuple[Analysis, Conclusion, dict[str, Any]]:
    """Analyse un tableau déjà propre, sans repasser par l'import."""
    types = [(name, kind) for name, (kind, _) in table.items()]
    rows = list(zip(*(values for _, values in table.values()), strict=True))
    with duckdb.connect() as db:
        cells = ", ".join(f"c{i} {SQL_TYPES.get(k, 'VARCHAR')}" for i, (_, k) in enumerate(types))
        db.execute(f"CREATE TABLE t (n BIGINT, {cells})")
        marks = ", ".join("?" * (len(types) + 1))
        db.execute("BEGIN")
        db.executemany(f"INSERT INTO t VALUES ({marks})", [(i, *r) for i, r in enumerate(rows, 2)])
        db.execute("COMMIT")
        db.execute(f"COPY t TO '{(folder / 'clean.parquet').as_posix()}'")
        db.execute(
            "COPY (SELECT '' AS kind, 0 AS col, 0::BIGINT AS n WHERE false)"
            f" TO '{(folder / 'issues_after.parquet').as_posix()}'"
        )
    columns = tuple(
        Column(i, name, kind, len(rows), len({row[i] for row in rows}))
        for i, (name, kind) in enumerate(types)
    )
    quality = Quality(score, 100, 100, 100, 100)
    converted = tuple(kind in SQL_TYPES for _, kind in types)
    cleaned = Cleaned(len(rows), columns, converted, (), quality, quality)
    with connect(folder / "tmp") as db:
        analysis = analyze(db, folder, cleaned, objective)
        conclusion = decide(analysis, score, objective)
        cube = build_cube(db, analysis, conclusion)
        dashboard(db, analysis, cube)
    return analysis, conclusion, cube


def noise(seed: int, rows: int = 400) -> Table:
    """Aucun signal : tout est tiré au hasard, avec des montants très étalés."""
    r = random.Random(seed)
    day = dt.date(2024, 1, 1)
    return {
        "date": (ColumnType.DATE, [day + dt.timedelta(r.randrange(700)) for _ in range(rows)]),
        "ville": (ColumnType.CATEGORY, [r.choice("ABCDE") for _ in range(rows)]),
        "canal": (ColumnType.CATEGORY, [r.choice("XYZ") for _ in range(rows)]),
        "statut": (ColumnType.CATEGORY, [r.choice(["ok", "ok", "retard"]) for _ in range(rows)]),
        "fidele": (ColumnType.BOOLEAN, [r.random() < 0.3 for _ in range(rows)]),
        "montant": (ColumnType.NUMBER, [r.lognormvariate(8, 1) for _ in range(rows)]),
        "note": (ColumnType.NUMBER, [r.gauss(12, 3) for _ in range(rows)]),
        "poids": (ColumnType.NUMBER, [r.uniform(1, 30) for _ in range(rows)]),
    }


def signals(rows: int = 900) -> Table:
    """Quatre signaux connus : une ville, un transporteur, un lien et une hausse."""
    r = random.Random(7)
    table = noise(7, rows)
    dates = sorted(table["date"][1])
    towns, senders = table["ville"][1], [r.choice(["Rapido", "Navette", "Colis"]) for _ in dates]
    months = [(d - dates[0]).days / 30 for d in dates]
    amounts = [
        1000 + 60 * month + (900 if town == "C" else 0) + r.gauss(0, 300)
        for town, month in zip(towns, months, strict=True)
    ]
    late = [r.random() < (0.45 if s == "Rapido" else 0.08) for s in senders]
    return {
        "date": (ColumnType.DATE, dates),
        "ville": (ColumnType.CATEGORY, towns),
        "transporteur": (ColumnType.CATEGORY, senders),
        "statut": (ColumnType.CATEGORY, ["retard" if x else "livré" for x in late]),
        "montant": (ColumnType.NUMBER, amounts),
        "poids": (ColumnType.NUMBER, [a / 100 + r.gauss(0, 5) for a in amounts]),
    }


# --- Statistiques ---


def test_against_published_tables() -> None:
    assert isclose(t_p_value(2.228, 10), 0.05, abs_tol=1e-4)
    assert isclose(t_p_value(3.291, 1e6), 0.001, abs_tol=1e-5)
    assert isclose(t_quantile(5), 2.5706, abs_tol=1e-4)
    assert isclose(t_quantile(30), 2.0423, abs_tol=1e-4)
    assert isclose(correlation_p_value(0.361, 30), 0.05, abs_tol=1e-3)
    assert benjamini_hochberg([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.02, 0.04, 0.04, 0.02])


def test_welch_and_merge() -> None:
    a, b = [27.5, 21.0, 19.0, 23.6, 17.0], [27.1, 22.0, 20.8, 23.4, 23.4, 23.5, 25.8]
    with duckdb.connect() as db:

        def group(values: list[float]) -> Group:
            row = db.execute(
                "SELECT count(x), avg(x), var_samp(x) FROM unnest(?::DOUBLE[]) t(x)", [values]
            ).fetchone()
            assert row
            return Group(*row)

        found = merge([group(a), group(b)])
        assert (found.n, found.mean, found.var) == pytest.approx(
            (12, group(a + b).mean, group(a + b).var)
        )
        gap = welch(group(a), group(b))
    assert gap and gap.low < gap.value < gap.high and gap.low < 0 < gap.high and gap.p > 0.05


def test_line_and_surprises() -> None:
    r = random.Random(1)
    points = [(i, 10 + 2 * i + r.gauss(0, 1)) for i in range(20)]
    points[7] = (7, 60.0)
    fitted = line(points)
    assert fitted
    p = surprises(points, fitted)
    assert p[7] < 1e-6 and min(p[:7] + p[8:]) > 0.05


# --- Trouver ce qui existe ---


def test_known_signals_are_found(tmp_path: Path) -> None:
    analysis, conclusion, _ = study(tmp_path, signals())
    assert analysis.time == Time(0, "date", "month")
    high = {d.finding for d in conclusion.decisions if d.confidence is Confidence.HIGH}
    assert {"correlation-m4-m5", "trend-m4"} <= high
    segments = {(f.measure.label, f.segment) for f in analysis.findings if f.id in high}
    assert {("montant", "C"), ("statut", "Rapido")} <= segments
    late = next(d for d in conclusion.decisions if "Rapido" in d.title)
    assert "« retard »" in late.title and ", contre " in late.title
    assert late.action.startswith("Examinez")


def test_figures_match_a_separate_calculation(tmp_path: Path) -> None:
    analysis, _, _ = study(tmp_path, signals())
    path = (tmp_path / "clean.parquet").as_posix()
    checked = 0
    for f in analysis.findings:
        value = f"c{f.measure.column}"
        if f.measure.value:
            value = f"(c{f.measure.column} = '{f.measure.value}')::INT"
        if f.dimension:
            row = query(f"""SELECT avg({value}) FILTER (d = s),
                avg({value}) FILTER (d <> s),
                count(*) FILTER (d = s), count(*) FILTER (d <> s)
                FROM (SELECT *, c{f.dimension.column} AS d, '{f.segment}' AS s FROM '{path}')
                """)
            ids = ("mean", "rest", "rows", "rest_rows")
            assert row == pytest.approx([f[id_].value for id_ in ids])
            checked += 1
        elif f.other:
            text = f"SELECT corr({value}, c{f.other.column}), count(*) FROM '{path}'"
            assert query(text) == pytest.approx((f["pearson"].value, f["rows"].value))
            checked += 1
    assert checked >= 3


@pytest.mark.parametrize("seed", [7, 8])
def test_every_number_comes_from_a_figure(tmp_path: Path, seed: int) -> None:
    analysis, conclusion, _ = study(tmp_path, signals() if seed == 7 else noise(seed))
    findings = {f.id: f for f in analysis.findings}
    for decision in conclusion.decisions:
        finding = findings[decision.finding]
        allowed = " ".join(f"{x.text} {x.label}" for x in finding.figures)
        text = f"{decision.title} {decision.evidence} {decision.action}"
        text = text.replace("L'échelle va de −1 à 1 ; 0 veut dire aucun lien.", "")
        for written in re.findall(r"[−\d][\d\u00a0,]*", text):
            assert written.strip("\u00a0,") in allowed, (written, text)


def test_objective_comes_first(tmp_path: Path) -> None:
    _, conclusion, _ = study(tmp_path, signals(), "Réduire les retards par transporteur")
    assert "Rapido" in conclusion.decisions[0].title


def test_opposite_measures_never_condemn(tmp_path: Path) -> None:
    """Moins vendu mais plus cher : ni « à examiner en priorité », ni « à imiter »."""
    r = random.Random(4)
    products = [r.choice(["Riz", "Huile", "Savon parfumé"]) for _ in range(900)]
    scale = {"Riz": (4, 900, 90), "Huile": (10, 400, 80), "Savon parfumé": (10, 400, -90)}
    table: Table = {
        "produit": (ColumnType.CATEGORY, products),
        **{
            name: (ColumnType.NUMBER, [scale[p][i] + r.gauss(0, noise) for p in products])
            for i, (name, noise) in enumerate(
                {"quantité": 1.5, "montant": 200, "Marge": 40}.items()
            )
        },
    }
    _, conclusion, _ = study(tmp_path, table)
    soap, rice = (
        next(d for d in conclusion.decisions if d.filter.value == name)
        for name in ("Savon parfumé", "Riz")
    )
    assert soap.title.startswith("Savon parfumé est en négatif : −") and "de marge" in soap.title
    assert not soap.mixed and "en priorité" in soap.action
    assert rice.mixed and rice.action.startswith("Ne décidez pas sur ce seul chiffre")
    assert conclusion.decisions.index(soap) < conclusion.decisions.index(rice)


def test_low_quality_lowers_confidence(tmp_path: Path) -> None:
    _, medium, _ = study(tmp_path, signals(), score=80)
    assert {d.confidence for d in medium.decisions} == {Confidence.MEDIUM}
    _, low, _ = study(tmp_path, signals(), score=50)
    assert {d.confidence for d in low.decisions} == {Confidence.LOW} and low.message


# --- Ne rien inventer ---


def test_noise_never_gives_high_confidence(tmp_path: Path) -> None:
    decided = 0
    for seed in range(20):
        analysis, conclusion, _ = study(tmp_path, noise(seed))
        assert analysis.tests > 30
        assert all(d.confidence is not Confidence.HIGH for d in conclusion.decisions)
        decided += any(d.confidence is Confidence.MEDIUM for d in conclusion.decisions)
    assert decided <= 4  # 5 % attendus par construction


def test_obvious_links_are_set_aside(tmp_path: Path) -> None:
    r = random.Random(3)
    quantity = [r.randint(1, 30) for _ in range(300)]
    price = [r.uniform(5, 90) for _ in range(300)]
    table: Table = {
        "quantite": (ColumnType.NUMBER, quantity),
        "prix": (ColumnType.NUMBER, price),
        "montant": (ColumnType.NUMBER, [q * p for q, p in zip(quantity, price, strict=True)]),
        "gamme": (ColumnType.CATEGORY, ["haut" if p > 47 else "bas" for p in price]),
    }
    analysis, conclusion, _ = study(tmp_path, table)
    assert not [f for f in analysis.findings if f.other and "montant" in f.other.label]
    assert any("se calcule" in s.reason for s in analysis.skipped)
    assert all(d.finding != "correlation-m0-m2" for d in conclusion.decisions)


@pytest.mark.parametrize("rows", [1, 5])
def test_tiny_tables_do_not_conclude(tmp_path: Path, rows: int) -> None:
    _, conclusion, cube = study(tmp_path, noise(1, rows))
    assert not conclusion.decisions and conclusion.message
    assert sum(cube["cells"]["n"]) == rows


# --- Cube ---


def test_cube_matches_duckdb(tmp_path: Path) -> None:
    table = noise(5, 600)
    r = random.Random(5)
    for name in ("ville", "montant", "date"):  # des cases vides
        kind, values = table[name]
        table[name] = kind, [None if r.random() < 0.05 else v for v in values]
    kind, _ = table["canal"]
    table["canal"] = kind, [f"canal {int(r.expovariate(0.2)) % 20}" for _ in range(600)]
    analysis, _, cube = study(tmp_path, table)
    path = (tmp_path / "clean.parquet").as_posix()
    dimensions = {d.id: d for d in analysis.dimensions}
    starts = cube["periods"]
    assert any(d["others"] for d in cube["dimensions"])
    for _ in range(80):
        measure = r.choice(cube["measures"])
        filters, where = {}, ["true"]
        for d in r.sample(cube["dimensions"], r.randint(0, 2)):
            kept = set(r.sample(range(len(d["values"]) + 1), r.randint(1, 2)))
            filters[d["id"]] = kept
            names = [name for name, _ in dimensions[d["id"]].values]
            position = "CASE " + " ".join(
                f"WHEN d = '{'Oui' if name == 'Oui' else name}' THEN"
                f" {min(i, len(d['values']) - 1)}" for i, name in enumerate(names)
            ) + f" ELSE {d['empty']} END"  # fmt: skip
            column = f"c{dimensions[d['id']].column}"
            if dimensions[d["id"]].label == "fidele":
                column = f"CASE WHEN {column} THEN 'Oui' ELSE 'Non' END"
            where.append(f"{position.replace('d =', f'{column} =')} IN {(*kept, -1)}")
        between = None
        if r.random() < 0.5:
            i, j = sorted(r.sample(range(len(starts)), 2))
            between = i, j
            unit = cube["period"]
            where.append(
                f"date_trunc('{unit}', c0) BETWEEN DATE '{starts[i]}' AND DATE '{starts[j]}'"
            )
        value = f"c{measure['id'][1:]}"
        value = f"{value}::INT" if measure["role"] == Role.RATE else value
        expected = query(
            f"SELECT count(*), coalesce(sum({value}), 0), count({value}) FROM '{path}'"
            f" WHERE {' AND '.join(where)}"
        )
        found = aggregate(cube, measure["id"], None, filters, between).get(None, (0, 0.0, 0))
        assert found == pytest.approx(expected)


# --- De bout en bout ---


@pytest.mark.parametrize("name", FILES)
def test_five_datasets_end_to_end(tmp_path: Path, name: str) -> None:
    prepared = prepare(DATASETS / name, tmp_path)
    answers = {c.id: Answer(True) for c in prepared.corrections if not c.safe}
    complete(tmp_path, prepared, answers, name=name)
    result = json.loads((tmp_path / "result.json").read_text("utf-8"))
    cube = json.loads((tmp_path / "cube.json").read_text("utf-8"))
    assert result["decisions"] or result["message"]
    assert sum(cube["cells"]["n"]) == result["rows"]
    assert (tmp_path / "report.pdf").read_bytes().startswith(b"%PDF")
    assert all((tmp_path / internal).stat().st_size for internal in EXPORTS)
    with duckdb.connect() as db:
        exported = db.execute(f"FROM '{(tmp_path / 'export.parquet').as_posix()}'").description
    assert tuple(d[0] for d in exported or ()) == prepared.imported.columns
    # Aucune donnée personnelle dans ce qui servira aux textes et au tableau de bord
    shown = json.dumps([result["decisions"], result["dashboard"], cube], ensure_ascii=False)
    assert not re.search(r"@example\.org|\b0[157]( \d\d){4}", shown)


TWICE = """
import sys
from pathlib import Path
from tamis_engine.cleaning import Decision
from tamis_engine.pipeline import complete, prepare
source, folder = map(Path, sys.argv[1:])
prepared = prepare(source, folder)
complete(folder, prepared, {c.id: Decision(True) for c in prepared.corrections if not c.safe},
         name=source.name)
"""


@pytest.mark.parametrize("name", FILES)
def test_two_runs_give_the_same_files(tmp_path: Path, name: str) -> None:
    """Deux programmes séparés : l'ordre interne de Python change de l'un à l'autre."""
    runs = []
    for seed in ("1", "2"):
        folder = tmp_path / seed
        folder.mkdir()
        subprocess.run(  # noqa: S603
            [sys.executable, "-c", TWICE, str(DATASETS / name), str(folder)],
            env=os.environ | {"PYTHONHASHSEED": seed},
            check=True,
        )
        files = {f.name: f.read_bytes() for f in folder.iterdir() if f.is_file()}
        # Le PDF porte sa date de création, à la seconde, et une empreinte qui en dépend.
        files["report.pdf"] = re.sub(
            rb"/CreationDate \(.*?\)|/ID \[.*?\]", b"", files["report.pdf"]
        )
        # Une présentation est un zip daté, qui contient des classeurs datés : on compare les pages.
        with zipfile.ZipFile(io.BytesIO(files.pop("slides.pptx"))) as deck:
            files |= {n: deck.read(n) for n in deck.namelist() if re.search(r"/(slide|chart)s/", n)}
        runs.append(files)
    first, second = runs
    assert {"clean.parquet", "clean.csv", "result.json", "cube.json"} <= first.keys()
    assert [n for n in first if first[n] != second.get(n)] == []


@pytest.mark.parametrize("accept", [True, False, None])
@pytest.mark.parametrize("name", FILES)
def test_impact_adds_up(tmp_path: Path, name: str, accept: bool | None) -> None:
    """Chaque ligne reçue est comptée une fois, et la carte redonne les vrais totaux."""
    prepared = prepare(DATASETS / name, tmp_path)
    questions = [c.id for c in prepared.corrections if not c.safe]
    answers = None if accept is None else {id_: Answer(accept) for id_ in questions}
    result = complete(tmp_path, prepared, answers, name=name)
    flow, bands = result["cleaning"]["flow"], result["cleaning"]["map"]
    kept = sum(part["count"] for part in flow["kept"])
    removed = sum(part["count"] for part in flow["removed"])
    assert flow["received"] == prepared.diagnosis.rows == kept + removed
    assert kept == result["rows"]
    assert (sum(bands["lines"]), sum(bands["removed"])) == (flow["received"], removed)
    raw, clean, issues = (
        f"'{(tmp_path / f'{file}.parquet').as_posix()}'" for file in ("raw", "clean", "issues")
    )
    for column in bands["columns"]:
        c = column["id"]
        assert len(column["empty"]) == len(column["wrong_after"]) == len(bands["lines"])
        gaps, flagged = query(
            "SELECT count(DISTINCT n) FILTER (kind = 'missing'),"
            f" count(DISTINCT n) FILTER (kind <> 'missing') FROM {issues} WHERE col = {c[1:]}"
        )
        assert (sum(column["empty"]), sum(column["wrong"])) == (gaps, flagged)
        assert (sum(column["empty_after"]),) == query(f"SELECT count(*) - count({c}) FROM {clean}")
        assert sum(column["wrong_after"]) <= flagged
    assert (flow["received"],) == query(f"SELECT count(*) FROM {raw}")


def test_impact_tells_where(tmp_path: Path) -> None:
    lines = ["Ville;Montant"] + [
        f"{'Abidjan' if i % 2 else 'Bouaké'};{i % 9 + 1}" for i in range(120)
    ]
    lines[1:4] = ["Abidjan;N/A", "Bouake;3", "Bouaké;voir"]
    source = tmp_path / "source.csv"
    source.write_text("\n".join(lines), encoding="utf-8")
    (tmp_path / "a").mkdir()
    prepared = prepare(source, tmp_path / "a")
    answers = {
        c.id: Answer(c.kind in ("merge", "invalid")) for c in prepared.corrections if not c.safe
    }
    bands = complete(tmp_path / "a", prepared, answers, name="x")["cleaning"]["map"]
    towns, amounts = bands["columns"]
    # Deux lignes par tranche : les trois problèmes sont tout au début du fichier.
    assert (towns["wrong"][:3], towns["wrong_after"][:3]) == ([1, 0, 0], [0, 0, 0])
    assert (amounts["empty"][:3], amounts["wrong"][:3]) == ([1, 0, 0], [0, 1, 0])
    # La valeur illisible a été vidée : elle devient une case vide, elle ne disparaît pas.
    assert (amounts["empty_after"][:3], amounts["wrong_after"][:3]) == ([1, 1, 0], [0, 0, 0])


def test_sample_and_matrix(tmp_path: Path) -> None:
    prepared = prepare(DATASETS / "ventes.csv", tmp_path)
    answers = {c.id: Answer(True) for c in prepared.corrections if not c.safe}
    result = complete(tmp_path, prepared, answers, name="ventes.csv")
    cube = json.loads((tmp_path / "cube.json").read_text("utf-8"))
    sample, matrix = result["dashboard"]["sample"], result["dashboard"]["matrix"]
    assert len(sample["t"]) == min(400, result["rows"])
    names = {c["id"]: c["name"] for c in result["columns"]}
    path = f"'{(tmp_path / 'clean.parquet').as_posix()}'"
    for i in range(0, len(sample["t"]), 40):  # chaque grain est une vraie ligne du fichier propre
        where = ["true"]
        for shown, values in zip(cube["dimensions"], sample["d"], strict=True):
            if values[i] < shown["empty"] - bool(shown["others"]):
                label = shown["values"][values[i]]["label"].replace("'", "''")
                where.append(f"c{shown['id'][1:]} = '{label}'")
        for measure, values in zip(sample["measures"], sample["v"], strict=True):
            assert names[f"c{measure['id'][1:]}"] == measure["label"]
            value = values[i]
            where.append(
                f"c{measure['id'][1:]} IS NOT DISTINCT FROM {'NULL' if value is None else value}"
            )
        assert query(f"SELECT count(*) FROM {path} WHERE {' AND '.join(where)}")[0] >= 1
    for link in matrix["links"]:
        a, b = (f"c{link[side][1:]}" for side in "ab")
        assert query(f"SELECT corr({a}, {b}) FROM {path}")[0] == pytest.approx(
            link["pearson"], abs=6e-4
        )
        found = f"correlation-{link['a']}-{link['b']}" in {f["id"] for f in result["findings"]}
        assert not found or link["state"] == "linked"


@pytest.mark.parametrize(
    ("cell", "risky"),
    [
        ("=1+1", True), ("@SUM(A1)", True), ("+cmd|' /C calc'!A0", True),
        ("-1+cmd|' /C calc'!A0", True), ("+1+HYPERLINK(\"http://x\")", True),
        ("+1+HYPERLINK (\"http://x\")", True), ("-1+LOG10 \n (1)", True),
        ("-2+3\n+LOG10(1)", True), ("+1+'autre'!A1", True),
        ("+225 07 01 02 03", False), ("+33 (0)1 02 03", False), ("-5 kg", False),
        ("- 3,5", False), ("Prix (net)", False), ("a|b", False),
    ],
)  # fmt: skip
def test_formulas_are_neutralised(cell: str, risky: bool) -> None:
    found = duckdb.execute(f"SELECT {_safe('$1')}", [cell]).fetchall()
    assert found == [(("'" if risky else "") + cell,)]


def test_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source, target = tmp_path / "source.csv", tmp_path / "sortie"
    source.write_text('nom"x;=calcul;texte\nA;1,5;=1+1\nB;2;+225 07\nC;3;@x\n', encoding="utf-8")
    before = source.read_bytes()
    assert main(["analyser", str(source), "--sortie", str(target)]) == 0
    assert "ne permettent pas de conclure" in capsys.readouterr().out
    assert {p.name for p in target.iterdir()} == set(EXPORTS.values())
    text = (target / "donnees-propres.csv").read_text("utf-8-sig")
    assert text.splitlines() == [
        '"nom""x";\'=calcul;texte',
        "A;1,5;'=1+1",
        "B;2,0;+225 07",
        "C;3,0;'@x",
    ]
    assert source.read_bytes() == before
    assert main(["analyser", str(source), "--sortie", str(target)]) == 1
    assert main(["analyser", str(tmp_path / "absent.csv")]) == 1


def test_numbers_are_readable() -> None:
    texts = [number(v) for v in (1234567.8, 12.5, 0.01234, -3, 1e-7, 0)]
    assert texts == ["1\u00a0234\u00a0568", "12,5", "0,0123", "−3", "1,0e−07", "0"]
