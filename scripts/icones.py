# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow>=12"]
# ///
"""Les icônes de l'application, dessinées comme le favicon : des grains blancs, un citron.

uv run scripts/icones.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

DOSSIER = Path(__file__).parents[1] / "web/public"
GRAIN, FOND, CITRON = "#ffffff", "#2a349f", "#d8f24a"


def dessiner(cote: int, nom: str, part: float, arrondi: float = 0) -> None:
    """« part » : la place du dessin. Le téléphone découpe parfois l'icône en rond."""
    n = cote * 4
    image = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    trait = ImageDraw.Draw(image)
    trait.rounded_rectangle((0, 0, n - 1, n - 1), n * arrondi, fill=FOND)
    for x, y, teinte in ((-1, -1, GRAIN), (1, -1, GRAIN), (-1, 1, GRAIN), (1, 1, CITRON)):
        cx, cy, r = (n * (0.5 + 0.172 * part * k) for k in (x, y, 0))
        r = n * 0.141 * part
        trait.ellipse((cx - r, cy - r, cx + r, cy + r), fill=teinte)
    image.resize((cote, cote), Image.Resampling.LANCZOS).save(DOSSIER / nom, optimize=True)


if __name__ == "__main__":
    dessiner(192, "icone-192.png", 1, 0.25)
    dessiner(512, "icone-512.png", 1, 0.25)
    dessiner(512, "icone-ronde-512.png", 0.8)
    dessiner(180, "icone-apple.png", 1)
