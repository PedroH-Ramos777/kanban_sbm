/**
 * =============================================================================
 * services/api.ts — Cliente HTTP e Conexão em Tempo Real (SSE)
 * =============================================================================
 * Responsabilidade:
 *   Centralizar todas as chamadas para a API `/api/*` e gerenciar o canal
 *   Server-Sent Events (`EventSource`) usado pelo Painel TV (`/tv`) e pela
 *   Tela de Operação (`/operacao`).
 *
 * Onde ajustar:
 *   - `API_BASE`: mantido vazio ("") para usar o proxy do Vite em dev e o
 *     Nginx em produção na mesma origem.
 * =============================================================================
 */

import type {
  AnexoOP,
  Feriado,
  OrdemProducao,
  OrdemProducaoPayload,
  PainelTVResponse,
  SetorProducao,
  StatusEtapa,
  StatusMacro,
} from "../types/op";

const rawApiUrl = (import.meta.env.VITE_API_URL ?? "").trim().replace(/\/$/, "");
const API_BASE = rawApiUrl
  ? rawApiUrl.startsWith("http")
    ? rawApiUrl
    : `https://${rawApiUrl}`
  : "";

async function tratarResposta<T>(resposta: Response): Promise<T> {
  if (!resposta.ok) {
    let mensagem = `Erro na comunicação com o servidor (${resposta.status}).`;
    try {
      const corpo = await resposta.json();
      if (typeof corpo?.detail === "string") {
        mensagem = corpo.detail;
      } else if (Array.isArray(corpo?.detail) && corpo.detail[0]?.msg) {
        mensagem = corpo.detail[0].msg;
      }
    } catch {
      // Mantém mensagem padrão se o corpo não for JSON
    }
    throw new Error(mensagem);
  }

  if (resposta.status === 204) {
    return undefined as T;
  }

  return (await resposta.json()) as T;
}

// -----------------------------------------------------------------------------
// Ordens de Produção (OPs) e Etapas
// -----------------------------------------------------------------------------

export async function listarOPs(filtros?: {
  status_macro?: StatusMacro | "todas";
  busca?: string;
}): Promise<OrdemProducao[]> {
  const params = new URLSearchParams();
  if (filtros?.status_macro && filtros.status_macro !== "todas") {
    params.set("status_macro", filtros.status_macro);
  }
  if (filtros?.busca && filtros.busca.trim()) {
    params.set("busca", filtros.busca.trim());
  }

  const query = params.toString();
  const url = `${API_BASE}/api/ops${query ? `?${query}` : ""}`;
  const resp = await fetch(url);
  return tratarResposta<OrdemProducao[]>(resp);
}

export async function criarOP(payload: OrdemProducaoPayload): Promise<OrdemProducao> {
  const resp = await fetch(`${API_BASE}/api/ops`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return tratarResposta<OrdemProducao>(resp);
}

export async function atualizarOP(
  opId: number,
  payload: OrdemProducaoPayload
): Promise<OrdemProducao> {
  const resp = await fetch(`${API_BASE}/api/ops/${opId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return tratarResposta<OrdemProducao>(resp);
}

export async function atualizarEtapaOP(
  opId: number,
  setor: SetorProducao,
  status: StatusEtapa
): Promise<OrdemProducao> {
  const resp = await fetch(`${API_BASE}/api/ops/${opId}/etapas/${setor}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
  return tratarResposta<OrdemProducao>(resp);
}

export async function excluirOP(opId: number): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/ops/${opId}`, {
    method: "DELETE",
  });
  return tratarResposta<void>(resp);
}

// -----------------------------------------------------------------------------
// Anexos PDF
// -----------------------------------------------------------------------------

export async function enviarAnexoPDF(opId: number, arquivo: File): Promise<AnexoOP> {
  const formData = new FormData();
  formData.append("arquivo", arquivo);

  const resp = await fetch(`${API_BASE}/api/ops/${opId}/anexos`, {
    method: "POST",
    body: formData,
  });
  return tratarResposta<AnexoOP>(resp);
}

export function urlVisualizarAnexo(anexoId: number): string {
  return `${API_BASE}/api/anexos/${anexoId}/visualizar`;
}

export async function removerAnexoPDF(anexoId: number): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/anexos/${anexoId}`, {
    method: "DELETE",
  });
  return tratarResposta<void>(resp);
}

// -----------------------------------------------------------------------------
// Feriados
// -----------------------------------------------------------------------------

export async function listarFeriados(): Promise<Feriado[]> {
  const resp = await fetch(`${API_BASE}/api/feriados`);
  return tratarResposta<Feriado[]>(resp);
}

export async function cadastrarFeriado(payload: Feriado): Promise<Feriado> {
  const resp = await fetch(`${API_BASE}/api/feriados`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return tratarResposta<Feriado>(resp);
}

export async function removerFeriado(dataISO: string): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/feriados/${dataISO}`, {
    method: "DELETE",
  });
  return tratarResposta<void>(resp);
}

// -----------------------------------------------------------------------------
// Painel TV e Stream Tempo Real (SSE)
// -----------------------------------------------------------------------------

export async function obterPainelTV(): Promise<PainelTVResponse> {
  const resp = await fetch(`${API_BASE}/api/painel/tv`);
  return tratarResposta<PainelTVResponse>(resp);
}

export type StatusConexaoSSE = "conectado" | "reconectando";

const EVENTOS_ATUALIZACAO_PAINEL = [
  "op_criada",
  "op_atualizada",
  "op_removida",
  "etapa_atualizada",
  "anexo_adicionado",
  "anexo_removido",
  "feriados_atualizados",
] as const;

/**
 * Abre uma conexão SSE com `/api/painel/stream` e executa `onAtualizacao`
 * sempre que o servidor emitir uma alteração na fábrica.
 * Retorna uma função de limpeza para ser chamada no `useEffect`.
 */
export function conectarStreamPainel(opcoes: {
  onAtualizacao: () => void;
  onStatusConexao?: (status: StatusConexaoSSE) => void;
}): () => void {
  const fonte = new EventSource(`${API_BASE}/api/painel/stream`);

  const lidarConectado = () => {
    opcoes.onStatusConexao?.("conectado");
  };

  const lidarMudanca = () => {
    opcoes.onStatusConexao?.("conectado");
    opcoes.onAtualizacao();
  };

  fonte.addEventListener("conectado", lidarConectado);
  for (const evento of EVENTOS_ATUALIZACAO_PAINEL) {
    fonte.addEventListener(evento, lidarMudanca);
  }

  fonte.onopen = () => {
    opcoes.onStatusConexao?.("conectado");
  };

  fonte.onerror = () => {
    // O EventSource do navegador tenta reconectar automaticamente;
    // apenas sinalizamos visualmente no topo da TV.
    opcoes.onStatusConexao?.("reconectando");
  };

  return () => {
    fonte.close();
  };
}
