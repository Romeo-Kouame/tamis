"""Commandes du propriétaire. Elles utilisent l'accès de migration, absent du serveur en ligne.

uv run --env-file .env tamis-admin proprietaire
uv run --env-file .env tamis-admin cle "Awa" --quota 20
"""

import argparse
import getpass
import os
import sys

import psycopg

from tamis_api.security import KEY_PREFIX, digest, hash_password, new_secret

MIN_PASSWORD = 12


def main() -> int:
    parser = argparse.ArgumentParser(prog="tamis-admin", description="Accès à Tamis.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("proprietaire", help="créer le compte, ou changer son mot de passe")
    key = commands.add_parser("cle", help="créer une clé API")
    key.add_argument("nom")
    key.add_argument("--quota", type=int, default=20, help="analyses par jour")
    revoke = commands.add_parser("revoquer", help="révoquer une clé")
    revoke.add_argument("cle", help="la clé, ou ses 10 premiers caractères : tamis_Ab3x")
    options = parser.parse_args()
    url = os.environ.get("DATABASE_URL_MIGRATION")
    if not url:
        return _fail("DATABASE_URL_MIGRATION est absente. Ajoutez --env-file .env")
    with psycopg.connect(url) as db:
        if options.command == "proprietaire":
            return _owner(db)
        if options.command == "cle":
            return _key(db, options.nom, options.quota)
        return _revoke(db, options.cle)


def _owner(db: psycopg.Connection) -> int:
    email = input("Email : ").strip().lower()
    password = getpass.getpass(f"Mot de passe ({MIN_PASSWORD} caractères au moins) : ")
    if "@" not in email or len(password) < MIN_PASSWORD:
        return _fail("Email ou mot de passe trop court. Rien n'a été changé.")
    if password != getpass.getpass("Encore une fois : "):
        return _fail("Les deux saisies diffèrent. Rien n'a été changé.")
    db.execute(
        "INSERT INTO clients (kind, name, email, password_hash) VALUES ('owner', 'Propriétaire',"
        " %s, %s) ON CONFLICT (kind) WHERE kind = 'owner'"
        " DO UPDATE SET email = excluded.email, password_hash = excluded.password_hash",
        [email, hash_password(password)],
    )
    db.execute("DELETE FROM sessions")
    print("Compte enregistré. Les sessions ouvertes sont fermées.")
    return 0


def _key(db: psycopg.Connection, name: str, quota: int) -> int:
    if not 1 <= len(name) <= 60 or not 1 <= quota <= 1000:
        return _fail("Nom de 1 à 60 caractères, quota de 1 à 1000.")
    key = new_secret(KEY_PREFIX)
    db.execute(
        "INSERT INTO clients (kind, name, daily_quota, key_prefix, key_hash)"
        " VALUES ('key', %s, %s, %s, %s)",
        [name, quota, key[: len(KEY_PREFIX) + 4], digest(key)],
    )
    print(f"Clé de {name}, affichée une seule fois :\n{key}")
    return 0


def _revoke(db: psycopg.Connection, key: str) -> int:
    revoked = db.execute(
        "UPDATE clients SET revoked_at = now()"
        " WHERE starts_with(%s, key_prefix) AND revoked_at IS NULL RETURNING name",
        [key.strip()],
    ).fetchall()
    if not revoked:
        return _fail("Aucune clé active ne correspond. Donnez au moins ses 10 premiers caractères.")
    print(f"Clé révoquée : {', '.join(name for (name,) in revoked)}")
    return 0


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
