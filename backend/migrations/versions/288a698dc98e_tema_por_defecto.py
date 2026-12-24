"""tema por defecto

Revision ID: 288a698dc98e
Revises: 5e2904d94c4f
Create Date: 2026-12-24 15:19:58.144431

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '288a698dc98e'
down_revision: Union[str, Sequence[str], None] = '5e2904d94c4f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Guardar un objetivo puede crear el perfil sin tema
    op.alter_column("profiles", "theme", server_default="cream")


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column("profiles", "theme", server_default=None)
