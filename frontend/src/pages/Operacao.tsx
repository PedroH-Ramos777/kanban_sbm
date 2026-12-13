/**
 * =============================================================================
 * pages/Operacao.tsx — Tela de Operação (/operacao) da SBM Fundição
 * =============================================================================
 * Responsabilidade:
 *   Tela de gestão diária da fábrica com disposição em grade + abas de filtro
 *   (sem colunas FAZER/FAZENDO/FEITO, que ficam exclusivas do Painel TV `/tv`),
 *   mantendo a paleta industrial clara (`bg-slate-50`, cards `bg-white`,
 *   destaques em laranja) e o componente `CardOP`:
 *     - Header com logo SBM Fundição, Feriados, link Painel TV e `+ Nova OP`.
 *     - Barra de filtros por status (`Todas`, `Em Produção`, `A Iniciar`,
 *       `Concluídas`) + busca por OP, cliente ou peça.
 *     - Grade de cards com clique direto nas etapas (Modelagem, Fundição,
 *       Acabamento, Pintura), modal de criação/edição e visualizador de PDF.
 * =============================================================================
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CalendarDays,
  Loader2,
  LogOut,
  Monitor,
  Plus,
  RefreshCw,
  Search,
  Users,
} from "lucide-react";

import { CardOP } from "../components/CardOP";
import { ModalFeriados } from "../components/ModalFeriados";
import { ModalHistoricoOP } from "../components/ModalHistoricoOP";
import { ModalOP } from "../components/ModalOP";
import { ModalPDF } from "../components/ModalPDF";
import { ModalUsuarios } from "../components/ModalUsuarios";
import { RodapeLGPD } from "../components/RodapeLGPD";
import {
  atualizarEtapaOP,
  conectarStreamPainel,
  excluirOP,
  limparSessao,
  listarOPs,
  obterUsuarioLogado,
} from "../services/api";
import {
  LABELS_STATUS_MACRO,
  type AnexoOP,
  type OrdemProducao,
  type SetorProducao,
  type StatusEtapa,
  type StatusMacro,
} from "../types/op";

type FiltroMacro = "todas" | StatusMacro;

const ABAS_FILTRO: Array<{ valor: FiltroMacro; rotulo: string }> = [
  { valor: "todas", rotulo: "Todas" },
  { valor: "em_producao", rotulo: LABELS_STATUS_MACRO.em_producao },
  { valor: "a_iniciar", rotulo: LABELS_STATUS_MACRO.a_iniciar },
  { valor: "concluida", rotulo: LABELS_STATUS_MACRO.concluida },
];

export function Operacao() {
  const [ops, setOps] = useState<OrdemProducao[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);

  const [filtroMacro, setFiltroMacro] = useState<FiltroMacro>("todas");
  const [busca, setBusca] = useState("");

  // Controle de modais e clique em etapas
  const [modalOPAberto, setModalOPAberto] = useState(false);
  const [opEmEdicao, setOpEmEdicao] = useState<OrdemProducao | null>(null);
  const [anexoEmVisualizacao, setAnexoEmVisualizacao] = useState<AnexoOP | null>(null);
  const [modalFeriadosAberto, setModalFeriadosAberto] = useState(false);
  const [modalUsuariosAberto, setModalUsuariosAberto] = useState(false);
  const [opHistorico, setOpHistorico] = useState<OrdemProducao | null>(null);
  const [atualizandoEtapa, setAtualizandoEtapa] = useState<{
    opId: number;
    setor: SetorProducao;
  } | null>(null);
  const usuario = useMemo(() => obterUsuarioLogado(), []);
  const ehAdmin = usuario?.perfil !== "operador";

  const lidarSair = () => {
    limparSessao();
    window.location.href = "/login";
  };

  const carregarOPs = useCallback(async () => {
    try {
      setErro(null);
      const lista = await listarOPs();
      setOps(lista);
    } catch (err) {
      setErro(
        err instanceof Error ? err.message : "Erro ao carregar Ordens de Produção."
      );
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    carregarOPs();
    // Mantém múltiplas telas de operação sincronizadas em tempo real
    const desconectar = conectarStreamPainel({
      onAtualizacao: () => {
        carregarOPs();
      },
    });
    return desconectar;
  }, [carregarOPs]);

  const opsFiltradas = useMemo(() => {
    const termo = busca.trim().toLowerCase();
    return ops.filter((op) => {
      if (filtroMacro !== "todas" && op.status_macro !== filtroMacro) {
        return false;
      }
      if (!termo) return true;
      const bateCodigo = op.codigo_op.toLowerCase().includes(termo);
      const bateCliente = op.cliente.toLowerCase().includes(termo);
      const bateProduto = op.itens.some((i) => i.produto.toLowerCase().includes(termo));
      return bateCodigo || bateCliente || bateProduto;
    });
  }, [ops, filtroMacro, busca]);

  const contadores = useMemo(() => {
    return {
      todas: ops.length,
      em_producao: ops.filter((o) => o.status_macro === "em_producao").length,
      a_iniciar: ops.filter((o) => o.status_macro === "a_iniciar").length,
      concluida: ops.filter((o) => o.status_macro === "concluida").length,
    };
  }, [ops]);

  const lidarAvancarEtapa = async (
    opId: number,
    setor: SetorProducao,
    novoStatus: StatusEtapa
  ) => {
    try {
      setErro(null);
      setAtualizandoEtapa({ opId, setor });
      const opAtualizada = await atualizarEtapaOP(opId, setor, novoStatus);
      setOps((atual) => atual.map((o) => (o.id === opId ? opAtualizada : o)));
    } catch (err) {
      setErro(
        err instanceof Error ? err.message : "Não foi possível atualizar a etapa."
      );
    } finally {
      setAtualizandoEtapa(null);
    }
  };

  const lidarExcluirOP = async (op: OrdemProducao) => {
    const confirmou = window.confirm(
      `Deseja realmente excluir a ${op.codigo_op} (${op.cliente})?\nOs desenhos em PDF vinculados também serão removidos.`
    );
    if (!confirmou) return;

    try {
      setErro(null);
      await excluirOP(op.id);
      setOps((atual) => atual.filter((o) => o.id !== op.id));
    } catch (err) {
      setErro(
        err instanceof Error ? err.message : "Erro ao excluir Ordem de Produção."
      );
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      {/* Cabeçalho fixo da operação */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-4">
            <img
              src="/logo-sbm.png"
              alt="SBM Fundição"
              className="h-10 w-auto object-contain"
            />
            <div className="h-7 w-px bg-slate-200" />
            <div>
              <h1 className="text-xl font-bold tracking-tight text-slate-900 leading-tight">
                Operação Kanban
              </h1>
              <p className="text-xs font-medium text-slate-600">
                Conde – PB • Clique nas etapas para atualizar o Painel TV em tempo real
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {usuario && (
              <span className="inline-flex min-h-10 items-center rounded-md border border-slate-200 bg-slate-50 px-3 text-xs font-medium text-slate-700">
                {usuario.nome} ({usuario.perfil})
              </span>
            )}

            {ehAdmin && (
              <>
                <button
                  type="button"
                  onClick={() => setModalUsuariosAberto(true)}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
                >
                  <Users className="h-4 w-4 text-slate-600" />
                  Usuários
                </button>
                <button
                  type="button"
                  onClick={() => setModalFeriadosAberto(true)}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
                >
                  <CalendarDays className="h-4 w-4 text-orange-700" />
                  Feriados
                </button>
              </>
            )}

            <a
              href="/tv"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-10 items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
            >
              <Monitor className="h-4 w-4 text-emerald-700" />
              Abrir Painel TV
            </a>

            <button
              type="button"
              onClick={() => {
                setOpEmEdicao(null);
                setModalOPAberto(true);
              }}
              className="inline-flex min-h-10 items-center gap-1.5 rounded-md bg-orange-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-orange-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 focus-visible:ring-offset-2"
            >
              <Plus className="h-4 w-4" />
              Nova OP
            </button>

            <button
              type="button"
              onClick={lidarSair}
              aria-label="Sair do sistema"
              className="inline-flex min-h-10 items-center gap-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-red-50 hover:text-red-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
              title="Sair"
            >
              <LogOut className="h-4 w-4" />
              Sair
            </button>
          </div>
        </div>
      </header>

      {/* Conteúdo Principal */}
      <main className="mx-auto w-full max-w-7xl flex-1 space-y-6 px-4 py-6 sm:px-6">
        {/* Barra de Filtros e Busca (disposição original) */}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            {ABAS_FILTRO.map((aba) => {
              const ativo = filtroMacro === aba.valor;
              return (
                <button
                  key={aba.valor}
                  type="button"
                  onClick={() => setFiltroMacro(aba.valor)}
                  className={`inline-flex min-h-10 items-center gap-2 rounded-md border px-3.5 py-2 text-xs font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 ${
                    ativo
                      ? "border-orange-300 bg-orange-50 text-orange-900"
                      : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <span>{aba.rotulo}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[11px] font-bold tabular-nums ${
                      ativo
                        ? "bg-orange-100 text-orange-900"
                        : "bg-slate-100 text-slate-800"
                    }`}
                  >
                    {contadores[aba.valor]}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2">
            <div className="relative flex-1 sm:w-80">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={busca}
                onChange={(e) => setBusca(e.target.value)}
                aria-label="Buscar por OP, cliente ou peça"
                placeholder="Buscar por OP, cliente ou peça..."
                className="min-h-10 w-full rounded-md border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder-slate-400 focus-visible:border-orange-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
              />
            </div>

            <button
              type="button"
              onClick={carregarOPs}
              aria-label="Recarregar lista de Ordens de Produção"
              className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-md border border-slate-300 bg-white p-2 text-slate-700 transition hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
              title="Recarregar lista"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
          </div>
        </div>

        {erro && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-700">
            {erro}
          </div>
        )}

        {/* Grade de Cards */}
        {carregando ? (
          <div className="flex flex-col items-center justify-center gap-3 py-20 text-slate-500">
            <Loader2 className="h-8 w-8 animate-spin text-orange-600" />
            <p className="text-sm font-medium">Carregando Ordens de Produção...</p>
          </div>
        ) : opsFiltradas.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
            <p className="text-base font-semibold text-slate-700">
              Nenhuma Ordem de Produção encontrada para o filtro atual.
            </p>
            <p className="mt-1 text-sm text-slate-500">
              Clique em &ldquo;+ Nova OP&rdquo; para cadastrar a primeira ordem de produção.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 xl:grid-cols-3">
            {opsFiltradas.map((op) => (
              <CardOP
                key={op.id}
                op={op}
                variante="operacao"
                setorAtualizando={
                  atualizandoEtapa?.opId === op.id ? atualizandoEtapa.setor : null
                }
                onAvancarEtapa={lidarAvancarEtapa}
                onEditar={(opSelecionada) => {
                  setOpEmEdicao(opSelecionada);
                  setModalOPAberto(true);
                }}
                onExcluir={ehAdmin ? lidarExcluirOP : undefined}
                onVisualizarPDF={(anexo) => setAnexoEmVisualizacao(anexo)}
                onVerHistorico={(opSelecionada) => setOpHistorico(opSelecionada)}
              />
            ))}
          </div>
        )}
      </main>

      {/* Modais */}
      <ModalOP
        aberto={modalOPAberto}
        opEmEdicao={opEmEdicao}
        onFechar={() => setModalOPAberto(false)}
        onSalvo={carregarOPs}
        onVisualizarPDF={(anexo) => setAnexoEmVisualizacao(anexo)}
      />

      <ModalPDF
        anexo={anexoEmVisualizacao}
        onFechar={() => setAnexoEmVisualizacao(null)}
      />

      <ModalFeriados
        aberto={modalFeriadosAberto}
        onFechar={() => setModalFeriadosAberto(false)}
        onAtualizado={carregarOPs}
      />

      <ModalUsuarios
        aberto={modalUsuariosAberto}
        usuarioLogadoId={usuario?.id}
        onFechar={() => setModalUsuariosAberto(false)}
      />

      <ModalHistoricoOP
        op={opHistorico}
        onFechar={() => setOpHistorico(null)}
      />

      <RodapeLGPD />
    </div>
  );
}
