"""Un second fichier du même modèle retrouve les réponses du premier, sans rien décider seul."""

from typing import Any

from helpers import Tamis


def start(tamis: Tamis, who: dict[str, str], content: bytes, name: str = "janvier.csv") -> str:
    job = tamis.send(who, content, mode="review", name=name).json()["id"]
    tamis.work()
    return f"/v1/jobs/{job}"


def answer(tamis: Tamis, who: dict[str, str], url: str, **content: Any) -> None:
    sent = tamis.http.post(f"{url}/decisions", json=content, headers=who)
    assert sent.status_code == 202, sent.text
    tamis.work()


def questions(tamis: Tamis, who: dict[str, str], url: str) -> list[dict[str, Any]]:
    found = tamis.http.get(f"{url}/corrections", headers=who).json()["corrections"]
    return [c for c in found if not c["safe"]]


def recipe(tamis: Tamis, who: dict[str, str], url: str) -> Any:
    found = tamis.http.get(f"{url}/recipe", headers=who)
    assert found.status_code == 200, found.text
    return found.json()


def first_file(tamis: Tamis, who: dict[str, str], sales: bytes) -> dict[str, Any]:
    """Tout est accepté, sauf les doublons. Rend les réponses, par genre de correction."""
    url = start(tamis, who, sales)
    assert recipe(tamis, who, url) is None
    answer(tamis, who, url, kind="types", columns={"Ville": "text"}, sensitive=["Ville"],
           remember=True)  # fmt: skip
    asked = questions(tamis, who, url)
    given = {
        q["id"]: {"accept": q["kind"] != "duplicates",
                  "method": q["options"][-1]["method"] if q["options"] else None}
        for q in asked
    }  # fmt: skip
    answer(tamis, who, url, kind="corrections", corrections=given, remember=True)
    return {q["kind"]: given[q["id"]] for q in asked}


def test_the_next_file_finds_the_answers(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    given = first_file(tamis, awa, sales)
    assert {"duplicates", "fill"} <= given.keys()

    # Le mois suivant : une colonne de plus, une autre écrite autrement, d'autres lignes.
    lines = sales.decode().splitlines()
    lines[0] = lines[0].replace("Montant", "MONTANT") + ";Note"
    later = "\n".join([lines[0], *(f"{line};{i % 240 % 7}" for i, line in enumerate(lines[1:]))])
    url = start(tamis, awa, later.encode(), "fevrier.csv")
    found = recipe(tamis, awa, url)
    assert (found["file_name"], found["columns"]) == ("janvier.csv", {"Ville": "text"})
    assert found["sensitive"] == ["Ville"]
    assert found["corrections"] == {}
    # Valider les types met le même modèle à jour : les corrections de janvier restent là.
    answer(tamis, awa, url, kind="types", columns=found["columns"], remember=True)
    assert tamis.sql("SELECT count(*), max(file_name) FROM recipes") == [(1, "janvier.csv")]
    filled = recipe(tamis, awa, url)["corrections"]
    kinds = {q["id"]: q["kind"] for q in questions(tamis, awa, url)}
    assert {kinds[id_]: value for id_, value in filled.items()} == {
        kind: value for kind, value in given.items() if kind in {kinds[id_] for id_ in filled}
    }
    assert {"duplicates", "fill"} <= {kinds[id_] for id_ in filled}
    # Proposer n'est pas répondre : l'analyse attend toujours.
    assert tamis.http.get(url, headers=awa).json()["waiting_for"] == "corrections"


def test_a_merge_is_only_recognised_by_its_exact_spellings(tamis: Tamis, sales: bytes) -> None:
    def merges(url: str) -> dict[str, bool]:
        found = recipe(tamis, awa, url)
        return {id_: a["accept"] for id_, a in (found or {"corrections": {}})["corrections"].items()
                if id_.startswith("merge")}  # fmt: skip

    awa = tamis.key()
    url = start(tamis, awa, sales)
    answer(tamis, awa, url, kind="types")
    asked = questions(tamis, awa, url)
    assert any(q["kind"] == "merge" for q in asked)
    yes = {q["id"]: {"accept": True} for q in asked}
    answer(tamis, awa, url, kind="corrections", corrections=yes, remember=True)
    for content, expected in ((sales + b"\n", 1), (sales.replace(b"bouake", b"BOUAKE"), 0)):
        url = start(tamis, awa, content)
        answer(tamis, awa, url, kind="types")
        assert len(merges(url)) == expected
    # Aucune valeur du fichier en base, seulement des noms de colonnes et des empreintes.
    stored = str(tamis.sql("SELECT * FROM recipes")).lower()
    assert "bouak" not in stored and "abidjan" not in stored


def test_recipes_belong_to_one_client(tamis: Tamis, sales: bytes) -> None:
    awa, koffi = tamis.key(), tamis.key("Koffi")
    first_file(tamis, awa, sales)
    [(kept,)] = tamis.sql("SELECT id::text FROM recipes")
    assert recipe(tamis, koffi, start(tamis, koffi, sales)) is None
    url = start(tamis, awa, sales)
    assert tamis.http.get(f"{url}/recipe", headers=koffi).status_code == 404
    path = f"/v1/recipes/{kept}"
    assert tamis.http.delete(path, headers=koffi).status_code == 404
    assert recipe(tamis, awa, url)["id"] == kept
    assert tamis.http.delete(path, headers=awa).status_code == 204
    assert recipe(tamis, awa, url) is None


def test_nothing_is_kept_unless_asked(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    url = start(tamis, awa, sales)
    answer(tamis, awa, url, kind="types", columns={"Ville": "text"})
    assert tamis.sql("SELECT count(*) FROM recipes") == [(0,)]
    # Un fichier sans rapport ne reçoit pas les réponses d'un autre.
    first_file(tamis, awa, sales)
    other = "Nom;Classe;Note\n" + "\n".join(f"Élève {i};{i % 4 + 3}e;{i % 21}" for i in range(80))
    assert recipe(tamis, awa, start(tamis, awa, other.encode())) is None


def test_the_oldest_leaves_its_place(tamis: Tamis, sales: bytes) -> None:
    awa = tamis.key()
    tamis.sql(
        "INSERT INTO recipes (client_id, file_name, columns, updated_at)"
        " SELECT c.id, n::text, '{}', now() - n * interval '1 day'"
        " FROM clients c, generate_series(1, 20) n"
    )
    url = start(tamis, awa, sales)
    answer(tamis, awa, url, kind="types", remember=True)
    names = {name for (name,) in tamis.sql("SELECT file_name FROM recipes")}
    assert len(names) == 20 and "janvier.csv" in names and "20" not in names
