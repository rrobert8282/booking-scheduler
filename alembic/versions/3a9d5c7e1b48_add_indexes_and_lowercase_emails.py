"""add indexes and lowercase emails

Revision ID: 3a9d5c7e1b48
Revises: f8e845004160
Create Date: 2026-12-18

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '3a9d5c7e1b48'
down_revision: Union[str, None] = 'f8e845004160'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index('ix_bookings_business_start', 'bookings', ['business_id', 'start_at'])
    op.create_index('ix_availability_rules_staff_day', 'availability_rules', ['staff_id', 'day_of_week'])
    op.create_index('ix_staff_business_id', 'staff', ['business_id'])
    op.create_index('ix_services_business_id', 'services', ['business_id'])
    # Fails, changing nothing, if two accounts differ only in capitals: those need merging by hand.
    op.execute("UPDATE businesses SET email = lower(email) WHERE email <> lower(email)")


def downgrade() -> None:
    op.drop_index('ix_services_business_id', table_name='services')
    op.drop_index('ix_staff_business_id', table_name='staff')
    op.drop_index('ix_availability_rules_staff_day', table_name='availability_rules')
    op.drop_index('ix_bookings_business_start', table_name='bookings')
