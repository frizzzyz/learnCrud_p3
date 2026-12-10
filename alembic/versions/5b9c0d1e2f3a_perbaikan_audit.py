"""perbaikan audit: sesi ikut password, kode barang unik hanya yang aktif

Revision ID: 5b9c0d1e2f3a
Revises: 24eac2cce7db
Create Date: 2026-12-10 12:00:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = '5b9c0d1e2f3a'
down_revision: str | None = '24eac2cce7db'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('users', sa.Column('password_changed_at', sa.DateTime(), nullable=True))
    op.drop_constraint('items_code_key', 'items', type_='unique')
    op.create_index(
        'uq_items_code_active', 'items', ['code'], unique=True,
        postgresql_where=sa.text('deleted_at IS NULL'),
    )


def downgrade() -> None:
    op.drop_index('uq_items_code_active', table_name='items')
    op.create_unique_constraint('items_code_key', 'items', ['code'])
    op.drop_column('users', 'password_changed_at')
