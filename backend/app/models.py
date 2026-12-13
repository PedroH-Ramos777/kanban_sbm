"""
================================================================================
models.py — Modelos ORM (Tabelas PostgreSQL) da SBM Fundição
================================================================================
Responsabilidade:
    Definir a estrutura das 5 tabelas do banco de dados e os Enums fixos de
    negócio:
      1. `ordens_producao` — Dados principais da OP e status macro.
      2. `itens_op`        — Peças/produtos e quantidades pertencentes à OP.
      3. `etapas_op`       — Os 4 setores fixos (Modelagem, Fusão, Acabamento, Pintura).
      4. `anexos_op`       — Metadados dos desenhos técnicos em PDF.
      5. `feriados`        — Datas que não contam como dia útil no cálculo de prazo.

Onde alterar se precisar:
    - Para incluir um novo setor produtivo no futuro, adicione no enum `SetorProducao`
      e na constante `ORDEM_SETORES` (e ajuste o peso percentual em `services.py`).
================================================================================
"""

from datetime import date, datetime, timezone
from enum import Enum

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import settings
from app.database import Base


def agora_local() -> datetime:
    """Retorna data/hora atual no fuso horário configurado (America/Fortaleza)."""
    return datetime.now(settings.timezone)


# ------------------------------------------------------------------------------
# Enums de Negócio (valores salvos no banco de dados)
# ------------------------------------------------------------------------------


class StatusMacro(str, Enum):
    """Estado geral da Ordem de Produção no Kanban."""

    A_INICIAR = "a_iniciar"
    EM_PRODUCAO = "em_producao"
    CONCLUIDA = "concluida"


class SetorProducao(str, Enum):
    """Os 4 setores produtivos fixos pelos quais toda OP passa."""

    MODELAGEM = "modelagem"
    FUSAO = "fusao"
    ACABAMENTO = "acabamento"
    PINTURA = "pintura"


class StatusEtapa(str, Enum):
    """Situação individual de cada setor dentro de uma OP."""

    PENDENTE = "pendente"
    EM_ANDAMENTO = "em_andamento"
    CONCLUIDO = "concluido"


class PerfilUsuario(str, Enum):
    """Perfis de acesso (RBAC) para usuários autenticados na fábrica."""

    ADMIN = "admin"
    OPERADOR = "operador"


# Ordem fixa de exibição dos setores nos cards e na tabela de etapas
ORDEM_SETORES: tuple[SetorProducao, ...] = (
    SetorProducao.MODELAGEM,
    SetorProducao.FUSAO,
    SetorProducao.ACABAMENTO,
    SetorProducao.PINTURA,
)


# ------------------------------------------------------------------------------
# Tabelas do Banco de Dados
# ------------------------------------------------------------------------------


class OrdemProducao(Base):
    """Tabela principal das Ordens de Produção (OP)."""

    __tablename__ = "ordens_producao"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    codigo_op: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    cliente: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    data_pedido: Mapped[date] = mapped_column(Date, nullable=False)
    data_entrega: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    data_conclusao: Mapped[date | None] = mapped_column(Date, nullable=True)
    observacoes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_macro: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=StatusMacro.A_INICIAR.value,
        index=True,
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_local,
    )
    criado_por_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    atualizado_por_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    atualizado_em: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    logo_nomenclatura_path: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relacionamentos com exclusão em cascata: ao excluir a OP, apaga itens, etapas, anexos e histórico.
    itens: Mapped[list["ItemOP"]] = relationship(
        "ItemOP",
        back_populates="op",
        cascade="all, delete-orphan",
        order_by="ItemOP.id",
    )
    etapas: Mapped[list["EtapaOP"]] = relationship(
        "EtapaOP",
        back_populates="op",
        cascade="all, delete-orphan",
        order_by="EtapaOP.id",
    )
    anexos: Mapped[list["AnexoOP"]] = relationship(
        "AnexoOP",
        back_populates="op",
        cascade="all, delete-orphan",
        order_by="AnexoOP.criado_em.desc()",
    )
    historico: Mapped[list["HistoricoOP"]] = relationship(
        "HistoricoOP",
        back_populates="op",
        cascade="all, delete-orphan",
        order_by="HistoricoOP.criado_em.desc()",
    )


class ItemOP(Base):
    """Itens (peças/tampões e quantidades) vinculados a uma Ordem de Produção."""

    __tablename__ = "itens_op"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    op_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("ordens_producao.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    produto: Mapped[str] = mapped_column(String(200), nullable=False)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)

    op: Mapped["OrdemProducao"] = relationship("OrdemProducao", back_populates="itens")


class EtapaOP(Base):
    """Progresso de cada um dos 4 setores dentro de uma Ordem de Produção."""

    __tablename__ = "etapas_op"
    __table_args__ = (
        # Impede duplicidade de setor para a mesma OP
        UniqueConstraint("op_id", "setor", name="uq_etapa_op_setor"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    op_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("ordens_producao.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    setor: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=StatusEtapa.PENDENTE.value,
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_local,
        onupdate=agora_local,
    )

    op: Mapped["OrdemProducao"] = relationship("OrdemProducao", back_populates="etapas")


class AnexoOP(Base):
    """Registro dos desenhos técnicos em PDF anexados à OP."""

    __tablename__ = "anexos_op"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    op_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("ordens_producao.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    nome_original: Mapped[str] = mapped_column(String(255), nullable=False)
    # Nome/caminho relativo dentro de STORAGE_PDF_DIR (ex.: "uuid_desenho.pdf")
    caminho_arquivo: Mapped[str] = mapped_column(String(500), nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_local,
    )

    op: Mapped["OrdemProducao"] = relationship("OrdemProducao", back_populates="anexos")


class Feriado(Base):
    """
    Calendário de feriados desconsiderados no cálculo de dias úteis.
    Inclui feriados nacionais, da Paraíba e municipais de Conde-PB.
    """

    __tablename__ = "feriados"

    data: Mapped[date] = mapped_column(Date, primary_key=True)
    descricao: Mapped[str] = mapped_column(String(160), nullable=False)


class Usuario(Base):
    """Usuários autenticados para operar o Kanban (`/operacao`)."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    perfil: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PerfilUsuario.OPERADOR.value,
    )
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_local,
    )


class HistoricoOP(Base):
    """Trilha de auditoria registrando todas as ações realizadas em cada OP."""

    __tablename__ = "historico_op"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    op_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("ordens_producao.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    usuario_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    acao: Mapped[str] = mapped_column(String(60), nullable=False)
    detalhes: Mapped[str] = mapped_column(Text, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    op: Mapped["OrdemProducao"] = relationship("OrdemProducao", back_populates="historico")
    usuario: Mapped["Usuario | None"] = relationship("Usuario")
