"""Parcours complet dans un vrai navigateur : uv run scripts/parcours.py

Prépare une base jetable, démarre l'API et le site déjà construit, puis lance web/tests/parcours.
TEST_DATABASE_URL désigne un serveur PostgreSQL de test : sa base « parcours » est effacée.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from tamis_api.security import hash_password

ROOT = Path(__file__).parent.parent
# « localhost » et non 127.0.0.1 : une clé d'accès est liée à un nom, pas à un numéro.
SITE, API = "http://localhost:3111", "http://127.0.0.1:8000"
# Un robot clique plus vite qu'une personne : il dépasserait 60 requêtes par minute et
# par client, 120 par adresse. Ces limites restent celles du vrai serveur ; les tests de l'API les
# vérifient.
SERVER = """
import uvicorn
from tamis_api.main import create_app
from tamis_api.security import RateLimiter
app = create_app()
app.state.services.per_client = RateLimiter(600)
app.state.services.per_address = RateLimiter(1200)
uvicorn.run(app, port=8000, access_log=False)
"""
EMAIL, PASSWORD, SECRET = "moi@exemple.test", "mot-de-passe-test", "secret-du-relais-de-test"

# Un faux Google, tenu par le même test. Le vrai n'est jamais appelé.
GOOGLE = {
    "NUXT_SITE": SITE, "NUXT_SESSION_PASSWORD": "phrase-de-test-de-plus-de-32-lettres",
    "NUXT_GOOGLE_ID": "tamis-essai", "NUXT_GOOGLE_SECRET": "secret-de-test",
    "NUXT_GOOGLE_AUTORISATION": "http://127.0.0.1:2526/choix",
    "NUXT_GOOGLE_JETON": "http://127.0.0.1:2526/jeton",
}  # fmt: skip


def prepare(server: str) -> dict[str, str]:
    """Une base neuve à chaque fois, avec le compte du propriétaire."""
    with psycopg.connect(server, autocommit=True) as db:
        db.execute("DROP DATABASE IF EXISTS parcours WITH (FORCE)")
        db.execute("CREATE DATABASE parcours")
    base = re.sub(r"/[^/]*$", "/parcours", server)
    os.environ["DATABASE_URL_MIGRATION"] = base
    command.upgrade(Config(ROOT / "api" / "alembic.ini"), "head")
    with psycopg.connect(base) as db:
        db.execute("ALTER ROLE tamis_api PASSWORD 'test'")
        db.execute("ALTER ROLE tamis_system PASSWORD 'test'")
        db.execute(
            "INSERT INTO clients (kind, name, email, password_hash)"
            " VALUES ('owner', 'Propriétaire', %s, %s)",
            [EMAIL, hash_password(PASSWORD)],
        )
        # Une table ordinaire, pour lire une base depuis le site : un an de ventes.
        db.execute(
            "CREATE TABLE ventes_essai AS SELECT date '2025-01-01' + g AS jour,"
            " CASE g % 2 WHEN 0 THEN 'Riz' ELSE 'Café' END AS produit,"
            " 1000 + g % 7 * 50 AS montant, 'client' || g || '@exemple.test' AS email"
            " FROM generate_series(0, 364) g"
        )
    return {
        f"DATABASE_URL_{role.upper()}": re.sub(r"//[^@]*@", f"//tamis_{role}:test@", base)
        for role in ("api", "system")
    }


def wait(url: str) -> None:
    for _ in range(60):
        try:
            urllib.request.urlopen(url, timeout=2).close()  # noqa: S310
            return
        except urllib.error.URLError, OSError:
            time.sleep(0.5)
    raise SystemExit(f"{url} ne répond pas.")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    server, node = os.environ.get("TEST_DATABASE_URL"), shutil.which("node")
    built = ROOT / "web" / ".output" / "server" / "index.mjs"
    if not server or not node or not built.exists():
        print("Il faut TEST_DATABASE_URL, Node et le site construit (npm run build dans web/).")
        return 1
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as storage:
        api = {
            **os.environ, **prepare(server), "APP_ENV": "local", "STORAGE_BACKEND": "local",
            "STORAGE_PATH": storage, "LLM_PROVIDER": "", "RELAY_SECRET": SECRET,
            "IP_HASH_SECRET": "adresses-de-test", "WEB_ORIGIN": SITE,
        }  # fmt: skip
        web = {
            **os.environ, "HOST": "127.0.0.1", "PORT": "3111",
            "NUXT_ANALYSE_URL": API, "NUXT_ANALYSE_SECRET": SECRET,
            # Une fausse boîte d'envoi, tenue par comptes.test.ts : aucun e-mail ne sort.
            "NUXT_COURRIER_HOTE": "127.0.0.1", "NUXT_COURRIER_PORT": "2525",
            "NUXT_COURRIER_ADRESSE": "tamis@exemple.test", "NUXT_COURRIER_MOT_DE_PASSE": "essai",
            **GOOGLE,
        }  # fmt: skip
        started = [
            subprocess.Popen([sys.executable, "-c", SERVER], cwd=ROOT, env=api),  # noqa: S603
            subprocess.Popen([node, str(built)], cwd=ROOT, env=web),  # noqa: S603
        ]
        try:
            wait(API + "/health")
            wait(SITE)
            # L'un après l'autre : ces fichiers se partagent la même base.
            names = ("parcours", "resultats", "loin", "visiteur", "comptes", "ensemble")
            files = [f"tests/parcours/{name}.test.ts" for name in names]
            test = [node, "--test", "--test-concurrency=1", *files]
            access = {
                "SITE": SITE, "EMAIL": EMAIL, "MOT_DE_PASSE": PASSWORD,
                "BASE": re.sub(r"/[^/]*$", "/parcours", server),
            }  # fmt: skip
            return subprocess.run(  # noqa: S603
                test, cwd=ROOT / "web", env={**os.environ, **access}
            ).returncode
        finally:
            for program in started:
                program.terminate()
                program.wait(timeout=15)


if __name__ == "__main__":
    sys.exit(main())
