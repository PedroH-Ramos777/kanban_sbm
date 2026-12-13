/**
 * =============================================================================
 * utils/formatters.ts — Utilitários de Formatação e Tokens Semânticos
 * =============================================================================
 * Responsabilidade:
 *   Centralizar formatação de datas (sem deslocamento de fuso UTC) e os
 *   tokens de cor do Design System industrial claro (`bg-slate-50` / `bg-white`).
 * =============================================================================
 */

import type { CorSemaforo, StatusEtapa, StatusMacro } from "../types/op";

/**
 * Formata uma data ISO (`YYYY-MM-DD`) para `DD/MM/YYYY`.
 * Fazemos split manual em vez de `new Date(dataISO)` porque `new Date("2026-12-11")`
 * assume UTC e exibe 1 dia antes no fuso do Brasil (-03:00).
 */
export function formatarDataBR(dataISO: string | null | undefined): string {
  if (!dataISO) return "—";
  const partes = dataISO.slice(0, 10).split("-");
  if (partes.length !== 3) return dataISO;
  const [ano, mes, dia] = partes;
  return `${dia}/${mes}/${ano}`;
}

/** Retorna a data de hoje no formato YYYY-MM-DD no fuso local do navegador. */
export function hojeISO(): string {
  const agora = new Date();
  const ano = agora.getFullYear();
  const mes = String(agora.getMonth() + 1).padStart(2, "0");
  const dia = String(agora.getDate()).padStart(2, "0");
  return `${ano}-${mes}-${dia}`;
}

/**
 * Tokens visuais das 3 colunas macro (FAZER / FAZENDO / FEITO) seguindo o
 * Guia de Design System da SBM Fundição.
 */
export const ESTILOS_STATUS_MACRO: Record<
  StatusMacro,
  {
    barraLateral: string;
    badgeCodigo: string;
    barraProgresso: string;
  }
> = {
  a_iniciar: {
    barraLateral: "bg-slate-300",
    badgeCodigo: "bg-sky-50 text-sky-900 border-sky-200",
    barraProgresso: "bg-sky-500",
  },
  em_producao: {
    barraLateral: "bg-orange-500",
    badgeCodigo: "bg-orange-50 text-orange-900 border-orange-200",
    barraProgresso: "bg-orange-500",
  },
  concluida: {
    barraLateral: "bg-emerald-500",
    badgeCodigo: "bg-emerald-50 text-emerald-900 border-emerald-200",
    barraProgresso: "bg-emerald-500",
  },
};

/**
 * Badges de prazo conforme o semáforo de urgência (contraste WCAG >= 4.5:1).
 */
export const ESTILOS_BADGE_PRAZO: Record<CorSemaforo, string> = {
  verde: "bg-slate-100 text-slate-800 border-slate-300",
  amarelo: "bg-amber-50 text-amber-900 border-amber-300",
  laranja: "bg-orange-50 text-orange-900 border-orange-300",
  vermelho: "bg-red-50 text-red-800 border-red-300",
};

/**
 * Cores dos 4 setores no rodapé do CardOP (contraste WCAG AA >= 4.5:1):
 *   - Pendente     : Cinza neutro (text-slate-700 em slate-100)
 *   - Em Andamento : Laranja escuro (text-white em orange-700 >= 5.1:1)
 *   - Concluído    : Verde escuro (text-white em emerald-700 >= 5.4:1)
 */
export const ESTILOS_MINI_ETAPA: Record<StatusEtapa, string> = {
  pendente: "bg-slate-100 text-slate-700 border-slate-300",
  em_andamento: "bg-orange-700 text-white border-orange-800",
  concluido: "bg-emerald-700 text-white border-emerald-800",
};

/**
 * Ordem de transição ao clicar em um setor na tela `/operacao`:
 * Pendente -> Em Andamento -> Concluído -> Pendente.
 */
export function proximoStatusEtapa(statusAtual: StatusEtapa): StatusEtapa {
  if (statusAtual === "pendente") return "em_andamento";
  if (statusAtual === "em_andamento") return "concluido";
  return "pendente";
}
