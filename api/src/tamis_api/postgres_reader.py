"""Lecture d'une table PostgreSQL, à part : python -m tamis_api.postgres_reader DOSSIER.

Le serveur visé est inconnu, comme un fichier reçu : ce processus n'a ni secret ni accès à notre
base, et l'API l'arrête s'il traîne. La demande arrive par l'entrée standard, jamais dans la ligne
de commande, visible des autres programmes. Rien n'est écrit dans le journal.
"""

import ipaddress
import json
import os
import socket
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

import certifi
import psycopg
from psycopg import sql

SECONDS = 25
MAX_BYTES = 10 * 1024 * 1024
MAX_TABLES = 200
LISTING = """
SELECT n.nspname, c.relname, c.relkind IN ('v', 'm'), greatest(c.reltuples, 0)::bigint,
       json_agg(json_build_object('name', a.attname, 'type', format_type(a.atttypid, NULL))
                ORDER BY a.attnum),
       has_table_privilege(c.oid, 'INSERT') OR has_table_privilege(c.oid, 'UPDATE')
         OR has_table_privilege(c.oid, 'DELETE')
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f') AND NOT c.relispartition
  AND n.nspname <> 'information_schema' AND n.nspname NOT LIKE 'pg\\_%%'
  AND has_schema_privilege(n.oid, 'USAGE') AND has_table_privilege(c.oid, 'SELECT')
GROUP BY n.nspname, c.oid, c.relname, c.relkind, c.reltuples
ORDER BY n.nspname <> 'public', n.nspname, c.relname
LIMIT %s
"""


class Refused(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def public(address: str) -> bool:
    """Une adresse d'Internet, et rien du réseau où tourne ce serveur."""
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address):
        # Seules les adresses ordinaires : les autres peuvent cacher une adresse IPv4 interne.
        hidden = ip.ipv4_mapped or ip.sixtofour or ip.teredo
        return ip in ipaddress.ip_network("2000::/3") and ip.is_global and not hidden
    return ip.is_global and not ip.is_multicast


def resolve(host: str, port: int, *, private: bool) -> str:
    """L'adresse est choisie une fois, puis imposée : le nom ne peut plus mener ailleurs."""
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise Refused("unreachable") from None
    addresses = [str(item[4][0]).split("%")[0] for item in found]
    kept = sorted((a for a in addresses if private or public(a)), key=lambda a: ":" in a)
    if not kept:
        raise Refused("private")
    return kept[0]


def connect(asked: dict[str, Any]) -> psycopg.Connection[Any]:
    private = asked["private"]
    address = resolve(asked["host"], asked["port"], private=private)
    security: dict[str, Any] = {"sslmode": "verify-full", "sslrootcert": certifi.where()}
    if asked["trust"]:
        # Chiffré, sans preuve d'identité. Le mot de passe n'est alors jamais envoyé lui-même :
        # avec SCRAM, le serveur reçoit seulement la preuve qu'on le connaît.
        security = {"sslmode": "require", "require_auth": "scram-sha-256"}
    elif private and ipaddress.ip_address(address).is_loopback:
        security = {"sslmode": "prefer"}  # Tamis et la base sur le même ordinateur
    try:
        db = psycopg.connect(
            host=asked["host"], hostaddr=address, port=asked["port"], dbname=asked["database"],
            user=asked["user"], password=asked["password"], connect_timeout=8,
            gssencmode="disable", application_name="Tamis (lecture seule)", autocommit=False,
            prepare_threshold=None, **security,
        )  # fmt: skip
    except psycopg.OperationalError as error:
        text = str(error).lower()
        if "certificate" in text or "ssl" in text:
            raise Refused("no_ssl" if "does not support ssl" in text else "certificate") from None
        if any(word in text for word in ("password", "authentication", "role", "database", "auth")):
            raise Refused("denied") from None
        raise Refused("unreachable") from None
    db.read_only = True
    db.execute("SELECT set_config('statement_timeout', %s, true)", [f"{SECONDS}s"])
    db.execute("SELECT set_config('datestyle', 'ISO, YMD', true)")
    return db


def tables(db: psycopg.Connection[Any]) -> dict[str, Any]:
    rows = db.execute(LISTING, [MAX_TABLES + 1]).fetchall()
    return {
        "tables": [
            {"schema": row[0], "name": row[1], "view": row[2], "rows": row[3], "columns": row[4]}
            for row in rows[:MAX_TABLES]
        ],
        "more": len(rows) > MAX_TABLES,
        "can_write": any(row[5] for row in rows),
    }


def copy(db: psycopg.Connection[Any], asked: dict[str, Any], target: Path) -> dict[str, Any]:
    """Seulement une table et des colonnes de la liste : aucune requête écrite par quelqu'un."""
    known = db.execute(
        "SELECT a.attname, format_type(a.atttypid, NULL) FROM pg_attribute a"
        " JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace"
        " WHERE n.nspname = %s AND c.relname = %s AND a.attnum > 0 AND NOT a.attisdropped"
        " AND n.nspname <> 'information_schema' AND n.nspname NOT LIKE 'pg\\_%%'"
        " ORDER BY a.attnum",
        [asked["schema"], asked["table"]],
    ).fetchall()
    wanted = set(asked["columns"])
    columns = [(name, kind) for name, kind in known if name in wanted]
    if not columns or len(columns) != len(wanted):
        raise Refused("unknown_table")
    cells = [
        # PostgreSQL écrit « t » et « f » : illisible pour quelqu'un, et pour le nettoyage.
        sql.SQL("CASE WHEN {0} THEN 'oui' WHEN NOT {0} THEN 'non' END AS {0}").format(
            sql.Identifier(name)
        )
        if kind == "boolean"
        else sql.Identifier(name)
        for name, kind in columns
    ]
    query = sql.SQL(
        "COPY (SELECT {} FROM {}) TO STDOUT WITH (FORMAT csv, HEADER, ENCODING 'UTF8')"
    ).format(sql.SQL(", ").join(cells), sql.Identifier(asked["schema"], asked["table"]))
    size = 0
    with target.open("wb") as file, db.cursor() as cursor, cursor.copy(query) as rows:
        for chunk in rows:
            size += len(chunk)
            if size > MAX_BYTES:
                raise Refused("too_large")
            file.write(chunk)
    return {"bytes": size}


def run(asked: dict[str, Any], folder: Path) -> dict[str, Any]:
    try:
        with connect(asked) as db:
            if asked["action"] == "tables":
                return tables(db)
            return copy(db, asked, folder / "table.csv")
    except Refused as reason:
        return {"error": reason.code}
    except psycopg.errors.QueryCanceled:
        return {"error": "too_slow"}
    except psycopg.errors.InsufficientPrivilege:
        return {"error": "forbidden_table"}
    except psycopg.Error, UnicodeError:
        return {"error": "failed"}


def main() -> None:
    # Mémoire du serveur épuisée : Linux arrête ce processus-ci, pas l'API.
    with suppress(OSError):
        Path("/proc/self/oom_score_adj").write_text("1000")
    folder = Path(sys.argv[1])
    answer = run(json.loads(sys.stdin.read()), folder)
    (folder / "answer.json").write_text(json.dumps(answer), encoding="utf-8")
    os._exit(0)  # une copie interrompue peut attendre longtemps la fin de l'envoi


if __name__ == "__main__":
    main()
