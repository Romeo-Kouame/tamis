"""La recherche de l'assistant : à jour, juste, et mesurée sur des questions de visiteurs."""

import re
import sys
from math import sumprod
from pathlib import Path

import pytest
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
    """La bonne source est parmi les 7 passages envoyés à l'IA. Contrôle : jamais servi à régler."""
    ranks = rag.measure(open_index(), name)["les deux (RRF)"]
    assert rag.share(ranks, 7) >= least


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
