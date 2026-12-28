"""La recherche de l'assistant : à jour, juste, et mesurée sur des questions de visiteurs."""

import re
import sys
from math import sumprod
from pathlib import Path

import pytest
from tamis_api.helpdesk import GIVEN
from tamis_api.rag.search import HERE, open_index, terms
from tamis_api.rag.vectors import Words

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))

import rag


def test_the_index_matches_the_documents() -> None:
    """Un document a changé ? uv run --env-file .env.production scripts/rag.py questions"""
    built = rag.build()
    # Pas « == » dans l'assertion : pytest écrirait 300 Ko de différences.
    same = built == (HERE / "passages.json").read_text("utf-8")
    assert same, "Index périmé : lancez scripts/rag.py questions"


def test_every_card_leads_to_a_page() -> None:
    for passage in open_index().passages:
        assert passage.text
        assert len(passage.text) < 2 * rag.LONGEST
        # Une page du site, ou rien : aucun lien vers le code source.
        assert re.fullmatch(r"(/[a-z-]+)?", passage.url)
        assert len(passage.vectors) == 1 + len(passage.questions)


@pytest.mark.parametrize(("name", "least"), [("rag_questions", 0.9), ("rag_control", 0.9)])
def test_the_right_source_is_found(name: str, least: float) -> None:
    """La bonne source est parmi les 8 passages envoyés à l'IA. Contrôle : jamais servi à régler."""
    ranks = rag.measure(open_index(), name)["les deux (RRF)"]
    assert rag.share(ranks, 8) >= least


def test_words_lose_accents_and_endings() -> None:
    assert terms("Les données supprimées de l'année") == terms("DONNEE supprimer annee")
    assert terms("Est-ce que vous pouvez ?") == ["pouvez"]


def test_close_meanings_have_close_vectors() -> None:
    words = Words(HERE / "words.bin")
    price, cost, weather = (words.vector(w) for w in ("prix", "coût", "météo"))
    assert sumprod(price, cost) > sumprod(price, weather) + 0.1
    assert sum(x * x for x in price) == pytest.approx(1)
    assert not any(words.vector("?"))


def test_a_damaged_file_is_refused(tmp_path: Path) -> None:
    broken = tmp_path / "words.bin"
    broken.write_bytes((HERE / "words.bin").read_bytes()[:-10])
    with pytest.raises(ValueError, match="abîmé"):
        Words(broken)


def test_a_suggested_question_has_its_answer() -> None:
    """Une question proposée mène à la fiche qui y répond, sinon elle tromperait le visiteur."""
    index = open_index()
    proposed = [p for p in index.passages if p.ask]
    assert len(proposed) > 40
    lost = [p.ask for p in proposed if p not in index.search(p.ask, GIVEN)]
    assert not lost


@pytest.mark.parametrize(
    ("status", "answer", "ok"),
    [
        ("answered", "Non, 10 Mo au plus.", True),
        ("answered", "Oui, 10 Mo au plus.", False),
        ("answered", "Une annonce de 10 Mo.", False),
        ("unknown", "", False),
    ],
)
def test_an_answer_is_marked_by_its_facts(status: str, answer: str, ok: bool) -> None:
    expected = {"all": [["non", "impossible"], ["10 mo"]], "none": ["oui"]}
    assert rag.right(expected, status, answer) is ok
    assert rag.right({"unknown": True}, status, answer) is (status == "unknown")
