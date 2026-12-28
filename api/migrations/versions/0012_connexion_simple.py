"""Mot de passe pour les comptes, et avis dans l'espace de chacun."""

from alembic import op

revision = "0012"
down_revision = "0011"

SQL = """
-- Un compte peut avoir un mot de passe. Il reste facultatif : sans lui, on entre par un code.
ALTER TABLE clients DROP CONSTRAINT clients_credentials;
ALTER TABLE clients ADD CONSTRAINT clients_credentials CHECK (
  (kind = 'owner' AND email IS NOT NULL AND password_hash IS NOT NULL
     AND key_hash IS NULL AND key_prefix IS NULL AND revoked_at IS NULL)
  OR
  (kind = 'key' AND key_hash IS NOT NULL AND key_prefix IS NOT NULL
     AND daily_quota IS NOT NULL AND email IS NULL AND password_hash IS NULL)
  OR
  (kind = 'account' AND email IS NOT NULL AND char_length(email) <= 254
     AND daily_quota IS NOT NULL AND key_hash IS NULL AND key_prefix IS NULL)
);
-- Recevoir aussi les avis par e-mail : chacun peut l'arrêter depuis son compte.
ALTER TABLE clients ADD COLUMN mail_notices boolean NOT NULL DEFAULT true;
GRANT UPDATE (password_hash, mail_notices) ON clients TO tamis_system;

-- Le mot de passe du propriétaire ne change que par la ligne de commande, jamais depuis le site.
CREATE FUNCTION keep_owner_password() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF current_user = 'tamis_system' AND OLD.kind <> 'account' THEN
    RAISE insufficient_privilege USING MESSAGE = 'Seul un compte change de mot de passe ici.';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER owner_password BEFORE UPDATE OF password_hash ON clients
  FOR EACH ROW EXECUTE FUNCTION keep_owner_password();

-- Ce qui a changé pour un compte, écrit par le système et lu par lui seul. Effacé après 90 jours.
CREATE TABLE notices (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id  uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  kind       text NOT NULL CHECK (kind = 'quota'),
  before     smallint NOT NULL CHECK (before > 0),
  after      smallint NOT NULL CHECK (after > 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  read_at    timestamptz
);
CREATE INDEX notices_client ON notices (client_id, created_at DESC);
CREATE INDEX notices_age    ON notices (created_at);

ALTER TABLE notices ENABLE ROW LEVEL SECURITY;
GRANT SELECT, UPDATE (read_at) ON notices TO tamis_api;
GRANT SELECT, INSERT, DELETE ON notices TO tamis_system;
CREATE POLICY notices_read ON notices FOR SELECT TO tamis_api USING (client_id = current_client());
CREATE POLICY notices_seen ON notices FOR UPDATE TO tamis_api USING (client_id = current_client());
CREATE POLICY system_all   ON notices TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
