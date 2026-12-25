"""Schéma initial : docs/schema.sql."""

from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None

SCHEMA = Path(__file__).parents[3] / "docs" / "schema.sql"


def upgrade() -> None:
    # Sans paramètre, psycopg exécute le fichier entier tel quel.
    op.get_bind().connection.cursor().execute(SCHEMA.read_text(encoding="utf-8"))
