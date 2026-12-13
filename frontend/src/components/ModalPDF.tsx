/**
 * =============================================================================
 * components/ModalPDF.tsx — Visualizador Inline de Desenhos Técnicos (PDF)
 * =============================================================================
 * Responsabilidade:
 *   Exibir o desenho técnico em PDF dentro de um modal limpo na tela
 *   `/operacao`, respeitando o Design System industrial claro.
 * =============================================================================
 */

import { useEffect } from "react";
import { ExternalLink, FileText, X } from "lucide-react";

import { urlVisualizarAnexo } from "../services/api";
import type { AnexoOP } from "../types/op";

interface ModalPDFProps {
  anexo: AnexoOP | null;
  onFechar: () => void;
}

export function ModalPDF({ anexo, onFechar }: ModalPDFProps) {
  useEffect(() => {
    if (!anexo) return;
    const lidarTecla = (evento: KeyboardEvent) => {
      if (evento.key === "Escape") onFechar();
    };
    window.addEventListener("keydown", lidarTecla);
    return () => window.removeEventListener("keydown", lidarTecla);
  }, [anexo, onFechar]);

  if (!anexo) return null;

  const urlPDF = urlVisualizarAnexo(anexo.id);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
      onClick={onFechar}
    >
      <div
        className="flex h-[90vh] w-full max-w-5xl flex-col overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between gap-3 border-b border-slate-200 bg-slate-50 px-5 py-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <FileText className="h-5 w-5 shrink-0 text-orange-600" />
            <h2 className="truncate text-base font-bold text-slate-900">
              {anexo.nome_original}
            </h2>
          </div>

          <div className="flex items-center gap-2">
            <a
              href={urlPDF}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              Abrir em nova aba
            </a>
            <button
              type="button"
              onClick={onFechar}
              aria-label="Fechar visualizador de PDF"
              className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-md p-1.5 text-slate-600 transition hover:bg-slate-200 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
              title="Fechar (ESC)"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        <div className="flex-1 bg-slate-100">
          <iframe
            src={urlPDF}
            title={anexo.nome_original}
            className="h-full w-full border-0"
          />
        </div>
      </div>
    </div>
  );
}
