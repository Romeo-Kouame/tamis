"""L'assistant : réponses comptées, votes par passage, questions transmises à l'auteur."""

from alembic import op

revision = "0013"
down_revision = "0012"

SQL = """
-- Combien de réponses par jour, et de quelle sorte. Jamais la question.
CREATE TABLE answers_daily (
  day   date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
  kind  text NOT NULL CHECK (kind IN ('answered', 'unknown', 'passages')),
  count integer NOT NULL DEFAULT 1 CHECK (count > 0),
  PRIMARY KEY (day, kind)
);

-- « Utile » ou « Pas utile », compté sur le passage qui a servi à répondre : c'est lui qu'il faut
-- corriger. Ni la question, ni la personne.
CREATE TABLE answer_votes (
  day     date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
  passage text NOT NULL CHECK (char_length(passage) BETWEEN 1 AND 160),
  useful  integer NOT NULL DEFAULT 0 CHECK (useful >= 0),
  useless integer NOT NULL DEFAULT 0 CHECK (useless >= 0),
  PRIMARY KEY (day, passage)
);

-- Une question que son auteur a choisi de transmettre, sans rien qui dise de qui elle vient.
-- Effacée une fois traitée, 60 jours au plus.
CREATE TABLE open_questions (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  question   text NOT NULL CHECK (char_length(question) BETWEEN 2 AND 300),
  reason     text NOT NULL CHECK (reason IN ('unknown', 'useless')),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX open_questions_age ON open_questions (created_at);

ALTER TABLE answers_daily  ENABLE ROW LEVEL SECURITY;
ALTER TABLE answer_votes   ENABLE ROW LEVEL SECURITY;
ALTER TABLE open_questions ENABLE ROW LEVEL SECURITY;

GRANT SELECT ON answers_daily, answer_votes TO tamis_api;
GRANT SELECT, DELETE ON open_questions TO tamis_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON answers_daily, answer_votes TO tamis_system;
GRANT SELECT, INSERT, DELETE ON open_questions TO tamis_system;
CREATE POLICY answers_owner        ON answers_daily  TO tamis_api USING (is_owner());
CREATE POLICY votes_owner          ON answer_votes   TO tamis_api USING (is_owner());
CREATE POLICY open_questions_owner ON open_questions TO tamis_api USING (is_owner());
CREATE POLICY system_all ON answers_daily  TO tamis_system USING (true);
CREATE POLICY system_all ON answer_votes   TO tamis_system USING (true);
CREATE POLICY system_all ON open_questions TO tamis_system USING (true);
"""


def upgrade() -> None:
    op.get_bind().connection.cursor().execute(SQL)
