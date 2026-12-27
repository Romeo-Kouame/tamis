"""Lire une base PostgreSQL : sans jamais écrire, atteindre le réseau interne, ni rien garder."""

import json
from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import urlsplit

import psycopg
import pytest
from helpers import Tamis
from tamis_api import postgres, postgres_reader
from tamis_api.postgres_reader import Refused, public, resolve

SECRET = "lecture-de-test"  # noqa: S105


@pytest.fixture
def shop(database: str) -> Iterator[dict[str, Any]]:
    """Une base « du client » : un compte qui peut lire, et une table qui lui est fermée."""
    with psycopg.connect(database, autocommit=True) as db:
        db.execute("DROP SCHEMA IF EXISTS boutique CASCADE")
        db.execute("DROP ROLE IF EXISTS lecteur")
        db.execute(f"CREATE ROLE lecteur LOGIN PASSWORD '{SECRET}'")  # noqa: S608
        db.execute("CREATE SCHEMA boutique; GRANT USAGE ON SCHEMA boutique TO lecteur")
        db.execute(
            'CREATE TABLE boutique."Ventes ""2025""" (jour date, ville text,'
            " montant numeric(10, 2), payé boolean)"
        )
        db.execute(
            'INSERT INTO boutique."Ventes ""2025""" SELECT date \'2025-01-01\' + i,'
            " 'Ville ' || i % 3, i * 10.5, i % 2 = 0 FROM generate_series(1, 50) i"
        )
        db.execute("CREATE TABLE boutique.secrets AS SELECT 1 AS code")
        db.execute('GRANT SELECT ON boutique."Ventes ""2025""" TO lecteur')
        address = urlsplit(database)
        yield {
            "host": address.hostname, "port": address.port or 5432,
            "database": address.path[1:] or "postgres", "user": "lecteur", "password": SECRET,
        }  # fmt: skip
        db.execute("DROP SCHEMA boutique CASCADE")
        db.execute("DROP OWNED BY lecteur")
        db.execute("DROP ROLE lecteur")


def ask(tamis: Tamis, who: dict[str, str], where: str, body: dict[str, Any]) -> Any:
    return tamis.http.post(f"/v1/postgres/{where}", json=body, headers=who)


def test_a_table_becomes_an_analysis(
    tamis: Tamis, shop: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    awa = tamis.key()
    found = ask(tamis, awa, "tables", shop)
    assert found.status_code == 200, found.text
    names = [(t["schema"], t["name"]) for t in found.json()["tables"]]
    assert ("boutique", 'Ventes "2025"') in names
    assert ("boutique", "secrets") not in names
    assert found.json()["can_write"] is False
    table = next(t for t in found.json()["tables"] if t["schema"] == "boutique")
    assert [c["name"] for c in table["columns"]] == ["jour", "ville", "montant", "payé"]

    wanted = {"schema": "boutique", "table": 'Ventes "2025"', "columns": ["jour", "payé"]}
    read = ask(tamis, awa, "table", shop | wanted)
    assert read.status_code == 200, read.text
    assert read.headers["content-disposition"] == 'attachment; filename="Ventes-2025.csv"'
    lines = read.content.decode().splitlines()
    assert lines[:3] == ["jour,payé", "2025-01-02,non", "2025-01-03,oui"]
    assert len(lines) == 51
    assert tamis.send(awa, read.content, name="Ventes-2025.csv").status_code == 202
    # Le mot de passe, l'utilisateur et l'adresse ne sont écrits nulle part.
    printed = "".join(capsys.readouterr())
    assert SECRET not in printed
    assert "lecteur" not in printed


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"user": "inconnu"}, "postgres_denied"),
        ({"database": "inconnue"}, "postgres_denied"),
        ({"port": 1025}, "postgres_unreachable"),
        ({"host": "nom-qui-n-existe-pas.invalid"}, "postgres_unreachable"),
    ],
)
def test_connections_that_fail(
    tamis: Tamis, shop: dict[str, Any], change: dict[str, Any], code: str
) -> None:
    refused = ask(tamis, tamis.key(), "tables", shop | change)
    assert refused.json()["error"]["code"] == code
    assert SECRET not in refused.text


@pytest.mark.parametrize(
    "table",
    [
        {"schema": "boutique", "table": "secrets", "columns": ["code"]},
        {"schema": "boutique", "table": 'Ventes "2025"', "columns": ["jour", "prix"]},
        {"schema": "pg_catalog", "table": "pg_authid", "columns": ["rolpassword"]},
        {"schema": "boutique", "table": 'x"; DROP TABLE clients; --', "columns": ["jour"]},
    ],
)
def test_only_listed_tables_are_read(
    tamis: Tamis, shop: dict[str, Any], table: dict[str, Any]
) -> None:
    refused = ask(tamis, tamis.key(), "table", shop | table)
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] in ("postgres_unknown_table", "postgres_forbidden")


def test_the_session_cannot_write(shop: dict[str, Any], database: str) -> None:
    """Même un compte tout-puissant ne modifie rien par ici."""
    owner = urlsplit(database)
    asked = shop | {"user": owner.username, "password": owner.password or ""}
    with postgres_reader.connect(asked | {"private": True, "trust": False}) as db:
        assert postgres_reader.tables(db)["can_write"] is True
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            db.execute("INSERT INTO boutique.secrets VALUES (2)")


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.0.0.5", "172.16.3.4", "192.168.1.1", "169.254.169.254", "100.64.0.1",
     "0.0.0.0", "224.0.0.1", "::1", "fd12:abcd::1", "fe80::1", "::ffff:10.0.0.1",  # noqa: S104
     "2002:a00:1::", "64:ff9b::a00:1"],
)  # fmt: skip
def test_internal_addresses_are_refused(address: str) -> None:
    assert not public(address)


def test_a_public_name_may_not_lead_inside(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(*addresses: str) -> Callable[..., list[Any]]:
        return lambda *_, **__: [(0, 0, 0, "", (address, 5432)) for address in addresses]

    monkeypatch.setattr("socket.getaddrinfo", fake("10.0.0.5"))
    with pytest.raises(Refused, match="private"):
        resolve("piege.exemple.com", 5432, private=False)
    # L'adresse retenue est celle qui a été vérifiée, et l'IPv4 passe d'abord.
    monkeypatch.setattr("socket.getaddrinfo", fake("10.0.0.5", "2a00:1450::1", "8.8.8.8"))
    assert resolve("base.exemple.com", 5432, private=False) == "8.8.8.8"


def test_online_the_server_itself_is_out_of_reach(
    start: Callable[..., Tamis], shop: dict[str, Any]
) -> None:
    tamis = start(online=True)
    refused = ask(tamis, tamis.key(), "tables", shop | {"host": "localhost"})
    assert refused.json()["error"]["code"] == "postgres_private"


@pytest.mark.parametrize(
    "change",
    [{"host": "/var/run/postgresql"}, {"host": "a.com,b.com"}, {"host": "a.com port=1"},
     {"port": 22}, {"user": ""}, {"sslmode": "disable"}, {"database": "a\nb"}],
)  # fmt: skip
def test_strange_requests_are_refused(tamis: Tamis, change: dict[str, Any]) -> None:
    body = {"host": "a.com", "database": "b", "user": "c", "password": SECRET} | change
    refused = ask(tamis, tamis.key(), "tables", body)
    assert refused.status_code == 422
    assert SECRET not in refused.text


def test_too_much_data(tamis: Tamis, shop: dict[str, Any], database: str) -> None:
    with psycopg.connect(database, autocommit=True) as db:
        db.execute(
            "CREATE TABLE boutique.lourde AS SELECT repeat('a', 1000) AS texte"
            " FROM generate_series(1, 11000)"
        )
        db.execute("GRANT SELECT ON boutique.lourde TO lecteur")
    wanted = {"schema": "boutique", "table": "lourde", "columns": ["texte"]}
    refused = ask(tamis, tamis.key(), "table", shop | wanted)
    assert (refused.status_code, refused.json()["error"]["code"]) == (413, "too_large")


def test_only_known_people_and_not_too_often(tamis: Tamis, monkeypatch: pytest.MonkeyPatch) -> None:
    body = {"host": "a.com", "database": "b", "user": "c", "password": SECRET}
    assert ask(tamis, {}, "tables", body).status_code == 401
    seen: list[str] = []

    def fake(request: str) -> tuple[dict[str, Any], bytes]:
        seen.append(request)
        return {"error": "unreachable"}, b""

    monkeypatch.setattr(postgres, "_run", fake)
    awa = tamis.key()
    codes = [ask(tamis, awa, "tables", body).status_code for _ in range(21)]
    assert codes == [502] * 20 + [429]
    assert json.loads(seen[0])["private"] is True


def test_a_server_that_never_ends_is_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(postgres, "SECONDS", 0.01)
    assert postgres._run("{}") == ({"error": "too_slow"}, b"")
