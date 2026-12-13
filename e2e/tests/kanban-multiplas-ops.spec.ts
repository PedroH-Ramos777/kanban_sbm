/**
 * =============================================================================
 * kanban-multiplas-ops.spec.ts — Testes Ponta a Ponta (Navegador Real + Docker)
 * =============================================================================
 * Valida contra os containers ativos em http://localhost:
 *   1. Múltiplas OPs (10 OPs) em FAZER, FAZENDO e FEITO com paginação na TV.
 *   2. Integridade visual na TV (1920x1080): logo carregada, AO VIVO ativo,
 *      sem rolagem global, todas as peças visíveis e badges por cor.
 *   3. Sincronização em tempo real (SSE) entre /operacao e /tv sem recarregar.
 *   4. Criação via modal (+ Nova OP), upload de PDF, ModalPDF inline e filtros.
 *
 * Segurança de dados:
 *   Todas as OPs criadas usam prefixo "OP-E2E-" e são apagadas automaticamente
 *   antes e depois de cada teste, preservando OPs reais existentes no banco.
 * =============================================================================
 */

import { expect, test, type APIRequestContext } from "@playwright/test";

const PREFIXO_TESTE = "OP-E2E-";

function dataDeslocadaISO(dias: number): string {
  const d = new Date();
  d.setDate(d.getDate() + dias);
  const ano = d.getFullYear();
  const mes = String(d.getMonth() + 1).padStart(2, "0");
  const dia = String(d.getDate()).padStart(2, "0");
  return `${ano}-${mes}-${dia}`;
}

async function limparOPsDeTeste(request: APIRequestContext) {
  const resp = await request.get("/api/ops");
  expect(resp.ok()).toBeTruthy();
  const ops = (await resp.json()) as Array<{ id: number; codigo_op: string }>;
  for (const op of ops) {
    if (op.codigo_op.startsWith(PREFIXO_TESTE)) {
      await request.delete(`/api/ops/${op.id}`);
    }
  }
}

async function criarOPViaAPI(
  request: APIRequestContext,
  dados: {
    codigo_op: string;
    cliente: string;
    diasEntrega: number;
    itens: Array<{ produto: string; quantidade: number }>;
    etapas?: Record<string, "pendente" | "em_andamento" | "concluido">;
  }
) {
  const resp = await request.post("/api/ops", {
    data: {
      codigo_op: dados.codigo_op,
      cliente: dados.cliente,
      data_pedido: dataDeslocadaISO(-5),
      data_entrega: dataDeslocadaISO(dados.diasEntrega),
      itens: dados.itens,
    },
  });
  expect(resp.status()).toBe(201);
  const op = (await resp.json()) as { id: number };

  if (dados.etapas) {
    for (const [setor, status] of Object.entries(dados.etapas)) {
      const rPatch = await request.patch(`/api/ops/${op.id}/etapas/${setor}`, {
        data: { status },
      });
      expect(rPatch.ok()).toBeTruthy();
    }
  }
  return op;
}

test.describe("Kanban SBM Fundição — Cenários Múltiplos E2E", () => {
  test.beforeEach(async ({ request }) => {
    await limparOPsDeTeste(request);
  });

  test.afterEach(async ({ request }) => {
    await limparOPsDeTeste(request);
  });

  test("exibe múltiplas OPs na TV (1920x1080) e reflete cliques da Operação em tempo real via SSE", async ({
    browser,
    request,
  }) => {
    // Cria 10 OPs em diferentes status: 3 FAZER, 5 FAZENDO (ativa Pág. 1/2), 2 FEITO
    await criarOPViaAPI(request, {
      codigo_op: "OP-E2E-01",
      cliente: "Cliente Atrasado Fazer",
      diasEntrega: -3,
      itens: [{ produto: "TAMPÃO T-60", quantidade: 5 }],
    });
    await criarOPViaAPI(request, {
      codigo_op: "OP-E2E-02",
      cliente: "Cliente Hoje Fazer",
      diasEntrega: 0,
      itens: [{ produto: "GRELHA G-40", quantidade: 10 }],
    });
    await criarOPViaAPI(request, {
      codigo_op: "OP-E2E-03",
      cliente: "Cliente Transição SSE",
      diasEntrega: 6,
      itens: [{ produto: "SBM-600 ESPUMA", quantidade: 12 }],
    });

    // OP-E2E-04 com prazo mais urgente de FAZENDO e 5 peças para validar ausência de corte
    await criarOPViaAPI(request, {
      codigo_op: "OP-E2E-04",
      cliente: "Cliente 5 Peças Completo",
      diasEntrega: -2,
      itens: [
        { produto: "PEÇA E2E UM", quantidade: 20 },
        { produto: "PEÇA E2E DOIS", quantidade: 15 },
        { produto: "PEÇA E2E TRÊS", quantidade: 10 },
        { produto: "PEÇA E2E QUATRO", quantidade: 8 },
        { produto: "PEÇA E2E CINCO FINAL", quantidade: 4 },
      ],
      etapas: { modelagem: "concluido", fusao: "em_andamento" },
    });

    for (let i = 5; i <= 8; i++) {
      await criarOPViaAPI(request, {
        codigo_op: `OP-E2E-0${i}`,
        cliente: `Cliente Produção ${i}`,
        diasEntrega: i,
        itens: [{ produto: `PRODUTO-${i}`, quantidade: i }],
        etapas: { modelagem: "em_andamento" },
      });
    }

    for (let i = 9; i <= 10; i++) {
      await criarOPViaAPI(request, {
        codigo_op: `OP-E2E-${i}`,
        cliente: `Cliente Concluído ${i}`,
        diasEntrega: 5,
        itens: [{ produto: `FINAL-${i}`, quantidade: 2 }],
        etapas: {
          modelagem: "concluido",
          fusao: "concluido",
          acabamento: "concluido",
          pintura: "concluido",
        },
      });
    }

    const contextoTV = await browser.newContext({
      viewport: { width: 1920, height: 1080 },
    });
    const paginaTV = await contextoTV.newPage();
    const errosConsoleTV: string[] = [];
    paginaTV.on("pageerror", (err) => errosConsoleTV.push(err.message));
    paginaTV.on("console", (msg) => {
      if (msg.type() === "error") errosConsoleTV.push(msg.text());
    });

    const contextoOp = await browser.newContext({
      viewport: { width: 1366, height: 900 },
    });
    const paginaOp = await contextoOp.newPage();

    try {
      await paginaTV.goto("/tv");
      await expect(paginaTV.getByText("Painel de Produção")).toBeVisible();
      await expect(paginaTV.getByText("AO VIVO")).toBeVisible();

      // Verifica logo carregada e sem rolagem vertical global na TV
      const checagemTV = await paginaTV.evaluate(() => {
        const img = document.querySelector<HTMLImageElement>('img[alt="SBM Fundição"]');
        return {
          logoCarregada: Boolean(img && img.complete && img.naturalWidth > 0),
          scrollHeight: document.documentElement.scrollHeight,
          innerHeight: window.innerHeight,
        };
      });
      expect(checagemTV.logoCarregada).toBe(true);
      expect(checagemTV.scrollHeight).toBeLessThanOrEqual(checagemTV.innerHeight);

      // Verifica 5ª peça completa na TV (sem corte) e paginação Pág. 1/2 na coluna FAZENDO
      await expect(paginaTV.getByText(/PEÇA E2E CINCO FINAL \(4 un\.\)/)).toBeVisible();
      await expect(paginaTV.getByText("Pág. 1/2")).toBeVisible();

      // Localiza exatamente cada uma das 3 colunas da TV pelo título exato
      const colunaFazer = paginaTV.locator("section").filter({
        has: paginaTV.getByRole("heading", { name: "FAZER", exact: true }),
      });
      const colunaFazendo = paginaTV.locator("section").filter({
        has: paginaTV.getByRole("heading", { name: "FAZENDO", exact: true }),
      });
      const colunaFeito = paginaTV.locator("section").filter({
        has: paginaTV.getByRole("heading", { name: "FEITO", exact: true }),
      });

      await expect(colunaFazer.getByText("OP-E2E-03")).toBeVisible();

      // Abre /operacao na segunda aba
      await paginaOp.goto("/operacao");
      await expect(paginaOp.getByText("Operação Kanban")).toBeVisible();
      // Confirma que /operacao não possui as colunas FAZER/FAZENDO/FEITO
      await expect(paginaOp.getByRole("heading", { name: "FAZER" })).toHaveCount(0);

      // Filtra por OP-E2E-03 na Operação para clicar nos setores sem interferência
      await paginaOp.getByPlaceholder(/Buscar por OP, cliente ou peça/i).fill("OP-E2E-03");
      const cardOp03 = paginaOp.locator("article", { hasText: "OP-E2E-03" });
      await expect(cardOp03).toBeVisible();

      // 1º clique em Modelagem (Pendente -> Em Andamento) deve mover na TV de FAZER para FAZENDO via SSE
      await cardOp03.getByRole("button", { name: "Modelagem" }).click();
      await expect(colunaFazer.getByText("OP-E2E-03")).toHaveCount(0, { timeout: 10_000 });
      await expect(colunaFazendo.getByText("OP-E2E-03")).toBeVisible({ timeout: 10_000 });

      // Conclui os 4 setores na Operação (cada setor precisa de 2 cliques: -> Em Andamento -> Concluído, exceto Modelagem que precisa +1)
      await cardOp03.getByRole("button", { name: "Modelagem" }).click();
      for (const setor of ["Fundição", "Acabamento", "Pintura"]) {
        const botao = cardOp03.getByRole("button", { name: setor });
        await botao.click();
        await expect(botao).toHaveClass(/bg-orange-700/);
        await botao.click();
        await expect(botao).toHaveClass(/bg-emerald-700/);
      }

      // Sem recarregar a TV, OP-E2E-03 deve aparecer em FEITO (100%)
      await expect(colunaFeito.getByText("OP-E2E-03")).toBeVisible({ timeout: 10_000 });
      await expect(colunaFazendo.getByText("OP-E2E-03")).toHaveCount(0);
      expect(errosConsoleTV).toEqual([]);
    } finally {
      await contextoTV.close();
      await contextoOp.close();
    }
  });

  test("cadastra nova OP pelo modal, envia PDF, abre ModalPDF e valida filtros em /operacao", async ({
    page,
  }) => {
    await page.goto("/operacao");

    await page.getByRole("button", { name: /Nova OP/i }).click();
    await page.getByPlaceholder("Automático (OP-0001)").fill("OP-E2E-UI1");
    await page.getByPlaceholder(/Ex\.: Neoenergia/i).fill("Cliente Modal UI");
    await page.getByPlaceholder(/Ex\.: SBM-600 Espuma/i).fill("TAMPÃO MODAL 900");

    // Anexa um PDF mínimo em memória no input file do modal
    const pdfValido = Buffer.from("%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF");
    await page.locator('input[type="file"]').setInputFiles({
      name: "desenho_e2e.pdf",
      mimeType: "application/pdf",
      buffer: pdfValido,
    });

    await page.getByRole("button", { name: /Cadastrar OP/i }).click();

    const card = page.locator("article", { hasText: "OP-E2E-UI1" });
    await expect(card).toBeVisible();
    await expect(card.getByText(/TAMPÃO MODAL 900 \(1 un\.\)/)).toBeVisible();

    // Abre o PDF inline no ModalPDF
    await card.getByRole("button", { name: /Ver PDF/i }).click();
    await expect(page.getByRole("heading", { name: "desenho_e2e.pdf" })).toBeVisible();
    await expect(page.locator('iframe[title="desenho_e2e.pdf"]')).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.locator('iframe[title="desenho_e2e.pdf"]')).toHaveCount(0);

    // Valida filtro por status "A Iniciar" e "Concluídas"
    await page.getByRole("button", { name: /Concluídas/i }).click();
    await expect(page.locator("article", { hasText: "OP-E2E-UI1" })).toHaveCount(0);

    await page.getByRole("button", { name: /A Iniciar/i }).click();
    await expect(page.locator("article", { hasText: "OP-E2E-UI1" })).toBeVisible();
  });
});
