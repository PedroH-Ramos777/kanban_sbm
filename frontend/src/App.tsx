/**
 * =============================================================================
 * App.tsx — Roteamento das Telas (/tv e /operacao)
 * =============================================================================
 * Responsabilidade:
 *   Direcionar o navegador conforme o caminho da URL:
 *     - `/tv`       -> Painel TV em tempo real (modo Kiosk)
 *     - `/operacao` -> Tela de Operação (cadastro, etapas, PDFs e feriados)
 *     - `/`         -> Redireciona para `/operacao`
 * =============================================================================
 */

import { useEffect, useState } from "react";

import { Operacao } from "./pages/Operacao";
import { PainelTV } from "./pages/PainelTV";

export function App() {
  const [caminho, setCaminho] = useState(() => window.location.pathname);

  useEffect(() => {
    if (window.location.pathname === "/") {
      window.history.replaceState(null, "", "/operacao");
      setCaminho("/operacao");
    }

    const lidarPopState = () => {
      setCaminho(window.location.pathname);
    };

    window.addEventListener("popstate", lidarPopState);
    return () => window.removeEventListener("popstate", lidarPopState);
  }, []);

  if (caminho.startsWith("/tv")) {
    return <PainelTV />;
  }

  return <Operacao />;
}

export default App;
