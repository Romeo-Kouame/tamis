"""Revenir facilement : session durable, clé d'accès, et entrée par Google."""

import hashlib
import json
import struct
from base64 import urlsafe_b64encode
from typing import Any

import cbor2
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from helpers import RELAY, Tamis
from tamis_api.purge import purge
from test_members import MAIL, ask, check, error, join

SITE = "https://site.exemple"


def b64(raw: bytes) -> str:
    return urlsafe_b64encode(raw).rstrip(b"=").decode()


class Phone:
    """Un appareil avec lecteur d'empreinte : il signe, sans jamais montrer sa clé privée."""

    def __init__(self, origin: str = SITE, flags: int = 0x05) -> None:
        self.origin, self.flags, self.count = origin, flags, 0
        self.key, self.id = ec.generate_private_key(ec.SECP256R1()), b"appareil-de-test"

    def _said(self, kind: str, challenge: str) -> bytes:
        said = {"type": kind, "challenge": challenge, "origin": self.origin, "crossOrigin": False}
        return json.dumps(said).encode()

    def _data(self, extra: int = 0) -> bytes:
        self.count += 1
        domain = hashlib.sha256(self.origin.split("//")[1].encode()).digest()
        return domain + struct.pack(">BI", self.flags | extra, self.count)

    def _credential(self, response: dict[str, str]) -> dict[str, Any]:
        id_ = b64(self.id)
        return {"id": id_, "rawId": id_, "type": "public-key", "response": response}

    def create(self, options: dict[str, Any]) -> dict[str, Any]:
        point = self.key.public_key().public_numbers()
        public = {1: 2, 3: -7, -1: 1, -2: point.x.to_bytes(32), -3: point.y.to_bytes(32)}
        data = self._data(0x40) + bytes(16) + struct.pack(">H", len(self.id)) + self.id
        proof = {"fmt": "none", "attStmt": {}, "authData": data + cbor2.dumps(public)}
        return self._credential({
            "clientDataJSON": b64(self._said("webauthn.create", options["challenge"])),
            "attestationObject": b64(cbor2.dumps(proof)),
        })  # fmt: skip

    def sign(self, options: dict[str, Any]) -> dict[str, Any]:
        said, data = self._said("webauthn.get", options["challenge"]), self._data()
        signed = self.key.sign(data + hashlib.sha256(said).digest(), ec.ECDSA(hashes.SHA256()))
        return self._credential({
            "clientDataJSON": b64(said), "authenticatorData": b64(data), "signature": b64(signed),
        })  # fmt: skip


def post(tamis: Tamis, path: str, headers: dict[str, str] = RELAY, **sent: Any) -> Any:
    answer = tamis.http.post(f"/v1/{path}", json=sent, headers=headers)
    tamis.http.cookies.clear()
    return answer


def register(tamis: Tamis, who: dict[str, str], phone: Phone) -> Any:
    options = post(tamis, "passkeys/options", who).json()
    return post(tamis, "passkeys", who, credential=phone.create(options), name="Mon téléphone")


def enter(tamis: Tamis, phone: Phone, **more: Any) -> Any:
    options = post(tamis, "passkeys/login/options").json()
    return post(tamis, "passkeys/login", credential=phone.sign(options), **more)


def session(answer: Any) -> dict[str, str]:
    assert answer.status_code == 204, answer.text
    return {**RELAY, "Cookie": answer.headers["set-cookie"].split(";")[0]}


def google(tamis: Tamis, email: str = MAIL, **more: Any) -> Any:
    return post(tamis, "google", email=email, **more)


# --- Session ---


def test_a_lasting_session_is_extended_by_each_visit(tamis: Tamis) -> None:
    code = ask(tamis).json()["code"]
    sent = {"email": MAIL, "code": code, "consent": True, "remember": True}
    opened = post(tamis, "codes/check", **sent)
    assert "Max-Age=7776000" in opened.headers["set-cookie"]  # 90 jours
    awa = session(opened)
    assert "set-cookie" not in tamis.http.get("/v1/me", headers=awa).headers
    tamis.sql("UPDATE sessions SET expires_at = now() + interval '3 days'")
    again = tamis.http.get("/v1/me", headers=awa)
    assert "Max-Age=77" in again.headers["set-cookie"] and "HttpOnly" in again.headers["set-cookie"]
    left = "SELECT extract(day FROM expires_at - now())::int FROM sessions"
    assert tamis.sql(left) == [(89,)]
    # Un an après la connexion, il faut prouver à nouveau qui l'on est.
    tamis.sql("UPDATE sessions SET created_at = now() - interval '360 days'")
    tamis.sql("UPDATE sessions SET expires_at = now() + interval '1 day'")
    tamis.http.get("/v1/me", headers=awa)
    assert tamis.sql(left)[0][0] <= 5
    tamis.sql("UPDATE sessions SET expires_at = now() - interval '1 second'")
    assert tamis.http.get("/v1/me", headers=awa).status_code == 401


def test_a_shared_device_forgets_quickly(tamis: Tamis) -> None:
    opened = check(tamis, ask(tamis).json()["code"])
    assert "Max-Age" not in opened.headers["set-cookie"]
    left = "SELECT round(extract(epoch FROM expires_at - now()) / 3600)::int FROM sessions"
    assert tamis.sql(left) == [(12,)]
    tamis.sql("UPDATE sessions SET expires_at = now() + interval '1 hour'")
    assert "set-cookie" not in tamis.http.get("/v1/me", headers=session(opened)).headers
    assert tamis.sql(left) == [(1,)]


def test_closing_the_other_devices(tamis: Tamis) -> None:
    home, phone, koffi = join(tamis), join(tamis), join(tamis, "koffi@exemple.org")
    assert tamis.http.get("/v1/entry", headers=home).json()["other_sessions"] == 1
    assert tamis.http.delete("/v1/sessions", headers=home).status_code == 204
    states = [tamis.http.get("/v1/me", headers=who).status_code for who in (home, phone, koffi)]
    assert states == [200, 401, 200]


# --- Clé d'accès ---


def test_a_passkey_opens_the_account_without_an_address(tamis: Tamis) -> None:
    awa, phone = join(tamis), Phone()
    assert register(tamis, awa, phone).status_code == 201
    opened = enter(tamis, phone, remember=True)
    assert "Max-Age=7776000" in opened.headers["set-cookie"]
    assert tamis.http.get("/v1/me", headers=session(opened)).json()["email"] == MAIL
    known = tamis.http.get("/v1/entry", headers=awa).json()["passkeys"]
    assert known[0]["name"] == "Mon téléphone" and known[0]["last_used_at"]
    # Le même appareil n'est pas enregistré deux fois.
    assert error(register(tamis, awa, phone)) == (400, "passkey_refused")


def test_a_passkey_answer_serves_once(tamis: Tamis) -> None:
    phone = Phone()
    register(tamis, join(tamis), phone)
    answer = phone.sign(post(tamis, "passkeys/login/options").json())
    assert post(tamis, "passkeys/login", credential=answer).status_code == 204
    assert error(post(tamis, "passkeys/login", credential=answer)) == (400, "passkey_refused")
    late = post(tamis, "passkeys/login/options").json()
    tamis.sql("UPDATE passkey_challenges SET expires_at = now() - interval '1 second'")
    refused = post(tamis, "passkeys/login", credential=phone.sign(late))
    assert error(refused) == (400, "passkey_refused")
    purge(tamis.app.state.services)
    assert tamis.sql("SELECT count(*) FROM passkey_challenges") == [(0,)]


def test_false_passkeys_are_refused(tamis: Tamis) -> None:
    awa, phone, refused = join(tamis), Phone(), (400, "passkey_refused")
    # Un site qui imite celui-ci, ou un appareil qui n'a pas vérifié la personne.
    assert error(register(tamis, awa, Phone("https://site-exemple.co"))) == refused
    assert error(register(tamis, awa, Phone(flags=0x01))) == refused
    register(tamis, awa, phone)
    other = Phone()  # même numéro, autre clé privée
    assert error(enter(tamis, other)) == refused
    phone.flags = 0x01
    assert error(enter(tamis, phone)) == refused
    phone.flags, phone.origin = 0x05, "https://site-exemple.co"
    assert error(enter(tamis, phone)) == refused
    # Un défi demandé pour se connecter ne sert pas à ajouter une clé, ni celui d'un autre compte.
    options = post(tamis, "passkeys/login/options").json()
    new = Phone()
    new.id = b"un-autre-appareil"
    assert error(post(tamis, "passkeys", awa, credential=new.create(options), name="x")) == refused
    options = post(tamis, "passkeys/options", join(tamis, "koffi@exemple.org")).json()
    assert error(post(tamis, "passkeys", awa, credential=new.create(options), name="x")) == refused


@pytest.mark.parametrize("broken", [
    {}, {"response": 3}, {"response": {"clientDataJSON": "é"}},
    {"response": {"clientDataJSON": b64(b"[]")}}, {"response": {"clientDataJSON": b64(b"{}")}},
])  # fmt: skip
def test_nonsense_is_refused_cleanly(tamis: Tamis, broken: dict[str, Any]) -> None:
    assert error(post(tamis, "passkeys/login", credential=broken)) == (400, "passkey_refused")


def test_damaged_answers_are_refused_cleanly(tamis: Tamis) -> None:
    awa, phone = join(tamis), Phone()
    register(tamis, awa, phone)
    for part in ("authenticatorData", "signature"):
        for damaged in ("", "AAAA", 5, None):
            answer = phone.sign(post(tamis, "passkeys/login/options").json())
            answer["response"][part] = damaged
            assert post(tamis, "passkeys/login", credential=answer).status_code == 400
    for damaged in ("", "AAAA", b64(cbor2.dumps({})), b64(cbor2.dumps([1])), 5, None):
        answer = Phone().create(post(tamis, "passkeys/options", awa).json())
        answer["response"]["attestationObject"] = damaged
        assert post(tamis, "passkeys", awa, credential=answer, name="x").status_code == 400


def test_a_removed_passkey_or_a_blocked_account_stays_out(tamis: Tamis) -> None:
    owner, awa, koffi, phone = tamis.owner(), join(tamis), join(tamis, "koffi@exemple.org"), Phone()
    passkey = register(tamis, awa, phone).json()["id"]
    assert tamis.http.delete(f"/v1/passkeys/{passkey}", headers=koffi).status_code == 404
    account = tamis.http.get("/v1/accounts", headers=owner).json()["accounts"][1]
    path = f"/v1/accounts/{account['id']}/block"
    tamis.http.post(path, json={"blocked": True}, headers=owner)
    assert error(enter(tamis, phone)) == (403, "blocked")
    tamis.http.post(path, json={"blocked": False}, headers=owner)
    awa = session(enter(tamis, phone))
    assert tamis.http.delete(f"/v1/passkeys/{passkey}", headers=awa).status_code == 204
    assert error(enter(tamis, phone)) == (400, "passkey_refused")


def test_the_owner_adds_a_passkey_just_after_the_password(tamis: Tamis) -> None:
    owner, phone = tamis.owner(), Phone()
    tamis.sql("UPDATE sessions SET created_at = now() - interval '16 minutes'")
    assert error(register(tamis, owner, phone)) == (403, "old_session")
    tamis.sql("UPDATE sessions SET created_at = now()")
    assert register(tamis, owner, phone).status_code == 201
    # Jamais de longue session pour le propriétaire.
    opened = enter(tamis, phone, remember=True)
    assert "Max-Age" not in opened.headers["set-cookie"]
    assert tamis.http.get("/v1/me", headers=session(opened)).json()["kind"] == "owner"


def test_passkeys_need_the_site_and_a_person(tamis: Tamis) -> None:
    for path in ("passkeys/login/options", "passkeys/login", "google"):
        assert post(tamis, path, {}, credential={}, email=MAIL).status_code == 404
    assert error(post(tamis, "passkeys/options", tamis.key())) == (403, "session_only")
    assert post(tamis, "passkeys/options").status_code == 401


# --- Google ---


def test_google_opens_the_same_account_as_the_code(tamis: Tamis) -> None:
    assert error(google(tamis)) == (409, "consent_needed")
    assert tamis.sql("SELECT count(*) FROM clients") == [(0,)]
    awa = session(google(tamis, "Awa@Exemple.org", consent=True, remember=True))
    first = tamis.sql("SELECT id FROM clients")
    assert tamis.http.get("/v1/me", headers=awa).json()["email"] == MAIL
    assert google(tamis).status_code == 204
    join(tamis)
    assert tamis.sql("SELECT id FROM clients") == first


def test_google_never_opens_the_owner_nor_a_blocked_account(tamis: Tamis) -> None:
    tamis.owner()
    assert error(google(tamis, "moi@exemple.org", consent=True)) == (403, "password_only")
    join(tamis)
    tamis.sql("UPDATE clients SET revoked_at = now() WHERE kind = 'account'")
    assert error(google(tamis)) == (403, "blocked")
