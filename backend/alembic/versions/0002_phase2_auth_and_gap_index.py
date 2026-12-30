"""phase2_auth_and_gap_index

Revision ID: 0002_phase2_auth_and_gap_index
Revises: 0001_initial_schema
Create Date: 2026-12-30

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase2_auth_and_gap_index"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("refresh_token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])

    op.drop_index("uq_custody_gaps_active_condition", table_name="custody_gaps")
    op.execute(
        """
        CREATE UNIQUE INDEX uq_custody_gaps_active_condition
        ON custody_gaps (battery_id, gap_type, handover_id, incident_id)
        NULLS NOT DISTINCT
        WHERE status = 'OPEN';
        """
    )


def downgrade() -> None:
    op.drop_index("uq_custody_gaps_active_condition", table_name="custody_gaps")
    op.execute(
        """
        CREATE UNIQUE INDEX uq_custody_gaps_active_condition
        ON custody_gaps (
            battery_id,
            gap_type,
            COALESCE(handover_id, '00000000-0000-0000-0000-000000000000'::uuid),
            COALESCE(incident_id, '00000000-0000-0000-0000-000000000000'::uuid)
        )
        WHERE status = 'OPEN';
        """
    )
    op.drop_index("ix_user_sessions_user_id", table_name="user_sessions")
    op.drop_table("user_sessions")
