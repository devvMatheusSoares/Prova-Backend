"""Cria a tabela inicial de produtos.

Revision ID: 0001
Revises:
Create Date: 2026-06-18
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# Identificadores de revisão usados pelo Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria a tabela ``produtos`` e seus índices."""
    op.create_table(
        "produtos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nome", sa.String(length=100), nullable=False),
        sa.Column("preco", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column(
            "estoque",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "ativo",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_produtos_id", "produtos", ["id"], unique=False)
    # Índice único em nome: previne duplicidade e acelera buscas.
    op.create_index("ix_produtos_nome", "produtos", ["nome"], unique=True)


def downgrade() -> None:
    """Reverte a criação da tabela ``produtos``."""
    op.drop_index("ix_produtos_nome", table_name="produtos")
    op.drop_index("ix_produtos_id", table_name="produtos")
    op.drop_table("produtos")
