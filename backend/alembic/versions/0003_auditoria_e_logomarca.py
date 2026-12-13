"""Adiciona auditoria (historico_op) e logomarca do cliente em ordens_producao

Revision ID: 0003_auditoria_e_logomarca
Revises: 0002_usuarios
Create Date: 2026-12-13 12:40:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_auditoria_e_logomarca"
down_revision: Union[str, None] = "0002_usuarios"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Adiciona colunas de autoria/logomarca em ordens_producao e cria historico_op."""
    op.add_column("ordens_producao", sa.Column("criado_por_id", sa.Integer(), nullable=True))
    op.add_column("ordens_producao", sa.Column("atualizado_por_id", sa.Integer(), nullable=True))
    op.add_column("ordens_producao", sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ordens_producao", sa.Column("logo_nomenclatura_path", sa.Text(), nullable=True))

    op.create_foreign_key(
        "fk_op_criado_por",
        "ordens_producao",
        "usuarios",
        ["criado_por_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_op_atualizado_por",
        "ordens_producao",
        "usuarios",
        ["atualizado_por_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "historico_op",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("op_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=True),
        sa.Column("acao", sa.String(length=60), nullable=False),
        sa.Column("detalhes", sa.Text(), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["op_id"], ["ordens_producao.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_historico_op_id", "historico_op", ["id"], unique=False)
    op.create_index("ix_historico_op_op_id", "historico_op", ["op_id"], unique=False)
    op.create_index("ix_historico_op_usuario_id", "historico_op", ["usuario_id"], unique=False)


def downgrade() -> None:
    """Reverte auditoria e logomarca."""
    op.drop_index("ix_historico_op_usuario_id", table_name="historico_op")
    op.drop_index("ix_historico_op_op_id", table_name="historico_op")
    op.drop_index("ix_historico_op_id", table_name="historico_op")
    op.drop_table("historico_op")

    op.drop_constraint("fk_op_atualizado_por", "ordens_producao", type_="foreignkey")
    op.drop_constraint("fk_op_criado_por", "ordens_producao", type_="foreignkey")
    op.drop_column("ordens_producao", "logo_nomenclatura_path")
    op.drop_column("ordens_producao", "atualizado_em")
    op.drop_column("ordens_producao", "atualizado_por_id")
    op.drop_column("ordens_producao", "criado_por_id")
