/**
 * =============================================================================
 * types/op.ts — Tipagens TypeScript (Espelho dos Schemas do Backend)
 * =============================================================================
 * Responsabilidade:
 *   Definir todas as interfaces, tipos e rótulos em português usados pelos
 *   componentes de `/operacao` e `/tv`.
 *
 * Onde alterar rótulos visuais:
 *   - `NOMES_SETORES`: texto exibido para cada etapa produtiva.
 *   - `LABELS_STATUS_ETAPA`: texto exibido nos botões do stepper.
 *   - `LABELS_STATUS_MACRO`: texto das abas de filtro na tela de operação.
 * =============================================================================
 */

export type StatusMacro = "a_iniciar" | "em_producao" | "concluida";

export type SetorProducao = "modelagem" | "fusao" | "acabamento" | "pintura";

export type StatusEtapa = "pendente" | "em_andamento" | "concluido";

export type NivelSemaforo = "em_dia" | "atencao" | "hoje" | "atrasado";
export type CorSemaforo = "verde" | "amarelo" | "laranja" | "vermelho";

export interface ItemOP {
  id?: number;
  produto: string;
  quantidade: number;
}

export interface EtapaOP {
  id: number;
  setor: SetorProducao;
  status: StatusEtapa;
  atualizado_em: string;
}

export interface AnexoOP {
  id: number;
  op_id: number;
  nome_original: string;
  criado_em: string;
}

export interface Semaforo {
  nivel: NivelSemaforo;
  cor: CorSemaforo;
  texto: string;
  dias_uteis: number;
}

export interface OrdemProducao {
  id: number;
  codigo_op: string;
  cliente: string;
  data_pedido: string;
  data_entrega: string;
  data_conclusao: string | null;
  observacoes: string | null;
  status_macro: StatusMacro;
  criado_em: string;
  avanco_percentual: number;
  dias_uteis_restantes: number;
  semaforo: Semaforo;
  possui_anexo: boolean;
  total_anexos: number;
  possui_logo?: boolean;
  logo_url?: string | null;
  atualizado_em?: string | null;
  itens: ItemOP[];
  etapas: EtapaOP[];
  anexos: AnexoOP[];
}

export interface OrdemProducaoPayload {
  codigo_op?: string | null;
  cliente: string;
  data_pedido: string;
  data_entrega: string;
  observacoes?: string | null;
  itens: Array<{ produto: string; quantidade: number }>;
}

export interface ResumoPainelTV {
  total_ativas: number;
  atrasadas: number;
  entrega_hoje: number;
  em_atencao: number;
  em_dia: number;
}

export interface PainelTVResponse {
  atualizado_em: string;
  resumo: ResumoPainelTV;
  ordens: OrdemProducao[];
}

export interface PainelSnapshotResponse {
  atualizado_em: string;
  dias_uteis_atencao: number;
  feriados: Feriado[];
  ordens: OrdemProducao[];
}

export interface Feriado {
  data: string; // YYYY-MM-DD
  descricao: string;
}

export type PerfilUsuario = "admin" | "operador";

export interface UsuarioLogado {
  id: number;
  nome: string;
  email: string;
  perfil: PerfilUsuario;
  ativo: boolean;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  usuario: UsuarioLogado;
}

export interface HistoricoOP {
  id: number;
  op_id: number;
  usuario_id: number | null;
  usuario_nome: string;
  acao: string;
  detalhes: string;
  criado_em: string;
}

// -----------------------------------------------------------------------------
// Rótulos legíveis para exibição nas telas
// -----------------------------------------------------------------------------

export const NOMES_SETORES: Record<SetorProducao, string> = {
  modelagem: "Modelagem",
  // Chave interna no banco/API permanece "fusao"; exibição na fábrica como "Fundição"
  fusao: "Fundição",
  acabamento: "Acabamento",
  pintura: "Pintura",
};

export const LABELS_STATUS_ETAPA: Record<StatusEtapa, string> = {
  pendente: "Pendente",
  em_andamento: "Em Andamento",
  concluido: "Concluído",
};

export const LABELS_STATUS_MACRO: Record<StatusMacro, string> = {
  a_iniciar: "A Iniciar",
  em_producao: "Em Produção",
  concluida: "Concluídas",
};
