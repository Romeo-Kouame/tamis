"""Connexion facile : sessions longues et clés d'accès (empreinte, visage)."""

from alembic import op

revision = "0009"
down_revision = "0008"

SQL = """
-- Une session durable est prolongée à chaque visite, dans la limite d'un an.
ALTER TABLE sessions ADD COLUMN lasting boolean NOT NULL DEFAULT false;
CREATE INDEX sessions_client ON sessions (client_id);
GRANT UPDATE (expires_at) ON sessions TO tamis_system;

-- Clés d'accès. Le serveur garde la clé publique ; l'empreinte ou le visage ne quittent pas
-- l'appareil. Absentes des sauvegardes : après une restauration, le code par e-mail suffit.
CREATE TABLE passkeys (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id     uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  credential_id bytea NOT NULL UNIQUE CHECK (octet_length(credential_id) BETWEEN 1 AND 1023),
  public_key    bytea NOT NULL CHECK (octet_length(public_key) BETWEEN 1 AND 2000),
  sign_count    bigint NOT NULL DEFAULT 0 CHECK (sign_count >= 0),
  name          text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
  created_at    timestamptz NOT NULL DEFAULT now(),
  last_used_at  timestamptz
);
CREATE INDEX passkeys_client ON passkeys (client_id);

-- Un défi ne sert qu'une fois, pendant 5 minutes. client_id : à qui la nouvelle clé est destinée ;
-- vide pour une connexion.
CREATE TABLE passkey_challenges (
  challenge_hash bytea PRIMARY KEY CHECK (octet_length(challenge_hash) = 32),
  client_id      uuid REFERENCES clients ON DELETE CASCADE,
  expires_at     timestamptz NOT NULL DEFAULT now() + interval '5 minutes'
);
CREATE INDEX passkey_challenges_expiry ON passkey_challenges (expires_at);

ALTER TABLE passkeys           ENABLE ROW LEVEL SECURITY;
ALTER TABLE passkey_challenges ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, DELETE ON passkeys, passkey_challenges TO tamis_system;
GRANT UPDATE (sign_count, last_used_at) ON passkeys TO tamis_system;
CREATE POLICY system_all ON passkeys           TO tamis_system USING (true);
CREATE POLICY system_all ON passkey_challenges TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
