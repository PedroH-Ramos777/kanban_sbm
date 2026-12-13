/**
 * =============================================================================
 * components/RodapeLGPD.tsx — Rodapé Institucional e Modal de Privacidade (LGPD)
 * =============================================================================
 */

import { useEffect, useState } from "react";
import { ShieldCheck, X } from "lucide-react";

export function RodapeLGPD() {
  const [modalAberto, setModalAberto] = useState(false);

  useEffect(() => {
    if (!modalAberto) return;
    const lidarTecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") setModalAberto(false);
    };
    window.addEventListener("keydown", lidarTecla);
    return () => window.removeEventListener("keydown", lidarTecla);
  }, [modalAberto]);

  return (
    <>
      <footer className="mt-auto border-t border-slate-200 bg-white px-4 py-3 text-center text-xs text-slate-600">
        <span>SBM Fundição — Conde/PB • Sistema Corporativo de Uso Restrito</span>
        <span className="mx-2 text-slate-300">|</span>
        <button
          type="button"
          onClick={() => setModalAberto(true)}
          className="font-semibold text-slate-700 underline decoration-slate-300 underline-offset-2 transition hover:text-orange-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 rounded px-1"
        >
          Normas Internas e Privacidade
        </button>
      </footer>

      {modalAberto && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
          onClick={() => setModalAberto(false)}
          role="dialog"
          aria-modal="true"
          aria-labelledby="titulo-lgpd"
        >
          <div
            className="w-full max-w-lg overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-5 py-3.5">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-orange-700" />
                <h2 id="titulo-lgpd" className="text-base font-bold text-slate-900">
                  Normas Internas e Privacidade (LGPD)
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setModalAberto(false)}
                aria-label="Fechar normas internas e privacidade"
                className="min-h-10 min-w-10 inline-flex items-center justify-center rounded-md text-slate-600 hover:bg-slate-200 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="space-y-3 p-5 text-sm leading-relaxed text-slate-700">
              <p>
                Este sistema é de uso corporativo exclusivo da{" "}
                <strong>SBM Fundição (Conde – PB)</strong> para controle produtivo de Ordens
                de Produção (OP).
              </p>
              <ul className="list-disc space-y-1.5 pl-5 text-xs text-slate-600">
                <li>
                  <strong>Dados mínimos coletados:</strong> apenas nome, e-mail corporativo e
                  perfil de acesso necessários à autenticação.
                </li>
                <li>
                  <strong>Rastreabilidade produtiva:</strong> criações, edições, avanços de
                  setor e anexos ficam registrados na trilha de auditoria interna com
                  identificação do colaborador responsável.
                </li>
                <li>
                  <strong>Preservação de histórico:</strong> contas desativadas têm o acesso
                  bloqueado imediatamente sem apagar o histórico produtivo das OPs antigas.
                </li>
              </ul>
              <div className="flex justify-end pt-2">
                <button
                  type="button"
                  onClick={() => setModalAberto(false)}
                  className="min-h-10 rounded-md bg-orange-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-orange-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 focus-visible:ring-offset-2"
                >
                  Entendi
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
