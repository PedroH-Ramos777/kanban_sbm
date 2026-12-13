/**
 * =============================================================================
 * components/ModalFeriados.tsx — Gestão de Feriados (Conde-PB / PB / Nacionais)
 * =============================================================================
 * Responsabilidade:
 *   Permitir consultar, incluir e excluir feriados mantendo o tema industrial claro.
 * =============================================================================
 */

import { useEffect, useState, type FormEvent } from "react";
import { CalendarDays, Loader2, Plus, Trash2, X } from "lucide-react";

import { cadastrarFeriado, listarFeriados, removerFeriado } from "../services/api";
import type { Feriado } from "../types/op";
import { formatarDataBR } from "../utils/formatters";

interface ModalFeriadosProps {
  aberto: boolean;
  onFechar: () => void;
  onAtualizado: () => void;
}

export function ModalFeriados({ aberto, onFechar, onAtualizado }: ModalFeriadosProps) {
  const [feriados, setFeriados] = useState<Feriado[]>([]);
  const [carregando, setCarregando] = useState(false);
  const [novaData, setNovaData] = useState("");
  const [novaDescricao, setNovaDescricao] = useState("");
  const [erro, setErro] = useState<string | null>(null);

  const carregar = async () => {
    try {
      setCarregando(true);
      setErro(null);
      const dados = await listarFeriados();
      setFeriados(dados);
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Erro ao carregar feriados.");
    } finally {
      setCarregando(false);
    }
  };

  useEffect(() => {
    if (aberto) carregar();
  }, [aberto]);

  useEffect(() => {
    if (!aberto) return;
    const lidarTecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") onFechar();
    };
    window.addEventListener("keydown", lidarTecla);
    return () => window.removeEventListener("keydown", lidarTecla);
  }, [aberto, onFechar]);

  if (!aberto) return null;

  const lidarAdicionar = async (evento: FormEvent) => {
    evento.preventDefault();
    if (!novaData || !novaDescricao.trim()) return;
    try {
      setErro(null);
      await cadastrarFeriado({ data: novaData, descricao: novaDescricao.trim() });
      setNovaData("");
      setNovaDescricao("");
      await carregar();
      onAtualizado();
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não foi possível cadastrar o feriado.");
    }
  };

  const lidarRemover = async (dataISO: string) => {
    try {
      setErro(null);
      await removerFeriado(dataISO);
      await carregar();
      onAtualizado();
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Erro ao remover feriado.");
    }
  };

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/60 p-4"
      onClick={onFechar}
    >
      <div
        className="flex max-h-[88vh] w-full max-w-xl flex-col overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-6 py-4">
          <div className="flex items-center gap-2">
            <CalendarDays className="h-5 w-5 text-orange-600" />
            <h2 className="text-lg font-bold text-slate-900">Calendário de Feriados</h2>
          </div>
          <button
            type="button"
            onClick={onFechar}
            aria-label="Fechar calendário de feriados"
            className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-md p-1.5 text-slate-600 transition hover:bg-slate-200 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-6">
          {erro && (
            <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
              {erro}
            </div>
          )}

          <form onSubmit={lidarAdicionar} className="flex flex-col gap-2 sm:flex-row">
            <input
              type="date"
              required
              value={novaData}
              onChange={(e) => setNovaData(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm tabular-nums text-slate-900 focus:border-orange-500 focus:outline-none"
            />
            <input
              type="text"
              required
              value={novaDescricao}
              onChange={(e) => setNovaDescricao(e.target.value)}
              placeholder="Descrição (ex.: Feriado Municipal Conde-PB)"
              className="flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-orange-500 focus:outline-none"
            />
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1 rounded-md bg-orange-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-orange-700"
            >
              <Plus className="h-4 w-4" />
              Incluir
            </button>
          </form>

          {carregando ? (
            <div className="flex items-center justify-center py-8 text-slate-500">
              <Loader2 className="h-5 w-5 animate-spin" />
            </div>
          ) : (
            <div className="divide-y divide-slate-200 overflow-hidden rounded-lg border border-slate-200 bg-white">
              {feriados.length === 0 ? (
                <p className="p-4 text-center text-sm text-slate-500">
                  Nenhum feriado cadastrado.
                </p>
              ) : (
                feriados.map((f) => (
                  <div
                    key={f.data}
                    className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm"
                  >
                    <div>
                      <span className="mr-3 font-bold tabular-nums text-slate-900">
                        {formatarDataBR(f.data)}
                      </span>
                      <span className="text-slate-600">{f.descricao}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => lidarRemover(f.data)}
                      aria-label={`Remover feriado ${formatarDataBR(f.data)}`}
                      className="inline-flex min-h-10 min-w-10 items-center justify-center rounded p-1.5 text-slate-500 transition hover:bg-red-50 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
                      title="Remover feriado"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
