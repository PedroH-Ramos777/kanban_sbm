"""
================================================================================
schemas.py — Contratos de Entrada e Saída da API (Pydantic v2)
================================================================================
Responsabilidade:
    Definir e validar os dados trocados entre o frontend (React) e o backend
    (FastAPI), garantindo tipagem forte e mensagens de erro claras.

Observação de manutenção:
    Sempre que alterar algum campo aqui, espelhe a mesma alteração no arquivo
    `frontend/src/types/op.ts` para manter backend e frontend sincronizados.
================================================================================
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import PerfilUsuario, SetorProducao, StatusEtapa, StatusMacro


# ------------------------------------------------------------------------------
# Schemas de Itens da OP
# ------------------------------------------------------------------------------


class ItemOPBase(BaseModel):
    produto: str = Field(..., min_length=1, max_length=200, examples=["SBM-600 - ESPUMA"])
    quantidade: int = Field(..., ge=1, examples=[10])

    @field_validator("produto")
    @classmethod
    def limpar_produto(cls, valor: str) -> str:
        texto = valor.strip()
        if not texto:
            raise ValueError("O nome do produto não pode ficar em branco.")
        return texto


class ItemOPCreate(ItemOPBase):
    pass


class ItemOPResponse(ItemOPBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------------------
# Schemas de Etapas (Setores) da OP
# ------------------------------------------------------------------------------


class EtapaOPResponse(BaseModel):
    id: int
    setor: SetorProducao
    status: StatusEtapa
    atualizado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class EtapaOPUpdate(BaseModel):
    status: StatusEtapa


# ------------------------------------------------------------------------------
# Schemas de Anexos (PDF)
# ------------------------------------------------------------------------------


class AnexoOPResponse(BaseModel):
    id: int
    op_id: int
    nome_original: str
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------------------
# Semáforo de Urgência Calculado (não é salvo no banco; calculado em tempo real)
# ------------------------------------------------------------------------------

NivelSemaforo = Literal["em_dia", "atencao", "hoje", "atrasado"]
CorSemaforo = Literal["verde", "amarelo", "laranja", "vermelho"]


class SemaforoResponse(BaseModel):
    nivel: NivelSemaforo
    cor: CorSemaforo
    texto: str
    dias_uteis: int


# ------------------------------------------------------------------------------
# Schemas de Ordem de Produção (OP)
# ------------------------------------------------------------------------------


class OPBase(BaseModel):
    codigo_op: str | None = Field(
        default=None,
        max_length=40,
        description="Código único da OP (ex.: OP-0001). Se omitido na criação, será gerado automaticamente.",
    )
    cliente: str = Field(..., min_length=1, max_length=180, examples=["Prefeitura de Conde"])
    data_pedido: date
    data_entrega: date
    observacoes: str | None = Field(default=None, max_length=2000)

    @field_validator("cliente")
    @classmethod
    def limpar_cliente(cls, valor: str) -> str:
        texto = valor.strip()
        if not texto:
            raise ValueError("O nome do cliente não pode ficar em branco.")
        return texto

    @field_validator("codigo_op")
    @classmethod
    def limpar_codigo_op(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        texto = valor.strip().upper()
        return texto or None


class OPCreate(OPBase):
    itens: list[ItemOPCreate] = Field(..., min_length=1)


class OPUpdate(BaseModel):
    codigo_op: str = Field(..., min_length=1, max_length=40)
    cliente: str = Field(..., min_length=1, max_length=180)
    data_pedido: date
    data_entrega: date
    observacoes: str | None = Field(default=None, max_length=2000)
    itens: list[ItemOPCreate] = Field(..., min_length=1)

    @field_validator("codigo_op", "cliente")
    @classmethod
    def limpar_campos_obrigatorios(cls, valor: str) -> str:
        texto = valor.strip()
        if not texto:
            raise ValueError("Campo obrigatório não pode ficar em branco.")
        return texto


class OPResponse(BaseModel):
    id: int
    codigo_op: str
    cliente: str
    data_pedido: date
    data_entrega: date
    data_conclusao: date | None
    observacoes: str | None
    status_macro: StatusMacro
    criado_em: datetime

    # Campos calculados em `services.py`
    avanco_percentual: float
    dias_uteis_restantes: int
    semaforo: SemaforoResponse
    possui_anexo: bool
    total_anexos: int
    possui_logo: bool = False
    logo_url: str | None = None
    atualizado_em: datetime | None = None

    itens: list[ItemOPResponse]
    etapas: list[EtapaOPResponse]
    anexos: list[AnexoOPResponse]

    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------------------
# Schemas do Painel TV
# ------------------------------------------------------------------------------


class ResumoPainelTV(BaseModel):
    total_ativas: int
    atrasadas: int
    entrega_hoje: int
    em_atencao: int
    em_dia: int


class PainelTVResponse(BaseModel):
    atualizado_em: datetime
    resumo: ResumoPainelTV
    ordens: list[OPResponse]


# ------------------------------------------------------------------------------
# Schemas de Feriados
# ------------------------------------------------------------------------------


class FeriadoBase(BaseModel):
    data: date
    descricao: str = Field(..., min_length=2, max_length=160)

    @field_validator("descricao")
    @classmethod
    def limpar_descricao(cls, valor: str) -> str:
        texto = valor.strip()
        if len(texto) < 2:
            raise ValueError("Informe uma descrição válida para o feriado.")
        return texto


class FeriadoCreate(FeriadoBase):
    pass


class FeriadoResponse(FeriadoBase):
    model_config = ConfigDict(from_attributes=True)


class PainelSnapshotResponse(BaseModel):
    """
    Snapshot completo consumido pela rota `/tv` (Etapa 5 — Keep-Alive 30s + Cache Offline):
    entrega todas as OPs (FAZER, FAZENDO e FEITO), a lista completa de feriados e o
    limiar de atenção para que a TV possa recalcular dias úteis localmente caso fique offline.
    """

    atualizado_em: datetime
    dias_uteis_atencao: int
    feriados: list[FeriadoResponse]
    ordens: list[OPResponse]


# ------------------------------------------------------------------------------
# Schemas de Autenticação e Usuários (Etapa 1)
# ------------------------------------------------------------------------------


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=180)
    senha: str = Field(..., min_length=1, max_length=128)


class UsuarioCreate(BaseModel):
    nome: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=180)
    senha: str = Field(..., min_length=6, max_length=128)
    perfil: PerfilUsuario = PerfilUsuario.OPERADOR


class UsuarioResponse(BaseModel):
    id: int
    nome: str
    email: str
    perfil: PerfilUsuario
    ativo: bool

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioResponse


class UsuarioStatusUpdate(BaseModel):
    ativo: bool


class UsuarioSenhaUpdate(BaseModel):
    nova_senha: str = Field(..., min_length=6, max_length=128)


# ------------------------------------------------------------------------------
# Schema de Trilha de Auditoria (Etapa 2)
# ------------------------------------------------------------------------------


class HistoricoOPResponse(BaseModel):
    id: int
    op_id: int
    usuario_id: int | None
    usuario_nome: str
    acao: str
    detalhes: str
    criado_em: datetime
