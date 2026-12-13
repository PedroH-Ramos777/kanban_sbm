/**
 * =============================================================================
 * components/CardOP.tsx — Card Padrão de Ordem de Produção (/tv e /operacao)
 * =============================================================================
 * Responsabilidade:
 *   Renderizar cada Ordem de Produção seguindo exatamente a anatomia do
 *   Design System industrial claro (`bg-white`, `border-slate-200`, `rounded-md`):
 *     1. Barra lateral colorida pelo status macro (`slate-300`, `orange-500`, `emerald-500`).
 *     2. Topo: Código da OP + Barra de progresso e % (em FAZENDO/FEITO) + Badge de prazo.
 *     3. Corpo: Cliente, Peças (todos os itens sem corte), Entrega e Observações.
 *     4. Rodapé: Badges com o nome completo dos 4 setores (Modelagem, Fundição,
 *        Acabamento e Pintura), onde a cor indica o andamento:
 *          - Cinza   = Pendente
 *          - Laranja = Em Andamento
 *          - Verde   = Concluído
 *        Na tela `/operacao`, os badges são clicáveis para avançar o setor e
 *        há botões discretos para ver PDFs anexados, editar e excluir a OP.
 * =============================================================================
 */

import { useEffect, useState } from "react";
import {
  Box,
  Calendar,
  FileText,
  History,
  Image as ImageIcon,
  Loader2,
  Paperclip,
  Pencil,
  Trash2,
  Users,
} from "lucide-react";

import { resolverUrlLogo } from "../services/api";

import {
  LABELS_STATUS_ETAPA,
  NOMES_SETORES,
  type AnexoOP,
  type OrdemProducao,
  type SetorProducao,
  type StatusEtapa,
} from "../types/op";
import {
  ESTILOS_BADGE_PRAZO,
  ESTILOS_MINI_ETAPA,
  ESTILOS_STATUS_MACRO,
  formatarDataBR,
  proximoStatusEtapa,
} from "../utils/formatters";

interface CardOPProps {
  op: OrdemProducao;
  variante: "tv" | "operacao";
  /** Data URL em cache local na TV para manter a logomarca visível mesmo offline */
  logoSrcOverride?: string | null;
  setorAtualizando?: SetorProducao | null;
  onAvancarEtapa?: (opId: number, setor: SetorProducao, novoStatus: StatusEtapa) => void;
  onEditar?: (op: OrdemProducao) => void;
  onExcluir?: (op: OrdemProducao) => void;
  onVisualizarPDF?: (anexo: AnexoOP) => void;
  onVerHistorico?: (op: OrdemProducao) => void;
}

export function CardOP({
  op,
  variante,
  logoSrcOverride,
  setorAtualizando = null,
  onAvancarEtapa,
  onEditar,
  onExcluir,
  onVisualizarPDF,
  onVerHistorico,
}: CardOPProps) {
  const ehTV = variante === "tv";
  const estiloMacro = ESTILOS_STATUS_MACRO[op.status_macro];
  const ehConcluida = op.status_macro === "concluida";
  const ehEmProducao = op.status_macro === "em_producao";
  const logoUrl = logoSrcOverride ?? resolverUrlLogo(op.logo_url);
  const [erroLogo, setErroLogo] = useState(false);

  useEffect(() => {
    setErroLogo(false);
  }, [logoUrl]);

  const mostrarLogoTV = ehTV && Boolean(logoUrl) && !erroLogo;

  // Conforme o Design System, a barra de progresso aparece em FAZENDO e FEITO
  const mostrarProgresso = ehEmProducao || ehConcluida;

  // Na TV os mini-badges dos setores ficam obrigatórios em FAZENDO (mantendo FAZER e FEITO limpos).
  // Na Operação ficam visíveis em todos os cards para permitir avançar/reverter qualquer OP.
  const mostrarMiniSetores = !ehTV || ehEmProducao;

  // Formata a lista de peças no padrão compacto do guia: "SBM-600 Espuma (20 un.), ..."
  const resumoPecas = op.itens
    .map((item) => `${item.produto} (${item.quantidade} un.)`)
    .join(", ");

  // Texto e estilo do badge de prazo no topo direito
  const classeBadgePrazo = ehConcluida
    ? "bg-emerald-50 text-emerald-800 border-emerald-200"
    : ESTILOS_BADGE_PRAZO[op.semaforo.cor];

  const textoBadgePrazo = ehConcluida
    ? op.data_conclusao
      ? `Concluída ${formatarDataBR(op.data_conclusao)}`
      : "Concluída"
    : op.semaforo.texto;

  return (
    <article className="flex overflow-hidden rounded-md border border-slate-200 bg-white shadow-xs">
      {/* 1. Barra Lateral Colorida (status macro) */}
      <div className={`w-1.5 shrink-0 ${estiloMacro.barraLateral}`} />

      {/* 2. Conteúdo Principal */}
      <div className="flex min-w-0 flex-1 flex-col gap-2.5 p-3.5">
        {ehTV ? (
          /* Cabeçalho compacto do Card na TV (sem botões de ação; quebra linha sem sobrepor em TVs HD) */
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2.5">
              <span
                className={`shrink-0 rounded border px-2 py-0.5 text-sm font-bold tabular-nums ${estiloMacro.badgeCodigo}`}
              >
                {op.codigo_op}
              </span>

              {mostrarProgresso && (
                <div className="flex items-center gap-2">
                  <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-200 sm:w-28">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${estiloMacro.barraProgresso}`}
                      style={{
                        width: `${Math.min(100, Math.max(0, op.avanco_percentual))}%`,
                      }}
                    />
                  </div>
                  <span className="shrink-0 text-sm font-bold tabular-nums text-slate-800">
                    {op.avanco_percentual}%
                  </span>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {op.possui_anexo && (
                <span
                  title="OP possui desenho técnico em PDF"
                  className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold text-slate-600"
                >
                  <Paperclip className="h-3 w-3" />
                  {op.total_anexos > 1 ? `${op.total_anexos} PDFs` : "PDF"}
                </span>
              )}

              <span
                className={`whitespace-nowrap rounded border px-2 py-0.5 text-xs font-semibold ${classeBadgePrazo}`}
              >
                {textoBadgePrazo}
              </span>
            </div>
          </div>
        ) : (
          /* Cabeçalho em 2 linhas na Operação (/operacao): evita sobreposição entre código, prazo, barra de progresso e ícones */
          <div className="flex flex-col gap-2">
            {/* Linha 1: Código da OP (+ selo Logo) à esquerda e ícones de ação à direita */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`shrink-0 rounded border px-2 py-0.5 text-sm font-bold tabular-nums ${estiloMacro.badgeCodigo}`}
                >
                  {op.codigo_op}
                </span>

                {logoUrl && (
                  <span
                    title="OP possui logomarca do cliente"
                    className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[11px] font-medium text-slate-600"
                  >
                    <ImageIcon className="h-3 w-3 text-orange-600" />
                    Logo
                  </span>
                )}
              </div>

              <div className="flex shrink-0 items-center gap-0.5">
                {onVerHistorico && (
                  <button
                    type="button"
                    onClick={() => onVerHistorico(op)}
                    aria-label={`Ver histórico de alterações da ${op.codigo_op}`}
                    className="inline-flex min-h-10 min-w-10 items-center justify-center rounded text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
                    title="Histórico de alterações"
                  >
                    <History className="h-4 w-4" />
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => onEditar?.(op)}
                  aria-label={`Editar ${op.codigo_op}`}
                  className="inline-flex min-h-10 min-w-10 items-center justify-center rounded text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
                  title="Editar OP"
                >
                  <Pencil className="h-4 w-4" />
                </button>
                {onExcluir && (
                  <button
                    type="button"
                    onClick={() => onExcluir(op)}
                    aria-label={`Excluir ${op.codigo_op}`}
                    className="inline-flex min-h-10 min-w-10 items-center justify-center rounded text-slate-500 transition hover:bg-red-50 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
                    title="Excluir OP"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>

            {/* Linha 2: Contagem de prazo à esquerda e barra de progresso + % à direita */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span
                className={`whitespace-nowrap rounded border px-2 py-0.5 text-xs font-semibold ${classeBadgePrazo}`}
              >
                {textoBadgePrazo}
              </span>

              {mostrarProgresso && (
                <div className="flex min-w-[120px] flex-1 items-center justify-end gap-2">
                  <div className="h-2 max-w-[160px] flex-1 overflow-hidden rounded-full bg-slate-200">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${estiloMacro.barraProgresso}`}
                      style={{
                        width: `${Math.min(100, Math.max(0, op.avanco_percentual))}%`,
                      }}
                    />
                  </div>
                  <span className="shrink-0 text-xs font-bold tabular-nums text-slate-800">
                    {op.avanco_percentual}%
                  </span>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Corpo: Cliente, Peças e Entrega (2 colunas na TV quando houver logomarca válida) */}
        <div
          className={
            mostrarLogoTV
              ? "grid grid-cols-5 items-center gap-3"
              : "space-y-1 text-sm"
          }
        >
          <div className={mostrarLogoTV ? "col-span-3 space-y-1 text-sm" : "space-y-1 text-sm"}>
            <div className="flex items-start gap-2 text-slate-800">
              <Users className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
              <span className="shrink-0 font-medium text-slate-500">Cliente:</span>
              <span className="font-semibold text-slate-900 break-words">
                {op.cliente}
              </span>
            </div>

            <div className="flex items-start gap-2 text-slate-800">
              <Box className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
              <span className="shrink-0 font-medium text-slate-500">Peças:</span>
              <span className="leading-snug text-slate-700 break-words">
                {resumoPecas}
              </span>
            </div>

            <div className="flex items-center gap-2 text-slate-800">
              <Calendar className="h-4 w-4 shrink-0 text-slate-400" />
              <span className="font-medium text-slate-500">Entrega:</span>
              <span className="font-semibold tabular-nums text-slate-900">
                {formatarDataBR(op.data_entrega)}
              </span>
            </div>
          </div>

          {mostrarLogoTV && logoUrl && (
            <div className="col-span-2 flex items-center justify-center rounded-lg border border-slate-200 bg-white p-2">
              <img
                src={logoUrl}
                alt={`Logomarca ${op.cliente}`}
                onError={() => setErroLogo(true)}
                className="max-h-28 w-full object-contain"
              />
            </div>
          )}
        </div>

        {/* Observação completa quando preenchida */}
        {op.observacoes && (
          <p className="rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-600 break-words">
            <span className="font-semibold text-slate-700">Obs.: </span>
            {op.observacoes}
          </p>
        )}

        {/* Rodapé: Nome completo dos 4 setores (cor indica Pendente/Em Andamento/Concluído) */}
        {(mostrarMiniSetores || (!ehTV && op.anexos.length > 0)) && (
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            {mostrarMiniSetores && (
              <div className="flex flex-wrap gap-1.5">
                {op.etapas.map((etapa) => {
                  const rotuloSetor = NOMES_SETORES[etapa.setor] ?? etapa.setor;
                  const rotuloStatus = LABELS_STATUS_ETAPA[etapa.status] ?? etapa.status;
                  const classeBadge = ESTILOS_MINI_ETAPA[etapa.status];
                  const carregando = setorAtualizando === etapa.setor;
                  const proximo = proximoStatusEtapa(etapa.status);

                  if (ehTV) {
                    return (
                      <span
                        key={etapa.id}
                        className={`rounded border px-2 py-0.5 text-xs font-semibold ${classeBadge}`}
                        title={`${rotuloSetor}: ${rotuloStatus}`}
                      >
                        {rotuloSetor}
                      </span>
                    );
                  }

                  return (
                    <button
                      key={etapa.id}
                      type="button"
                      disabled={carregando}
                      onClick={() => onAvancarEtapa?.(op.id, etapa.setor, proximo)}
                      title={`${rotuloSetor} (${rotuloStatus}) — clique para mudar para "${LABELS_STATUS_ETAPA[proximo]}"`}
                      className={`inline-flex min-h-10 items-center gap-1 rounded border px-2.5 py-1.5 text-xs font-semibold transition hover:brightness-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 active:scale-[0.98] disabled:opacity-60 ${classeBadge}`}
                    >
                      {carregando && <Loader2 className="h-3 w-3 animate-spin" />}
                      {rotuloSetor}
                    </button>
                  );
                })}
              </div>
            )}

            {/* Botões discretos "Ver PDF" exclusivos de /operacao */}
            {!ehTV && op.anexos.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5">
                {op.anexos.map((anexo, idx) => (
                  <button
                    key={anexo.id}
                    type="button"
                    onClick={() => onVisualizarPDF?.(anexo)}
                    title={`Abrir desenho técnico: ${anexo.nome_original}`}
                    className="inline-flex min-h-10 items-center gap-1.5 rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-800 transition hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
                  >
                    <FileText className="h-3.5 w-3.5 text-orange-700" />
                    {op.anexos.length === 1 ? "Ver PDF" : `PDF ${idx + 1}`}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </article>
  );
}
