"""
================================================================================
seed.py — Carga Inicial Idempotente de Feriados (Nacional, Paraíba e Conde-PB)
================================================================================
Responsabilidade:
    Popular a tabela `feriados` sem duplicar registros já existentes, garantindo
    que o cálculo de dias úteis funcione logo após subir o sistema.

Onde alterar feriados:
    - Edite `FERIADOS_FIXOS_POR_MES_DIA` abaixo para adicionar ou remover datas
      municipais de Conde-PB, estaduais da Paraíba ou pontos facultativos da SBM.
    - Também será possível cadastrar/excluir feriados pela API (`/api/feriados`)
      e pela tela `/operacao`.

Uso via terminal:
    python -m app.seed
================================================================================
"""

from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Feriado, PerfilUsuario, Usuario

# ------------------------------------------------------------------------------
# Feriados fixos (mês, dia): descrição
# Edite esta lista livremente caso a fábrica adote ou remova alguma data.
# ------------------------------------------------------------------------------
FERIADOS_FIXOS_POR_MES_DIA: dict[tuple[int, int], str] = {
    # Nacionais
    (1, 1): "Confraternização Universal (Nacional)",
    (4, 21): "Tiradentes (Nacional)",
    (5, 1): "Dia do Trabalhador (Nacional)",
    (9, 7): "Independência do Brasil (Nacional)",
    (10, 12): "Nossa Senhora Aparecida (Nacional)",
    (11, 2): "Finados (Nacional)",
    (11, 15): "Proclamação da República (Nacional)",
    (11, 20): "Dia Nacional de Zumbi e da Consciência Negra (Nacional)",
    (12, 25): "Natal (Nacional)",
    # Estadual — Paraíba
    (8, 5): "Fundação do Estado da Paraíba (Estadual - PB)",
    # Municipais — Conde-PB (ajuste ou complemente conforme calendário da prefeitura)
    (11, 18): "Emancipação Política de Conde (Municipal - Conde/PB)",
    (12, 8): "Dia de Nossa Senhora da Conceição (Municipal - Conde/PB)",
}


def calcular_pascoa(ano: int) -> date:
    """
    Calcula o domingo de Páscoa usando o algoritmo gregoriano anônimo (Meeus/Jones/Butcher).
    A partir da Páscoa derivam-se Carnaval, Sexta-Feira Santa e Corpus Christi.
    """
    a = ano % 19
    b = ano // 100
    c = ano % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(ano, mes, dia)


def gerar_feriados_do_ano(ano: int) -> list[tuple[date, str]]:
    """Gera a lista completa de feriados fixos e móveis para um determinado ano."""
    feriados: list[tuple[date, str]] = []

    for (mes, dia), descricao in FERIADOS_FIXOS_POR_MES_DIA.items():
        feriados.append((date(ano, mes, dia), descricao))

    pascoa = calcular_pascoa(ano)
    # Feriados/datas móveis tradicionais do calendário brasileiro
    feriados.extend(
        [
            (pascoa - timedelta(days=48), "Segunda-feira de Carnaval (Ponto Facultativo)"),
            (pascoa - timedelta(days=47), "Terça-feira de Carnaval (Ponto Facultativo)"),
            (pascoa - timedelta(days=2), "Sexta-Feira Santa (Nacional)"),
            (pascoa + timedelta(days=60), "Corpus Christi"),
        ]
    )

    return feriados


def seed_feriados(db: Session, anos: list[int] | None = None) -> int:
    """
    Insere os feriados que ainda não existem no banco de dados.
    Retorna a quantidade de novos registros inseridos.
    """
    if anos is None:
        ano_atual = date.today().year
        # Popula o ano anterior, atual e os próximos 3 anos para evitar virada de ano sem feriados
        anos = list(range(ano_atual - 1, ano_atual + 4))

    inseridos = 0
    datas_existentes = {row[0] for row in db.query(Feriado.data).all()}

    for ano in anos:
        for data_feriado, descricao in gerar_feriados_do_ano(ano):
            if data_feriado not in datas_existentes:
                db.add(Feriado(data=data_feriado, descricao=descricao))
                datas_existentes.add(data_feriado)
                inseridos += 1

    if inseridos > 0:
        db.commit()

    return inseridos


def seed_admin(db: Session) -> bool:
    """
    Cria o usuário administrador inicial a partir de `ADMIN_USER` e `ADMIN_PASSWORD`
    caso ainda não exista no banco. Retorna True se criou um novo usuário.
    """
    from app.auth import gerar_hash_senha

    email_admin = settings.ADMIN_USER.strip().lower()
    existente = db.query(Usuario.id).filter(Usuario.email == email_admin).first()
    if existente:
        return False

    admin = Usuario(
        nome="Administrador SBM",
        email=email_admin,
        senha_hash=gerar_hash_senha(settings.ADMIN_PASSWORD),
        perfil=PerfilUsuario.ADMIN.value,
        ativo=True,
    )
    db.add(admin)
    db.commit()
    return True


if __name__ == "__main__":
    # Garante execução manual direta: `python -m app.seed` dentro da pasta backend/
    sessao = SessionLocal()
    try:
        total = seed_feriados(sessao)
        criou_admin = seed_admin(sessao)
        print(
            f"Seed concluído ({settings.TZ}): {total} novo(s) feriado(s), "
            f"admin inicial {'criado' if criou_admin else 'já existente'}."
        )
    finally:
        sessao.close()
