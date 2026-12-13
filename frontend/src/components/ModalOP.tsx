/**
 * =============================================================================
 * components/ModalOP.tsx — Formulário de OP + PDF + Logomarca (Ctrl+V) + Histórico
 * =============================================================================
 */

import {
  useEffect,
  useState,
  type ClipboardEvent,
  type DragEvent,
  type FormEvent,
} from "react";
import {
  FileText,
  History,
  Image as ImageIcon,
  Loader2,
  Plus,
  Trash2,
  Upload,
  X,
} from "lucide-react";

import {
  atualizarOP,
  criarOP,
  enviarAnexoPDF,
  enviarLogoOP,
  listarHistoricoOP,
  removerAnexoPDF,
  removerLogoOP,
  resolverUrlLogo,
} from "../services/api";
import type { AnexoOP, HistoricoOP, ItemOP, OrdemProducao } from "../types/op";
import { hojeISO } from "../utils/formatters";

interface ModalOPProps {
  aberto: boolean;
  opEmEdicao: OrdemProducao | null;
  onFechar: () => void;
  onSalvo: () => void;
  onVisualizarPDF: (anexo: AnexoOP) => void;
}

export function ModalOP({
  aberto,
  opEmEdicao,
  onFechar,
  onSalvo,
  onVisualizarPDF,
}: ModalOPProps) {
  const ehEdicao = Boolean(opEmEdicao);

  const [abaAtiva, setAbaAtiva] = useState<"dados" | "historico">("dados");
  const [codigoOP, setCodigoOP] = useState("");
  const [cliente, setCliente] = useState("");
  const [dataPedido, setDataPedido] = useState(hojeISO());
  const [dataEntrega, setDataEntrega] = useState(hojeISO());
  const [observacoes, setObservacoes] = useState("");
  const [itens, setItens] = useState<ItemOP[]>([{ produto: "", quantidade: 1 }]);

  const [anexosExistentes, setAnexosExistentes] = useState<AnexoOP[]>([]);
  const [novosArquivosPDF, setNovosArquivosPDF] = useState<File[]>([]);

  // Logomarca do cliente (nomenclatura da tampa)
  const [arquivoLogoNovo, setArquivoLogoNovo] = useState<File | null>(null);
  const [previewLogoLocal, setPreviewLogoLocal] = useState<string | null>(null);
  const [logoExistenteUrl, setLogoExistenteUrl] = useState<string | null>(null);
  const [removerLogoExistente, setRemoverLogoExistente] = useState(false);

  // Aba de Histórico dentro do modal de edição
  const [historico, setHistorico] = useState<HistoricoOP[]>([]);
  const [carregandoHistorico, setCarregandoHistorico] = useState(false);

  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (!aberto) return;
    setAbaAtiva("dados");
    setErro(null);
    setNovosArquivosPDF([]);
    setArquivoLogoNovo(null);
    setPreviewLogoLocal(null);
    setRemoverLogoExistente(false);

    if (opEmEdicao) {
      setCodigoOP(opEmEdicao.codigo_op);
      setCliente(opEmEdicao.cliente);
      setDataPedido(opEmEdicao.data_pedido);
      setDataEntrega(opEmEdicao.data_entrega);
      setObservacoes(opEmEdicao.observacoes ?? "");
      setItens(
        opEmEdicao.itens.length > 0
          ? opEmEdicao.itens.map((i) => ({ produto: i.produto, quantidade: i.quantidade }))
          : [{ produto: "", quantidade: 1 }]
      );
      setAnexosExistentes(opEmEdicao.anexos);
      setLogoExistenteUrl(resolverUrlLogo(opEmEdicao.logo_url));
    } else {
      const hoje = hojeISO();
      setCodigoOP("");
      setCliente("");
      setDataPedido(hoje);
      setDataEntrega(hoje);
      setObservacoes("");
      setItens([{ produto: "", quantidade: 1 }]);
      setAnexosExistentes([]);
      setLogoExistenteUrl(null);
    }
  }, [aberto, opEmEdicao]);

  // Libera ObjectURL criada para preview local de imagem
  useEffect(() => {
    if (!arquivoLogoNovo) {
      setPreviewLogoLocal(null);
      return;
    }
    const url = URL.createObjectURL(arquivoLogoNovo);
    setPreviewLogoLocal(url);
    return () => URL.revokeObjectURL(url);
  }, [arquivoLogoNovo]);

  // Carrega histórico ao abrir a aba Histórico
  useEffect(() => {
    if (!aberto || !opEmEdicao || abaAtiva !== "historico") return;
    let ativo = true;
    const carregar = async () => {
      try {
        setCarregandoHistorico(true);
        const lista = await listarHistoricoOP(opEmEdicao.id);
        if (ativo) setHistorico(lista);
      } catch (err) {
        if (ativo) {
          setErro(err instanceof Error ? err.message : "Erro ao carregar histórico.");
        }
      } finally {
        if (ativo) setCarregandoHistorico(false);
      }
    };
    carregar();
    return () => {
      ativo = false;
    };
  }, [aberto, opEmEdicao, abaAtiva]);

  useEffect(() => {
    if (!aberto) return;
    const lidarTecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") onFechar();
    };
    window.addEventListener("keydown", lidarTecla);
    return () => window.removeEventListener("keydown", lidarTecla);
  }, [aberto, onFechar]);

  if (!aberto) return null;

  const adicionarItem = () => {
    setItens((atual) => [...atual, { produto: "", quantidade: 1 }]);
  };

  const removerItem = (indice: number) => {
    setItens((atual) => (atual.length > 1 ? atual.filter((_, i) => i !== indice) : atual));
  };

  const atualizarItem = (indice: number, campo: "produto" | "quantidade", valor: string) => {
    setItens((atual) =>
      atual.map((item, i) => {
        if (i !== indice) return item;
        if (campo === "quantidade") {
          const numero = Math.max(1, Number.parseInt(valor || "1", 10) || 1);
          return { ...item, quantidade: numero };
        }
        return { ...item, produto: valor };
      })
    );
  };

  const selecionarLogoArquivo = (arquivo: File | null | undefined) => {
    if (!arquivo) return;
    if (!arquivo.type.startsWith("image/")) {
      setErro("Selecione uma imagem válida (PNG, JPG ou WEBP) para a logomarca.");
      return;
    }
    setErro(null);
    setArquivoLogoNovo(arquivo);
    setRemoverLogoExistente(false);
  };

  // Suporte a Ctrl+V (colar imagem direto da área de transferência no modal)
  const lidarPasteNoModal = (evento: ClipboardEvent<HTMLDivElement>) => {
    const items = evento.clipboardData?.items;
    if (!items) return;
    for (const item of Array.from(items)) {
      if (item.type.startsWith("image/")) {
        const arquivo = item.getAsFile();
        if (arquivo) {
          evento.preventDefault();
          selecionarLogoArquivo(arquivo);
          break;
        }
      }
    }
  };

  const lidarDropLogo = (evento: DragEvent<HTMLDivElement>) => {
    evento.preventDefault();
    const arquivo = evento.dataTransfer.files?.[0];
    selecionarLogoArquivo(arquivo);
  };

  const lidarSelecaoArquivos = (arquivos: FileList | null) => {
    if (!arquivos) return;
    setNovosArquivosPDF((atual) => [...atual, ...Array.from(arquivos)]);
  };

  const removerArquivoDaFila = (indice: number) => {
    setNovosArquivosPDF((atual) => atual.filter((_, i) => i !== indice));
  };

  const lidarRemoverAnexoExistente = async (anexoId: number) => {
    try {
      setErro(null);
      await removerAnexoPDF(anexoId);
      setAnexosExistentes((atual) => atual.filter((a) => a.id !== anexoId));
      onSalvo();
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não foi possível remover o PDF.");
    }
  };

  const lidarSubmit = async (evento: FormEvent) => {
    evento.preventDefault();
    setErro(null);

    const itensValidos = itens
      .map((i) => ({ produto: i.produto.trim(), quantidade: i.quantidade }))
      .filter((i) => i.produto.length > 0);

    if (!cliente.trim()) {
      setErro("Informe o nome do cliente.");
      return;
    }
    if (itensValidos.length === 0) {
      setErro("Adicione pelo menos um produto/peça com nome preenchido.");
      return;
    }

    try {
      setSalvando(true);
      const payload = {
        codigo_op: codigoOP.trim() ? codigoOP.trim().toUpperCase() : null,
        cliente: cliente.trim(),
        data_pedido: dataPedido,
        data_entrega: dataEntrega,
        observacoes: observacoes.trim() ? observacoes.trim() : null,
        itens: itensValidos,
      };

      const opSalva =
        ehEdicao && opEmEdicao
          ? await atualizarOP(opEmEdicao.id, payload)
          : await criarOP(payload);

      for (const arquivo of novosArquivosPDF) {
        await enviarAnexoPDF(opSalva.id, arquivo);
      }

      if (arquivoLogoNovo) {
        await enviarLogoOP(opSalva.id, arquivoLogoNovo);
      } else if (removerLogoExistente && ehEdicao) {
        await removerLogoOP(opSalva.id);
      }

      onSalvo();
      onFechar();
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Erro ao salvar Ordem de Produção.");
    } finally {
      setSalvando(false);
    }
  };

  const urlPreviewAtual =
    previewLogoLocal ?? (!removerLogoExistente ? logoExistenteUrl : null);

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/60 p-4"
      onClick={onFechar}
    >
      <div
        className="flex max-h-[92vh] w-full max-w-3xl flex-col overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg"
        onClick={(e) => e.stopPropagation()}
        onPaste={lidarPasteNoModal}
      >
        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-6 py-4">
          <div className="flex items-center gap-4">
            <h2 className="text-lg font-bold text-slate-900">
              {ehEdicao ? `Editar ${opEmEdicao?.codigo_op}` : "Nova Ordem de Produção (OP)"}
            </h2>
            {ehEdicao && (
              <div className="flex rounded-md border border-slate-200 bg-white p-0.5 text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => setAbaAtiva("dados")}
                  className={`rounded px-2.5 py-1 transition ${
                    abaAtiva === "dados"
                      ? "bg-orange-600 text-white"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Dados e Anexos
                </button>
                <button
                  type="button"
                  onClick={() => setAbaAtiva("historico")}
                  className={`inline-flex items-center gap-1 rounded px-2.5 py-1 transition ${
                    abaAtiva === "historico"
                      ? "bg-orange-600 text-white"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <History className="h-3.5 w-3.5" />
                  Histórico
                </button>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={onFechar}
            aria-label="Fechar modal"
            className="rounded-md p-1.5 text-slate-500 transition hover:bg-slate-200 hover:text-slate-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {abaAtiva === "historico" ? (
          <div className="flex-1 overflow-y-auto p-6">
            {carregandoHistorico ? (
              <div className="flex justify-center py-10 text-slate-500">
                <Loader2 className="h-6 w-6 animate-spin text-orange-600" />
              </div>
            ) : historico.length === 0 ? (
              <p className="py-10 text-center text-sm text-slate-500">
                Nenhuma alteração registrada ainda.
              </p>
            ) : (
              <div className="divide-y divide-slate-200 rounded-lg border border-slate-200">
                {historico.map((h) => (
                  <div key={h.id} className="space-y-1 px-4 py-3 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-bold text-slate-900">
                        {h.acao} • {h.usuario_nome}
                      </span>
                      <span className="text-xs tabular-nums text-slate-500">
                        {new Date(h.criado_em).toLocaleString("pt-BR")}
                      </span>
                    </div>
                    <p className="text-xs text-slate-600">{h.detalhes}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
          <form onSubmit={lidarSubmit} className="flex-1 space-y-5 overflow-y-auto p-6">
            {erro && (
              <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-700">
                {erro}
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Código da OP
                </label>
                <input
                  type="text"
                  value={codigoOP}
                  onChange={(e) => setCodigoOP(e.target.value)}
                  required={ehEdicao}
                  placeholder="Automático (OP-0001)"
                  className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm tabular-nums text-slate-900 placeholder-slate-400 focus:border-orange-500 focus:outline-none"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Cliente *
                </label>
                <input
                  type="text"
                  required
                  value={cliente}
                  onChange={(e) => setCliente(e.target.value)}
                  placeholder="Ex.: Neoenergia / Prefeitura de Conde"
                  className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-orange-500 focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Data do Pedido *
                </label>
                <input
                  type="date"
                  required
                  value={dataPedido}
                  onChange={(e) => setDataPedido(e.target.value)}
                  className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm tabular-nums text-slate-900 focus:border-orange-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Prazo de Entrega *
                </label>
                <input
                  type="date"
                  required
                  value={dataEntrega}
                  onChange={(e) => setDataEntrega(e.target.value)}
                  className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm tabular-nums text-slate-900 focus:border-orange-500 focus:outline-none"
                />
              </div>
            </div>

            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Itens / Peças da OP *
                </label>
                <button
                  type="button"
                  onClick={adicionarItem}
                  className="inline-flex items-center gap-1 rounded border border-orange-200 bg-orange-50 px-2.5 py-1 text-xs font-semibold text-orange-800 transition hover:bg-orange-100"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Adicionar Item
                </button>
              </div>

              <div className="space-y-2">
                {itens.map((item, idx) => (
                  <div key={idx} className="flex items-center gap-2">
                    <input
                      type="text"
                      required
                      value={item.produto}
                      onChange={(e) => atualizarItem(idx, "produto", e.target.value)}
                      placeholder="Ex.: SBM-600 Espuma"
                      className="flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-orange-500 focus:outline-none"
                    />
                    <input
                      type="number"
                      min={1}
                      required
                      value={item.quantidade}
                      onChange={(e) => atualizarItem(idx, "quantidade", e.target.value)}
                      className="w-24 rounded-md border border-slate-300 bg-white px-3 py-2 text-right text-sm tabular-nums text-slate-900 focus:border-orange-500 focus:outline-none"
                      title="Quantidade"
                    />
                    <button
                      type="button"
                      onClick={() => removerItem(idx)}
                      disabled={itens.length <= 1}
                      aria-label={`Remover item ${idx + 1}`}
                      className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-md border border-slate-200 bg-slate-50 p-2 text-slate-600 transition hover:border-red-200 hover:bg-red-50 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 disabled:opacity-40"
                      title="Remover item"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                Observações
              </label>
              <textarea
                rows={2}
                value={observacoes}
                onChange={(e) => setObservacoes(e.target.value)}
                placeholder="Detalhes de acabamento, pintura ou entrega..."
                className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-orange-500 focus:outline-none"
              />
            </div>

            {/* Logomarca do Cliente (Nomenclatura da Tampa) — suporta Ctrl+V e Drag&Drop */}
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={lidarDropLogo}
              className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="block text-xs font-semibold uppercase tracking-wider text-slate-700">
                    Logomarca do Cliente (Nomenclatura da Tampa)
                  </span>
                  <span className="text-[11px] text-slate-500">
                    PNG, JPG ou WEBP (máx. 5 MB) • Você pode clicar, arrastar ou colar com{" "}
                    <strong>Ctrl+V</strong>
                  </span>
                </div>
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100">
                  <ImageIcon className="h-3.5 w-3.5 text-orange-600" />
                  {urlPreviewAtual ? "Substituir" : "Selecionar Imagem"}
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    className="hidden"
                    onChange={(e) => {
                      selecionarLogoArquivo(e.target.files?.[0]);
                      e.target.value = "";
                    }}
                  />
                </label>
              </div>

              {urlPreviewAtual ? (
                <div className="flex items-center justify-between gap-4 rounded-md border border-slate-200 bg-white p-3">
                  <img
                    src={urlPreviewAtual}
                    alt="Preview da logomarca"
                    className="max-h-24 w-auto object-contain"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      setArquivoLogoNovo(null);
                      setRemoverLogoExistente(true);
                    }}
                    className="inline-flex items-center gap-1 rounded border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-semibold text-red-700 hover:bg-red-100"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Remover
                  </button>
                </div>
              ) : (
                <p className="text-xs text-slate-500">
                  Nenhuma logomarca anexada. Opcional: aparecerá à direita nos cards da TV.
                </p>
              )}
            </div>

            {/* Desenhos Técnicos (PDF) */}
            <div className="space-y-2.5 rounded-lg border border-slate-200 bg-slate-50 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Desenhos Técnicos (PDF — máx. 25 MB)
                </span>
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100">
                  <Upload className="h-3.5 w-3.5 text-orange-600" />
                  Selecionar PDF
                  <input
                    type="file"
                    accept="application/pdf,.pdf"
                    multiple
                    className="hidden"
                    onChange={(e) => {
                      lidarSelecaoArquivos(e.target.files);
                      e.target.value = "";
                    }}
                  />
                </label>
              </div>

              {anexosExistentes.length > 0 && (
                <div className="space-y-1.5">
                  {anexosExistentes.map((anexo) => (
                    <div
                      key={anexo.id}
                      className="flex items-center justify-between gap-2 rounded border border-slate-200 bg-white px-3 py-2 text-xs"
                    >
                      <button
                        type="button"
                        onClick={() => onVisualizarPDF(anexo)}
                        className="flex min-w-0 items-center gap-2 text-left font-medium text-sky-800 hover:underline"
                      >
                        <FileText className="h-4 w-4 shrink-0 text-orange-600" />
                        <span className="truncate">{anexo.nome_original}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => lidarRemoverAnexoExistente(anexo.id)}
                        className="rounded p-1 text-red-600 hover:bg-red-50"
                        title="Remover anexo salvo"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {novosArquivosPDF.length > 0 && (
                <div className="space-y-1.5">
                  {novosArquivosPDF.map((arq, idx) => (
                    <div
                      key={`${arq.name}-${idx}`}
                      className="flex items-center justify-between gap-2 rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800"
                    >
                      <span className="truncate">Novo para enviar: {arq.name}</span>
                      <button
                        type="button"
                        onClick={() => removerArquivoDaFila(idx)}
                        className="rounded p-1 text-emerald-700 hover:bg-emerald-100"
                        title="Cancelar envio deste PDF"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {anexosExistentes.length === 0 && novosArquivosPDF.length === 0 && (
                <p className="text-xs text-slate-500">Nenhum desenho PDF selecionado.</p>
              )}
            </div>

            <div className="flex items-center justify-end gap-3 border-t border-slate-200 pt-4">
              <button
                type="button"
                onClick={onFechar}
                className="min-h-10 rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
              >
                Cancelar
              </button>
              <button
                type="submit"
                disabled={salvando}
                className="inline-flex min-h-10 items-center gap-2 rounded-md bg-orange-600 px-5 py-2 text-sm font-semibold text-white transition hover:bg-orange-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500 focus-visible:ring-offset-2 disabled:opacity-60"
              >
                {salvando && <Loader2 className="h-4 w-4 animate-spin" />}
                {ehEdicao ? "Salvar Alterações" : "Cadastrar OP"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
