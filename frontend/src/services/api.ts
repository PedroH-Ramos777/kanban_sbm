/**
 * =============================================================================
 * services/api.ts — Cliente HTTP, Autenticação JWT e Conexão em Tempo Real (SSE)
 * =============================================================================
 */

import type {
  AnexoOP,
  Feriado,
  HistoricoOP,
  LoginResponse,
  OrdemProducao,
  OrdemProducaoPayload,
  PainelSnapshotResponse,
  PainelTVResponse,
  SetorProducao,
  StatusEtapa,
  StatusMacro,
  UsuarioLogado,
} from "../types/op";

const rawApiUrl = (import.meta.env.VITE_API_URL ?? "").trim().replace(/\/$/, "");
const API_BASE = rawApiUrl
  ? rawApiUrl.startsWith("http")
    ? rawApiUrl
    : `https://${rawApiUrl}`
  : "";

const CHAVE_TOKEN = "sbm_kanban_token";
const CHAVE_USUARIO = "sbm_kanban_usuario";

export function obterTokenJWT(): string | null {
  return window.localStorage.getItem(CHAVE_TOKEN);
}

export function obterUsuarioLogado(): UsuarioLogado | null {
  const bruto = window.localStorage.getItem(CHAVE_USUARIO);
  if (!bruto) return null;
  try {
    return JSON.parse(bruto) as UsuarioLogado;
  } catch {
    return null;
  }
}

export function salvarSessao(token: string, usuario: UsuarioLogado): void {
  window.localStorage.setItem(CHAVE_TOKEN, token);
  window.localStorage.setItem(CHAVE_USUARIO, JSON.stringify(usuario));
}

export function limparSessao(): void {
  window.localStorage.removeItem(CHAVE_TOKEN);
  window.localStorage.removeItem(CHAVE_USUARIO);
}

function cabecalhosAuth(extras?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extras ?? {}) };
  const token = obterTokenJWT();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
}

async function tratarResposta<T>(resposta: Response): Promise<T> {
  if (resposta.status === 401 && !window.location.pathname.startsWith("/tv")) {
    limparSessao();
    if (!window.location.pathname.startsWith("/login")) {
      window.location.href = "/login";
    }
  }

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
// Autenticação
// -----------------------------------------------------------------------------

export async function fazerLogin(email: string, senha: string): Promise<LoginResponse> {
  const resp = await fetch(`${API_BASE}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, senha }),
  });
  const dados = await tratarResposta<LoginResponse>(resp);
  salvarSessao(dados.access_token, dados.usuario);
  return dados;
}

export async function listarUsuarios(): Promise<UsuarioLogado[]> {
  const resp = await fetch(`${API_BASE}/api/auth/usuarios`, {
    headers: cabecalhosAuth(),
  });
  return tratarResposta<UsuarioLogado[]>(resp);
}

export async function criarUsuario(payload: {
  nome: string;
  email: string;
  senha: string;
  perfil: "admin" | "operador";
}): Promise<UsuarioLogado> {
  const resp = await fetch(`${API_BASE}/api/auth/usuarios`, {
    method: "POST",
    headers: cabecalhosAuth({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return tratarResposta<UsuarioLogado>(resp);
}

export async function alterarStatusUsuario(
  usuarioId: number,
  ativo: boolean
): Promise<UsuarioLogado> {
  const resp = await fetch(`${API_BASE}/api/auth/usuarios/${usuarioId}/status`, {
    method: "PATCH",
    headers: cabecalhosAuth({ "Content-Type": "application/json" }),
    body: JSON.stringify({ ativo }),
  });
  return tratarResposta<UsuarioLogado>(resp);
}

export async function redefinirSenhaUsuario(
  usuarioId: number,
  novaSenha: string
): Promise<UsuarioLogado> {
  const resp = await fetch(`${API_BASE}/api/auth/usuarios/${usuarioId}/senha`, {
    method: "PATCH",
    headers: cabecalhosAuth({ "Content-Type": "application/json" }),
    body: JSON.stringify({ nova_senha: novaSenha }),
  });
  return tratarResposta<UsuarioLogado>(resp);
}

// -----------------------------------------------------------------------------
// Ordens de Produção (OPs) e Etapas
// -----------------------------------------------------------------------------

export async function listarOPs(
  filtros?: {
    status_macro?: StatusMacro | "todas";
    busca?: string;
  },
  tvToken?: string
): Promise<OrdemProducao[]> {
  const params = new URLSearchParams();
  if (filtros?.status_macro && filtros.status_macro !== "todas") {
    params.set("status_macro", filtros.status_macro);
  }
  if (filtros?.busca && filtros.busca.trim()) {
    params.set("busca", filtros.busca.trim());
  }
  if (tvToken) {
    params.set("k", tvToken);
  }

  const query = params.toString();
  const url = `${API_BASE}/api/ops${query ? `?${query}` : ""}`;
  const resp = await fetch(url, {
    headers: tvToken ? {} : cabecalhosAuth(),
  });
  return tratarResposta<OrdemProducao[]>(resp);
}

export async function criarOP(payload: OrdemProducaoPayload): Promise<OrdemProducao> {
  const resp = await fetch(`${API_BASE}/api/ops`, {
    method: "POST",
    headers: cabecalhosAuth({ "Content-Type": "application/json" }),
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
    headers: cabecalhosAuth({ "Content-Type": "application/json" }),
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
    headers: cabecalhosAuth({ "Content-Type": "application/json" }),
    body: JSON.stringify({ status }),
  });
  return tratarResposta<OrdemProducao>(resp);
}

export async function excluirOP(opId: number): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/ops/${opId}`, {
    method: "DELETE",
    headers: cabecalhosAuth(),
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
    headers: cabecalhosAuth(),
    body: formData,
  });
  return tratarResposta<AnexoOP>(resp);
}

export function urlVisualizarAnexo(anexoId: number): string {
  const token = obterTokenJWT();
  const query = token ? `?token=${encodeURIComponent(token)}` : "";
  return `${API_BASE}/api/anexos/${anexoId}/visualizar${query}`;
}

export async function removerAnexoPDF(anexoId: number): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/anexos/${anexoId}`, {
    method: "DELETE",
    headers: cabecalhosAuth(),
  });
  return tratarResposta<void>(resp);
}

// -----------------------------------------------------------------------------
// Logomarca do Cliente e Trilha de Auditoria (Etapa 2)
// -----------------------------------------------------------------------------

export async function enviarLogoOP(opId: number, arquivo: File): Promise<OrdemProducao> {
  const formData = new FormData();
  formData.append("arquivo", arquivo);

  const resp = await fetch(`${API_BASE}/api/ops/${opId}/logo`, {
    method: "POST",
    headers: cabecalhosAuth(),
    body: formData,
  });
  return tratarResposta<OrdemProducao>(resp);
}

export async function removerLogoOP(opId: number): Promise<OrdemProducao> {
  const resp = await fetch(`${API_BASE}/api/ops/${opId}/logo`, {
    method: "DELETE",
    headers: cabecalhosAuth(),
  });
  return tratarResposta<OrdemProducao>(resp);
}

export async function listarHistoricoOP(opId: number): Promise<HistoricoOP[]> {
  const resp = await fetch(`${API_BASE}/api/ops/${opId}/historico`, {
    headers: cabecalhosAuth(),
  });
  return tratarResposta<HistoricoOP[]>(resp);
}

export function resolverUrlLogo(logoUrl: string | null | undefined): string | null {
  if (!logoUrl) return null;
  if (logoUrl.startsWith("http")) return logoUrl;
  return `${API_BASE}${logoUrl}`;
}

// -----------------------------------------------------------------------------
// Feriados
// -----------------------------------------------------------------------------

export async function listarFeriados(): Promise<Feriado[]> {
  const resp = await fetch(`${API_BASE}/api/feriados`, {
    headers: cabecalhosAuth(),
  });
  return tratarResposta<Feriado[]>(resp);
}

export async function cadastrarFeriado(payload: Feriado): Promise<Feriado> {
  const resp = await fetch(`${API_BASE}/api/feriados`, {
    method: "POST",
    headers: cabecalhosAuth({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  return tratarResposta<Feriado>(resp);
}

export async function removerFeriado(dataISO: string): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/feriados/${dataISO}`, {
    method: "DELETE",
    headers: cabecalhosAuth(),
  });
  return tratarResposta<void>(resp);
}

// -----------------------------------------------------------------------------
// Painel TV, Snapshot Keep-Alive (Etapa 5) e Stream Tempo Real (SSE)
// -----------------------------------------------------------------------------

export async function obterPainelSnapshot(tvToken?: string): Promise<PainelSnapshotResponse> {
  const query = tvToken ? `?k=${encodeURIComponent(tvToken)}` : "";
  const resp = await fetch(`${API_BASE}/api/painel${query}`, {
    headers: tvToken ? {} : cabecalhosAuth(),
  });
  return tratarResposta<PainelSnapshotResponse>(resp);
}

export async function obterPainelTV(tvToken?: string): Promise<PainelTVResponse> {
  const query = tvToken ? `?k=${encodeURIComponent(tvToken)}` : "";
  const resp = await fetch(`${API_BASE}/api/painel/tv${query}`, {
    headers: tvToken ? {} : cabecalhosAuth(),
  });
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
  "logo_atualizada",
  "feriados_atualizados",
] as const;

export function conectarStreamPainel(opcoes: {
  onAtualizacao: () => void;
  onStatusConexao?: (status: StatusConexaoSSE) => void;
  tvToken?: string;
}): () => void {
  const params = new URLSearchParams();
  if (opcoes.tvToken) {
    params.set("k", opcoes.tvToken);
  }
  const query = params.toString();
  const urlStream = `${API_BASE}/api/painel/stream${query ? `?${query}` : ""}`;

  let fonte: EventSource | null = null;
  let timerReabertura: number | null = null;
  let encerrado = false;

  const limparTimer = () => {
    if (timerReabertura !== null) {
      window.clearTimeout(timerReabertura);
      timerReabertura = null;
    }
  };

  const iniciarFonte = () => {
    if (encerrado) return;
    limparTimer();
    fonte?.close();

    const novaFonte = new EventSource(urlStream);
    fonte = novaFonte;

    const lidarConectado = () => {
      if (!encerrado) {
        opcoes.onStatusConexao?.("conectado");
      }
    };

    const lidarMudanca = () => {
      if (!encerrado) {
        opcoes.onStatusConexao?.("conectado");
        opcoes.onAtualizacao();
      }
    };

    novaFonte.addEventListener("conectado", lidarConectado);
    for (const evento of EVENTOS_ATUALIZACAO_PAINEL) {
      novaFonte.addEventListener(evento, lidarMudanca);
    }

    novaFonte.onopen = () => {
      if (!encerrado) {
        opcoes.onStatusConexao?.("conectado");
      }
    };

    novaFonte.onerror = () => {
      if (encerrado) return;
      opcoes.onStatusConexao?.("reconectando");
      // Caso o navegador encerre definitivamente o EventSource (CLOSED) após queda longa,
      // recria a conexão automaticamente a cada 10s sem nunca usar window.location.reload()
      if (novaFonte.readyState === EventSource.CLOSED && timerReabertura === null) {
        timerReabertura = window.setTimeout(() => {
          timerReabertura = null;
          iniciarFonte();
        }, 10_000);
      }
    };
  };

  const aoVoltarOnline = () => {
    if (!encerrado && (!fonte || fonte.readyState === EventSource.CLOSED)) {
      iniciarFonte();
    }
  };

  iniciarFonte();
  window.addEventListener("online", aoVoltarOnline);

  return () => {
    encerrado = true;
    limparTimer();
    window.removeEventListener("online", aoVoltarOnline);
    fonte?.close();
    fonte = null;
  };
}
