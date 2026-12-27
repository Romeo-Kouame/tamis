"""Prépare la carte de la Côte d'Ivoire affichée par le site : web/app/data/cote-divoire.json.

    python scripts/carte.py regions.geojson CI.txt

Sources libres, à télécharger avant (licence CC BY 4.0 toutes les deux, citées sous la carte) :
- régions : https://www.geoboundaries.org/api/current/gbOpen/CIV/ADM2/ (Banque mondiale, OCHA),
  puis, pour alléger sans décoller les frontières communes :
  npx mapshaper ADM2.geojson -clean -simplify 1.6% keep-shapes -o regions.geojson precision=0.001
- villes : https://download.geonames.org/export/dump/CI.zip (GeoNames)
"""

import json
import sys
import unicodedata
from math import cos, radians
from pathlib import Path
from typing import Any

TARGET = Path(__file__).parent.parent / "web" / "app" / "data" / "cote-divoire.json"
WIDTH = 1000
MIN_PEOPLE = 15_000
SEATS = {"PPLC", "PPLA", "PPLA2", "PPLA3"}  # chefs-lieux
# Nom de la source : nom en usage, district.
REGIONS = {
    "Agneby-Tiassa": ("Agnéby-Tiassa", "Lagunes"),
    "Bafing": ("Bafing", "Woroba"),
    "Bagoue": ("Bagoué", "Savanes"),
    "Belier": ("Bélier", "Lacs"),
    "Bere": ("Béré", "Woroba"),
    "Bounkani": ("Bounkani", "Zanzan"),
    "Cavally": ("Cavally", "Montagnes"),
    "District Autonome D'Abidjan": ("Abidjan", "Abidjan"),
    "District Autonome De Yamoussoukro": ("Yamoussoukro", "Yamoussoukro"),
    "Folon": ("Folon", "Denguélé"),
    "Gbeke": ("Gbêkê", "Vallée du Bandama"),
    "Gbokle": ("Gbôklé", "Bas-Sassandra"),
    "Goh": ("Gôh", "Gôh-Djiboua"),
    "Gontougo": ("Gontougo", "Zanzan"),
    "Grands Ponts": ("Grands-Ponts", "Lagunes"),
    "Guemon": ("Guémon", "Montagnes"),
    "Hambol": ("Hambol", "Vallée du Bandama"),
    "Haut-Sassandra": ("Haut-Sassandra", "Sassandra-Marahoué"),
    "Iffou": ("Iffou", "Lacs"),
    "Indenie-Djuablin": ("Indénié-Djuablin", "Comoé"),
    "Kabadougou": ("Kabadougou", "Denguélé"),
    "Loh-Djiboua": ("Lôh-Djiboua", "Gôh-Djiboua"),
    "Marahoue": ("Marahoué", "Sassandra-Marahoué"),
    "Me": ("Mé", "Lagunes"),
    "Nawa": ("Nawa", "Bas-Sassandra"),
    "Poro": ("Poro", "Savanes"),
    "San Pedro": ("San-Pédro", "Bas-Sassandra"),
    "Sud-Comoe": ("Sud-Comoé", "Comoé"),
    "Tchologo": ("Tchologo", "Savanes"),
    "Tonkpi": ("Tonkpi", "Montagnes"),
    "Worodougou": ("Worodougou", "Woroba"),
    "N'Zi": ("N'Zi", "Lacs"),
    "Moronou": ("Moronou", "Lacs"),
}
# Communes d'Abidjan : GeoNames les range mal, ces dix centres sont relevés dans ses quartiers.
DISTRICT = {
    "Abobo": (5.4161, -4.0159), "Adjamé": (5.3505, -4.0246), "Attécoubé": (5.3333, -4.0433),
    "Cocody": (5.3499, -3.9817), "Koumassi": (5.2972, -3.9600), "Marcory": (5.3020, -3.9836),
    "Plateau": (5.3230, -4.0200), "Port-Bouët": (5.2568, -3.9430), "Treichville": (5.2960, -4.0060),
    "Yopougon": (5.3400, -4.0750), "Anyama": (5.4946, -4.0518), "Bingerville": (5.3558, -3.8854),
    "Songon": (5.3078, -4.2311),
}  # fmt: skip


def plain(text: str) -> str:
    kept = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in kept if c.isalnum())


def main() -> None:
    regions = json.loads(Path(sys.argv[1]).read_text("utf-8"))["features"]
    points = [p for f in regions for ring in rings(f["geometry"]) for p in ring]
    west, east = min(p[0] for p in points), max(p[0] for p in points)
    south, north = min(p[1] for p in points), max(p[1] for p in points)
    flat = cos(radians((south + north) / 2))  # un pays étroit : une projection simple suffit
    scale = WIDTH / ((east - west) * flat)

    def place(lon: float, lat: float) -> tuple[float, float]:
        return round((lon - west) * flat * scale, 1), round((north - lat) * scale, 1)

    def draw(geometry: dict[str, Any], view: Any) -> str:
        return "".join(
            "M" + "L".join(f"{x:g} {y:g}" for x, y in (view(*p) for p in ring[:-1])) + "Z"
            for ring in rings(geometry)
        )

    described = []
    for f in regions:
        name, district = REGIONS[f["properties"]["shapeName"]]
        ring = max(rings(f["geometry"]), key=len)
        middle = [sum(p[i] for p in ring[:-1]) / (len(ring) - 1) for i in (0, 1)]
        x, y = place(middle[0], middle[1])
        described.append(
            {"nom": name, "district": district, "x": x, "y": y, "d": draw(f["geometry"], place)}
        )

    towns: dict[str, tuple[int, list[Any]]] = {}
    for line in Path(sys.argv[2]).read_text("utf-8").splitlines():
        cells = line.split("\t")
        name, people = cells[1].replace("’", "'"), int(cells[14])
        if cells[6] != "P" or name in DISTRICT:
            continue
        if people < MIN_PEOPLE and cells[7] not in SEATS:
            continue
        # Deux villages du même nom : le plus peuplé.
        if people >= towns.get(plain(name), (-1, []))[0]:
            towns[plain(name)] = people, [name, *place(float(cells[5]), float(cells[4]))]

    # Le district d'Abidjan en gros plan : ses communes se touchent à l'échelle du pays.
    abidjan = next(f for f in regions if "Abidjan" in f["properties"]["shapeName"])["geometry"]
    ring = [p for r in rings(abidjan) for p in r]
    left, top = min(p[0] for p in ring), max(p[1] for p in ring)
    close = 400 / (max(p[0] for p in ring) - left)

    def near(lon: float, lat: float) -> tuple[float, float]:
        return round((lon - left) * close, 1), round((top - lat) * close, 1)

    content = {
        "largeur": WIDTH,
        "hauteur": round((north - south) * scale),
        "regions": sorted(described, key=lambda r: r["nom"]),
        "villes": sorted(town for _, town in towns.values()),
        "abidjan": {
            "largeur": 400,
            "hauteur": round((top - min(p[1] for p in ring)) * close),
            "d": draw(abidjan, near),
            "communes": [[n, *near(lon, lat)] for n, (lat, lon) in sorted(DISTRICT.items())],
        },
    }
    text = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
    TARGET.write_text(text, encoding="utf-8", newline="\n")
    print(len(described), "régions,", len(content["villes"]), "villes,", len(text) // 1000, "ko")


def rings(geometry: dict[str, Any]) -> list[Any]:
    shapes = geometry["coordinates"]
    return [r for s in (shapes if geometry["type"] == "MultiPolygon" else [shapes]) for r in s]


if __name__ == "__main__":
    main()
