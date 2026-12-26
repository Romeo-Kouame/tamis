"""Tableau de bord du propriétaire : compteurs par jour et annonces."""

from alembic import op

revision = "0006"
down_revision = "0005"

SQL = """
-- Ce qui disparaît ailleurs : une demande traitée est effacée, un compte peut être supprimé.
-- Un total par jour, sans rien de personnel.
CREATE TABLE events_daily (
  day   date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
  kind  text NOT NULL CHECK (kind IN ('request', 'account')),
  count integer NOT NULL DEFAULT 1 CHECK (count > 0),
  PRIMARY KEY (day, kind)
);
INSERT INTO events_daily (day, kind, count)
  SELECT (created_at AT TIME ZONE 'UTC')::date, 'request', count(*) FROM key_requests GROUP BY 1
  UNION ALL
  SELECT (created_at AT TIME ZONE 'UTC')::date, 'account', count(*) FROM clients
    WHERE kind = 'account' GROUP BY 1;

-- Une annonce s'affiche en haut du site entre ses deux dates, puis disparaît seule.
CREATE TABLE announcements (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  text       text NOT NULL CHECK (char_length(text) BETWEEN 1 AND 160),
  link       text CHECK (char_length(link) <= 300 AND link ~ '^(/([^/\\\\]|$)|https://)'),
  starts_at  timestamptz NOT NULL,
  ends_at    timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (ends_at > starts_at)
);

ALTER TABLE events_daily  ENABLE ROW LEVEL SECURITY;
ALTER TABLE announcements ENABLE ROW LEVEL SECURITY;

GRANT SELECT, INSERT, UPDATE ON events_daily TO tamis_system;
CREATE POLICY system_all ON events_daily TO tamis_system USING (true);

GRANT SELECT, INSERT, DELETE ON announcements TO tamis_api;
GRANT SELECT, DELETE ON announcements TO tamis_system;
CREATE POLICY announcements_owner ON announcements TO tamis_api USING (is_owner());
CREATE POLICY system_all ON announcements TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
