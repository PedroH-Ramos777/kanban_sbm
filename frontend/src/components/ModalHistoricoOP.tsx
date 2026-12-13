/**
 * =============================================================================
 * components/ModalHistoricoOP.tsx — Trilha de Auditoria da OP (/operacao)
 * =============================================================================
 * Responsabilidade:
 *   Exibir o histórico cronológico de alterações da OP com data/hora em pt-BR,
 *   responsável autenticado e descrição da ação.
 * =============================================================================
 */

import { useEffect, useState } from "react";
import { History, Loader2, X } from "lucide-react";

import { listarHistoricoOP } from "../services/api";
import type { HistoricoOP, OrdemProducao } from "../types/op";

interface ModalHistoricoOPProps {
  op: OrdemProducao | null;
  onFechar: () => void;
}

const ROTULOS_ACAO: Record<string, string> = {
  CRIAR_OP: "OP Criada",
  EDITAR_OP: "OP Editada",
  AVANCAR_ETAPA: "Etapa Atualizada",
  ANEXAR_PDF: "PDF Anexado",
  REMOVER_PDF: "PDF Removido",
  ANEXAR_LOGOMARCA: "Logomarca Anexada",
  REMOVER_LOGOMARCA: "Logomarca Removida",
};

export function ModalHistoricoOP({ op, onFechar }: ModalHistoricoOPProps) {
  const [itens, setItens] = useState<HistoricoOP[]>([]);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (!op) return;
    let ativo = true;
    const carregar = async () => {
      try {
        setCarregando(true);
        setErro(null);
        const dados = await listarHistoricoOP(op.id);
        if (ativo) setItens(dados);
      } catch (err) {
        if (ativo) {
          setErro(err instanceof Error ? err.message : "Erro ao carregar histórico.");
        }
      } finally {
        if (ativo) setCarregando(false);
      }
    };
    carregar();

    const lidarTecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") onFechar();
    };
    window.addEventListener("keydown", lidarTecla);
    return () => {
      ativo = false;
      window.removeEventListener("keydown", lidarTecla);
    };
  }, [op, onFechar]);

  if (!op) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
      onClick={onFechar}
    >
      <div
        className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-6 py-4">
          <div className="flex items-center gap-2">
            <History className="h-5 w-5 text-orange-600" />
            <h2 className="text-lg font-bold text-slate-900">
              Histórico de Alterações — {op.codigo_op}
            </h2>
          </div>
          <button
            type="button"
            onClick={onFechar}
            aria-label="Fechar histórico"
            className="rounded-md p-1.5 text-slate-500 transition hover:bg-slate-200 hover:text-slate-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6">
          {erro && (
            <div className="mb-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
              {erro}
            </div>
          )}

          {carregando ? (
            <div className="flex justify-center py-10 text-slate-500">
              <Loader2 className="h-6 w-6 animate-spin text-orange-600" />
            </div>
          ) : itens.length === 0 ? (
            <p className="py-10 text-center text-sm text-slate-500">
              Nenhum registro de auditoria encontrado para esta OP.
            </p>
          ) : (
            <div className="divide-y divide-slate-200 rounded-lg border border-slate-200">
              {itens.map((item) => (
                <div key={item.id} className="space-y-1 px-4 py-3 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="rounded border border-slate-200 bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-800">
                        {ROTULOS_ACAO[item.acao] ?? item.acao}
                      </span>
                      <span className="text-xs font-semibold text-slate-700">
                        por {item.usuario_nome}
                      </span>
                    </div>
                    <span className="text-xs tabular-nums text-slate-500">
                      {new Date(item.criado_em).toLocaleString("pt-BR")}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">{item.detalhes}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
