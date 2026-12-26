"""Formats de fichier : classeurs LibreOffice (.ods) et JSON."""

from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    _allow("'csv', 'xlsx', 'ods', 'json'")


def downgrade() -> None:
    _allow("'csv', 'xlsx'")


def _allow(formats: str) -> None:
    op.execute("ALTER TABLE jobs DROP CONSTRAINT jobs_file_format_check")
    op.execute(
        f"ALTER TABLE jobs ADD CONSTRAINT jobs_file_format_check CHECK (file_format IN ({formats}))"
    )
