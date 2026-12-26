"""Messages de contact et inscriptions aux nouvelles."""

from alembic import op

revision = "0003"
down_revision = "0002"

SQL = """
-- Messages envoyés par la page Contact. Effacés une fois traités, ou après 60 jours.
CREATE TABLE messages (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name       text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
  email      text NOT NULL CHECK (email = lower(email) AND char_length(email) <= 254),
  body       text NOT NULL CHECK (char_length(body) <= 2000),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX messages_age ON messages (created_at);

-- Personnes qui ont accepté de recevoir les nouvelles. Effacées dès leur désinscription.
CREATE TABLE subscribers (
  email      text PRIMARY KEY CHECK (email = lower(email) AND char_length(email) <= 254),
  created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE messages    ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscribers ENABLE ROW LEVEL SECURITY;

GRANT SELECT, DELETE ON messages TO tamis_api;
GRANT SELECT, INSERT, DELETE ON messages TO tamis_system;
CREATE POLICY messages_owner ON messages TO tamis_api USING (is_owner());
CREATE POLICY system_all ON messages TO tamis_system USING (true);

GRANT SELECT ON subscribers TO tamis_api;
GRANT SELECT, INSERT, DELETE ON subscribers TO tamis_system;
CREATE POLICY subscribers_owner ON subscribers TO tamis_api USING (is_owner());
CREATE POLICY system_all ON subscribers TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
