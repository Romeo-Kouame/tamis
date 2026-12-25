-- Tamis : schéma de référence de la base interne (V1).
-- Explications : 05-SCHEMA-BACKEND.md
-- À exécuter avec le rôle de migration, propriétaire des tables.
-- Les mots de passe des rôles sont définis à part, jamais dans ce fichier.
-- C'est aussi la première migration : une base existante évolue par api/migrations/versions/,
-- et ce fichier ne change plus.

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tamis_api') THEN
    CREATE ROLE tamis_api LOGIN NOBYPASSRLS;     -- requêtes faites au nom d'un client
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tamis_system') THEN
    CREATE ROLE tamis_system LOGIN NOBYPASSRLS;  -- authentification, file de tâches, purge
  END IF;
END $$;

CREATE TYPE client_kind AS ENUM ('owner', 'key');
CREATE TYPE job_status  AS ENUM ('queued', 'running', 'awaiting_review', 'completed', 'failed', 'expired');
CREATE TYPE job_step    AS ENUM ('import', 'diagnose', 'propose', 'clean', 'analyze', 'decide', 'export');
CREATE TYPE job_mode    AS ENUM ('review', 'auto');
CREATE TYPE review_kind AS ENUM ('sheet', 'types', 'corrections');

-- 1. Clients : le propriétaire et chaque clé API
CREATE TABLE clients (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kind          client_kind NOT NULL,
  name          text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
  daily_quota   integer CHECK (daily_quota BETWEEN 1 AND 1000),  -- NULL : sans limite
  key_prefix    text,
  key_hash      bytea UNIQUE CHECK (octet_length(key_hash) = 32),
  email         text CHECK (email = lower(email)),
  password_hash text,
  created_at    timestamptz NOT NULL DEFAULT now(),
  last_used_at  timestamptz,
  revoked_at    timestamptz,
  CONSTRAINT clients_credentials CHECK (
    (kind = 'owner' AND email IS NOT NULL AND password_hash IS NOT NULL
       AND key_hash IS NULL AND key_prefix IS NULL AND revoked_at IS NULL)
    OR
    (kind = 'key' AND key_hash IS NOT NULL AND key_prefix IS NOT NULL
       AND daily_quota IS NOT NULL AND email IS NULL AND password_hash IS NULL)
  )
);
CREATE UNIQUE INDEX clients_single_owner ON clients (kind) WHERE kind = 'owner';

-- 2. Sessions de l'interface web
CREATE TABLE sessions (
  token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash) = 32),
  client_id  uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL DEFAULT now() + interval '12 hours'
);
CREATE INDEX sessions_expiry ON sessions (expires_at);

-- 3. Échecs de connexion
CREATE TABLE login_failures (
  id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ip_hash   bytea NOT NULL,
  failed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX login_failures_recent ON login_failures (ip_hash, failed_at);

-- 4. Tâches d'analyse
CREATE TABLE jobs (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_id        uuid NOT NULL REFERENCES clients,
  status           job_status NOT NULL DEFAULT 'queued',
  step             job_step NOT NULL DEFAULT 'import',
  waiting_for      review_kind,
  mode             job_mode NOT NULL DEFAULT 'review',
  objective        text CHECK (char_length(objective) <= 500),
  ai_enabled       boolean NOT NULL DEFAULT true,
  file_name        text NOT NULL CHECK (char_length(file_name) BETWEEN 1 AND 255),
  file_format      text NOT NULL CHECK (file_format IN ('csv', 'xlsx')),
  file_bytes       bigint NOT NULL CHECK (file_bytes > 0),
  file_sha256      bytea NOT NULL CHECK (octet_length(file_sha256) = 32),
  row_count        bigint CHECK (row_count >= 0),
  quality_before   smallint CHECK (quality_before BETWEEN 0 AND 100),
  quality_after    smallint CHECK (quality_after BETWEEN 0 AND 100),
  engine_version   text,
  idempotency_key  text CHECK (char_length(idempotency_key) <= 100),
  request_hash     bytea NOT NULL CHECK (octet_length(request_hash) = 32),
  attempts         smallint NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 2),
  error_code       text,
  created_at       timestamptz NOT NULL DEFAULT now(),
  queued_at        timestamptz NOT NULL DEFAULT now(),
  started_at       timestamptz,
  finished_at      timestamptz,
  expires_at       timestamptz,               -- NULL en local : pas d'expiration
  files_deleted_at timestamptz,
  CONSTRAINT jobs_idempotency UNIQUE (client_id, idempotency_key),
  CONSTRAINT jobs_waiting CHECK ((status = 'awaiting_review') = (waiting_for IS NOT NULL)),
  CONSTRAINT jobs_error   CHECK (status <> 'failed' OR error_code IS NOT NULL),
  CONSTRAINT jobs_expired CHECK (status <> 'expired' OR files_deleted_at IS NOT NULL)
);
CREATE INDEX jobs_by_client ON jobs (client_id, created_at DESC, id DESC);
CREATE INDEX jobs_queue     ON jobs (queued_at) WHERE status = 'queued';
CREATE INDEX jobs_to_purge  ON jobs (expires_at) WHERE files_deleted_at IS NULL;

-- 5. Réponses données pendant la validation
CREATE TABLE job_reviews (
  job_id     uuid NOT NULL REFERENCES jobs ON DELETE CASCADE,
  kind       review_kind NOT NULL,
  answer     jsonb NOT NULL CHECK (jsonb_typeof(answer) = 'object' AND pg_column_size(answer) <= 262144),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (job_id, kind)
);

-- 6. Jetons à usage unique pour envoyer ou télécharger un fichier
CREATE TABLE file_tokens (
  token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash) = 32),
  client_id  uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  job_id     uuid REFERENCES jobs ON DELETE CASCADE,   -- NULL : envoi d'un nouveau fichier
  file_type  text CHECK (file_type IN ('csv', 'parquet', 'pdf', 'journal')),
  expires_at timestamptz NOT NULL DEFAULT now() + interval '5 minutes',
  CHECK ((job_id IS NULL) = (file_type IS NULL))
);
CREATE INDEX file_tokens_job    ON file_tokens (job_id);
CREATE INDEX file_tokens_expiry ON file_tokens (expires_at);

-- 7. Compteurs quotidiens
CREATE TABLE usage_daily (
  client_id uuid NOT NULL REFERENCES clients ON DELETE CASCADE,
  day       date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
  jobs      integer NOT NULL DEFAULT 0 CHECK (jobs >= 0),
  PRIMARY KEY (client_id, day)
);
CREATE TABLE llm_usage_daily (
  day      date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
  provider text NOT NULL,
  calls    integer NOT NULL DEFAULT 0 CHECK (calls >= 0),
  tokens   bigint  NOT NULL DEFAULT 0 CHECK (tokens >= 0),
  PRIMARY KEY (day, provider)
);

-- Identité de la requête, posée par l'API au début de chaque transaction :
--   SELECT set_config('app.client_id', '<uuid>', true);
-- Sans identité, la fonction renvoie NULL et aucune ligne n'est visible.
CREATE FUNCTION current_client() RETURNS uuid LANGUAGE sql STABLE
  RETURN nullif(current_setting('app.client_id', true), '')::uuid;

-- Vrai si la requête vient du propriétaire. SECURITY DEFINER évite une politique récursive.
CREATE FUNCTION is_owner() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
  SET search_path = pg_catalog, public, pg_temp
  AS $$ SELECT EXISTS (SELECT 1 FROM public.clients WHERE id = public.current_client() AND kind = 'owner') $$;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;
GRANT EXECUTE ON FUNCTION current_client(), is_owner() TO tamis_api;
GRANT USAGE ON SCHEMA public TO tamis_api, tamis_system;

ALTER TABLE clients         ENABLE ROW LEVEL SECURITY;
ALTER TABLE sessions        ENABLE ROW LEVEL SECURITY;
ALTER TABLE login_failures  ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobs            ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_reviews     ENABLE ROW LEVEL SECURITY;
ALTER TABLE file_tokens     ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage_daily     ENABLE ROW LEVEL SECURITY;
ALTER TABLE llm_usage_daily ENABLE ROW LEVEL SECURITY;

-- Droits de tamis_api : colonne par colonne. Les empreintes ne sont pas lisibles.
GRANT SELECT (id, kind, name, daily_quota, key_prefix, created_at, last_used_at, revoked_at) ON clients TO tamis_api;
GRANT INSERT (kind, name, daily_quota, key_prefix, key_hash) ON clients TO tamis_api;
GRANT UPDATE (name, daily_quota, revoked_at) ON clients TO tamis_api;
GRANT SELECT, DELETE ON jobs TO tamis_api;
GRANT INSERT (id, client_id, mode, objective, ai_enabled, file_name, file_format, file_bytes, file_sha256,
              idempotency_key, request_hash, expires_at) ON jobs TO tamis_api;
GRANT UPDATE (status, waiting_for, queued_at) ON jobs TO tamis_api;
GRANT SELECT, INSERT ON job_reviews TO tamis_api;
GRANT SELECT, INSERT, UPDATE ON usage_daily TO tamis_api;

CREATE POLICY clients_read   ON clients FOR SELECT TO tamis_api USING (id = current_client() OR is_owner());
CREATE POLICY clients_create ON clients FOR INSERT TO tamis_api WITH CHECK (is_owner() AND kind = 'key');
CREATE POLICY clients_edit   ON clients FOR UPDATE TO tamis_api USING (is_owner() AND kind = 'key');
-- Le propriétaire n'a pas d'exception ici : il ne voit pas les tâches de ses amis.
CREATE POLICY jobs_own    ON jobs        TO tamis_api USING (client_id = current_client());
CREATE POLICY reviews_own ON job_reviews TO tamis_api
  USING (EXISTS (SELECT 1 FROM jobs j WHERE j.id = job_id AND j.client_id = current_client()));
CREATE POLICY usage_read   ON usage_daily FOR SELECT TO tamis_api USING (client_id = current_client() OR is_owner());
CREATE POLICY usage_create ON usage_daily FOR INSERT TO tamis_api WITH CHECK (client_id = current_client());
CREATE POLICY usage_count  ON usage_daily FOR UPDATE TO tamis_api USING (client_id = current_client());

-- tamis_system : toutes les lignes, mais seulement les opérations utiles.
GRANT SELECT ON clients TO tamis_system;
GRANT UPDATE (last_used_at) ON clients TO tamis_system;
GRANT SELECT, INSERT, DELETE ON sessions, login_failures, file_tokens TO tamis_system;
GRANT SELECT, UPDATE, DELETE ON jobs TO tamis_system;
GRANT SELECT, DELETE ON job_reviews, usage_daily TO tamis_system;
GRANT SELECT, INSERT, UPDATE, DELETE ON llm_usage_daily TO tamis_system;
CREATE POLICY system_all ON clients         TO tamis_system USING (true);
CREATE POLICY system_all ON sessions        TO tamis_system USING (true);
CREATE POLICY system_all ON login_failures  TO tamis_system USING (true);
CREATE POLICY system_all ON jobs            TO tamis_system USING (true);
CREATE POLICY system_all ON job_reviews     TO tamis_system USING (true);
CREATE POLICY system_all ON file_tokens     TO tamis_system USING (true);
CREATE POLICY system_all ON usage_daily     TO tamis_system USING (true);
CREATE POLICY system_all ON llm_usage_daily TO tamis_system USING (true);
