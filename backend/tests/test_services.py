"""
================================================================================
test_services.py — Testes Unitários das Regras de Negócio da SBM Fundição
================================================================================
Valida:
    - Cálculo de avanço percentual (0%, 12.5%, 25%, 50%, 100%).
    - Transições automáticas de `status_macro` e `data_conclusao`.
    - Cálculo de dias úteis pulando sábados, domingos e feriados.
    - Classificação do semáforo (Verde, Amarelo, Laranja, Vermelho).
================================================================================
"""

from datetime import date, datetime

from app.config import Settings
from app.models import EtapaOP, ORDEM_SETORES, StatusEtapa, StatusMacro
from app.services import (
    calcular_avanco_percentual,
    calcular_dias_uteis,
    classificar_semaforo,
    determinar_status_macro,
)


def _criar_etapas(statuses: list[StatusEtapa]) -> list[EtapaOP]:
    """Auxiliar para instanciar as 4 etapas em memória nos testes."""
    return [
        EtapaOP(setor=setor.value, status=status.value, atualizado_em=datetime.now())
        for setor, status in zip(ORDEM_SETORES, statuses)
    ]


def test_avanco_percentual_e_status_macro():
    # Tudo pendente -> 0% e a_iniciar
    etapas_inicio = _criar_etapas([StatusEtapa.PENDENTE] * 4)
    assert calcular_avanco_percentual(etapas_inicio) == 0.0
    status, data_fim = determinar_status_macro(etapas_inicio, data_referencia=date(2026, 12, 11))
    assert status == StatusMacro.A_INICIAR
    assert data_fim is None

    # 1 concluído (25%) + 1 em andamento (12.5%) -> 37.5% e em_producao
    etapas_meio = _criar_etapas(
        [
            StatusEtapa.CONCLUIDO,
            StatusEtapa.EM_ANDAMENTO,
            StatusEtapa.PENDENTE,
            StatusEtapa.PENDENTE,
        ]
    )
    assert calcular_avanco_percentual(etapas_meio) == 37.5
    status, data_fim = determinar_status_macro(etapas_meio, data_referencia=date(2026, 12, 11))
    assert status == StatusMacro.EM_PRODUCAO
    assert data_fim is None

    # Tudo concluído -> 100% e concluida com data_conclusao preenchida
    etapas_fim = _criar_etapas([StatusEtapa.CONCLUIDO] * 4)
    assert calcular_avanco_percentual(etapas_fim) == 100.0
    status, data_fim = determinar_status_macro(etapas_fim, data_referencia=date(2026, 12, 11))
    assert status == StatusMacro.CONCLUIDA
    assert data_fim == date(2026, 12, 11)

    # Reabertura preserva limpeza de data_conclusao
    etapas_reaberta = _criar_etapas(
        [
            StatusEtapa.CONCLUIDO,
            StatusEtapa.CONCLUIDO,
            StatusEtapa.CONCLUIDO,
            StatusEtapa.EM_ANDAMENTO,
        ]
    )
    status, data_fim = determinar_status_macro(
        etapas_reaberta,
        data_conclusao_atual=date(2026, 12, 10),
        data_referencia=date(2026, 12, 11),
    )
    assert status == StatusMacro.EM_PRODUCAO
    assert data_fim is None


def test_dias_uteis_pula_fim_de_semana_e_feriado():
    # Sexta-feira 2026-12-04 até Quarta-feira 2026-12-09:
    # Sáb (05) e Dom (06) não contam. Seg (07) conta. Ter (08 - Nossa Sra. Conceição Conde) é feriado. Qua (09) conta.
    # Total esperado = 2 dias úteis.
    feriados = {date(2026, 12, 8)}
    origem = date(2026, 12, 4)
    entrega = date(2026, 12, 9)

    assert calcular_dias_uteis(origem, entrega, feriados) == 2


def test_dias_uteis_hoje_e_atrasado():
    feriados = {date(2026, 12, 8)}
    # Mesmo dia -> 0
    assert calcular_dias_uteis(date(2026, 12, 11), date(2026, 12, 11), feriados) == 0

    # Entrega em 2026-12-07 (segunda), consulta em 2026-12-11 (sexta) com feriado dia 08:
    # Dias úteis após 07: 09 (qua), 10 (qui), 11 (sex) -> -3
    assert calcular_dias_uteis(date(2026, 12, 11), date(2026, 12, 7), feriados) == -3


def test_classificar_semaforo():
    verde = classificar_semaforo(4, limiar_atencao=3)
    assert verde.nivel == "em_dia"
    assert verde.cor == "verde"
    assert verde.texto == "4 dias úteis restantes"

    amarelo = classificar_semaforo(3, limiar_atencao=3)
    assert amarelo.nivel == "atencao"
    assert amarelo.cor == "amarelo"
    assert amarelo.texto == "3 dias úteis restantes"

    amarelo_um = classificar_semaforo(1, limiar_atencao=3)
    assert amarelo_um.texto == "1 dia útil restante"

    laranja = classificar_semaforo(0, limiar_atencao=3)
    assert laranja.nivel == "hoje"
    assert laranja.cor == "laranja"
    assert laranja.texto == "Entrega hoje"

    vermelho = classificar_semaforo(-2, limiar_atencao=3)
    assert vermelho.nivel == "atrasado"
    assert vermelho.cor == "vermelho"
    assert vermelho.texto == "2 dias úteis em atraso"


def test_normalizacao_url_postgres_nuvem():
    assert Settings.normalizar_driver_postgres("postgres://u:p@host:5432/db") == (
        "postgresql+psycopg://u:p@host:5432/db"
    )
    assert Settings.normalizar_driver_postgres("postgresql://u:p@host:5432/db") == (
        "postgresql+psycopg://u:p@host:5432/db"
    )
    assert (
        Settings.normalizar_driver_postgres("postgresql+psycopg://u:p@host:5432/db")
        == "postgresql+psycopg://u:p@host:5432/db"
    )
