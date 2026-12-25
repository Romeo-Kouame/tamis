"""Transforme un texte en vecteur : la moyenne des vecteurs de ses morceaux de mots.

Deux textes de sens proche ont des vecteurs proches, même sans mot commun. Les vecteurs viennent de
`minishlab/potion-multilingual-128M` (licence MIT), réduits au vocabulaire français : pas de réseau,
pas de carte graphique, quelques mégaoctets de mémoire.
"""

import re
import struct
from array import array
from math import sqrt
from pathlib import Path

from tamis_engine.columns import plain_name

START = "▁"  # le début d'un mot, comme dans le modèle d'origine
MISSING = -30.0  # un caractère inconnu coûte plus cher que tous les morceaux connus
# Mots trop fréquents pour dire de quoi parle un texte. « Tamis » en fait partie : il est partout.
STOP = set(
    re.findall(
        r"\w+",
        "a ai as au aux avec c ca ce ces cet cette comment d dans de des du elle en es est et"
        " eu il ils j je l la le les leur lui m ma mais me mes moi mon n ne nos notre nous on ou"
        " par pas pour qu que quel quelle quels quelles qui quoi s sa se ses si son sont sur t"
        " ta te tes toi ton tu un une vos votre vous y sera etre ont faire fait peut peux puis"
        " dois tamis",
    )
)


def words_of(text: str) -> list[str]:
    """Les mots utiles, avec leurs accents : le modèle les distingue."""
    return [w for w in re.findall(r"[^\W_]+", text.lower()) if plain_name(w) not in STOP]


def cut(word: str, pieces: dict[str, tuple[int, float]], longest: int) -> list[int]:
    """Le découpage le plus probable d'un mot (algorithme de Viterbi)."""
    best: list[tuple[float, int, int | None]] = [(0.0, 0, None)]
    for end in range(1, len(word) + 1):
        options: list[tuple[float, int, int | None]] = [(best[end - 1][0] + MISSING, end - 1, None)]
        for start in range(max(0, end - longest), end):
            if known := pieces.get(word[start:end]):
                options.append((best[start][0] + known[1], start, known[0]))
        best.append(max(options, key=lambda option: option[0]))
    found, end = [], len(word)
    while end:
        _, end, piece = best[end]
        if piece is not None:
            found.append(piece)
    return found[::-1]


class Words:
    def __init__(self, path: Path) -> None:
        """Fichier : nombre de morceaux, dimensions, puis morceaux et poids, échelles, vecteurs."""
        data = path.read_bytes()
        count, self.size, text = struct.unpack_from("<III", data)
        at = struct.calcsize("<III")
        lines = data[at : at + text].decode().split("\n")
        self.pieces: dict[str, tuple[int, float]] = {}
        for i, line in enumerate(lines):
            piece, score = line.split("\t")
            self.pieces[piece] = (i, float(score))
        at += text
        self._scales = array("f", data[at : at + 4 * count])
        self._rows = array("b", data[at + 4 * count :])
        if len(self.pieces) != count or len(self._rows) != count * self.size:
            raise ValueError(f"{path.name} est abîmé.")
        self._longest = max(map(len, self.pieces))

    def split(self, text: str) -> list[int]:
        return [i for word in words_of(text) for i in cut(START + word, self.pieces, self._longest)]

    def vector(self, text: str) -> list[float]:
        """De longueur 1, ou nul si aucun morceau n'est connu."""
        total = [0.0] * self.size
        for i in self.split(text):
            scale = self._scales[i]
            row = self._rows[i * self.size : (i + 1) * self.size]
            total = [t + scale * x for t, x in zip(total, row, strict=True)]
        length = sqrt(sum(x * x for x in total))
        return [x / length for x in total] if length else total
