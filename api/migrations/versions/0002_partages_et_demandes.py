"""Liens de partage, demandes de clé et compteur de visites."""

from alembic import op

revision = "0002"
down_revision = "0001"

SQL = """
-- Un lien de lecture par analyse. Seule l'empreinte du jeton est gardée.
CREATE TABLE shares (
  token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash) = 32),
  job_id     uuid NOT NULL UNIQUE REFERENCES jobs ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL
);
CREATE INDEX shares_expiry ON shares (expires_at);

-- Demandes de clé faites sur le site. Effacées une fois traitées, ou après 60 jours.
CREATE TABLE key_requests (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name       text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
  email      text NOT NULL UNIQUE CHECK (email = lower(email) AND char_length(email) <= 254),
  reason     text NOT NULL CHECK (char_length(reason) <= 500),
  created_at timestamptz NOT NULL DEFAULT now()
);

-- Compteur affiché sur l'accueil : une visite par personne et par jour. L'empreinte de l'adresse
-- change chaque jour et disparaît à la purge suivante ; seul le total reste.
CREATE TABLE visitors (
  day     date NOT NULL,
  visitor bytea NOT NULL CHECK (octet_length(visitor) = 32),
  PRIMARY KEY (day, visitor)
);
CREATE TABLE visits_daily (
  day    date PRIMARY KEY,
  visits integer NOT NULL DEFAULT 1 CHECK (visits > 0)
);

ALTER TABLE visitors     ENABLE ROW LEVEL SECURITY;
ALTER TABLE visits_daily ENABLE ROW LEVEL SECURITY;
ALTER TABLE shares       ENABLE ROW LEVEL SECURITY;
ALTER TABLE key_requests ENABLE ROW LEVEL SECURITY;

GRANT SELECT (job_id, created_at, expires_at), INSERT, DELETE,
      UPDATE (token_hash, created_at, expires_at) ON shares TO tamis_api;
GRANT SELECT, DELETE ON shares TO tamis_system;
CREATE POLICY shares_own ON shares TO tamis_api
  USING (EXISTS (SELECT 1 FROM jobs j WHERE j.id = job_id AND j.client_id = current_client()));
CREATE POLICY system_all ON shares TO tamis_system USING (true);

GRANT SELECT, DELETE ON key_requests TO tamis_api;
GRANT SELECT, INSERT, DELETE ON key_requests TO tamis_system;
CREATE POLICY requests_owner ON key_requests TO tamis_api USING (is_owner());
CREATE POLICY system_all ON key_requests TO tamis_system USING (true);

GRANT SELECT, INSERT, DELETE ON visitors TO tamis_system;
GRANT SELECT, INSERT, UPDATE ON visits_daily TO tamis_system;
CREATE POLICY system_all ON visitors     TO tamis_system USING (true);
CREATE POLICY system_all ON visits_daily TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
