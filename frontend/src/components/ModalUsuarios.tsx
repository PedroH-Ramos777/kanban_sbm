/**
 * =============================================================================
 * components/ModalUsuarios.tsx — Gestão de Contas (Apenas Admin)
 * =============================================================================
 * Responsabilidade:
 *   Permitir ao administrador listar usuários, criar novas contas (admin ou
 *   operador), redefinir senhas e ativar/desativar acessos sem exclusão física.
 * =============================================================================
 */

import { useEffect, useState, type FormEvent } from "react";
import { KeyRound, Loader2, Plus, UserCheck, UserX, Users, X } from "lucide-react";

import {
  alterarStatusUsuario,
  criarUsuario,
  listarUsuarios,
  redefinirSenhaUsuario,
} from "../services/api";
import type { PerfilUsuario, UsuarioLogado } from "../types/op";

interface ModalUsuariosProps {
  aberto: boolean;
  usuarioLogadoId?: number;
  onFechar: () => void;
}

export function ModalUsuarios({ aberto, usuarioLogadoId, onFechar }: ModalUsuariosProps) {
  const [usuarios, setUsuarios] = useState<UsuarioLogado[]>([]);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [perfil, setPerfil] = useState<PerfilUsuario>("operador");

  const carregar = async () => {
    try {
      setCarregando(true);
      setErro(null);
      const lista = await listarUsuarios();
      setUsuarios(lista);
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Erro ao carregar usuários.");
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

  const lidarCriar = async (evento: FormEvent) => {
    evento.preventDefault();
    try {
      setErro(null);
      await criarUsuario({ nome: nome.trim(), email: email.trim(), senha, perfil });
      setNome("");
      setEmail("");
      setSenha("");
      setPerfil("operador");
      await carregar();
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não foi possível criar o usuário.");
    }
  };

  const lidarToggleStatus = async (u: UsuarioLogado) => {
    try {
      setErro(null);
      await alterarStatusUsuario(u.id, !u.ativo);
      await carregar();
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Erro ao alterar status.");
    }
  };

  const lidarRedefinirSenha = async (u: UsuarioLogado) => {
    const nova = window.prompt(`Nova senha para ${u.nome} (mín. 6 caracteres):`);
    if (!nova || nova.length < 6) return;
    try {
      setErro(null);
      await redefinirSenhaUsuario(u.id, nova);
      window.alert(`Senha de ${u.nome} atualizada.`);
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Erro ao redefinir senha.");
    }
  };

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/60 p-4"
      onClick={onFechar}
    >
      <div
        className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-6 py-4">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-orange-600" />
            <h2 className="text-lg font-bold text-slate-900">Gestão de Usuários</h2>
          </div>
          <button
            type="button"
            onClick={onFechar}
            aria-label="Fechar gestão de usuários"
            className="rounded-md p-1.5 text-slate-500 transition hover:bg-slate-200 hover:text-slate-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-6">
          {erro && (
            <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
              {erro}
            </div>
          )}

          {/* Cadastro de novo usuário */}
          <form
            onSubmit={lidarCriar}
            className="grid grid-cols-1 gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 sm:grid-cols-5"
          >
            <input
              type="text"
              required
              value={nome}
              onChange={(e) => setNome(e.target.value)}
              placeholder="Nome"
              className="rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-orange-500 focus:outline-none"
            />
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="E-mail / Login"
              className="rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-orange-500 focus:outline-none"
            />
            <input
              type="password"
              required
              minLength={6}
              value={senha}
              onChange={(e) => setSenha(e.target.value)}
              placeholder="Senha (6+)"
              className="rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-orange-500 focus:outline-none"
            />
            <select
              value={perfil}
              onChange={(e) => setPerfil(e.target.value as PerfilUsuario)}
              className="rounded-md border border-slate-300 bg-white px-2 py-2 text-xs font-medium text-slate-800 focus:border-orange-500 focus:outline-none"
            >
              <option value="operador">Operador</option>
              <option value="admin">Admin</option>
            </select>
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1 rounded-md bg-orange-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-orange-700"
            >
              <Plus className="h-3.5 w-3.5" />
              Criar
            </button>
          </form>

          {/* Lista de usuários */}
          {carregando ? (
            <div className="flex justify-center py-8 text-slate-500">
              <Loader2 className="h-5 w-5 animate-spin" />
            </div>
          ) : (
            <div className="divide-y divide-slate-200 rounded-lg border border-slate-200">
              {usuarios.map((u) => (
                <div
                  key={u.id}
                  className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
                >
                  <div>
                    <span className="font-bold text-slate-900">{u.nome}</span>
                    <span className="ml-2 text-slate-500">{u.email}</span>
                    <span className="ml-2 rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 font-semibold uppercase text-slate-700">
                      {u.perfil}
                    </span>
                    {!u.ativo && (
                      <span className="ml-2 rounded border border-red-200 bg-red-50 px-1.5 py-0.5 font-semibold text-red-700">
                        Inativo
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => lidarRedefinirSenha(u)}
                      className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-2 py-1 font-medium text-slate-700 hover:bg-slate-100"
                      title="Redefinir senha"
                    >
                      <KeyRound className="h-3.5 w-3.5" />
                      Senha
                    </button>
                    {u.id !== usuarioLogadoId && (
                      <button
                        type="button"
                        onClick={() => lidarToggleStatus(u)}
                        className={`inline-flex items-center gap-1 rounded border px-2 py-1 font-medium ${
                          u.ativo
                            ? "border-red-200 bg-red-50 text-red-700 hover:bg-red-100"
                            : "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                        }`}
                      >
                        {u.ativo ? (
                          <>
                            <UserX className="h-3.5 w-3.5" /> Desativar
                          </>
                        ) : (
                          <>
                            <UserCheck className="h-3.5 w-3.5" /> Ativar
                          </>
                        )}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
