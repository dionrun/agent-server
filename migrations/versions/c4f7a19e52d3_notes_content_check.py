"""notes content check

Alembic 자동 생성은 기본 설정에서 CHECK 제약을 감지하지 않아 직접 작성했다.

Revision ID: c4f7a19e52d3
Revises: de05825aad4e
Create Date: 2026-12-26 18:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4f7a19e52d3"
down_revision: str | Sequence[str] | None = "de05825aad4e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_check_constraint("notes_content_not_empty", "notes", "content <> ''")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("notes_content_not_empty", "notes", type_="check")
