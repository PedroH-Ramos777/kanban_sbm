/**
 * =============================================================================
 * pages/Login.tsx — Tela de Autenticação (/login) — SBM Fundição
 * =============================================================================
 * Responsabilidade:
 *   Autenticar administradores e operadores seguindo o Design System claro
 *   (`bg-slate-50`, card `bg-white`, borda `border-slate-200`, botão laranja).
 * =============================================================================
 */

import { useState, type FormEvent } from "react";
import { Loader2, Lock } from "lucide-react";

import { RodapeLGPD } from "../components/RodapeLGPD";
import { fazerLogin } from "../services/api";

interface LoginProps {
  onLoginSucesso: () => void;
}

export function Login({ onLoginSucesso }: LoginProps) {
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const lidarSubmit = async (evento: FormEvent) => {
    evento.preventDefault();
    setErro(null);
    try {
      setCarregando(true);
      await fazerLogin(email.trim(), senha);
      onLoginSucesso();
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Falha ao autenticar.");
    } finally {
      setCarregando(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <main className="flex flex-1 flex-col items-center justify-center p-4">
        <div className="w-full max-w-md rounded-lg border border-slate-200 bg-white p-8 shadow-xs">
          <div className="mb-6 flex flex-col items-center text-center">
            <img
              src="/logo-sbm.png"
              alt="SBM Fundição"
              className="mb-4 h-14 w-auto object-contain"
            />
            <h1 className="text-xl font-bold tracking-tight text-slate-900">
              Acesso à Operação Kanban
            </h1>
            <p className="mt-1 text-xs font-medium uppercase tracking-wider text-slate-500">
              SBM Fundição • Conde – PB
            </p>
          </div>

          {erro && (
            <div className="mb-4 rounded-md border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm font-medium text-red-700">
              {erro}
            </div>
          )}

          <form onSubmit={lidarSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="email"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600"
              >
                E-mail
              </label>
              <input
                id="email"
                type="email"
                required
                autoFocus
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@sbmfundicao.com.br"
                className="min-h-10 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus-visible:border-orange-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
              />
            </div>

            <div>
              <label
                htmlFor="senha"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600"
              >
                Senha
              </label>
              <input
                id="senha"
                type="password"
                required
                value={senha}
                onChange={(e) => setSenha(e.target.value)}
                placeholder="••••••••"
                className="min-h-10 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus-visible:border-orange-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
              />
            </div>

            <button
              type="submit"
              disabled={carregando}
              className="inline-flex min-h-10 w-full items-center justify-center gap-2 rounded-md bg-orange-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-orange-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 focus-visible:ring-offset-2 disabled:opacity-60"
            >
              {carregando ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Lock className="h-4 w-4" />
              )}
              Entrar
            </button>
          </form>
        </div>
      </main>
      <RodapeLGPD />
    </div>
  );
}
