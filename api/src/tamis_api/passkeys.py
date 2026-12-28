"""Clés d'accès (WebAuthn) : entrer avec son empreinte, son visage ou le code de son appareil."""

import json
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Request, Response
from psycopg.errors import UniqueViolation
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from tamis_api.access import COOKIE, Member, RelayOnly, Services, Shared, address, limit
from tamis_api.database import Connection
from tamis_api.errors import ApiError, not_found
from tamis_api.schemas import Entry, NewPasskey, Passkey, PasskeyLogin
from tamis_api.security import digest
from tamis_api.sessions import open_session, welcome

MAX_PASSKEYS = 10
router = APIRouter(include_in_schema=False)


def _site(shared: Services) -> str:
    """Le domaine auquel une clé est liée : elle ne marche pas sur un site qui imite celui-ci."""
    return urlsplit(shared.settings.web_origin).hostname or ""


def _refused() -> ApiError:
    message = "Cette clé d'accès n'est pas reconnue. Entrez avec votre adresse e-mail."
    return ApiError(400, "passkey_refused", message)


def _challenge(db: Connection, challenge: bytes, client: UUID | None) -> None:
    db.execute("DELETE FROM passkey_challenges WHERE expires_at < now()")
    db.execute(
        "INSERT INTO passkey_challenges (challenge_hash, client_id) VALUES (%s, %s)",
        [digest(challenge.hex()), client],
    )


def _answered(shared: Services, credential: dict[str, Any], client: UUID | None) -> bytes:
    """Le défi auquel répond le navigateur, s'il vient bien d'ici. Il ne resservira pas."""
    try:
        said = json.loads(base64url_to_bytes(credential["response"]["clientDataJSON"]))
        challenge = base64url_to_bytes(said["challenge"])
    except KeyError, TypeError, ValueError:
        raise _refused() from None
    with shared.database.system() as db:
        known = db.execute(
            "DELETE FROM passkey_challenges WHERE challenge_hash = %s"
            " AND client_id IS NOT DISTINCT FROM %s::uuid AND expires_at > now()",
            [digest(challenge.hex()), client],
        ).rowcount
    if not known:
        raise _refused()
    return challenge


# --- Ajouter et retirer ---


@router.get("/entry")
def entry(request: Request, member: Member, shared: Shared) -> Entry:
    """Ce qui peut ouvrir ce compte : les clés d'accès, et les autres appareils connectés."""
    with shared.database.system() as db:
        rows = db.execute(
            "SELECT id, name, created_at, last_used_at FROM passkeys WHERE client_id = %s"
            " ORDER BY created_at DESC, id",
            [member.id],
        ).fetchall()
        others = db.execute(
            "SELECT count(*) AS n FROM sessions WHERE client_id = %s AND token_hash <> %s"
            " AND expires_at > now()",
            [member.id, digest(request.cookies.get(COOKIE, ""))],
        ).fetchall()[0]["n"]
        choices = db.execute(
            "SELECT password_hash IS NOT NULL AS has_password, mail_notices, mail_jobs"
            " FROM clients"
            " WHERE id = %s",
            [member.id],
        ).fetchall()[0]
    return Entry(passkeys=[Passkey(**row) for row in rows], other_sessions=others, **choices)


@router.post("/passkeys/options")
def new_passkey_options(member: Member, shared: Shared) -> dict[str, Any]:
    with shared.database.system() as db:
        rows = db.execute(
            "SELECT credential_id FROM passkeys WHERE client_id = %s", [member.id]
        ).fetchall()
        if len(rows) >= MAX_PASSKEYS:
            message = "Vous avez déjà 10 clés d'accès. Retirez-en une d'abord."
            raise ApiError(409, "too_many_passkeys", message)
        options = generate_registration_options(
            rp_id=_site(shared),
            rp_name="Tamis",
            user_id=member.id.bytes,
            user_name=member.email or member.name,
            user_display_name=member.name,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED,
                user_verification=UserVerificationRequirement.REQUIRED,
            ),
            # Un même appareil ne crée pas deux clés pour le même compte.
            exclude_credentials=[
                PublicKeyCredentialDescriptor(row["credential_id"]) for row in rows
            ],
        )
        _challenge(db, options.challenge, member.id)
    found: dict[str, Any] = json.loads(options_to_json(options))
    return found


@router.post("/passkeys", status_code=201)
def add_passkey(new: NewPasskey, request: Request, member: Member, shared: Shared) -> Passkey:
    if member.owner:
        _check_recent(request, shared)
    challenge = _answered(shared, new.credential, member.id)
    try:
        made = verify_registration_response(
            credential=new.credential,
            expected_challenge=challenge,
            expected_rp_id=_site(shared),
            expected_origin=shared.settings.web_origin,
            require_user_verification=True,
        )
    except WebAuthnException, ValueError:
        raise _refused() from None
    try:
        with shared.database.system() as db:
            row = db.execute(
                "INSERT INTO passkeys (client_id, credential_id, public_key, sign_count, name)"
                " VALUES (%s, %s, %s, %s, %s) RETURNING id, name, created_at, last_used_at",
                [
                    member.id, made.credential_id, made.credential_public_key, made.sign_count,
                    new.name,
                ],
            ).fetchall()[0]  # fmt: skip
    except UniqueViolation:
        raise _refused() from None
    return Passkey(**row)


def _check_recent(request: Request, shared: Services) -> None:
    """Une session volée au propriétaire ne doit pas y gagner une entrée définitive."""
    with shared.database.system() as db:
        recent = db.execute(
            "SELECT 1 FROM sessions WHERE token_hash = %s"
            " AND created_at > now() - interval '15 minutes'",
            [digest(request.cookies.get(COOKIE, ""))],
        ).fetchone()
    if recent is None:
        message = "Par sécurité, déconnectez-vous, reconnectez-vous, puis recommencez aussitôt."
        raise ApiError(403, "old_session", message)


@router.delete("/passkeys/{passkey_id}", status_code=204)
def delete_passkey(passkey_id: UUID, member: Member, shared: Shared) -> None:
    with shared.database.system() as db:
        if not db.execute(
            "DELETE FROM passkeys WHERE id = %s AND client_id = %s", [passkey_id, member.id]
        ).rowcount:
            raise not_found()


# --- Entrer ---


@router.post("/passkeys/login/options", dependencies=[RelayOnly])
def login_options(request: Request, shared: Shared) -> dict[str, Any]:
    """Aucune adresse demandée : l'appareil propose lui-même les comptes qu'il connaît."""
    limit(shared.passkeys, address(request, shared.settings))
    options = generate_authentication_options(
        rp_id=_site(shared), user_verification=UserVerificationRequirement.REQUIRED
    )
    with shared.database.system() as db:
        _challenge(db, options.challenge, None)
    found: dict[str, Any] = json.loads(options_to_json(options))
    return found


@router.post("/passkeys/login", status_code=204, dependencies=[RelayOnly])
def log_in(given: PasskeyLogin, request: Request, response: Response, shared: Shared) -> None:
    limit(shared.code_checks, address(request, shared.settings))
    challenge = _answered(shared, given.credential, None)
    try:
        credential = base64url_to_bytes(given.credential["rawId"])
    except KeyError, TypeError, ValueError:
        raise _refused() from None
    with shared.database.system() as db:
        row = db.execute(
            "SELECT p.id, p.public_key, p.sign_count, c.id AS client_id, c.kind,"
            " c.revoked_at IS NOT NULL AS blocked FROM passkeys p"
            " JOIN clients c ON c.id = p.client_id WHERE p.credential_id = %s FOR UPDATE OF p",
            [credential],
        ).fetchone()
        if row is None:
            raise _refused()
        try:
            proof = verify_authentication_response(
                credential=given.credential,
                expected_challenge=challenge,
                expected_rp_id=_site(shared),
                expected_origin=shared.settings.web_origin,
                credential_public_key=row["public_key"],
                credential_current_sign_count=row["sign_count"],
                require_user_verification=True,
            )
        except WebAuthnException, ValueError:
            raise _refused() from None
        if row["blocked"]:
            message = "Ce compte est bloqué. Écrivez à l'auteur depuis la page Contact."
            raise ApiError(403, "blocked", message)
        db.execute(
            "UPDATE passkeys SET sign_count = %s, last_used_at = now() WHERE id = %s",
            [proof.new_sign_count, row["id"]],
        )
        lasting = given.remember and row["kind"] == "account"
        token = open_session(db, row["client_id"], lasting)
    welcome(response, shared, token, lasting)
