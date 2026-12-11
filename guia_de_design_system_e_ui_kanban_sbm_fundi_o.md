# Design System & Guia de UI — Painel Kanban SBM Fundição

Este documento define as diretrizes visuais, tokens de cor, tipografia e anatomia dos componentes para o frontend em **React + TypeScript + Vite + Tailwind CSS + Lucide Icons**. Ele serve como referência única para construir e replicar o layout limpo e industrial nas rotas `/tv` (Painel de Gestão à Vista) e `/operacao` (Gestão de OPs).

---

## 1. Diretrizes Gerais (Estética Industrial Limpa)

O objetivo é um visual técnico, legível à distância em TVs de 50–55" e livre de exageros visuais.

* **FAÇA (Padrão Obrigatório):**
  * Fundo claro de alto contraste (`#F8FAFC` / `bg-slate-50`) com cards brancos (`#FFFFFF`) e bordas finas bem definidas (`1px solid #E2E8F0`).
  * Cantos levemente arredondados e técnicos (`rounded-lg` para containers/colunas, `rounded-md` para cards e `rounded` para badges).
  * Sombras mínimas (`shadow-xs` ou `shadow-sm`) apenas para separar camadas.
  * Números sempre alinhados com `tabular-nums` (para relógio, KPIs, percentuais e quantidades).
* **NÃO FAÇA (Proibido):**
  * Não usar efeitos *neon*, *glow* (`drop-shadow` colorido) ou *glassmorphism* (`backdrop-blur`).
  * Não usar gradientes roxos/azulados ou fundos escuros futuristas.
  * Não usar bordas excessivamente arredondadas (`rounded-2xl`, `rounded-3xl` ou `rounded-full` em cards).

---

## 2. Paleta de Cores (Tokens Tailwind)

### Base e Superfícies
* **Fundo da Página:** `bg-slate-50` (`#F8FAFC`)
* **Superfície (Header, KPIs, Cards):** `bg-white` (`#FFFFFF`)
* **Borda Padrão:** `border-slate-200` (`#E2E8F0`)
* **Texto Principal:** `text-slate-900` (`#0F172A`)
* **Texto Secundário / Labels:** `text-slate-600` (`#475569`) e `text-slate-500` (`#64748B`)

### Cores Semânticas das Colunas e Status
| Contexto | Fundo Suave (Header/Badge) | Borda | Destaque / Barra Lateral | Texto |
| :--- | :--- | :--- | :--- | :--- |
| **FAZER (A Iniciar)** | `bg-sky-50` | `border-sky-200` | `bg-slate-300` | `text-sky-900` |
| **FAZENDO (Em Produção)** | `bg-orange-50` | `border-orange-200` | `bg-orange-500` | `text-orange-800` |
| **FEITO (Concluído)** | `bg-emerald-50` | `border-emerald-200` | `bg-emerald-500` | `text-emerald-800` |
| **EM ATENÇÃO (1–3 dias)** | `bg-amber-50` | `border-amber-200` | `bg-amber-500` | `text-amber-800` |
| **ATRASADO / AO VIVO** | `bg-red-50` | `border-red-200` | `bg-red-600` | `text-red-600` |
| **PENDENTE (Setor)** | `bg-slate-100` | `border-slate-200` | — | `text-slate-600` |

---

## 3. Tipografia

* **Fonte Principal:** `Inter` ou `Roboto` (sans-serif limpa e geométrica).
* **Hierarquia:**
  * **Título do Painel:** `text-2xl font-bold tracking-tight text-slate-900`
  * **Subtítulo do Painel:** `text-xs font-semibold uppercase tracking-wider text-slate-500`
  * **Relógio (Header):** `text-2xl font-bold tabular-nums text-slate-900`
  * **Números dos KPIs:** `text-3xl font-bold tabular-nums leading-none`
  * **Título da Coluna:** `text-base font-bold uppercase tracking-wide`
  * **Código da OP:** `text-sm font-bold tabular-nums`
  * **Corpo do Card (Cliente/Peças/Entrega):** `text-sm text-slate-700` (labels em `text-slate-500 font-medium`)

---

## 4. Estrutura do Layout (`/tv`)

A tela da TV deve ocupar exatamente `100vh` (`h-screen flex flex-col overflow-hidden bg-slate-50`) sem barra de rolagem global.

### 4.1. Cabeçalho (`Header`)
* **Container:** `bg-white border-b border-slate-200 px-6 py-3 flex items-center justify-between shrink-0`
* **Esquerda:**
  * Logo oficial `SBM Fundição` (`h-11 w-auto object-contain`, salva em `frontend/public/logo-sbm.png`).
  * Bloco de texto ao lado: `Painel de Produção` + subtítulo `KANBAN DE ORDENS DE PRODUÇÃO (OP)`.
* **Direita:**
  * Data por extenso (`Seg, 27 de Jan de 2025`), separador vertical (`h-6 w-px bg-slate-200`), hora atual (`10:24`) e indicador `AO VIVO` com ponto vermelho (`w-2.5 h-2.5 rounded-full bg-red-600`).

### 4.2. Faixa de Indicadores (`KPIBar`)
* **Grid:** `grid grid-cols-5 gap-4 px-6 py-4 shrink-0`
* **Card KPI:** `bg-white border border-slate-200 rounded-lg px-4 py-3 flex items-center gap-4 shadow-xs`
* **Ícones (Lucide React — `w-8 h-8 stroke-[1.75]`):**
  1. **Total de OPs:** `Layers` (`text-slate-700`)
  2. **Em Produção:** `PlayCircle` (`text-slate-700`)
  3. **A Iniciar:** `Clock` (`text-slate-700`)
  4. **Concluídas:** `CheckCircle2` (`text-emerald-600`, número em `text-emerald-600`)
  5. **Atrasadas:** `AlertTriangle` (`text-red-600`, número em `text-red-600`)

### 4.3. Quadro Kanban (`KanbanBoard`)
* **Grid:** `grid grid-cols-3 gap-5 px-6 pb-6 flex-1 min-h-0`
* **Container da Coluna:** `bg-white border border-slate-200 rounded-lg flex flex-col overflow-hidden shadow-xs`
* **Cabeçalho da Coluna:**
  * `px-4 py-2.5 border-b flex items-center justify-between shrink-0`
  * **FAZER:** `bg-sky-50 border-sky-200 text-sky-900` + ícone `ClipboardList` + contador em `bg-sky-100 text-sky-900 px-2 py-0.5 rounded font-bold text-sm`.
  * **FAZENDO:** `bg-orange-50 border-orange-200 text-orange-800` + ícone `Settings` + contador em `bg-orange-100 text-orange-900`.
  * **FEITO:** `bg-emerald-50 border-emerald-200 text-emerald-800` + ícone `CheckCircle2` + contador em `bg-emerald-100 text-emerald-900`.
* **Área dos Cards:** `p-3 flex-1 overflow-y-auto space-y-3 bg-slate-50/40`

---

## 5. Anatomia do Componente `CardOP.tsx`

Cada card representa uma Ordem de Produção e deve seguir rigorosamente esta estrutura:

```tsx
// Estrutura base de classes Tailwind para o CardOP
<article className="bg-white border border-slate-200 rounded-md shadow-xs overflow-hidden flex">
  {/* 1. Barra Lateral Colorida (status macro) */}
  <div className="w-1.5 shrink-0 bg-orange-400" />

  {/* 2. Conteúdo Principal */}
  <div className="p-3.5 flex-1 flex flex-col gap-2.5">
    {/* Linha Superior: Código OP + Barra de Progresso + % + Badge de Prazo */}
    <div className="flex items-center justify-between gap-2">
      <div className="flex items-center gap-2.5 flex-1">
        <span className="px-2 py-0.5 rounded text-sm font-bold tabular-nums bg-orange-50 text-orange-900 border border-orange-200">
          OP-0001
        </span>
        {/* Barra de progresso (visível em FAZENDO e FEITO) */}
        <div className="flex-1 h-2 bg-slate-200 rounded-full overflow-hidden max-w-[140px]">
          <div className="h-full bg-orange-500 rounded-full" style={{ width: '50%' }} />
        </div>
        <span className="text-sm font-bold tabular-nums text-slate-800">50%</span>
      </div>

      {/* Badge de Prazo / Status */}
      <span className="px-2 py-0.5 rounded text-xs font-semibold bg-amber-50 text-amber-800 border border-amber-200 whitespace-nowrap">
        1 dia útil restante
      </span>
    </div>

    {/* Corpo: Cliente, Peças e Entrega */}
    <div className="space-y-1 text-sm">
      <div className="flex items-center gap-2 text-slate-800">
        <Users className="w-4 h-4 text-slate-400 shrink-0" />
        <span className="text-slate-500 font-medium">Cliente:</span>
        <span className="font-semibold truncate">Neoenergia</span>
      </div>
      <div className="flex items-start gap-2 text-slate-800">
        <Box className="w-4 h-4 text-slate-400 shrink-0 mt-0.5" />
        <span className="text-slate-500 font-medium">Peças:</span>
        <span className="text-slate-700 leading-snug">
          SBM-600 Espuma (20 un.), SBM-600 Pluvial (15 un.)
        </span>
      </div>
      <div className="flex items-center gap-2 text-slate-800">
        <Calendar className="w-4 h-4 text-slate-400 shrink-0" />
        <span className="text-slate-500 font-medium">Entrega:</span>
        <span className="font-semibold tabular-nums">14/12/2026</span>
      </div>
    </div>

    {/* Rodapé (obrigatório na coluna FAZENDO): Mini-badges dos 4 setores */}
    <div className="pt-1 flex flex-wrap gap-1.5">
      <span className="px-1.5 py-0.5 rounded text-[11px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
        M: Concluído
      </span>
      <span className="px-1.5 py-0.5 rounded text-[11px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
        F: Concluído
      </span>
      <span className="px-1.5 py-0.5 rounded text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-200">
        A: Em Andamento
      </span>
      <span className="px-1.5 py-0.5 rounded text-[11px] font-semibold bg-slate-100 text-slate-600 border border-slate-200">
        P: Pendente
      </span>
    </div>
  </div>
</article>
```

---

## 6. Adaptação para a Tela de Operação (`/operacao`)

Para manter consistência visual entre as duas telas, a rota `/operacao` deve reutilizar exatamente a mesma paleta, tipografia e componente `CardOP`, adicionando apenas controles interativos:

* **No Header:** Substituir o relógio/AO VIVO por barra de busca (`Buscar OP ou cliente...`), filtro por status e botão primário `+ Nova OP` (`bg-orange-600 hover:bg-orange-700 text-white font-semibold px-4 py-2 rounded-md`).
* **No `CardOP`:**
  * Os mini-badges de setor (`M`, `F`, `A`, `P`) tornam-se clicáveis para alternar rapidamente entre `Pendente` → `Em Andamento` → `Concluído`.
  * Adicionar botão discreto `📄 Ver PDF` (quando houver anexo) para abrir o desenho técnico em modal inline, e ícone de edição (`Pencil`) no canto superior direito.

---

## 7. Prompt Pronto para Usar no Antigravity

Sempre que quiser criar ou refatorar uma tela mantendo este padrão, use o comando abaixo no Antigravity:

> "Siga estritamente o arquivo `DESIGN_SYSTEM.md` na raiz do projeto. Utilize React, TypeScript, Tailwind CSS e Lucide Icons. Mantenha o tema claro industrial (`bg-slate-50`, cards `bg-white`, bordas `border-slate-200`), sem efeitos neon, sem gradientes decorativos e sem bordas excessivamente arredondadas. Reaproveite o componente `CardOP` e a paleta semântica das colunas FAZER (sky), FAZENDO (orange) e FEITO (emerald)."