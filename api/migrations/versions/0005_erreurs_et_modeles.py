"""Erreurs vues par les visiteurs, choix de nettoyage retenus, export PowerPoint."""

from alembic import op

revision = "0005"
down_revision = "0004"

SQL = """
ALTER TABLE file_tokens DROP CONSTRAINT file_tokens_file_type_check;
ALTER TABLE file_tokens ADD CONSTRAINT file_tokens_file_type_check
  CHECK (file_type IN ('csv', 'parquet', 'pdf', 'pptx', 'journal'));

-- Une ligne par erreur différente du site, pas par visiteur. Le texte arrive déjà masqué, sans
-- adresse ni identité. Effacée 30 jours après sa dernière apparition.
CREATE TABLE browser_errors (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  fingerprint bytea NOT NULL UNIQUE CHECK (octet_length(fingerprint) = 32),
  message     text NOT NULL CHECK (char_length(message) BETWEEN 1 AND 300),
  place       text NOT NULL CHECK (char_length(place) <= 60),
  page        text NOT NULL CHECK (char_length(page) <= 80),
  browser     text NOT NULL CHECK (char_length(browser) <= 60),
  times       integer NOT NULL DEFAULT 1 CHECK (times > 0),
  first_seen  timestamptz NOT NULL DEFAULT now(),
  last_seen   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX browser_errors_age ON browser_errors (last_seen);

-- Choix faits sur un fichier, reproposés pour le suivant du même modèle. Des noms de colonnes et
-- des réponses, jamais une valeur du fichier. Effacés un an après leur dernier usage.
CREATE TABLE recipes (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id   uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  signature   bytea NOT NULL CHECK (octet_length(signature) = 32),
  file_name   text NOT NULL,
  columns     text[] NOT NULL,
  types       jsonb NOT NULL DEFAULT '{}',
  corrections jsonb NOT NULL DEFAULT '[]',
  updated_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (client_id, signature)
);
CREATE INDEX recipes_age ON recipes (updated_at);

ALTER TABLE browser_errors ENABLE ROW LEVEL SECURITY;
ALTER TABLE recipes        ENABLE ROW LEVEL SECURITY;

GRANT SELECT, DELETE ON browser_errors TO tamis_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON browser_errors TO tamis_system;
CREATE POLICY browser_errors_owner ON browser_errors TO tamis_api USING (is_owner());
CREATE POLICY system_all ON browser_errors TO tamis_system USING (true);

GRANT SELECT, INSERT, UPDATE, DELETE ON recipes TO tamis_api;
GRANT SELECT, DELETE ON recipes TO tamis_system;
CREATE POLICY recipes_own ON recipes TO tamis_api USING (client_id = current_client());
CREATE POLICY system_all ON recipes TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
