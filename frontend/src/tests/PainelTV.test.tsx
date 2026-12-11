/**
 * =============================================================================
 * tests/PainelTV.test.tsx — Testes de KPIs, 3 Colunas e Carrossel em /tv
 * =============================================================================
 * Valida com 12 OPs simultâneas:
 *   - Cálculo dos 5 KPIs (OP concluída com data passada NÃO conta como atrasada).
 *   - Distribuição nas colunas FAZER, FAZENDO e FEITO.
 *   - Paginação automática (carrossel) na coluna com mais de 4 cards após 12s.
 * =============================================================================
 */

import { act, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PainelTV } from "../pages/PainelTV";
import * as api from "../services/api";
import { criarOPMock } from "./fixtures";

describe("PainelTV", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("calcula 5 KPIs corretamente, separa 3 colunas e avança carrossel após 12s", async () => {
    vi.useFakeTimers();

    // 12 OPs: 3 FAZER (1 atrasada), 6 FAZENDO (1 atrasada), 3 FEITO (1 com prazo passado)
    const massaOPs = [
      criarOPMock({
        id: 1,
        codigo_op: "OP-F01",
        status_macro: "a_iniciar",
        data_entrega: "2026-12-09",
        semaforo: { nivel: "atrasado", cor: "vermelho", texto: "2 dias úteis em atraso", dias_uteis: -2 },
      }),
      criarOPMock({ id: 2, codigo_op: "OP-F02", status_macro: "a_iniciar", data_entrega: "2026-12-15" }),
      criarOPMock({ id: 3, codigo_op: "OP-F03", status_macro: "a_iniciar", data_entrega: "2026-12-16" }),

      criarOPMock({
        id: 4,
        codigo_op: "OP-P01",
        status_macro: "em_producao",
        data_entrega: "2026-12-08",
        semaforo: { nivel: "atrasado", cor: "vermelho", texto: "3 dias úteis em atraso", dias_uteis: -3 },
      }),
      criarOPMock({ id: 5, codigo_op: "OP-P02", status_macro: "em_producao", data_entrega: "2026-12-12" }),
      criarOPMock({ id: 6, codigo_op: "OP-P03", status_macro: "em_producao", data_entrega: "2026-12-13" }),
      criarOPMock({ id: 7, codigo_op: "OP-P04", status_macro: "em_producao", data_entrega: "2026-12-14" }),
      criarOPMock({ id: 8, codigo_op: "OP-P05", status_macro: "em_producao", data_entrega: "2026-12-17" }),
      criarOPMock({ id: 9, codigo_op: "OP-P06", status_macro: "em_producao", data_entrega: "2026-12-18" }),

      criarOPMock({
        id: 10,
        codigo_op: "OP-C01",
        status_macro: "concluida",
        data_entrega: "2026-12-05",
        data_conclusao: "2026-12-10",
        // Mesmo se backend retornar semaforo atrasado pela data antiga, KPI Atrasadas deve ignorar concluídas
        semaforo: { nivel: "atrasado", cor: "vermelho", texto: "4 dias úteis em atraso", dias_uteis: -4 },
      }),
      criarOPMock({ id: 11, codigo_op: "OP-C02", status_macro: "concluida", data_conclusao: "2026-12-11" }),
      criarOPMock({ id: 12, codigo_op: "OP-C03", status_macro: "concluida", data_conclusao: "2026-12-09" }),
    ];

    vi.spyOn(api, "listarOPs").mockResolvedValue(massaOPs);
    vi.spyOn(api, "conectarStreamPainel").mockImplementation(({ onStatusConexao }) => {
      onStatusConexao?.("conectado");
      return () => {};
    });

    render(<PainelTV />);

    // Resolve a Promise assíncrona inicial dentro do act
    await act(async () => {
      await Promise.resolve();
    });

    // Valida selo AO VIVO e KPIs
    expect(screen.getByText("AO VIVO")).toBeInTheDocument();
    const kpiSection = screen.getByText("Total de OPs").closest("section")!;
    expect(within(kpiSection).getByText("12")).toBeInTheDocument();
    expect(within(kpiSection).getByText("6")).toBeInTheDocument();
    expect(within(kpiSection).getByText("2")).toBeInTheDocument(); // apenas 2 ativas atrasadas

    // Na coluna FAZENDO (6 OPs, limite 4 por página): página 1 mostra OP-P01..P04 e "Pág. 1/2"
    expect(screen.getByText("Pág. 1/2")).toBeInTheDocument();
    expect(screen.getByText("OP-P01")).toBeInTheDocument();
    expect(screen.queryByText("OP-P05")).not.toBeInTheDocument();

    // Avança 12 segundos no relógio falso para o carrossel trocar para página 2
    await act(async () => {
      vi.advanceTimersByTime(12_000);
    });

    expect(screen.getByText("Pág. 2/2")).toBeInTheDocument();
    expect(screen.getByText("OP-P05")).toBeInTheDocument();
    expect(screen.getByText("OP-P06")).toBeInTheDocument();
    expect(screen.queryByText("OP-P01")).not.toBeInTheDocument();
  });
});
