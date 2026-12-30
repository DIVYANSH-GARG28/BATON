"""station_assignments

Revision ID: 0003_station_assignments
Revises: 0002_phase2_auth_and_gap_index
Create Date: 2026-12-30

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_station_assignments"
down_revision: Union[str, None] = "0002_phase2_auth_and_gap_index"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "station_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("station_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("organization_id", "station_id", "user_id", name="uq_station_assign_org_st_user"),
        sa.ForeignKeyConstraint(
            ["organization_id", "station_id"],
            ["stations.organization_id", "stations.id"],
            name="fk_station_assign_org_station",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_station_assignments_organization_id", "station_assignments", ["organization_id"])
    op.create_index("ix_station_assignments_station_id", "station_assignments", ["station_id"])
    op.create_index("ix_station_assignments_user_id", "station_assignments", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_station_assignments_user_id", table_name="station_assignments")
    op.drop_index("ix_station_assignments_station_id", table_name="station_assignments")
    op.drop_index("ix_station_assignments_organization_id", table_name="station_assignments")
    op.drop_table("station_assignments")
