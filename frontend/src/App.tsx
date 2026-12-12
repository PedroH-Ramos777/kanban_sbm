/**
 * =============================================================================
 * App.tsx — Roteamento e Proteção de Rotas (/login, /operacao, /tv)
 * =============================================================================
 */

import { useEffect, useState } from "react";

import { Login } from "./pages/Login";
import { Operacao } from "./pages/Operacao";
import { PainelTV } from "./pages/PainelTV";
import { obterTokenJWT } from "./services/api";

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

  if (caminho.startsWith("/login")) {
    return (
      <Login
        onLoginSucesso={() => {
          window.history.replaceState(null, "", "/operacao");
          setCaminho("/operacao");
        }}
      />
    );
  }

  // Protege /operacao exigindo JWT salvo no navegador
  if (!obterTokenJWT()) {
    window.history.replaceState(null, "", "/login");
    return (
      <Login
        onLoginSucesso={() => {
          window.history.replaceState(null, "", "/operacao");
          setCaminho("/operacao");
        }}
      />
    );
  }

  return <Operacao />;
}

export default App;
