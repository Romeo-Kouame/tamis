"""Trouve les passages de la documentation qui répondent à une question.

Deux recherches se complètent. Celle par mots (BM25) retrouve un terme précis : « Parquet ».
Celle par sens (vecteurs) retrouve « supprimer mes fichiers » quand on écrit « effacer mes
données ». Leurs classements sont fusionnés par rang (RRF) : leurs scores ne se comparent pas.
Chaque passage est aussi rangé sous quelques questions types, écrites d'avance par une IA : un
visiteur demande « ça coûte combien ? », la documentation dit « gratuit ».
"""

import json
import re
from base64 import b64decode
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cache
from itertools import batched
from math import log, sumprod
from pathlib import Path

from tamis_engine.columns import plain_name

from tamis_api.rag.vectors import STOP, Words

HERE = Path(__file__).parent
K1, B = 2.0, 0.8  # réglages de BM25, avec une pénalité modérée pour les longs passages
TITLE_WEIGHT = 4  # le titre résume le passage : ses mots comptent plus
# Réglés sur les questions de réglage, puis vérifiés sur d'autres : `scripts/rag.py mesurer`.
FUSION, DEPTH = 5, 50  # constante de RRF : petite, les premiers rangs comptent plus ; et rangs lus
WORDS_WEIGHT = 2.0  # la recherche par mots se trompe moins ici
CARD_WEIGHT = 1.2  # une fiche est écrite pour un visiteur, les autres documents pour un développeur


@dataclass(frozen=True)
class Passage:
    id: str
    place: str  # le document ou la page
    title: str
    url: str
    text: str
    ask: str = ""  # la question à proposer à un visiteur qui n'a pas encore lu ce passage
    page: str = ""  # la page du site qui aide à aller plus loin
    questions: tuple[str, ...] = ()
    vectors: tuple[tuple[float, ...], ...] = ()  # le texte, puis chaque question


def terms(text: str) -> list[str]:
    """Mots sans accents ni terminaisons courantes, sans les mots vides."""
    found = []
    for word in re.findall(r"[a-z0-9]+", plain_name(text.replace("’", "'"))):
        if word not in STOP:
            found.append(re.sub(r"(ements?|ations?|ees?|er|es|ent|e|s|x)$", "", word)
                         if len(word) > 4 else re.sub(r"[sx]$", "", word))  # fmt: skip
    return found


class Index:
    def __init__(self, passages: list[Passage], words: Words) -> None:
        self.passages, self.words = passages, words
        self._counts = [
            Counter(terms(" ".join([*[p.title] * TITLE_WEIGHT, p.text, *p.questions])))
            for p in passages
        ]
        self._lengths = [sum(count.values()) for count in self._counts]
        self._mean = sum(self._lengths) / len(passages)
        seen = Counter(term for count in self._counts for term in count)
        self._rarity = {t: log(1 + (len(passages) - n + 0.5) / (n + 0.5)) for t, n in seen.items()}

    def by_words(self, question: str) -> list[tuple[float, int]]:
        asked, found = set(terms(question)), []
        for i, count in enumerate(self._counts):
            size = K1 * (1 - B + B * self._lengths[i] / self._mean)
            score = sum(
                self._rarity[t] * count[t] * (K1 + 1) / (count[t] + size)
                for t in asked if t in count
            )  # fmt: skip
            if score:
                found.append((score, i))
        return sorted(found, reverse=True)

    def by_meaning(self, question: str) -> list[tuple[float, int]]:
        asked = self.words.vector(question)
        found = [
            (max(sumprod(asked, vector) for vector in p.vectors), i)
            for i, p in enumerate(self.passages)
        ]
        return sorted(found, reverse=True) if any(asked) else []

    def search(self, question: str, limit: int = 5) -> list[Passage]:
        merged: defaultdict[int, float] = defaultdict(float)
        rankings = ((self.by_words, WORDS_WEIGHT), (self.by_meaning, 1.0))
        for method, weight in rankings:
            for rank, (_, i) in enumerate(method(question)[:DEPTH], 1):
                merged[i] += weight / (FUSION + rank)
        for i in merged:
            if self.passages[i].id.startswith("fiche#"):
                merged[i] *= CARD_WEIGHT
        best = sorted(merged, key=lambda i: (-merged[i], i))[:limit]
        return [self.passages[i] for i in best]


@cache
def open_index() -> Index:
    """Lu à la première question, puis gardé : une analyse n'en a pas besoin."""
    words = Words(HERE / "words.bin")
    passages = []
    for row in json.loads((HERE / "passages.json").read_text("utf-8")):
        numbers = [x / 127 for x in memoryview(b64decode(row.pop("vectors"))).cast("b")]
        vectors = tuple(batched(numbers, words.size, strict=True))
        row |= {"questions": tuple(row["questions"]), "vectors": vectors}
        passages.append(Passage(**row))
    return Index(passages, words)
