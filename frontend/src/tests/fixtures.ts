/**
 * =============================================================================
 * tests/fixtures.ts — Construtor de OPs Fictícias para Testes de Frontend
 * =============================================================================
 * Centraliza a criação de Ordens de Produção de teste evitando código duplicado.
 * =============================================================================
 */

import type { OrdemProducao, StatusEtapa, StatusMacro } from "../types/op";

export function criarOPMock(parcial: Partial<OrdemProducao> = {}): OrdemProducao {
  const id = parcial.id ?? 1;
  const statusMacro: StatusMacro = parcial.status_macro ?? "em_producao";
  const statusPadrao: StatusEtapa =
    statusMacro === "concluida" ? "concluido" : "pendente";

  return {
    id,
    codigo_op: parcial.codigo_op ?? `OP-${String(id).padStart(4, "0")}`,
    cliente: parcial.cliente ?? `Cliente Teste ${id}`,
    data_pedido: parcial.data_pedido ?? "2026-12-01",
    data_entrega: parcial.data_entrega ?? "2026-12-15",
    data_conclusao:
      parcial.data_conclusao !== undefined
        ? parcial.data_conclusao
        : statusMacro === "concluida"
          ? "2026-12-11"
          : null,
    observacoes: parcial.observacoes ?? null,
    status_macro: statusMacro,
    criado_em: parcial.criado_em ?? "2026-12-01T10:00:00-03:00",
    avanco_percentual:
      parcial.avanco_percentual ??
      (statusMacro === "concluida" ? 100 : statusMacro === "a_iniciar" ? 0 : 25),
    dias_uteis_restantes: parcial.dias_uteis_restantes ?? 4,
    semaforo: parcial.semaforo ?? {
      nivel: "em_dia",
      cor: "verde",
      texto: "4 dias úteis restantes",
      dias_uteis: 4,
    },
    possui_anexo: parcial.possui_anexo ?? false,
    total_anexos: parcial.total_anexos ?? 0,
    possui_logo: parcial.possui_logo ?? false,
    logo_url: parcial.logo_url ?? null,
    itens: parcial.itens ?? [{ id: 1, produto: "SBM-600 - ESPUMA", quantidade: 10 }],
    etapas: parcial.etapas ?? [
      { id: id * 10 + 1, setor: "modelagem", status: statusPadrao, atualizado_em: "2026-12-11T08:00:00-03:00" },
      { id: id * 10 + 2, setor: "fusao", status: statusPadrao, atualizado_em: "2026-12-11T08:00:00-03:00" },
      { id: id * 10 + 3, setor: "acabamento", status: statusPadrao, atualizado_em: "2026-12-11T08:00:00-03:00" },
      { id: id * 10 + 4, setor: "pintura", status: statusPadrao, atualizado_em: "2026-12-11T08:00:00-03:00" },
    ],
    anexos: parcial.anexos ?? [],
  };
}
