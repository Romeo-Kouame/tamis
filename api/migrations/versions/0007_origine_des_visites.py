"""Origine des visites : un total par jour et par famille de sites."""

from alembic import op

revision = "0007"
down_revision = "0006"

SQL = """
-- « whatsapp », « search »… : jamais l'adresse de la page d'où vient le visiteur.
CREATE TABLE visits_sources (
  day    date NOT NULL,
  source text NOT NULL CHECK (source ~ '^[a-z]{1,12}$'),
  visits integer NOT NULL DEFAULT 1 CHECK (visits > 0),
  PRIMARY KEY (day, source)
);
ALTER TABLE visits_sources ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE ON visits_sources TO tamis_system;
CREATE POLICY system_all ON visits_sources TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
