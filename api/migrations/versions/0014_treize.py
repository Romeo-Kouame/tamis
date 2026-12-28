"""E-mails sur ses analyses, planifications, commentaires, annonces, état, double vérification."""

from alembic import op

revision = "0014"
down_revision = "0013"

SQL = """
-- E-mails sur ses propres analyses : seulement après un accord explicite.
ALTER TABLE clients ADD COLUMN mail_jobs boolean NOT NULL DEFAULT false;
GRANT UPDATE (mail_jobs) ON clients TO tamis_system;

-- Une feuille Google Sheets relue chaque semaine. Son lien est scellé : la base seule ne le
-- révèle pas.
CREATE TABLE schedules (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id  uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  name       text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
  link       bytea NOT NULL CHECK (octet_length(link) <= 1000),
  objective  text CHECK (char_length(objective) <= 500),
  ai_enabled boolean NOT NULL,
  weekday    smallint NOT NULL CHECK (weekday BETWEEN 1 AND 7),  -- 1 : lundi
  next_run   date NOT NULL,
  failures   smallint NOT NULL DEFAULT 0 CHECK (failures >= 0),
  last_error text,
  paused     text CHECK (paused IN ('asked', 'failures', 'away')),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX schedules_client ON schedules (client_id);
CREATE INDEX schedules_due    ON schedules (next_run) WHERE paused IS NULL;
ALTER TABLE jobs ADD COLUMN schedule_id uuid REFERENCES schedules ON DELETE SET NULL,
                 ADD COLUMN reminded_at timestamptz;
CREATE INDEX jobs_schedule ON jobs (schedule_id) WHERE schedule_id IS NOT NULL;
GRANT INSERT (schedule_id) ON jobs TO tamis_api;

-- Les avis ne parlent plus seulement du nombre d'analyses.
ALTER TABLE notices DROP CONSTRAINT notices_kind_check;
ALTER TABLE notices ADD CONSTRAINT notices_kind_check
  CHECK (kind IN ('quota', 'ready', 'expiry', 'schedule', 'comment'));
ALTER TABLE notices ALTER COLUMN before DROP NOT NULL, ALTER COLUMN after DROP NOT NULL;
ALTER TABLE notices ADD COLUMN job_id uuid REFERENCES jobs ON DELETE CASCADE,
                    ADD COLUMN due timestamptz,
                    ADD COLUMN detail text CHECK (char_length(detail) <= 60);
CREATE INDEX notices_job ON notices (job_id) WHERE job_id IS NOT NULL;

-- E-mails à envoyer. Le serveur du site les envoie ; l'adresse n'est lue qu'à ce moment.
CREATE TABLE letters (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id  uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  kind       text NOT NULL CHECK (kind IN ('ready', 'failed', 'expiry', 'schedule')),
  job_id     uuid REFERENCES jobs ON DELETE CASCADE,
  count      integer CHECK (count > 0),
  due        timestamptz,
  tries      smallint NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  sent_at    timestamptz
);
CREATE INDEX letters_client  ON letters (client_id);
CREATE INDEX letters_job     ON letters (job_id) WHERE job_id IS NOT NULL;
CREATE INDEX letters_waiting ON letters (id) WHERE sent_at IS NULL;

-- Commentaires laissés par qui a le lien, si la personne qui partage l'a permis. Ils partent avec
-- les fichiers de l'analyse.
ALTER TABLE shares ADD COLUMN comments boolean NOT NULL DEFAULT false;
GRANT SELECT (comments), UPDATE (comments) ON shares TO tamis_api;
CREATE TABLE share_comments (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id     uuid NOT NULL REFERENCES jobs ON DELETE CASCADE,
  author     text CHECK (char_length(author) BETWEEN 1 AND 60),  -- NULL : la personne qui partage
  body       text NOT NULL CHECK (char_length(body) BETWEEN 1 AND 1000),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX share_comments_job ON share_comments (job_id, created_at);

-- Annonces envoyées aux inscrits. Chaque inscrit porte la dernière reçue : jamais deux fois.
CREATE TABLE mailings (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  subject     text NOT NULL CHECK (char_length(subject) BETWEEN 3 AND 120),
  body        text NOT NULL CHECK (char_length(body) BETWEEN 10 AND 5000),
  created_at  timestamptz NOT NULL DEFAULT now(),
  sent        integer NOT NULL DEFAULT 0 CHECK (sent >= 0),
  failed      integer NOT NULL DEFAULT 0 CHECK (failed >= 0),
  finished_at timestamptz
);
CREATE UNIQUE INDEX mailings_single_open ON mailings ((true)) WHERE finished_at IS NULL;
ALTER TABLE subscribers ADD COLUMN last_mailing uuid, ADD COLUMN mailed_at timestamptz;
GRANT UPDATE (last_mailing, mailed_at) ON subscribers TO tamis_system;

-- Contrôles faits deux fois par jour depuis GitHub, montrés sur la page « État du service ».
CREATE TABLE status_checks (
  at   timestamptz PRIMARY KEY,
  site boolean NOT NULL,
  api  boolean NOT NULL,
  base boolean NOT NULL
);

-- Double vérification du propriétaire. Le secret est scellé, les codes de secours sont hachés.
CREATE TABLE second_factors (
  client_id    uuid PRIMARY KEY REFERENCES clients ON DELETE CASCADE,
  secret       bytea NOT NULL,
  last_step    bigint NOT NULL DEFAULT 0,  -- un code déjà utilisé ne ressert pas
  spare_codes  bytea[] NOT NULL DEFAULT '{}',
  created_at   timestamptz NOT NULL DEFAULT now(),
  confirmed_at timestamptz                 -- NULL : pas encore active
);
CREATE TABLE login_tickets (
  token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash) = 32),
  client_id  uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  expires_at timestamptz NOT NULL DEFAULT now() + interval '5 minutes'
);
CREATE INDEX login_tickets_client ON login_tickets (client_id);

ALTER TABLE schedules      ENABLE ROW LEVEL SECURITY;
ALTER TABLE letters        ENABLE ROW LEVEL SECURITY;
ALTER TABLE share_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE mailings       ENABLE ROW LEVEL SECURITY;
ALTER TABLE status_checks  ENABLE ROW LEVEL SECURITY;
ALTER TABLE second_factors ENABLE ROW LEVEL SECURITY;
ALTER TABLE login_tickets  ENABLE ROW LEVEL SECURITY;

GRANT SELECT, INSERT, DELETE, UPDATE (paused, failures, last_error, next_run)
  ON schedules TO tamis_api;
GRANT SELECT, DELETE, UPDATE (paused, failures, last_error, next_run)
  ON schedules TO tamis_system;
CREATE POLICY schedules_own ON schedules TO tamis_api USING (client_id = current_client());
CREATE POLICY system_all    ON schedules TO tamis_system USING (true);

GRANT SELECT, INSERT, UPDATE, DELETE ON letters TO tamis_system;
CREATE POLICY system_all ON letters TO tamis_system USING (true);

GRANT SELECT, INSERT, DELETE ON share_comments TO tamis_api, tamis_system;
CREATE POLICY comments_own ON share_comments TO tamis_api
  USING (EXISTS (SELECT 1 FROM jobs j WHERE j.id = job_id AND j.client_id = current_client()));
CREATE POLICY system_all ON share_comments TO tamis_system USING (true);

GRANT SELECT, INSERT, DELETE ON mailings TO tamis_api;
GRANT SELECT, DELETE, UPDATE (sent, failed, finished_at) ON mailings TO tamis_system;
CREATE POLICY mailings_owner ON mailings TO tamis_api USING (is_owner());
CREATE POLICY system_all     ON mailings TO tamis_system USING (true);

GRANT SELECT, INSERT, UPDATE, DELETE ON status_checks, second_factors, login_tickets
  TO tamis_system;
CREATE POLICY system_all ON status_checks  TO tamis_system USING (true);
CREATE POLICY system_all ON second_factors TO tamis_system USING (true);
CREATE POLICY system_all ON login_tickets  TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
