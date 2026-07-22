"""add slot soft holds

Revision ID: c8d9e0f1a2b3
Revises: b7c8d9e0f1a2
Create Date: 2026-07-22

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c8d9e0f1a2b3"
down_revision: Union[str, Sequence[str], None] = "b7c8d9e0f1a2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "parking_slots",
        sa.Column("hold_user_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "parking_slots",
        sa.Column("hold_expires_at", sa.DateTime(), nullable=True),
    )
    op.create_foreign_key(
        "fk_parking_slots_hold_user_id",
        "parking_slots",
        "users",
        ["hold_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_parking_slots_hold_expires_at",
        "parking_slots",
        ["hold_expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_parking_slots_hold_expires_at", table_name="parking_slots")
    op.drop_constraint("fk_parking_slots_hold_user_id", "parking_slots", type_="foreignkey")
    op.drop_column("parking_slots", "hold_expires_at")
    op.drop_column("parking_slots", "hold_user_id")
