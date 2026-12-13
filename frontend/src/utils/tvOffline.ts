/**
 * =============================================================================
 * utils/tvOffline.ts — Resiliência Offline e Cálculo Local da TV (Etapa 5)
 * =============================================================================
 * Responsabilidade:
 *   1. Persistir no `localStorage` o último snapshot válido do painel (`/tv`):
 *      lista de OPs, calendário de feriados, limiar de atenção e timestamp ISO.
 *   2. Fazer cache local das logomarcas otimizadas dos clientes (15–35 KB WEBP)
 *      convertendo-as em Data URL (`data:image/webp;base64,...`) no `localStorage`
 *      e também na `Cache API` do navegador quando disponível, impedindo ícones
 *      quebrados durante quedas de internet ou expiração de URL assinada.
 *   3. Espelhar no navegador o cálculo exato de dias úteis e do semáforo de
 *      3 dias úteis ("Em Atenção") de `backend/app/services.py`, garantindo que
 *      os prazos continuem atualizados mesmo se a TV virar a meia-noite offline.
 * =============================================================================
 */

import type { Feriado, OrdemProducao, Semaforo } from "../types/op";

export const CHAVE_CACHE_PAINEL_TV = "sbm_kanban_tv_snapshot_v1";
export const CHAVE_CACHE_LOGOS_TV = "sbm_kanban_tv_logos_v1";
export const NOME_CACHE_API_LOGOS = "sbm-tv-logos-v1";
export const DIAS_UTEIS_ATENCAO_PADRAO = 3;

const UM_DIA_MS = 86_400_000;

export interface SnapshotOfflineTV {
  ordens: OrdemProducao[];
  feriados: Feriado[];
  diasUteisAtencao: number;
  sincronizadoEm: string;
}

// -----------------------------------------------------------------------------
// 1. Persistência Silenciosa do Snapshot de OPs e Feriados (localStorage)
// -----------------------------------------------------------------------------

export function salvarSnapshotTV(snapshot: SnapshotOfflineTV): void {
  try {
    window.localStorage.setItem(CHAVE_CACHE_PAINEL_TV, JSON.stringify(snapshot));
  } catch {
    // Ignora silenciosamente caso o armazenamento esteja bloqueado ou cheio
  }
}

export function carregarSnapshotTV(): SnapshotOfflineTV | null {
  try {
    const bruto = window.localStorage.getItem(CHAVE_CACHE_PAINEL_TV);
    if (!bruto) return null;
    const parsed = JSON.parse(bruto) as Partial<SnapshotOfflineTV>;
    if (!Array.isArray(parsed.ordens)) return null;

    return {
      ordens: parsed.ordens,
      feriados: Array.isArray(parsed.feriados) ? parsed.feriados : [],
      diasUteisAtencao:
        typeof parsed.diasUteisAtencao === "number" && parsed.diasUteisAtencao >= 1
          ? parsed.diasUteisAtencao
          : DIAS_UTEIS_ATENCAO_PADRAO,
      sincronizadoEm:
        typeof parsed.sincronizadoEm === "string"
          ? parsed.sincronizadoEm
          : new Date().toISOString(),
    };
  } catch {
    return null;
  }
}

// -----------------------------------------------------------------------------
// 2. Cache Local de Logomarcas dos Clientes (Data URL + Cache API)
// -----------------------------------------------------------------------------

export function carregarMapaLogosCache(): Record<string, string> {
  try {
    const bruto = window.localStorage.getItem(CHAVE_CACHE_LOGOS_TV);
    if (!bruto) return {};
    const parsed = JSON.parse(bruto);
    if (!parsed || typeof parsed !== "object") return {};

    const mapaLimpo: Record<string, string> = {};
    for (const [chave, valor] of Object.entries(parsed as Record<string, unknown>)) {
      if (typeof valor === "string" && valor.startsWith("data:image/")) {
        mapaLimpo[chave] = valor;
      }
    }
    return mapaLimpo;
  } catch {
    return {};
  }
}

export function salvarMapaLogosCache(mapa: Record<string, string>): void {
  try {
    window.localStorage.setItem(CHAVE_CACHE_LOGOS_TV, JSON.stringify(mapa));
  } catch {
    // Falha silenciosa se exceder quota do navegador
  }
}

/** Converte um Blob de imagem em Data URL base64 compatível com browser e jsdom. */
export function blobParaDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const leitor = new FileReader();
    leitor.onloadend = () => {
      if (typeof leitor.result === "string") {
        resolve(leitor.result);
      } else {
        reject(new Error("Falha ao converter logomarca para Data URL."));
      }
    };
    leitor.onerror = () => reject(leitor.error ?? new Error("Erro de leitura do Blob."));
    leitor.readAsDataURL(blob);
  });
}

/**
 * Baixa e armazena localmente todas as logomarcas presentes nas OPs atuais,
 * removendo entradas antigas de OPs já excluídas ou logomarcas substituídas.
 */
export async function sincronizarCacheLogos(
  ordens: OrdemProducao[],
  mapaAtual: Record<string, string>,
  resolverUrl: (logoUrl: string | null | undefined) => string | null
): Promise<Record<string, string>> {
  const chavesAtivas = new Set<string>();
  for (const op of ordens) {
    if (op.logo_url) {
      chavesAtivas.add(op.logo_url);
    }
  }

  let alterou = false;
  const novoMapa: Record<string, string> = {};

  // Mantém apenas logomarcas que continuam em uso nas OPs atuais
  for (const [chave, dataUrl] of Object.entries(mapaAtual)) {
    if (chavesAtivas.has(chave) && dataUrl.startsWith("data:image/")) {
      novoMapa[chave] = dataUrl;
    } else {
      alterou = true;
    }
  }

  // Faz download apenas das logomarcas novas ou atualizadas (?v=uuid mudou)
  for (const chaveLogo of chavesAtivas) {
    if (novoMapa[chaveLogo]) continue;

    const urlCompleta = resolverUrl(chaveLogo);
    if (!urlCompleta) continue;

    try {
      const resp = await fetch(urlCompleta);
      if (!resp.ok) continue;

      // Salva também na Cache API do navegador quando disponível (HTTPS / localhost)
      if (typeof window !== "undefined" && "caches" in window && window.caches) {
        try {
          const cache = await window.caches.open(NOME_CACHE_API_LOGOS);
          await cache.put(urlCompleta, resp.clone());
        } catch {
          // Segue normalmente usando o snapshot Data URL
        }
      }

      const blob = await resp.blob();
      if (blob.size > 0) {
        const dataUrl = await blobParaDataUrl(blob);
        if (dataUrl.startsWith("data:")) {
          novoMapa[chaveLogo] = dataUrl;
          alterou = true;
        }
      }
    } catch {
      // Se a rede cair durante o download de uma logo, tenta novamente no próximo ciclo
    }
  }

  if (alterou) {
    salvarMapaLogosCache(novoMapa);
    return novoMapa;
  }

  return mapaAtual;
}

// -----------------------------------------------------------------------------
// 3. Cálculo Local de Dias Úteis e Semáforo ("Em Atenção" = 3 dias úteis)
// -----------------------------------------------------------------------------

/** Retorna a data `YYYY-MM-DD` no fuso horário da fábrica (`America/Fortaleza`). */
export function obterDataISOEmFortaleza(dataRef: Date = new Date()): string {
  try {
    const partes = new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Fortaleza",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).formatToParts(dataRef);

    const ano = partes.find((p) => p.type === "year")?.value;
    const mes = partes.find((p) => p.type === "month")?.value;
    const dia = partes.find((p) => p.type === "day")?.value;
    if (ano && mes && dia) {
      return `${ano}-${mes}-${dia}`;
    }
  } catch {
    // Fallback para data local da máquina caso Intl não suporte timeZone no ambiente
  }

  const y = dataRef.getFullYear();
  const m = String(dataRef.getMonth() + 1).padStart(2, "0");
  const d = String(dataRef.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function parseISOUtcMs(dataISO: string): number {
  const [ano, mes, dia] = dataISO.slice(0, 10).split("-").map(Number);
  return Date.UTC(ano, (mes || 1) - 1, dia || 1);
}

function formatarUtcMsISO(ms: number): string {
  const dt = new Date(ms);
  const y = dt.getUTCFullYear();
  const m = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const d = String(dt.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function ehDiaUtilUtc(ms: number, feriadosISO: ReadonlySet<string>): boolean {
  const diaSemana = new Date(ms).getUTCDay(); // 0 = Domingo, 6 = Sábado
  if (diaSemana === 0 || diaSemana === 6) return false;
  return !feriadosISO.has(formatarUtcMsISO(ms));
}

/**
 * Espelho exato de `calcular_dias_uteis` em `backend/app/services.py`:
 *   - `dataEntrega == dataOrigem` -> 0 ("Entrega hoje")
 *   - `dataEntrega > dataOrigem`  -> dias úteis em `(dataOrigem, dataEntrega]`
 *   - `dataEntrega < dataOrigem`  -> `-max(1, diasUteisAtraso)` em `(dataEntrega, dataOrigem]`
 */
export function calcularDiasUteisLocal(
  dataOrigemISO: string,
  dataEntregaISO: string,
  feriadosISO: ReadonlySet<string> = new Set()
): number {
  const origemLimpa = dataOrigemISO.slice(0, 10);
  const entregaLimpa = dataEntregaISO.slice(0, 10);

  if (entregaLimpa === origemLimpa) {
    return 0;
  }

  const origemMs = parseISOUtcMs(origemLimpa);
  const entregaMs = parseISOUtcMs(entregaLimpa);

  if (entregaMs > origemMs) {
    let dias = 0;
    for (let cursor = origemMs + UM_DIA_MS; cursor <= entregaMs; cursor += UM_DIA_MS) {
      if (ehDiaUtilUtc(cursor, feriadosISO)) {
        dias += 1;
      }
    }
    return dias;
  }

  let diasAtraso = 0;
  for (let cursor = entregaMs + UM_DIA_MS; cursor <= origemMs; cursor += UM_DIA_MS) {
    if (ehDiaUtilUtc(cursor, feriadosISO)) {
      diasAtraso += 1;
    }
  }
  return -Math.max(1, diasAtraso);
}

/**
 * Espelho exato de `classificar_semaforo` em `backend/app/services.py`:
 *   - `> limiar` (padrão 3): Verde ("em_dia")
 *   - `1..limiar`:           Amarelo ("atencao")
 *   - `0`:                   Laranja ("hoje" — "Entrega hoje")
 *   - `< 0`:                 Vermelho ("atrasado")
 */
export function classificarSemaforoLocal(
  diasUteis: number,
  limiarAtencao: number = DIAS_UTEIS_ATENCAO_PADRAO
): Semaforo {
  if (diasUteis > limiarAtencao) {
    return {
      nivel: "em_dia",
      cor: "verde",
      texto:
        diasUteis === 1 ? "1 dia útil restante" : `${diasUteis} dias úteis restantes`,
      dias_uteis: diasUteis,
    };
  }

  if (diasUteis >= 1 && diasUteis <= limiarAtencao) {
    return {
      nivel: "atencao",
      cor: "amarelo",
      texto:
        diasUteis === 1 ? "1 dia útil restante" : `${diasUteis} dias úteis restantes`,
      dias_uteis: diasUteis,
    };
  }

  if (diasUteis === 0) {
    return {
      nivel: "hoje",
      cor: "laranja",
      texto: "Entrega hoje",
      dias_uteis: 0,
    };
  }

  const atraso = Math.abs(diasUteis);
  return {
    nivel: "atrasado",
    cor: "vermelho",
    texto: atraso === 1 ? "1 dia útil em atraso" : `${atraso} dias úteis em atraso`,
    dias_uteis: diasUteis,
  };
}

/**
 * Reavalia localmente `dias_uteis_restantes` e `semaforo` de todas as OPs
 * usando a data atual (`YYYY-MM-DD`) e os feriados armazenados em cache.
 */
export function recalcularOrdensLocalmente(
  ordens: OrdemProducao[],
  feriados: Feriado[],
  hojeISO: string,
  limiarAtencao: number = DIAS_UTEIS_ATENCAO_PADRAO
): OrdemProducao[] {
  const conjuntoFeriados = new Set(feriados.map((f) => f.data.slice(0, 10)));

  return ordens.map((op) => {
    const diasUteis = calcularDiasUteisLocal(hojeISO, op.data_entrega, conjuntoFeriados);
    const semaforo = classificarSemaforoLocal(diasUteis, limiarAtencao);
    return {
      ...op,
      dias_uteis_restantes: diasUteis,
      semaforo,
    };
  });
}

/** Formata o horário `HH:MM` da última sincronização para o selo `OFFLINE (última att: HH:MM)`. */
export function formatarHoraSincronizacao(isoString: string | null): string {
  if (!isoString) return "--:--";
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return "--:--";

  try {
    return dt.toLocaleTimeString("pt-BR", {
      timeZone: "America/Fortaleza",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return dt.toLocaleTimeString("pt-BR", {
      hour: "2-digit",
      minute: "2-digit",
    });
  }
}
