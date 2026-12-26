"""Comptes ouverts par e-mail, avec un code à usage unique."""

from alembic import op

revision = "0004"
down_revision = "0003"

SQL = """
-- Un compte n'a ni mot de passe ni clé : son adresse est prouvée par un code.
ALTER TABLE clients DROP CONSTRAINT clients_credentials;
ALTER TABLE clients ADD CONSTRAINT clients_credentials CHECK (
  (kind = 'owner' AND email IS NOT NULL AND password_hash IS NOT NULL
     AND key_hash IS NULL AND key_prefix IS NULL AND revoked_at IS NULL)
  OR
  (kind = 'key' AND key_hash IS NOT NULL AND key_prefix IS NOT NULL
     AND daily_quota IS NOT NULL AND email IS NULL AND password_hash IS NULL)
  OR
  (kind = 'account' AND email IS NOT NULL AND char_length(email) <= 254
     AND daily_quota IS NOT NULL
     AND key_hash IS NULL AND key_prefix IS NULL AND password_hash IS NULL)
);
CREATE UNIQUE INDEX clients_email ON clients (email) WHERE email IS NOT NULL;

-- Codes envoyés. Seule l'empreinte est gardée. Une ligne par e-mail envoyé : elles servent aussi
-- à limiter les envois. Effacées au bout d'un jour.
CREATE TABLE login_codes (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email      text NOT NULL CHECK (email = lower(email) AND char_length(email) <= 254),
  code_hash  bytea NOT NULL CHECK (octet_length(code_hash) = 32),
  tries      smallint NOT NULL DEFAULT 0 CHECK (tries BETWEEN 0 AND 5),
  used       boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX login_codes_email ON login_codes (email, id DESC);
CREATE INDEX login_codes_age   ON login_codes (created_at);

-- Analyses du jour, tous comptes réunis. Supprimer un compte ne remet pas ce total à zéro.
CREATE TABLE accounts_daily (
  day  date PRIMARY KEY DEFAULT (now() AT TIME ZONE 'UTC')::date,
  jobs integer NOT NULL DEFAULT 1 CHECK (jobs > 0)
);

ALTER TABLE login_codes    ENABLE ROW LEVEL SECURITY;
ALTER TABLE accounts_daily ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON login_codes, accounts_daily TO tamis_system;
CREATE POLICY system_all ON login_codes    TO tamis_system USING (true);
CREATE POLICY system_all ON accounts_daily TO tamis_system USING (true);

-- Le propriétaire voit les comptes et peut les bloquer. Il ne voit toujours pas leurs analyses.
GRANT SELECT (email) ON clients TO tamis_api;
DROP POLICY clients_edit ON clients;
CREATE POLICY clients_edit ON clients FOR UPDATE TO tamis_api
  USING (is_owner() AND kind IN ('key', 'account'));

-- Le système ouvre et supprime des comptes, jamais le propriétaire ni une clé.
GRANT INSERT (kind, name, email, daily_quota), DELETE ON clients TO tamis_system;
CREATE POLICY accounts_create ON clients AS RESTRICTIVE FOR INSERT TO tamis_system
  WITH CHECK (kind = 'account');
CREATE POLICY accounts_delete ON clients AS RESTRICTIVE FOR DELETE TO tamis_system
  USING (kind = 'account');
"""


def upgrade() -> None:
    # PostgreSQL n'accepte une nouvelle valeur qu'une fois son ajout validé.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE client_kind ADD VALUE IF NOT EXISTS 'account'")
    op.get_bind().connection.cursor().execute(SQL)
