from pathlib import Path
from typing import Any

import psycopg
from fastapi.testclient import TestClient
from tamis_api.security import digest, hash_password, new_secret

RELAY = {"X-Relay-Secret": "relais-de-test"}
PASSWORD = "mot-de-passe-de-test"  # noqa: S105


class Tamis:
    """L'API démarrée, et de quoi préparer des clients."""

    def __init__(self, url: str, folder: Path, http: TestClient) -> None:
        self.url, self.folder, self.http = url, folder, http
        self.app: Any = http.app
        self.dispatcher = self.app.state.services.dispatcher

    def sql(self, query: str, *values: Any) -> list[tuple[Any, ...]]:
        with psycopg.connect(self.url) as db:
            cursor = db.execute(query, values)
            return cursor.fetchall() if cursor.description else []

    def key(self, name: str = "Awa", quota: int = 20) -> dict[str, str]:
        key = new_secret("tamis_")
        self.sql(
            "INSERT INTO clients (kind, name, daily_quota, key_prefix, key_hash)"
            " VALUES ('key', %s, %s, %s, %s)",
            name, quota, key[:10], digest(key),
        )  # fmt: skip
        return {"Authorization": f"Bearer {key}"}

    def owner(self) -> dict[str, str]:
        """En-têtes du propriétaire connecté, tels que le site les transmet."""
        self.sql(
            "INSERT INTO clients (kind, name, email, password_hash)"
            " VALUES ('owner', 'Propriétaire', 'moi@exemple.org', %s)",
            hash_password(PASSWORD),
        )
        login = {"email": "Moi@exemple.org", "password": PASSWORD}
        answer = self.http.post("/v1/session", json=login, headers=RELAY)
        assert answer.status_code == 204, answer.text
        cookie = answer.headers["set-cookie"].split(";")[0]
        self.http.cookies.clear()
        return {**RELAY, "Cookie": cookie}

    def send(self, headers: dict[str, str], content: bytes, **fields: str) -> Any:
        extra = {"Idempotency-Key": fields.pop("key")} if "key" in fields else {}
        name = fields.pop("name", "ventes.csv")
        return self.http.post(
            "/v1/jobs", headers={**headers, **extra}, files={"file": (name, content)}, data=fields
        )

    def work(self) -> None:
        self.dispatcher.run_pending()
