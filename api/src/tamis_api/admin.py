"""Commandes du propriétaire. Elles utilisent l'accès de migration, absent du serveur en ligne.

uv run --env-file .env tamis-admin proprietaire
uv run --env-file .env tamis-admin cle "Awa" --quota 20
uv run --env-file .env.production tamis-admin restaurer   (guide : docs/SAUVEGARDE.md)
"""

import argparse
import getpass
import os
import sys
import urllib.request
from pathlib import Path

import psycopg
from pyrage import DecryptError, IdentityError, x25519

from tamis_api.backup import restore
from tamis_api.security import KEY_PREFIX, digest, hash_password, new_secret

MIN_PASSWORD = 12
API = "https://tamis-api-production.up.railway.app"
PRIVATE_KEY = Path.home() / "Documents" / "Tamis" / "cle-sauvegarde.txt"


def main() -> int:
    parser = argparse.ArgumentParser(prog="tamis-admin", description="Accès à Tamis.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("proprietaire", help="créer le compte, ou changer son mot de passe")
    key = commands.add_parser("cle", help="créer une clé API")
    key.add_argument("nom")
    key.add_argument("--quota", type=int, default=20, help="analyses par jour")
    revoke = commands.add_parser("revoquer", help="révoquer une clé")
    revoke.add_argument("cle", help="la clé, ou ses 10 premiers caractères : tamis_Ab3x")
    commands.add_parser("sans-double-verification", help="téléphone perdu : entrer sans code")
    commands.add_parser("cle-sauvegarde", help="créer la clé qui ouvre les sauvegardes")
    again = commands.add_parser("restaurer", help="remplir une base neuve avec une sauvegarde")
    again.add_argument("--fichier", type=Path, help="par défaut : la dernière, demandée à l'API")
    for command in (commands.choices["cle-sauvegarde"], again):
        command.add_argument("--cle", type=Path, default=PRIVATE_KEY, help="fichier de la clé")
    options = parser.parse_args()
    if options.command == "cle-sauvegarde":
        return _backup_key(options.cle)
    url = os.environ.get("DATABASE_URL_MIGRATION")
    if not url:
        return _fail("DATABASE_URL_MIGRATION est absente. Ajoutez --env-file .env")
    with psycopg.connect(url) as db:
        if options.command == "proprietaire":
            return _owner(db)
        if options.command == "sans-double-verification":
            return _no_second_factor(db)
        if options.command == "cle":
            return _key(db, options.nom, options.quota)
        if options.command == "restaurer":
            return _restore(db, options.cle, options.fichier)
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


def _no_second_factor(db: psycopg.Connection) -> int:
    if not db.execute("DELETE FROM second_factors").rowcount:
        return _fail("La double vérification n'était pas active.")
    db.execute("DELETE FROM sessions s USING clients c WHERE c.id = s.client_id AND kind = 'owner'")
    print("Double vérification arrêtée. Reconnectez-vous, puis réactivez-la depuis Mon compte.")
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


def _backup_key(path: Path) -> int:
    if path.exists():
        return _fail(f"{path} existe déjà. La remplacer rendrait les sauvegardes illisibles.")
    key = x25519.Identity.generate()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "# Clé des sauvegardes de Tamis. Secrète : ne l'envoyez à personne.\n"
        "# Sans elle, les sauvegardes sont illisibles. Gardez-en une copie hors de ce PC.\n"
        f"{key}\n",
        encoding="utf-8",
    )
    print(f"Clé privée enregistrée : {path}\nÀ régler sur le serveur, sans danger :")
    print(f"BACKUP_PUBLIC_KEY={key.to_public()}")
    return 0


def _restore(db: psycopg.Connection, key: Path, file: Path | None) -> int:
    if not key.exists():
        return _fail(f"Clé introuvable : {key}. Indiquez son emplacement avec --cle.")
    lines = key.read_text(encoding="utf-8").splitlines()
    private = next((line for line in lines if line.startswith("AGE-SECRET-KEY-")), "")
    try:
        rows = restore(db, file.read_bytes() if file else _download(), private)
    except (DecryptError, IdentityError, ValueError, OSError) as error:
        db.rollback()
        return _fail(f"Restauration impossible, rien n'a été changé. {error}")
    print("Base restaurée :", ", ".join(f"{table} {n}" for table, n in rows.items()))
    print("Révoquez à nouveau les clés révoquées depuis cette sauvegarde, puis reconnectez-vous.")
    return 0


def _download() -> bytes:
    token = os.environ.get("MAINTENANCE_TOKEN", "")
    request = urllib.request.Request(  # noqa: S310
        f"{API}/v1/maintenance/backup", headers={"Authorization": f"Bearer {token}"}
    )
    with urllib.request.urlopen(request, timeout=120) as answer:  # noqa: S310
        content: bytes = answer.read()
    return content


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
