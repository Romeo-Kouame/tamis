"""Écrit la police des titres : Mona Sans réduite au français, largeur fixe, renommée.

La licence OFL réserve le nom « Mona » : une version modifiée doit porter un autre nom.
Depuis `web/` :
uv run --no-project --with fonttools --with brotli python ../scripts/police_titres.py
"""

from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

SOURCE = Path("node_modules/@fontsource-variable/mona-sans")
SORTIE = Path("app/assets/fonts")
CARACTERES = [
    *range(0x20, 0x7F),
    *range(0xA0, 0x100),
    *(0x152, 0x153, 0x178, 0x2013, 0x2019, 0x201C, 0x201D, 0x2026, 0x202F, 0x20AC, 0x2212),
]

police = TTFont(SOURCE / "files/mona-sans-latin-wdth-normal.woff2")
police = instancer.instantiateVariableFont(police, {"wght": (600, 800), "wdth": 110})
options = subset.Options()
options.flavor = "woff2"
options.hinting = False
options.layout_features = ["kern", "liga", "calt", "tnum", "ccmp", "locl", "mark"]
reduction = subset.Subsetter(options)
reduction.populate(unicodes=CARACTERES)
reduction.subset(police)
for nom in list(police["name"].names):
    if nom.nameID in (0, 13, 14):  # auteur et licence : à conserver
        continue
    if nom.nameID in (1, 4, 16):
        nom.string = "Tamis Titres"
    elif nom.nameID in (3, 6, 25):
        nom.string = "TamisTitres"
    elif "Mona" in nom.toUnicode():
        police["name"].names.remove(nom)
SORTIE.mkdir(parents=True, exist_ok=True)
police.flavor = "woff2"
police.save(SORTIE / "tamis-titres.woff2")
(SORTIE / "LICENCE-OFL.txt").write_bytes((SOURCE / "LICENSE").read_bytes())
