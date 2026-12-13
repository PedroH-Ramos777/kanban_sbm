/**
 * =============================================================================
 * tests/Operacao.test.tsx — Testes de Filtros, Busca e Disposição de /operacao
 * =============================================================================
 * Valida que `/operacao` mantém a disposição original (abas + grade, sem
 * colunas FAZER/FAZENDO/FEITO) e filtra corretamente várias OPs.
 * =============================================================================
 */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Operacao } from "../pages/Operacao";
import * as api from "../services/api";
import { criarOPMock } from "./fixtures";

describe("Operacao", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("filtra por abas e busca sem exibir colunas FAZER/FAZENDO/FEITO", async () => {
    const user = userEvent.setup();
    const ops = [
      criarOPMock({
        id: 1,
        codigo_op: "OP-0001",
        cliente: "Neoenergia",
        status_macro: "em_producao",
        itens: [{ id: 1, produto: "SBM-600 ESPUMA", quantidade: 10 }],
      }),
      criarOPMock({
        id: 2,
        codigo_op: "OP-0002",
        cliente: "Prefeitura Conde",
        status_macro: "a_iniciar",
        itens: [{ id: 2, produto: "TAMPÃO ESPECIAL", quantidade: 5 }],
      }),
      criarOPMock({
        id: 3,
        codigo_op: "OP-0003",
        cliente: "Cagepa",
        status_macro: "concluida",
        itens: [{ id: 3, produto: "GRELHA FUNDIDA", quantidade: 20 }],
      }),
    ];

    vi.spyOn(api, "listarOPs").mockResolvedValue(ops);
    vi.spyOn(api, "conectarStreamPainel").mockImplementation(() => () => {});

    render(<Operacao />);

    await waitFor(() => {
      expect(screen.getByText("OP-0001")).toBeInTheDocument();
    });

    // Confirma ausência das colunas do painel da TV na tela de Operação
    expect(screen.queryByRole("heading", { name: "FAZER" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "FAZENDO" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "FEITO" })).not.toBeInTheDocument();

    // Filtro por aba "Concluídas"
    await user.click(screen.getByRole("button", { name: /Concluídas/i }));
    expect(screen.getByText("OP-0003")).toBeInTheDocument();
    expect(screen.queryByText("OP-0001")).not.toBeInTheDocument();

    // Volta para "Todas" e busca por nome de peça
    await user.click(screen.getByRole("button", { name: /Todas/i }));
    await user.type(screen.getByPlaceholderText(/Buscar por OP, cliente ou peça/i), "TAMPÃO ESPECIAL");

    expect(screen.getByText("OP-0002")).toBeInTheDocument();
    expect(screen.queryByText("OP-0001")).not.toBeInTheDocument();
    expect(screen.queryByText("OP-0003")).not.toBeInTheDocument();

    // Confirma rodapé institucional LGPD e abertura do modal de privacidade
    await user.click(screen.getByRole("button", { name: /Normas Internas e Privacidade/i }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText(/Rastreabilidade produtiva/i)).toBeInTheDocument();
  });
});
