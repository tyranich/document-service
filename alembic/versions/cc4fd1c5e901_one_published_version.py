"""Guarantee one published version per template."""

from alembic import op
import sqlalchemy as sa

revision = "cc4fd1c5e901"
down_revision = "6aaabf12da16"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "uq_template_one_published_version",
        "template_versions",
        ["template_id"],
        unique=True,
        postgresql_where=sa.text("status = 'PUBLISHED'"),
    )


def downgrade() -> None:
    op.drop_index("uq_template_one_published_version", table_name="template_versions")
