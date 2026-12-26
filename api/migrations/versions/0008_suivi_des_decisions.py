"""Décisions suivies d'un fichier à l'autre."""

from alembic import op

revision = "0008"
down_revision = "0007"

SQL = """
-- Seule table qui garde un nom de groupe et des moyennes tirés d'un fichier : sans eux, il n'y a
-- rien à comparer le mois suivant. Rien n'y entre sans une demande du client pour une décision
-- précise. Absente des sauvegardes. Effacée à la demande, ou un an après le dernier usage.
CREATE TABLE followups (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id  uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  job_id     uuid NOT NULL,  -- sans lien : le suivi survit à l'analyse, effacée après 90 jours
  decision   text NOT NULL CHECK (char_length(decision) BETWEEN 1 AND 100),
  title      text NOT NULL,
  note       text NOT NULL CHECK (char_length(note) BETWEEN 1 AND 500),
  since      date NOT NULL,
  direction  smallint NOT NULL CHECK (direction IN (-1, 1)),
  target     jsonb NOT NULL,
  checks     jsonb NOT NULL DEFAULT '[]',
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (client_id, job_id, decision)
);
CREATE INDEX followups_age ON followups (updated_at);

ALTER TABLE followups ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON followups TO tamis_api;
GRANT SELECT, DELETE ON followups TO tamis_system;
CREATE POLICY followups_own ON followups TO tamis_api USING (client_id = current_client());
CREATE POLICY system_all ON followups TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
