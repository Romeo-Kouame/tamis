"""Prépare et mesure la recherche de l'assistant : api/src/tamis_api/rag/.

    uv run scripts/rag.py index      # après un changement dans la documentation
    uv run scripts/rag.py mesurer    # la bonne source est-elle trouvée ? (--controle)
    uv run --env-file .env.production scripts/rag.py questions
    uv run --env-file .env.production scripts/rag.py reponses   # l'IA répond-elle juste ?
    uv run scripts/rag.py mots --modele DOSSIER --frequences fr_50k.txt

« questions » demande à l'IA cinq questions types pour chaque passage nouveau ou modifié, puis
refait l'index. Elle ne voit que le passage : ni les questions des visiteurs, ni celles des mesures.
« reponses » pose de vraies questions à la vraie IA et cherche dans ses réponses les faits attendus.
« mots » ne sert qu'à changer de modèle ou de vocabulaire. DOSSIER contient tokenizer.json et
model.safetensors de minishlab/potion-multilingual-128M (Hugging Face, licence MIT, 512 Mo).
"""

import argparse
import html
import json
import os
import re
import struct
import sys
import time
from array import array
from base64 import b64encode
from collections.abc import Iterator
from hashlib import sha256
from pathlib import Path

from tamis_api.assistant import Groq, Unavailable
from tamis_api.explain import Question
from tamis_api.helpdesk import Asked, _steps, find
from tamis_api.rag.search import HERE, Index, Passage, open_index
from tamis_api.rag.vectors import START, Words, cut, words_of

ROOT = Path(__file__).parent.parent
LONGEST = 1100  # caractères par passage : une idée, et cinq passages tiennent dans une demande
SIZE = 128  # dimensions gardées ; le modèle range les plus utiles d'abord
SMALL_WORDS = 2  # les morceaux courts permettent de lire n'importe quel mot nouveau
# Ce qui n'est pas encore fait, l'historique et les réglages du serveur n'aident pas un visiteur.
SKIPPED = re.compile(
    r"^(\d+\. )?(versions|risques.*|choix validés.*|évolutions prévues|après la v1"
    r"|si le temps manque|mesures de la recherche|mesures des réponses"
    r"|critères de réussite.*|variables d'environnement|vérifications effectuées|parcours type"
    r"|services et limites vérifiées|test de mémoire réalisé|organisation du code|index"
    r"|ce qui n'a pas de table|composants|mise en page|écrans|états.*|contenu de .*|tests"
    r"|f13.*|f14.*|(demandes|choix) du \d.*)$",
    re.IGNORECASE,
)
DOCUMENTS = {
    "docs/API.md": "Guide de l'API",
    "docs/01-PRD.md": "Exigences produit",
    "docs/02-TRD.md": "Choix techniques",
    "docs/04-UX-UI.md": "Charte graphique",
    "docs/05-SCHEMA-BACKEND.md": "Schéma de la base",
}
PAGES = {
    "confidentialite": "Politique de confidentialité",
    "conditions": "Conditions d'utilisation",
}


# --- Découpage ---


def _plain(markdown: str) -> str:
    """Le texte d'un passage, sans décoration : c'est lui qui est cherché, puis lu par l'IA."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", markdown)
    text = re.sub(r"^\|[-| :]+\|$\n?", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\| *(.*?) *\|$", lambda row: re.sub(r" *\| *", " : ", row[1]), text,
                  flags=re.MULTILINE)  # fmt: skip
    text = re.sub(r"\*\*|`{3}\w*\n?|`|^- \[[ x]\] ", "", text, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _slug(title: str) -> str:
    """Le titre, réduit à un nom court et stable."""
    return re.sub(r" ", "-", re.sub(r"[^\w\- ]", "", title.lower()).strip())


def _pieces(text: str) -> list[str]:
    """Coupe entre deux paragraphes, sinon entre deux lignes, jamais dans une phrase."""
    parts, current = [], ""
    blocks = [b if len(b) <= LONGEST else b.split("\n") for b in text.split("\n\n")]
    for block in blocks:
        for i, line in enumerate(block if isinstance(block, list) else [block]):
            joint = "\n" if isinstance(block, list) and i else "\n\n"
            if current and len(current) + len(line) > LONGEST:
                parts.append(current)
                current = line
            else:
                current = f"{current}{joint}{line}" if current else line
    return [*parts, current]


def _sections(markdown: str) -> list[tuple[list[str], str]]:
    """Chaque titre avec ses titres parents et le texte qui le suit."""
    markdown = re.sub(r"```mermaid.*?```", "", markdown, flags=re.DOTALL)
    path: list[str] = []
    found: list[tuple[list[str], str]] = []
    code = False
    for line in markdown.splitlines():
        code ^= line.startswith("```")
        title = None if code else re.match(r"(#+) (.+)", line)
        if title:
            path = [*path[: len(title[1]) - 1], title[2].strip()]
            found.append((path, ""))
        elif found:
            found[-1] = (found[-1][0], found[-1][1] + line + "\n")
    return found


def _from_document(path: str, place: str) -> list[Passage]:
    found = []
    for titles, body in _sections((ROOT / path).read_text("utf-8")):
        text = _plain(body)
        if len(titles) < 2 or len(text) < 40 or any(SKIPPED.match(t) for t in titles):
            continue
        name = re.sub(r"^[\d.]+ |^F\d+\. ", "", titles[-1])
        for n, part in enumerate(_pieces(text)):
            anchor = _slug(titles[-1])
            identity = f"{Path(path).stem}#{anchor}{f'~{n + 1}' if n else ''}"
            # Les autres documents n'ont pas de page sur le site : le passage se lit sans lien.
            url = "/documentation" if path == "docs/API.md" else ""
            found.append(Passage(identity, place, name, url, part))
    return found


def _from_page(name: str, place: str) -> list[Passage]:
    """Les pages légales du site : leurs titres et leurs phrases, sans les balises."""
    source = (ROOT / f"web/app/pages/{name}.vue").read_text("utf-8")
    source = source[source.index("<PageTexte") : source.index("</PageTexte>")]
    source = source.replace("{{ CONTACT }}", "l'adresse des mentions légales")
    found = []
    for section in re.split(r"<h2[^>]*>", source)[1:]:
        title, body = section.split("</h2>", 1)
        text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</(p|li)>\s*", "\n\n", body)))
        text = re.sub(r"\n\s*\n\s*", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()
        for n, part in enumerate(_pieces(text)):
            identity = f"{name}#{_slug(title)}{f'~{n + 1}' if n else ''}"
            found.append(Passage(identity, place, title, f"/{name}", part, page=f"/{name}"))
    return found


def _from_cards() -> list[Passage]:
    found = []
    for titles, body in _sections((HERE / "connaissances.md").read_text("utf-8")):
        page = re.match(r"page: (\S+)\n(?:question: (.+)\n)?", body)
        if page:
            slug, text = _slug(titles[-1]), _plain(body[page.end() :])
            card = Passage(f"fiche#{slug}", "Tamis en bref", titles[-1], page[1], text,
                           page[2] or "", page[1])  # fmt: skip
            found.append(card)
    return found


def passages() -> list[Passage]:
    found = _from_cards()
    for name, place in PAGES.items():
        found += _from_page(name, place)
    for path, place in DOCUMENTS.items():
        found += _from_document(path, place)
    double = {p.id for p in found if [q.id for q in found].count(p.id) > 1}
    if double:
        raise SystemExit(f"Deux passages portent le même nom : {', '.join(sorted(double))}")
    return found


def build() -> str:
    """Le contenu exact de passages.json. Le test compare le fichier à ce résultat."""
    words, known, rows = Words(HERE / "words.bin"), _known(), []
    for p in passages():
        asked = known.get(p.id, {}).get("questions", [])
        numbers = array("b")
        for text in (f"{p.title}. {p.text}", *asked):
            numbers.extend(round(x * 127) for x in words.vector(text))
        rows.append({"id": p.id, "place": p.place, "title": p.title, "url": p.url, "page": p.page,
                     "ask": p.ask, "text": p.text, "questions": asked,
                     "vectors": b64encode(numbers.tobytes()).decode()})  # fmt: skip
    return json.dumps(rows, ensure_ascii=False, indent=1) + "\n"


# --- Questions types ---

ASK = """Tu prépares la recherche d'un assistant de site. Le site présente Tamis, un outil qui \
nettoie et analyse des fichiers de données.

Tu reçois des passages de sa documentation. Pour chacun, écris exactement 5 questions auxquelles \
ce passage répond, comme les écrirait un visiteur qui ne l'a pas lu : phrases courtes, mots de \
tous les jours, sans reprendre les mots du passage quand un synonyme existe. Varie : une question \
très courte, une à la première personne, une dite autrement que dans le passage. Un passage \
technique appelle les questions d'un développeur ou d'un recruteur. N'écris pas « le passage » ni \
« ce texte »."""
_LIST = {"type": "array", "items": {"type": "string"}}
FORM = {
    "type": "object",
    "properties": {"passages": {"type": "array", "items": {
        "type": "object", "properties": {"numero": {"type": "integer"}, "questions": _LIST},
        "required": ["numero", "questions"], "additionalProperties": False}}},
    "required": ["passages"], "additionalProperties": False,
}  # fmt: skip


def _mark(p: Passage) -> str:
    return sha256(f"{p.title}\n{p.text}".encode()).hexdigest()[:12]


def _known() -> dict[str, dict[str, object]]:
    """Les questions déjà écrites, sans celles d'un passage modifié depuis."""
    file = HERE / "questions.json"
    known = json.loads(file.read_text("utf-8")) if file.exists() else {}
    return {p.id: known[p.id] for p in passages() if known.get(p.id, {}).get("mark") == _mark(p)}


def ask_questions() -> None:
    """Seulement les passages nouveaux ou modifiés. Chaque lot est enregistré dès qu'il arrive."""
    known, found = _known(), passages()
    missing = [p for p in found if p.id not in known]
    groq = Groq("openai/gpt-oss-120b", os.environ["GROQ_API_KEY"], seconds=60)
    while missing:
        batch = missing[:5]
        texts = [{"numero": n, "document": p.place, "titre": p.title, "texte": p.text}
                 for n, p in enumerate(batch, 1)]  # fmt: skip
        try:
            reply = groq.ask(Question(ASK, json.dumps(texts, ensure_ascii=False), FORM)).content
        except Unavailable as problem:
            if problem.reason not in ("http_429", "http_400", "http_503", "timeout", "bad_reply"):
                raise
            print(f"  {problem.reason}, nouvel essai dans 30 s")
            time.sleep(30)
            continue
        for row in reply["passages"]:
            asked = [
                " ".join(q.replace("\u2011", "-").split())[:160]
                for q in row["questions"] if len(q) > 5
            ][:5]  # fmt: skip
            if 1 <= row["numero"] <= len(batch) and len(asked) >= 3:
                p = batch[row["numero"] - 1]
                known[p.id] = {"mark": _mark(p), "questions": asked}
        ordered = {p.id: known[p.id] for p in found if p.id in known}
        written = json.dumps(ordered, ensure_ascii=False, indent=1) + "\n"
        (HERE / "questions.json").write_bytes(written.encode())
        missing = [p for p in found if p.id not in known]
        print(f"  {len(known)} passages sur {len(found)}", flush=True)
        time.sleep(15)  # le palier gratuit compte les jetons par minute


# --- Vocabulaire ---


def keep_words(model: Path, frequencies: Path) -> None:
    """Garde les vecteurs utiles au français : 512 Mo deviennent quelques mégaoctets."""
    vocabulary = json.loads((model / "tokenizer.json").read_text("utf-8"))["model"]["vocab"]
    known = {piece: (i, score) for i, (piece, score) in enumerate(vocabulary)}
    longest = max(map(len, known))
    text = " ".join(line.split()[0] for line in frequencies.read_text("utf-8").splitlines())
    text += " ".join(f" {p.title} {p.text}" for p in passages())
    kept = {i for word in set(words_of(text)) for i in cut(START + word, known, longest)}
    letters = re.compile(rf"{START}?[a-zà-öø-ÿœ0-9]{{1,{SMALL_WORDS}}}")
    kept |= {i for piece, (i, _) in known.items() if letters.fullmatch(piece) or len(piece) == 1
             and ord(piece) < 256}  # fmt: skip
    rows = sorted(kept)
    scales, vectors = array("f"), array("b")
    with (model / "model.safetensors").open("rb") as file:
        header = struct.unpack("<Q", file.read(8))[0]
        tensor = json.loads(file.read(header))["embeddings"]
        width, start = tensor["shape"][1], 8 + header + tensor["data_offsets"][0]
        for i in rows:
            file.seek(start + i * width * 4)
            row = array("f", file.read(SIZE * 4))
            scale = max(map(abs, row)) / 127 or 1.0
            scales.append(scale)
            vectors.extend(round(x / scale) for x in row)
    lines = "\n".join(f"{vocabulary[i][0]}\t{vocabulary[i][1]:.4f}" for i in rows).encode()
    head = struct.pack("<III", len(rows), SIZE, len(lines))
    (HERE / "words.bin").write_bytes(head + lines + scales.tobytes() + vectors.tobytes())
    print(f"{len(rows)} morceaux de mots, {(HERE / 'words.bin').stat().st_size / 1e6:.1f} Mo")


# --- Mesure ---


def measure(index: Index, name: str) -> dict[str, list[int]]:
    """Pour chaque méthode, le rang de la bonne source à chaque question (0 : pas trouvée)."""
    questions = json.loads((ROOT / f"api/tests/{name}.json").read_text("utf-8"))

    def ids(ranking: list[tuple[float, int]]) -> list[str]:
        return [index.passages[i].id for _, i in ranking]

    methods = {
        "mots (BM25)": lambda q: ids(index.by_words(q)),
        "sens (vecteurs)": lambda q: ids(index.by_meaning(q)),
        "les deux (RRF)": lambda q: [p.id for p in index.search(q, 50)],
    }
    return {
        title: [
            next((n for n, x in enumerate(method(q["question"]), 1)
                  if x.split("~")[0] in q["sources"]), 0)
            for q in questions
        ]
        for title, method in methods.items()
    }  # fmt: skip


def share(ranks: list[int], limit: int) -> float:
    return sum(1 for rank in ranks if 0 < rank <= limit) / len(ranks)


def right(expected: dict[str, object], status: str, answer: str) -> bool:
    """Tous les faits attendus, et aucun fait interdit. Un fait a plusieurs écritures possibles."""
    text = " ".join(answer.lower().replace("’", "'").split())
    facts: list[list[str]] = expected.get("all", [])  # type: ignore[assignment]
    wrong: list[str] = expected.get("none", [])  # type: ignore[assignment]
    if expected.get("unknown") and (status == "unknown" or not facts):
        return status == "unknown"
    # « non » ne se cherche pas dans « noncé » : un fait commence au début d'un mot.
    return (
        status == "answered"
        and all(any(re.search(rf"(?<!\w){re.escape(w)}", text) for w in ways) for ways in facts)
        and not any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text) for w in wrong)
    )


def measure_answers() -> None:
    """Par le même chemin que le site : recherche, consigne, vérification des sources."""
    groq = Groq("openai/gpt-oss-20b", os.environ["GROQ_API_KEY"], seconds=30)

    class Real:
        def stream(self, question: Question, *_: object) -> Iterator[str]:
            yield from (part for part in groq.stream(question) if isinstance(part, str))

    questions = json.loads((ROOT / "api/tests/assistant_reponses.json").read_text("utf-8"))
    good = 0
    for asked in questions:
        for _ in range(4):
            time.sleep(25)  # le palier gratuit compte les jetons par minute
            sent = Asked(question=asked["question"])
            *_, last = _steps(sent, find(sent), Real())  # type: ignore[arg-type]
            if last["status"] != "passages":
                break
        ok = right(asked, last["status"], last["answer"] or "")
        good += ok
        print(f"{'juste' if ok else 'FAUX '} | {asked['question']} | {last['status']}"
              f" | {last['answer'] or ''}", flush=True)  # fmt: skip
    print(f"{good} réponses justes sur {len(questions)}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    reader = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    reader.add_argument("action", choices=["index", "mesurer", "questions", "reponses", "mots"])
    reader.add_argument("--controle", action="store_true", help="le jeu jamais utilisé pour régler")
    reader.add_argument("--modele", type=Path)
    reader.add_argument("--frequences", type=Path)
    asked = reader.parse_args()
    if asked.action == "mesurer":
        for title, ranks in measure(
            open_index(), "rag_control" if asked.controle else "rag_questions"
        ).items():
            parts = ", ".join(f"{share(ranks, n):.0%} dans les {n} premiers" for n in (3, 5, 8))
            print(f"{title:16} : {share(ranks, 1):.0%} en tête, {parts} ({len(ranks)} questions)")
        return
    if asked.action == "reponses":
        measure_answers()
        return
    if asked.action == "mots":
        keep_words(asked.modele, asked.frequences)
    if asked.action == "questions":
        ask_questions()
    (HERE / "passages.json").write_bytes(build().encode())
    print(f"{len(passages())} passages")


if __name__ == "__main__":
    main()
