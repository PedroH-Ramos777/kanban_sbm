"""
================================================================================
simular_producao.py — Simulador Visual de Massa de Produção (SBM Fundição)
================================================================================
Responsabilidade:
    Popular rapidamente o sistema rodando (http://localhost) com 15 Ordens de
    Produção fictícias em diferentes status, prazos e quantidades de peças para
    inspeção visual na TV (/tv) e na Operação (/operacao), permitindo limpar
    tudo com um único comando sem afetar OPs reais.

Segurança:
    Todas as OPs geradas usam o prefixo `SIM-`. O comando `limpar` remove
    exclusivamente registros iniciados por `SIM-`.

Como usar (na raiz do projeto):
    backend\\.venv\\Scripts\\python.exe scripts\\simular_producao.py popular
    backend\\.venv\\Scripts\\python.exe scripts\\simular_producao.py limpar
================================================================================
"""

import argparse
from datetime import date, timedelta
import httpx

PREFIXO_SIMULACAO = "SIM-"


def _data_iso(dias_deslocamento: int) -> str:
    return (date.today() + timedelta(days=dias_deslocamento)).isoformat()


def _cenario_simulado() -> list[dict]:
    """Define 15 OPs cobrindo FAZER, FAZENDO (com carrossel) e FEITO."""
    return [
        # --- FAZER (4 OPs) ---
        {
            "codigo_op": "SIM-001",
            "cliente": "Neoenergia Cosern",
            "dias_entrega": -2,
            "observacoes": "Urgente — aguardando liberação de molde.",
            "itens": [{"produto": "TAMPÃO T-60", "quantidade": 12}],
            "etapas": {},
        },
        {
            "codigo_op": "SIM-002",
            "cliente": "Prefeitura de Conde",
            "dias_entrega": 0,
            "observacoes": "Entrega programada para hoje.",
            "itens": [
                {"produto": "GRELHA PLUVIAL 50x50", "quantidade": 20},
                {"produto": "QUADRO FERRO FUNDIDO", "quantidade": 20},
            ],
            "etapas": {},
        },
        {
            "codigo_op": "SIM-003",
            "cliente": "Cagepa Paraíba",
            "dias_entrega": 2,
            "observacoes": None,
            "itens": [{"produto": "SBM-600 - ESPUMA", "quantidade": 15}],
            "etapas": {},
        },
        {
            "codigo_op": "SIM-004",
            "cliente": "Construtora Atlântico",
            "dias_entrega": 8,
            "observacoes": None,
            "itens": [{"produto": "TAMPA D-400 REFORÇADA", "quantidade": 30}],
            "etapas": {},
        },
        # --- FAZENDO (7 OPs -> testa paginação/carrossel na TV) ---
        {
            "codigo_op": "SIM-005",
            "cliente": "Energisa Paraíba",
            "dias_entrega": -3,
            "observacoes": "Prioridade máxima no forno.",
            "itens": [{"produto": "ARCO T-80", "quantidade": 10}],
            "etapas": {"modelagem": "concluido", "fusao": "em_andamento"},
        },
        {
            "codigo_op": "SIM-006",
            "cliente": "Compesa Obras",
            "dias_entrega": 0,
            "observacoes": "Conferir espessura após jateamento.",
            "itens": [{"produto": "SBM-800 - PLUVIAL", "quantidade": 18}],
            "etapas": {
                "modelagem": "concluido",
                "fusao": "concluido",
                "acabamento": "em_andamento",
            },
        },
        {
            "codigo_op": "SIM-007",
            "cliente": "Neoenergia Pernambuco",
            "dias_entrega": 2,
            "observacoes": "Lote completo com 5 modelos distintos.",
            "itens": [
                {"produto": "SBM-600 - ESPUMA", "quantidade": 20},
                {"produto": "SBM-600 - PLUVIAL", "quantidade": 15},
                {"produto": "ANEL NIVELADOR 600", "quantidade": 20},
                {"produto": "TAMPA CEGA 600", "quantidade": 10},
                {"produto": "TRAVA INOX PADRAO", "quantidade": 40},
            ],
            "etapas": {"modelagem": "em_andamento"},
            "com_pdf": True,
        },
        {
            "codigo_op": "SIM-008",
            "cliente": "Saneamento Litoral Sul",
            "dias_entrega": 3,
            "observacoes": None,
            "itens": [{"produto": "GRELHA ARTICULADA", "quantidade": 25}],
            "etapas": {
                "modelagem": "concluido",
                "fusao": "concluido",
                "acabamento": "concluido",
                "pintura": "em_andamento",
            },
        },
        {
            "codigo_op": "SIM-009",
            "cliente": "Porto de Cabedelo",
            "dias_entrega": 6,
            "observacoes": "Pintura epóxi preta.",
            "itens": [{"produto": "CABEÇO DE AMARRAÇÃO", "quantidade": 4}],
            "etapas": {"modelagem": "concluido", "fusao": "em_andamento"},
        },
        {
            "codigo_op": "SIM-010",
            "cliente": "Indústria Nordeste",
            "dias_entrega": 9,
            "observacoes": None,
            "itens": [{"produto": "CAIXA DE PASSAGEM T-40", "quantidade": 16}],
            "etapas": {"modelagem": "concluido"},
        },
        {
            "codigo_op": "SIM-011",
            "cliente": "Rodovias PB",
            "dias_entrega": 12,
            "observacoes": None,
            "itens": [{"produto": "TAMPA DRENAGEM", "quantidade": 50}],
            "etapas": {"modelagem": "concluido", "fusao": "concluido"},
        },
        # --- FEITO (4 OPs) ---
        {
            "codigo_op": "SIM-012",
            "cliente": "Prefeitura João Pessoa",
            "dias_entrega": 4,
            "observacoes": "Pronto para expedição.",
            "itens": [{"produto": "TAMPÃO ARTICULADO 600", "quantidade": 22}],
            "etapas": {
                "modelagem": "concluido",
                "fusao": "concluido",
                "acabamento": "concluido",
                "pintura": "concluido",
            },
        },
        {
            "codigo_op": "SIM-013",
            "cliente": "Construtora Horizonte",
            "dias_entrega": 5,
            "observacoes": None,
            "itens": [{"produto": "GRELHA G-30", "quantidade": 40}],
            "etapas": {
                "modelagem": "concluido",
                "fusao": "concluido",
                "acabamento": "concluido",
                "pintura": "concluido",
            },
        },
        {
            "codigo_op": "SIM-014",
            "cliente": "Águas do Conde",
            "dias_entrega": -1,
            "observacoes": "Concluída após ajuste de lote.",
            "itens": [{"produto": "SBM-600 - ESGOTO", "quantidade": 14}],
            "etapas": {
                "modelagem": "concluido",
                "fusao": "concluido",
                "acabamento": "concluido",
                "pintura": "concluido",
            },
        },
        {
            "codigo_op": "SIM-015",
            "cliente": "Metalúrgica Norte",
            "dias_entrega": 7,
            "observacoes": None,
            "itens": [{"produto": "FLANGE FERRO NODULAR", "quantidade": 8}],
            "etapas": {
                "modelagem": "concluido",
                "fusao": "concluido",
                "acabamento": "concluido",
                "pintura": "concluido",
            },
        },
    ]


def limpar(client: httpx.Client) -> int:
    """Remove apenas as OPs criadas pela simulação (`SIM-*`)."""
    resp = client.get("/api/ops")
    resp.raise_for_status()
    removidas = 0
    for op in resp.json():
        if str(op["codigo_op"]).startswith(PREFIXO_SIMULACAO):
            r_del = client.delete(f"/api/ops/{op['id']}")
            r_del.raise_for_status()
            removidas += 1
    return removidas


def popular(client: httpx.Client) -> int:
    """Limpa simulações anteriores e cria as 15 OPs de exemplo."""
    limpar(client)
    criadas = 0
    pdf_exemplo = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"

    for item in _cenario_simulado():
        r_post = client.post(
            "/api/ops",
            json={
                "codigo_op": item["codigo_op"],
                "cliente": item["cliente"],
                "data_pedido": _data_iso(-7),
                "data_entrega": _data_iso(item["dias_entrega"]),
                "observacoes": item["observacoes"],
                "itens": item["itens"],
            },
        )
        r_post.raise_for_status()
        op_id = r_post.json()["id"]

        for setor, status in item["etapas"].items():
            r_patch = client.patch(
                f"/api/ops/{op_id}/etapas/{setor}",
                json={"status": status},
            )
            r_patch.raise_for_status()

        if item.get("com_pdf"):
            r_pdf = client.post(
                f"/api/ops/{op_id}/anexos",
                files={"arquivo": ("desenho_simulado.pdf", pdf_exemplo, "application/pdf")},
            )
            r_pdf.raise_for_status()

        criadas += 1
    return criadas


def main():
    parser = argparse.ArgumentParser(
        description="Popula ou limpa OPs simuladas (prefixo SIM-) para testes visuais."
    )
    parser.add_argument("acao", choices=["popular", "limpar"])
    parser.add_argument("--url", default="http://localhost", help="URL base do sistema")
    args = parser.parse_args()

    with httpx.Client(base_url=args.url, timeout=15.0) as client:
        if args.acao == "popular":
            total = popular(client)
            print(f"{total} OPs simuladas (SIM-001..SIM-015) criadas em {args.url}.")
        else:
            total = limpar(client)
            print(f"{total} OPs simuladas removidas de {args.url}.")


if __name__ == "__main__":
    main()
