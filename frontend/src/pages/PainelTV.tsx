/**
 * =============================================================================
 * pages/PainelTV.tsx — Painel Kanban de Gestão à Vista (/tv) — SBM Fundição
 * =============================================================================
 * Responsabilidade:
 *   Tela principal para TV 50–55" no chão de fábrica (Conde / Jacumã), seguindo
 *   estritamente o Design System industrial claro (`bg-slate-50`, cards `bg-white`,
 *   `100vh` sem rolagem global) e a Resiliência Offline da Etapa 5:
 *     1. Cache Local Silencioso: persiste OPs + feriados no `localStorage` e
 *        armazena logomarcas dos clientes localmente (Data URL + Cache API),
 *        exibindo o cache imediatamente durante o Cold Start com aviso discreto
 *        `"Sincronizando servidor..."`.
 *     2. Estratégia Híbrida: SSE para tempo real instantâneo + polling leve
 *        `GET /api/painel` a cada 30s para manter o servidor acordado.
 *     3. Modo Offline Anti-F5 e Cálculo Local: nunca chama `window.location.reload()`,
 *        mantém todos os cards e logomarcas visíveis no cache, altera o selo para
 *        `"OFFLINE (última att: HH:MM)"` (âmbar), reconecta a cada 10s e recalcula
 *        localmente os dias úteis e o alerta de 3 dias úteis ("Em Atenção").
 * =============================================================================
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Clock,
  Layers,
  PlayCircle,
  RefreshCw,
  Settings,
} from "lucide-react";

import { CardOP } from "../components/CardOP";
import {
  conectarStreamPainel,
  obterPainelSnapshot,
  resolverUrlLogo,
} from "../services/api";
import type { Feriado, OrdemProducao } from "../types/op";
import {
  carregarMapaLogosCache,
  carregarSnapshotTV,
  DIAS_UTEIS_ATENCAO_PADRAO,
  formatarHoraSincronizacao,
  obterDataISOEmFortaleza,
  recalcularOrdensLocalmente,
  salvarSnapshotTV,
  sincronizarCacheLogos,
} from "../utils/tvOffline";

// -----------------------------------------------------------------------------
// Parâmetros ajustáveis do Painel TV (50–55") e Resiliência (Etapa 5)
// -----------------------------------------------------------------------------
const MAX_CARDS_POR_COLUNA_TV = 4;
const INTERVALO_CARROSSEL_SEGUNDOS = 12;
export const INTERVALO_POLLING_KEEPALIVE_SEGUNDOS = 30;
export const INTERVALO_RECONEXAO_OFFLINE_SEGUNDOS = 10;

type ModoConexaoTV = "sincronizando" | "ao_vivo" | "offline";

export function PainelTV() {
  const snapshotInicial = useMemo(() => carregarSnapshotTV(), []);

  const [ordensBrutas, setOrdensBrutas] = useState<OrdemProducao[]>(
    () => snapshotInicial?.ordens ?? []
  );
  const [feriados, setFeriados] = useState<Feriado[]>(
    () => snapshotInicial?.feriados ?? []
  );
  const [diasUteisAtencao, setDiasUteisAtencao] = useState<number>(
    () => snapshotInicial?.diasUteisAtencao ?? DIAS_UTEIS_ATENCAO_PADRAO
  );
  const [ultimaSincronizacao, setUltimaSincronizacao] = useState<string | null>(
    () => snapshotInicial?.sincronizadoEm ?? null
  );
  const [logosCache, setLogosCache] = useState<Record<string, string>>(() =>
    carregarMapaLogosCache()
  );
  const [modoConexao, setModoConexao] = useState<ModoConexaoTV>("sincronizando");
  const [tickCarrossel, setTickCarrossel] = useState(0);
  const [agora, setAgora] = useState(() => new Date());

  const sincronizandoRef = useRef(false);
  const montadoRef = useRef(true);
  const logosCacheRef = useRef<Record<string, string>>(logosCache);

  useEffect(() => {
    logosCacheRef.current = logosCache;
  }, [logosCache]);

  useEffect(() => {
    montadoRef.current = true;
    return () => {
      montadoRef.current = false;
    };
  }, []);

  const tvToken = useMemo(
    () => new URLSearchParams(window.location.search).get("k") ?? undefined,
    []
  );

  /**
   * Sincroniza OPs e feriados via `GET /api/painel` sem jamais limpar o estado
   * atual nem recarregar a página (`window.location.reload()`) em caso de falha.
   */
  const sincronizarPainel = useCallback(async () => {
    if (sincronizandoRef.current) return;
    sincronizandoRef.current = true;

    try {
      const dados = await obterPainelSnapshot(tvToken);
      if (!montadoRef.current) return;

      const timestampSync = dados.atualizado_em || new Date().toISOString();
      const limiar =
        typeof dados.dias_uteis_atencao === "number" && dados.dias_uteis_atencao >= 1
          ? dados.dias_uteis_atencao
          : DIAS_UTEIS_ATENCAO_PADRAO;

      setOrdensBrutas(dados.ordens);
      setFeriados(dados.feriados);
      setDiasUteisAtencao(limiar);
      setUltimaSincronizacao(timestampSync);
      setModoConexao("ao_vivo");

      salvarSnapshotTV({
        ordens: dados.ordens,
        feriados: dados.feriados,
        diasUteisAtencao: limiar,
        sincronizadoEm: timestampSync,
      });

      // Atualiza silenciosamente o cache local de logomarcas (Data URL + Cache API)
      void sincronizarCacheLogos(
        dados.ordens,
        logosCacheRef.current,
        resolverUrlLogo
      ).then((novoMapa) => {
        if (montadoRef.current && novoMapa !== logosCacheRef.current) {
          logosCacheRef.current = novoMapa;
          setLogosCache(novoMapa);
        }
      });
    } catch {
      if (montadoRef.current) {
        setModoConexao("offline");
      }
    } finally {
      sincronizandoRef.current = false;
    }
  }, [tvToken]);

  // Carga inicial + stream SSE em tempo real + eventos online/offline do navegador
  useEffect(() => {
    void sincronizarPainel();

    const desconectar = conectarStreamPainel({
      onAtualizacao: () => {
        void sincronizarPainel();
      },
      onStatusConexao: (status) => {
        if (status === "reconectando") {
          // Confirma imediatamente se o servidor caiu; se falhar, entra em modo OFFLINE
          void sincronizarPainel();
        }
      },
      tvToken,
    });

    const lidarOfflineNavegador = () => {
      setModoConexao("offline");
    };

    const lidarOnlineNavegador = () => {
      void sincronizarPainel();
    };

    window.addEventListener("offline", lidarOfflineNavegador);
    window.addEventListener("online", lidarOnlineNavegador);

    return () => {
      desconectar();
      window.removeEventListener("offline", lidarOfflineNavegador);
      window.removeEventListener("online", lidarOnlineNavegador);
    };
  }, [sincronizarPainel, tvToken]);

  // Estratégia híbrida:
  //   - Online (`ao_vivo`): polling leve a cada 30s para manter o Render acordado.
  //   - Offline (`offline`): tentativa automática de reconexão a cada 10s (sem F5).
  useEffect(() => {
    if (modoConexao === "sincronizando") return;

    const intervaloMs =
      modoConexao === "offline"
        ? INTERVALO_RECONEXAO_OFFLINE_SEGUNDOS * 1000
        : INTERVALO_POLLING_KEEPALIVE_SEGUNDOS * 1000;

    const timer = window.setInterval(() => {
      void sincronizarPainel();
    }, intervaloMs);

    return () => window.clearInterval(timer);
  }, [modoConexao, sincronizarPainel]);

  // Relógio atualizado a cada segundo
  useEffect(() => {
    const timerRelogio = window.setInterval(() => setAgora(new Date()), 1000);
    return () => window.clearInterval(timerRelogio);
  }, []);

  // Reavalia localmente no navegador os dias úteis e o alerta de 3 dias úteis ("Em Atenção")
  const hojeISO = useMemo(() => obterDataISOEmFortaleza(agora), [agora]);

  const ordens = useMemo(
    () =>
      recalcularOrdensLocalmente(
        ordensBrutas,
        feriados,
        hojeISO,
        diasUteisAtencao
      ),
    [ordensBrutas, feriados, hojeISO, diasUteisAtencao]
  );

  // Separa as OPs nas 3 colunas do Kanban mantendo atrasadas/urgentes no topo
  const colunas = useMemo(() => {
    const fazer = ordens
      .filter((op) => op.status_macro === "a_iniciar")
      .sort((a, b) => a.data_entrega.localeCompare(b.data_entrega) || a.id - b.id);

    const fazendo = ordens
      .filter((op) => op.status_macro === "em_producao")
      .sort((a, b) => a.data_entrega.localeCompare(b.data_entrega) || a.id - b.id);

    // Concluídas ordenadas da mais recente para a mais antiga
    const feito = ordens
      .filter((op) => op.status_macro === "concluida")
      .sort((a, b) => {
        const dataA = a.data_conclusao ?? a.data_entrega;
        const dataB = b.data_conclusao ?? b.data_entrega;
        return dataB.localeCompare(dataA) || b.id - a.id;
      });

    return { fazer, fazendo, feito };
  }, [ordens]);

  // Calcula KPIs do cabeçalho (atrasadas considera apenas OPs ainda não concluídas)
  const kpis = useMemo(() => {
    const atrasadas = ordens.filter(
      (op) => op.status_macro !== "concluida" && op.semaforo.nivel === "atrasado"
    ).length;

    return {
      total: ordens.length,
      emProducao: colunas.fazendo.length,
      aIniciar: colunas.fazer.length,
      concluidas: colunas.feito.length,
      atrasadas,
    };
  }, [ordens, colunas]);

  // Avança o índice do carrossel automaticamente caso alguma coluna ultrapasse o limite visual
  const precisaCarrossel =
    colunas.fazer.length > MAX_CARDS_POR_COLUNA_TV ||
    colunas.fazendo.length > MAX_CARDS_POR_COLUNA_TV ||
    colunas.feito.length > MAX_CARDS_POR_COLUNA_TV;

  useEffect(() => {
    if (!precisaCarrossel) {
      setTickCarrossel(0);
      return;
    }

    const timer = window.setInterval(() => {
      setTickCarrossel((atual) => atual + 1);
    }, INTERVALO_CARROSSEL_SEGUNDOS * 1000);

    return () => window.clearInterval(timer);
  }, [precisaCarrossel]);

  /** Fatia os cards de uma coluna conforme a página atual do carrossel. */
  const paginarColuna = (lista: OrdemProducao[]) => {
    const totalPaginas = Math.max(1, Math.ceil(lista.length / MAX_CARDS_POR_COLUNA_TV));
    const pagina = totalPaginas > 1 ? tickCarrossel % totalPaginas : 0;
    const inicio = pagina * MAX_CARDS_POR_COLUNA_TV;
    return {
      itens: lista.slice(inicio, inicio + MAX_CARDS_POR_COLUNA_TV),
      paginaAtual: pagina + 1,
      totalPaginas,
    };
  };

  const pagFazer = paginarColuna(colunas.fazer);
  const pagFazendo = paginarColuna(colunas.fazendo);
  const pagFeito = paginarColuna(colunas.feito);

  /** Prioriza a logomarca em cache local (Data URL) para resiliência offline. */
  const resolverLogoCard = useCallback(
    (op: OrdemProducao): string | null => {
      if (!op.logo_url) return null;
      return logosCache[op.logo_url] ?? resolverUrlLogo(op.logo_url);
    },
    [logosCache]
  );

  // Formatação de data/hora conforme Design System
  const horaFormatada = agora.toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
  });
  const dataFormatada = agora.toLocaleDateString("pt-BR", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    year: "numeric",
  });

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-slate-50 text-slate-900">
      {/* 4.1. Cabeçalho (Header) */}
      <header className="flex shrink-0 items-center justify-between border-b border-slate-200 bg-white px-6 py-3">
        {/* Esquerda: Logo oficial SBM Fundição + Título do Painel */}
        <div className="flex items-center gap-4">
          <img
            src="/logo-sbm.png"
            alt="SBM Fundição"
            className="h-11 w-auto object-contain"
          />
          <div className="h-8 w-px bg-slate-200" />
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 leading-tight">
              Painel de Produção
            </h1>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              KANBAN DE ORDENS DE PRODUÇÃO (OP)
            </p>
          </div>
        </div>

        {/* Direita: Data + Separador + Relógio + Indicador de Conexão */}
        <div className="flex items-center gap-4 shrink-0">
          <span className="text-sm font-medium capitalize text-slate-600">
            {dataFormatada}
          </span>

          <div className="h-6 w-px bg-slate-200" />

          <span className="text-2xl font-bold tabular-nums text-slate-900">
            {horaFormatada}
          </span>

          {modoConexao === "sincronizando" && (
            <div
              role="status"
              className="inline-flex items-center gap-2 rounded border border-slate-300 bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700"
            >
              <RefreshCw className="h-3.5 w-3.5 animate-spin text-slate-600" />
              Sincronizando servidor...
            </div>
          )}

          {modoConexao === "ao_vivo" && (
            <div
              role="status"
              className="inline-flex items-center gap-2 rounded border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-bold tracking-wider text-red-700"
            >
              <span className="h-2.5 w-2.5 rounded-full bg-red-600" />
              AO VIVO
            </div>
          )}

          {modoConexao === "offline" && (
            <div
              role="status"
              className="inline-flex items-center gap-2 rounded border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-bold tracking-wide text-amber-900"
            >
              <span className="h-2.5 w-2.5 rounded-full bg-amber-500" />
              {`OFFLINE (última att: ${formatarHoraSincronizacao(ultimaSincronizacao)})`}
            </div>
          )}
        </div>
      </header>

      {/* 4.2. Faixa de Indicadores (KPIBar) */}
      <section className="grid shrink-0 grid-cols-5 gap-4 px-6 py-4">
        {/* 1. Total de OPs */}
        <div className="flex items-center gap-4 rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-xs">
          <Layers className="h-8 w-8 shrink-0 stroke-[1.75] text-slate-700" />
          <div>
            <span className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Total de OPs
            </span>
            <span className="text-3xl font-bold tabular-nums leading-none text-slate-900">
              {kpis.total}
            </span>
          </div>
        </div>

        {/* 2. Em Produção */}
        <div className="flex items-center gap-4 rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-xs">
          <PlayCircle className="h-8 w-8 shrink-0 stroke-[1.75] text-slate-700" />
          <div>
            <span className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Em Produção
            </span>
            <span className="text-3xl font-bold tabular-nums leading-none text-slate-900">
              {kpis.emProducao}
            </span>
          </div>
        </div>

        {/* 3. A Iniciar */}
        <div className="flex items-center gap-4 rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-xs">
          <Clock className="h-8 w-8 shrink-0 stroke-[1.75] text-slate-700" />
          <div>
            <span className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
              A Iniciar
            </span>
            <span className="text-3xl font-bold tabular-nums leading-none text-slate-900">
              {kpis.aIniciar}
            </span>
          </div>
        </div>

        {/* 4. Concluídas */}
        <div className="flex items-center gap-4 rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-xs">
          <CheckCircle2 className="h-8 w-8 shrink-0 stroke-[1.75] text-emerald-600" />
          <div>
            <span className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Concluídas
            </span>
            <span className="text-3xl font-bold tabular-nums leading-none text-emerald-600">
              {kpis.concluidas}
            </span>
          </div>
        </div>

        {/* 5. Atrasadas */}
        <div className="flex items-center gap-4 rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-xs">
          <AlertTriangle className="h-8 w-8 shrink-0 stroke-[1.75] text-red-600" />
          <div>
            <span className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
              Atrasadas
            </span>
            <span className="text-3xl font-bold tabular-nums leading-none text-red-600">
              {kpis.atrasadas}
            </span>
          </div>
        </div>
      </section>

      {/* 4.3. Quadro Kanban (3 Colunas: FAZER, FAZENDO, FEITO) */}
      <main className="grid min-h-0 flex-1 grid-cols-3 gap-5 px-6 pb-6">
        {/* Coluna 1: FAZER (A Iniciar) */}
        <section className="flex flex-col overflow-hidden rounded-lg border border-slate-200 bg-white shadow-xs">
          <div className="flex shrink-0 items-center justify-between border-b border-sky-200 bg-sky-50 px-4 py-2.5 text-sky-900">
            <div className="flex items-center gap-2">
              <ClipboardList className="h-5 w-5" />
              <h2 className="text-base font-bold uppercase tracking-wide">FAZER</h2>
            </div>
            <div className="flex items-center gap-2">
              {pagFazer.totalPaginas > 1 && (
                <span className="text-xs font-semibold tabular-nums text-sky-800">
                  Pág. {pagFazer.paginaAtual}/{pagFazer.totalPaginas}
                </span>
              )}
              <span className="rounded bg-sky-100 px-2 py-0.5 text-sm font-bold tabular-nums text-sky-900">
                {colunas.fazer.length}
              </span>
            </div>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50/40 p-3">
            {pagFazer.itens.length === 0 ? (
              <p className="py-10 text-center text-sm text-slate-400">
                Nenhuma OP aguardando início.
              </p>
            ) : (
              pagFazer.itens.map((op) => (
                <CardOP
                  key={op.id}
                  op={op}
                  variante="tv"
                  logoSrcOverride={resolverLogoCard(op)}
                />
              ))
            )}
          </div>
        </section>

        {/* Coluna 2: FAZENDO (Em Produção) */}
        <section className="flex flex-col overflow-hidden rounded-lg border border-slate-200 bg-white shadow-xs">
          <div className="flex shrink-0 items-center justify-between border-b border-orange-200 bg-orange-50 px-4 py-2.5 text-orange-800">
            <div className="flex items-center gap-2">
              <Settings className="h-5 w-5" />
              <h2 className="text-base font-bold uppercase tracking-wide">FAZENDO</h2>
            </div>
            <div className="flex items-center gap-2">
              {pagFazendo.totalPaginas > 1 && (
                <span className="text-xs font-semibold tabular-nums text-orange-800">
                  Pág. {pagFazendo.paginaAtual}/{pagFazendo.totalPaginas}
                </span>
              )}
              <span className="rounded bg-orange-100 px-2 py-0.5 text-sm font-bold tabular-nums text-orange-900">
                {colunas.fazendo.length}
              </span>
            </div>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50/40 p-3">
            {pagFazendo.itens.length === 0 ? (
              <p className="py-10 text-center text-sm text-slate-400">
                Nenhuma OP em produção no momento.
              </p>
            ) : (
              pagFazendo.itens.map((op) => (
                <CardOP
                  key={op.id}
                  op={op}
                  variante="tv"
                  logoSrcOverride={resolverLogoCard(op)}
                />
              ))
            )}
          </div>
        </section>

        {/* Coluna 3: FEITO (Concluído) */}
        <section className="flex flex-col overflow-hidden rounded-lg border border-slate-200 bg-white shadow-xs">
          <div className="flex shrink-0 items-center justify-between border-b border-emerald-200 bg-emerald-50 px-4 py-2.5 text-emerald-800">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5" />
              <h2 className="text-base font-bold uppercase tracking-wide">FEITO</h2>
            </div>
            <div className="flex items-center gap-2">
              {pagFeito.totalPaginas > 1 && (
                <span className="text-xs font-semibold tabular-nums text-emerald-800">
                  Pág. {pagFeito.paginaAtual}/{pagFeito.totalPaginas}
                </span>
              )}
              <span className="rounded bg-emerald-100 px-2 py-0.5 text-sm font-bold tabular-nums text-emerald-900">
                {colunas.feito.length}
              </span>
            </div>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50/40 p-3">
            {pagFeito.itens.length === 0 ? (
              <p className="py-10 text-center text-sm text-slate-400">
                Nenhuma OP concluída ainda.
              </p>
            ) : (
              pagFeito.itens.map((op) => (
                <CardOP
                  key={op.id}
                  op={op}
                  variante="tv"
                  logoSrcOverride={resolverLogoCard(op)}
                />
              ))
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
