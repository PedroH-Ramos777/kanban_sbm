/**
 * =============================================================================
 * tests/CardOP.test.tsx — Testes de Renderização e Cliques do CardOP
 * =============================================================================
 * Garante que:
 *   1. Todas as peças aparecem sem cortes/reticências.
 *   2. Os 4 setores exibem nomes completos (Modelagem, Fundição, Acabamento,
 *      Pintura) com cores cinza (pendente), laranja (em andamento) e verde (concluído).
 *   3. Cliques na tela de operação avançam o setor e exibem botão "Ver PDF".
 * =============================================================================
 */

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { CardOP } from "../components/CardOP";
import { criarOPMock } from "./fixtures";

describe("CardOP", () => {
  it("exibe todas as peças sem cortes e nomes completos dos setores com cores corretas na TV", () => {
    const op = criarOPMock({
      id: 1,
      codigo_op: "OP-0010",
      status_macro: "em_producao",
      avanco_percentual: 37.5,
      itens: [
        { id: 1, produto: "SBM-600 - ESPUMA", quantidade: 20 },
        { id: 2, produto: "SBM-600 - PLUVIAL", quantidade: 15 },
        { id: 3, produto: "TAMPÃO T-80", quantidade: 8 },
        { id: 4, produto: "GRELHA ARTICULADA", quantidade: 12 },
        { id: 5, produto: "ANEL FINAL QUINTO ITEM", quantidade: 5 },
      ],
      etapas: [
        { id: 1, setor: "modelagem", status: "concluido", atualizado_em: "" },
        { id: 2, setor: "fusao", status: "em_andamento", atualizado_em: "" },
        { id: 3, setor: "acabamento", status: "pendente", atualizado_em: "" },
        { id: 4, setor: "pintura", status: "pendente", atualizado_em: "" },
      ],
    });

    render(<CardOP op={op} variante="tv" />);

    // Garante que o 5º item também aparece completo no texto de Peças
    expect(screen.getByText(/ANEL FINAL QUINTO ITEM \(5 un\.\)/)).toBeInTheDocument();

    // Garante nomes completos sem siglas ("M:", "F:") nem texto ": Pendente"
    const badgeModelagem = screen.getByText("Modelagem");
    const badgeFundicao = screen.getByText("Fundição");
    const badgeAcabamento = screen.getByText("Acabamento");
    const badgePintura = screen.getByText("Pintura");

    expect(badgeModelagem).toHaveClass("bg-emerald-700");
    expect(badgeFundicao).toHaveClass("bg-orange-700");
    expect(badgeAcabamento).toHaveClass("bg-slate-100");
    expect(badgePintura).toHaveClass("bg-slate-100");
    expect(screen.queryByText(/M:/)).not.toBeInTheDocument();
  });

  it("permite clicar em setor e abrir PDF na variante operacao", async () => {
    const user = userEvent.setup();
    const onAvancarEtapa = vi.fn();
    const onVisualizarPDF = vi.fn();

    const op = criarOPMock({
      id: 7,
      status_macro: "a_iniciar",
      possui_anexo: true,
      total_anexos: 1,
      anexos: [
        {
          id: 99,
          op_id: 7,
          nome_original: "desenho_tampao.pdf",
          criado_em: "2026-12-11T10:00:00-03:00",
        },
      ],
    });

    render(
      <CardOP
        op={op}
        variante="operacao"
        onAvancarEtapa={onAvancarEtapa}
        onVisualizarPDF={onVisualizarPDF}
      />
    );

    await user.click(screen.getByRole("button", { name: "Fundição" }));
    expect(onAvancarEtapa).toHaveBeenCalledWith(7, "fusao", "em_andamento");

    await user.click(screen.getByRole("button", { name: /Ver PDF/i }));
    expect(onVisualizarPDF).toHaveBeenCalledWith(op.anexos[0]);
  });

  it("exibe logomarca do cliente em layout de 2 colunas na TV quando houver logo_url", () => {
    const op = criarOPMock({
      id: 9,
      cliente: "Neoenergia",
      status_macro: "em_producao",
      possui_logo: true,
      logo_url: "/api/ops/9/logo?v=abc",
    });

    render(<CardOP op={op} variante="tv" />);
    const img = screen.getByRole("img", { name: /Logomarca Neoenergia/i });
    expect(img).toHaveAttribute("src", "/api/ops/9/logo?v=abc");
    expect(img).toHaveClass("max-h-28");
  });

  it("separa cabeçalho em duas linhas na operacao sem min-w-0 para impedir sobreposição", () => {
    const op = criarOPMock({
      id: 15,
      codigo_op: "OP-0015",
      status_macro: "em_producao",
      avanco_percentual: 62.5,
      possui_logo: true,
      logo_url: "/api/ops/15/logo?v=xyz",
      semaforo: {
        nivel: "atencao",
        cor: "amarelo",
        texto: "1 dia útil restante",
        dias_uteis: 1,
      },
    });

    render(
      <CardOP
        op={op}
        variante="operacao"
        onVerHistorico={vi.fn()}
        onEditar={vi.fn()}
        onExcluir={vi.fn()}
      />
    );

    const badgeCodigo = screen.getByText("OP-0015");
    const badgePrazo = screen.getByText("1 dia útil restante");
    expect(badgeCodigo).toBeInTheDocument();
    expect(badgePrazo).toBeInTheDocument();
    expect(screen.getByText("62.5%")).toBeInTheDocument();
    expect(screen.getByText("Logo")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Ver histórico de alterações da OP-0015/i })
    ).toBeInTheDocument();

    // Código da OP (linha 1) e badge de prazo (linha 2) não dividem o mesmo container flex encolhível
    expect(badgeCodigo.parentElement).not.toBe(badgePrazo.parentElement);
    expect(badgeCodigo.parentElement).not.toHaveClass("min-w-0");
  });
});
