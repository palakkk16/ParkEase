"""add upi payment method

Revision ID: b7c8d9e0f1a2
Revises: a1b2c3d4e5f6
Create Date: 2026-07-15

"""

from typing import Sequence, Union

from alembic import op

revision: str = "b7c8d9e0f1a2"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Postgres enum labels are uppercase (CASH, CARD, UPI)
    op.execute("ALTER TYPE paymentmethod ADD VALUE IF NOT EXISTS 'UPI'")


def downgrade() -> None:
    # Postgres cannot easily remove enum values; leave as no-op.
    pass
