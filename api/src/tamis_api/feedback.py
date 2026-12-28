"""Ce que les visiteurs pensent des réponses de l'assistant, sans savoir qui l'a dit.

Trois choses sont gardées : le nombre de réponses par jour, les votes comptés sur le passage qui a
servi, et les questions que leur auteur a choisi de transmettre.
"""

import logging
import re
from uuid import UUID

from fastapi import APIRouter, Request

from tamis_api.access import Owner, RelayOnly, Services, Shared, address, limit
from tamis_api.errors import invalid, not_found
from tamis_api.logs import log_failure
from tamis_api.rag.search import open_index
from tamis_api.schemas import (
    AssistantReport,
    OpenQuestion,
    SentQuestion,
    Vote,
    VotedPassage,
)

DAYS = 30
MAX_QUESTIONS = 300  # en attente : au-delà, c'est un abus
MAX_PASSAGES = 8
# Un e-mail, un lien, un numéro de téléphone. « 20 000 lignes » reste lisible.
PERSONAL = re.compile(r"https?://\S+|\S+@\S+|\+?(?:\d[ ./-]?){7,}\d")
log = logging.getLogger("tamis")
router = APIRouter()


def count_answer(shared: Services, kind: str) -> None:
    """Un compteur en panne ne coupe pas une réponse déjà donnée."""
    try:
        with shared.database.system() as db:
            db.execute(
                "INSERT INTO answers_daily AS a (kind) VALUES (%s)"
                " ON CONFLICT (day, kind) DO UPDATE SET count = a.count + 1",
                [kind],
            )
    except Exception as error:
        log_failure(log, error, during="count_answer")


@router.post("/votes", status_code=204, include_in_schema=False, dependencies=[RelayOnly])
def vote(sent: Vote, request: Request, shared: Shared) -> None:
    """Un passage inconnu est refusé : la table ne peut recevoir que des noms de l'index."""
    limit(shared.votes, address(request, shared.settings))
    if all(p.id != sent.passage for p in open_index().passages):
        raise invalid("passage", "Passage inconnu.")
    with shared.database.system() as db:
        db.execute(
            "INSERT INTO answer_votes AS v (passage, useful, useless) VALUES (%s, %s, %s)"
            " ON CONFLICT (day, passage) DO UPDATE SET useful = v.useful + excluded.useful,"
            "  useless = v.useless + excluded.useless",
            [sent.passage, int(sent.useful), int(not sent.useful)],
        )


@router.post("/open-questions", status_code=202, include_in_schema=False, dependencies=[RelayOnly])
def send_question(sent: SentQuestion, request: Request, shared: Shared) -> None:
    """Une adresse ou un long numéro est masqué : la question arrive sans dire de qui elle vient."""
    limit(shared.open_questions, address(request, shared.settings))
    question = " ".join(PERSONAL.sub("…", sent.question).split())
    if len(question) < 2:
        return
    with shared.database.system() as db:
        db.execute(
            "INSERT INTO open_questions (question, reason) SELECT %s, %s"
            " WHERE (SELECT count(*) FROM open_questions) < %s"
            "  AND NOT EXISTS (SELECT 1 FROM open_questions WHERE lower(question) = lower(%s))",
            [question, sent.reason, MAX_QUESTIONS, question],
        )


@router.get("/assistant", tags=["Propriétaire"], summary="Ce que valent les réponses")
def assistant_report(owner: Owner, shared: Shared) -> AssistantReport:
    with shared.database.client(owner.id) as db:
        since = "day > (now() AT TIME ZONE 'UTC')::date - %s"
        counts = db.execute(
            f"SELECT kind, sum(count)::int AS n FROM answers_daily WHERE {since} GROUP BY kind",  # noqa: S608
            [DAYS],
        ).fetchall()
        votes = db.execute(
            "SELECT passage, sum(useful)::int AS useful, sum(useless)::int AS useless"  # noqa: S608
            f" FROM answer_votes WHERE {since} GROUP BY passage ORDER BY 3 DESC, 1",
            [DAYS],
        ).fetchall()
        questions = db.execute(
            "SELECT id, question, reason, created_at FROM open_questions ORDER BY created_at DESC"
        ).fetchall()
    answers, known = {row["kind"]: row["n"] for row in counts}, open_index().passages
    names = {p.id: (p.title, p.place) for p in known}
    return AssistantReport(
        days=DAYS,
        answered=answers.get("answered", 0),
        unknown=answers.get("unknown", 0),
        passages=answers.get("passages", 0),
        useful=sum(row["useful"] for row in votes),
        useless=sum(row["useless"] for row in votes),
        # Un passage renommé depuis garde son ancien nom.
        weak=[
            VotedPassage(
                title=names.get(row["passage"], (row["passage"], ""))[0],
                place=names.get(row["passage"], ("", ""))[1],
                useful=row["useful"], useless=row["useless"],
            )
            for row in votes if row["useless"]
        ][:MAX_PASSAGES],
        questions=[OpenQuestion(**row) for row in questions],
    )  # fmt: skip


@router.delete(
    "/open-questions/{question_id}", status_code=204, tags=["Propriétaire"],
    summary="Effacer une question transmise",
)  # fmt: skip
def delete_question(question_id: UUID, owner: Owner, shared: Shared) -> None:
    with shared.database.client(owner.id) as db:
        if not db.execute("DELETE FROM open_questions WHERE id = %s", [question_id]).rowcount:
            raise not_found()
