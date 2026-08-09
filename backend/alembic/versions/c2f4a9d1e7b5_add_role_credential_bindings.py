"""add role_credential_bindings table

Revision ID: c2f4a9d1e7b5
Revises: b37862e3bdb8
Create Date: 2026-08-09 10:00:00.000000

角色级 SSH 账号授权：限定角色在指定服务器可用的 ServerCredential。
三外键均 ON DELETE CASCADE；UNIQUE(role_id, server_id, credential_id)。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c2f4a9d1e7b5'
down_revision: Union[str, Sequence[str], None] = 'b37862e3bdb8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('role_credential_bindings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.Column('server_id', sa.Integer(), nullable=False),
    sa.Column('credential_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['credential_id'], ['server_credentials.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['server_id'], ['servers.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('role_id', 'server_id', 'credential_id')
    )
    op.create_index(op.f('ix_role_credential_bindings_credential_id'), 'role_credential_bindings', ['credential_id'], unique=False)
    op.create_index(op.f('ix_role_credential_bindings_role_id'), 'role_credential_bindings', ['role_id'], unique=False)
    op.create_index(op.f('ix_role_credential_bindings_server_id'), 'role_credential_bindings', ['server_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_role_credential_bindings_credential_id'), table_name='role_credential_bindings')
    op.drop_index(op.f('ix_role_credential_bindings_server_id'), table_name='role_credential_bindings')
    op.drop_index(op.f('ix_role_credential_bindings_role_id'), table_name='role_credential_bindings')
    op.drop_table('role_credential_bindings')
