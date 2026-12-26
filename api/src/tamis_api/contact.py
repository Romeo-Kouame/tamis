"""Page Contact et nouvelles : ce qu'un visiteur écrit, et ce que le propriétaire lit."""

from uuid import UUID

from fastapi import APIRouter, Request

from tamis_api.access import Owner, RelayOnly, Shared, address, limit
from tamis_api.errors import ApiError, not_found
from tamis_api.schemas import Message, ReceivedMessage, Subscriber, Subscription, Unsubscription

MAX_MESSAGES = 200  # en attente : au-delà, c'est un abus
MAX_SUBSCRIBERS = 5000
router = APIRouter()


def full() -> ApiError:
    message = "Trop de messages en attente. Écrivez à l'auteur par e-mail."
    return ApiError(429, "too_many_requests", message, {"Retry-After": "86400"})


@router.post("/messages", status_code=202, include_in_schema=False, dependencies=[RelayOnly])
def send_message(sent: Message, request: Request, shared: Shared) -> None:
    limit(shared.messages, address(request, shared.settings))
    if sent.website:
        return
    with shared.database.system() as db:
        if db.execute("SELECT count(*) AS n FROM messages").fetchall()[0]["n"] >= MAX_MESSAGES:
            raise full()
        db.execute(
            "INSERT INTO messages (name, email, body) VALUES (%s, %s, %s)",
            [sent.name, sent.email.lower(), sent.body],
        )


@router.get("/messages", tags=["Propriétaire"], summary="Lister les messages reçus")
def list_messages(owner: Owner, shared: Shared) -> list[ReceivedMessage]:
    with shared.database.client(owner.id) as db:
        rows = db.execute(
            "SELECT id, name, email, body, created_at FROM messages ORDER BY created_at"
        ).fetchall()
    return [ReceivedMessage(**row) for row in rows]


@router.delete(
    "/messages/{message_id}", status_code=204, tags=["Propriétaire"], summary="Effacer un message"
)
def delete_message(message_id: UUID, owner: Owner, shared: Shared) -> None:
    with shared.database.client(owner.id) as db:
        if not db.execute("DELETE FROM messages WHERE id = %s", [message_id]).rowcount:
            raise not_found()


@router.post("/subscribers", status_code=202, include_in_schema=False, dependencies=[RelayOnly])
def subscribe(asked: Subscription, request: Request, shared: Shared) -> None:
    """Même réponse si l'adresse est déjà inscrite : elle ne dit à personne qui l'est."""
    limit(shared.subscriptions, address(request, shared.settings))
    if asked.website:
        return
    with shared.database.system() as db:
        count = db.execute("SELECT count(*) AS n FROM subscribers").fetchall()[0]["n"]
        if count >= MAX_SUBSCRIBERS:
            raise full()
        db.execute(
            "INSERT INTO subscribers (email) VALUES (%s) ON CONFLICT DO NOTHING",
            [asked.email.lower()],
        )


@router.post("/unsubscribe", status_code=202, include_in_schema=False, dependencies=[RelayOnly])
def unsubscribe(asked: Unsubscription, request: Request, shared: Shared) -> None:
    limit(shared.subscriptions, address(request, shared.settings))
    with shared.database.system() as db:
        db.execute("DELETE FROM subscribers WHERE email = %s", [asked.email.lower()])


@router.get("/subscribers", tags=["Propriétaire"], summary="Lister les inscrits aux nouvelles")
def list_subscribers(owner: Owner, shared: Shared) -> list[Subscriber]:
    with shared.database.client(owner.id) as db:
        rows = db.execute("SELECT email, created_at FROM subscribers ORDER BY created_at")
        return [Subscriber(**row) for row in rows.fetchall()]
