/**
 * =============================================================================
 * tests/PainelTV.test.tsx — Testes de KPIs, Carrossel e Resiliência Offline (/tv)
 * =============================================================================
 * Valida:
 *   1. Cálculo dos 5 KPIs, 3 colunas (FAZER, FAZENDO, FEITO) e carrossel 12s.
 *   2. Cold Start: exibe imediatamente OPs e logomarcas (Data URL) do cache
 *      local com aviso discreto `"Sincronizando servidor..."` até o backend responder.
 *   3. Estratégia Híbrida e Modo Offline Anti-F5: polling keep-alive a cada 30s,
 *      mudança para `"OFFLINE (última att: HH:MM)"` na queda de rede mantendo
 *      cards e logomarcas visíveis, reconexão automática a cada 10s e retorno
 *      a `"AO VIVO"` sem recarregar a página.
 *   4. Cálculo local no navegador de dias úteis (pulando fins de semana e
 *      feriados de Conde-PB) e alerta de 3 dias úteis ("Em Atenção").
 * =============================================================================
 */

import { act, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PainelTV } from "../pages/PainelTV";
import * as api from "../services/api";
import type { PainelSnapshotResponse } from "../types/op";
import {
  calcularDiasUteisLocal,
  classificarSemaforoLocal,
  salvarMapaLogosCache,
  salvarSnapshotTV,
} from "../utils/tvOffline";
import { criarOPMock } from "./fixtures";

const LOGO_DATA_URL_TESTE =
  "data:image/webp;base64,UklGRh4AAABXRUJQVlA4TBEAAAAvAAAAAAfQ//73v/+BiOh/AAA=";

describe("PainelTV", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    window.localStorage.clear();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("calcula 5 KPIs corretamente, separa 3 colunas e avança carrossel após 12s", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-11T12:00:00-03:00"));

    // 12 OPs: 3 FAZER (1 atrasada), 6 FAZENDO (1 atrasada), 3 FEITO (1 com prazo passado)
    const massaOPs = [
      criarOPMock({
        id: 1,
        codigo_op: "OP-F01",
        status_macro: "a_iniciar",
        data_entrega: "2026-12-09",
      }),
      criarOPMock({ id: 2, codigo_op: "OP-F02", status_macro: "a_iniciar", data_entrega: "2026-12-15" }),
      criarOPMock({ id: 3, codigo_op: "OP-F03", status_macro: "a_iniciar", data_entrega: "2026-12-16" }),

      criarOPMock({
        id: 4,
        codigo_op: "OP-P01",
        status_macro: "em_producao",
        data_entrega: "2026-12-08",
      }),
      criarOPMock({ id: 5, codigo_op: "OP-P02", status_macro: "em_producao", data_entrega: "2026-12-12" }),
      criarOPMock({ id: 6, codigo_op: "OP-P03", status_macro: "em_producao", data_entrega: "2026-12-14" }),
      criarOPMock({ id: 7, codigo_op: "OP-P04", status_macro: "em_producao", data_entrega: "2026-12-15" }),
      criarOPMock({ id: 8, codigo_op: "OP-P05", status_macro: "em_producao", data_entrega: "2026-12-17" }),
      criarOPMock({ id: 9, codigo_op: "OP-P06", status_macro: "em_producao", data_entrega: "2026-12-18" }),

      criarOPMock({
        id: 10,
        codigo_op: "OP-C01",
        status_macro: "concluida",
        data_entrega: "2026-12-05",
        data_conclusao: "2026-12-10",
      }),
      criarOPMock({ id: 11, codigo_op: "OP-C02", status_macro: "concluida", data_conclusao: "2026-12-11" }),
      criarOPMock({ id: 12, codigo_op: "OP-C03", status_macro: "concluida", data_conclusao: "2026-12-09" }),
    ];

    vi.spyOn(api, "obterPainelSnapshot").mockResolvedValue({
      atualizado_em: "2026-12-11T12:00:00-03:00",
      dias_uteis_atencao: 3,
      feriados: [],
      ordens: massaOPs,
    });
    vi.spyOn(api, "conectarStreamPainel").mockReturnValue(() => {});

    render(<PainelTV />);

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

  it("exibe cache local e logomarca Data URL imediatamente durante Cold Start com 'Sincronizando servidor...'", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-14T07:30:00-03:00"));

    const chaveLogo = "/api/ops/42/logo?v=logo_op42_hash";
    const opCache = criarOPMock({
      id: 42,
      codigo_op: "OP-CACHE",
      cliente: "Energisa Paraíba",
      status_macro: "em_producao",
      data_entrega: "2026-12-17",
      possui_logo: true,
      logo_url: chaveLogo,
    });

    salvarSnapshotTV({
      ordens: [opCache],
      feriados: [{ data: "2026-12-15", descricao: "Feriado Teste" }],
      diasUteisAtencao: 3,
      sincronizadoEm: "2026-12-13T17:45:00-03:00",
    });
    salvarMapaLogosCache({ [chaveLogo]: LOGO_DATA_URL_TESTE });

    let resolverColdStart!: (valor: PainelSnapshotResponse) => void;
    vi.spyOn(api, "obterPainelSnapshot").mockImplementation(
      () =>
        new Promise<PainelSnapshotResponse>((resolve) => {
          resolverColdStart = resolve;
        })
    );
    vi.spyOn(api, "conectarStreamPainel").mockReturnValue(() => {});

    render(<PainelTV />);

    // Mesmo antes da API responder (Cold Start), o card, a logomarca em cache e o aviso aparecem
    expect(screen.getByText("Sincronizando servidor...")).toBeInTheDocument();
    expect(screen.getByText("OP-CACHE")).toBeInTheDocument();
    const imgLogo = screen.getByRole("img", { name: /Logomarca Energisa Paraíba/i });
    expect(imgLogo).toHaveAttribute("src", LOGO_DATA_URL_TESTE);

    // Com feriado em 15/12 (terça), entre 14/12 (segunda) e 17/12 (quinta) há 2 dias úteis (16 e 17) -> Em Atenção!
    expect(screen.getByText("2 dias úteis restantes")).toHaveClass("bg-amber-50");

    // Quando o servidor no Render acorda e responde, troca para AO VIVO
    await act(async () => {
      resolverColdStart({
        atualizado_em: "2026-12-14T07:30:40-03:00",
        dias_uteis_atencao: 3,
        feriados: [{ data: "2026-12-15", descricao: "Feriado Teste" }],
        ordens: [opCache],
      });
      await Promise.resolve();
    });

    expect(screen.queryByText("Sincronizando servidor...")).not.toBeInTheDocument();
    expect(screen.getByText("AO VIVO")).toBeInTheDocument();
  });

  it("faz polling a cada 30s, entra em OFFLINE (última att: HH:MM) mantendo logo e reconecta em 10s", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-14T14:35:00-03:00"));

    const chaveLogo = "/api/ops/77/logo?v=logo_op77_cache";
    salvarMapaLogosCache({ [chaveLogo]: LOGO_DATA_URL_TESTE });

    const opInicial = criarOPMock({
      id: 77,
      codigo_op: "OP-RESILIENTE",
      cliente: "Cagepa",
      status_macro: "em_producao",
      data_entrega: "2026-12-18",
      possui_logo: true,
      logo_url: chaveLogo,
    });

    const opNovaAposVolta = criarOPMock({
      id: 78,
      codigo_op: "OP-POS-QUEDA",
      cliente: "Prefeitura de Conde",
      status_macro: "a_iniciar",
      data_entrega: "2026-12-19",
    });

    const spySnapshot = vi
      .spyOn(api, "obterPainelSnapshot")
      // 1ª chamada (mount): sucesso às 14:35
      .mockResolvedValueOnce({
        atualizado_em: "2026-12-14T14:35:00-03:00",
        dias_uteis_atencao: 3,
        feriados: [],
        ordens: [opInicial],
      })
      // 2ª chamada (polling keep-alive 30s): falha de rede!
      .mockRejectedValueOnce(new Error("Failed to fetch"))
      // 3ª chamada (1ª tentativa de reconexão após 10s): ainda sem internet
      .mockRejectedValueOnce(new Error("Failed to fetch"))
      // 4ª chamada (2ª tentativa de reconexão após +10s): internet voltou com nova OP!
      .mockResolvedValueOnce({
        atualizado_em: "2026-12-14T14:36:00-03:00",
        dias_uteis_atencao: 3,
        feriados: [],
        ordens: [opInicial, opNovaAposVolta],
      });

    vi.spyOn(api, "conectarStreamPainel").mockReturnValue(() => {});

    render(<PainelTV />);

    await act(async () => {
      await Promise.resolve();
    });

    expect(screen.getByText("AO VIVO")).toBeInTheDocument();
    expect(screen.getByText("OP-RESILIENTE")).toBeInTheDocument();
    expect(spySnapshot).toHaveBeenCalledTimes(1);

    // Avança 30s -> dispara o polling keep-alive, que falha e ativa modo OFFLINE
    await act(async () => {
      vi.advanceTimersByTime(30_000);
      await Promise.resolve();
    });

    expect(spySnapshot).toHaveBeenCalledTimes(2);
    expect(screen.getByText("OFFLINE (última att: 14:35)")).toBeInTheDocument();
    // Card e logomarca continuam 100% visíveis durante a queda
    expect(screen.getByText("OP-RESILIENTE")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Logomarca Cagepa/i })).toHaveAttribute(
      "src",
      LOGO_DATA_URL_TESTE
    );

    // Avança 10s -> 1ª tentativa automática offline (ainda sem rede)
    await act(async () => {
      vi.advanceTimersByTime(10_000);
      await Promise.resolve();
    });
    expect(spySnapshot).toHaveBeenCalledTimes(3);
    expect(screen.getByText("OFFLINE (última att: 14:35)")).toBeInTheDocument();

    // Avança mais 10s -> 2ª tentativa reconecta sozinha, restaura AO VIVO e traz OP nova
    await act(async () => {
      vi.advanceTimersByTime(10_000);
      await Promise.resolve();
    });
    expect(spySnapshot).toHaveBeenCalledTimes(4);
    expect(screen.getByText("AO VIVO")).toBeInTheDocument();
    expect(screen.getByText("OP-POS-QUEDA")).toBeInTheDocument();
  });

  it("recalcula localmente dias úteis, feriados e alerta de 3 dias úteis ('Em Atenção')", () => {
    const feriados = new Set(["2026-11-18"]); // Quarta-feira (Emancipação de Conde)
    // Segunda 16/11 -> Sexta 20/11: dias úteis são Ter(17), Qui(19), Sex(20) = 3 dias úteis
    const dias = calcularDiasUteisLocal("2026-11-16", "2026-11-20", feriados);
    expect(dias).toBe(3);

    const semaforoAtencao = classificarSemaforoLocal(dias, 3);
    expect(semaforoAtencao.nivel).toBe("atencao");
    expect(semaforoAtencao.cor).toBe("amarelo");
    expect(semaforoAtencao.texto).toBe("3 dias úteis restantes");

    expect(classificarSemaforoLocal(4, 3).nivel).toBe("em_dia");
    expect(classificarSemaforoLocal(0, 3).texto).toBe("Entrega hoje");
    expect(classificarSemaforoLocal(-1, 3).texto).toBe("1 dia útil em atraso");
  });
});
