"""add exclusion constraint to bookings

Revision ID: f1de9762c43e
Revises: e6483f0bef1e
Create Date: 2026-07-08

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'f1de9762c43e'
down_revision: Union[str, None] = 'e6483f0bef1e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable btree_gist so GiST indexes can handle plain equality (staff_id)
    # alongside range overlap (start_at/end_at) in one constraint.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")

    # No two non-cancelled bookings for the same staff member may have
    # overlapping [start_at, end_at) time ranges.
    op.execute("""
        ALTER TABLE bookings
        ADD CONSTRAINT no_overlapping_bookings
        EXCLUDE USING gist (
            staff_id WITH =,
            tstzrange(start_at, end_at) WITH &&
        )
        WHERE (status != 'cancelled');
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE bookings DROP CONSTRAINT no_overlapping_bookings;")
    op.execute("DROP EXTENSION IF EXISTS btree_gist;")
