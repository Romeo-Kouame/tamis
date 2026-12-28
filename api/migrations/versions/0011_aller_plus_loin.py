"""Réunir plusieurs fichiers, relancer une analyse terminée, objectifs chiffrés."""

from alembic import op

revision = "0011"
down_revision = "0010"

SQL = """
ALTER TYPE review_kind ADD VALUE IF NOT EXISTS 'assembly';

-- Une analyse terminée peut être refaite avec d'autres réponses, sans renvoyer le fichier.
ALTER TABLE jobs ADD COLUMN reruns smallint NOT NULL DEFAULT 0 CHECK (reruns BETWEEN 0 AND 10);
GRANT UPDATE (mode, reruns, attempts) ON jobs TO tamis_api;
GRANT UPDATE (answer, created_at) ON job_reviews TO tamis_api;

-- Un chiffre visé par le client pour une colonne, retrouvé dans ses fichiers suivants. Le nom de la
-- colonne et le chiffre viennent de lui, aucune valeur du fichier. Effacé à la demande, ou un an
-- après la dernière visite.
CREATE TABLE goals (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id  uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  measure    text NOT NULL CHECK (char_length(measure) BETWEEN 1 AND 100),
  value      text NOT NULL DEFAULT '' CHECK (char_length(value) <= 100),
  per        text NOT NULL CHECK (per IN ('file', 'day', 'week', 'month', 'year')),
  direction  smallint NOT NULL CHECK (direction IN (-1, 1)),
  target     double precision NOT NULL CHECK (target BETWEEN -1e15 AND 1e15),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (client_id, measure, value, per)
);
CREATE INDEX goals_age ON goals (updated_at);

ALTER TABLE goals ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON goals TO tamis_api;
GRANT SELECT, DELETE ON goals TO tamis_system;
CREATE POLICY goals_own  ON goals TO tamis_api USING (client_id = current_client());
CREATE POLICY system_all ON goals TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
