/**
 * =============================================================================
 * vite.config.ts — Configuração do Servidor de Desenvolvimento e Build (Vite)
 * =============================================================================
 * Responsabilidade:
 *   Configurar o React e redirecionar chamadas `/api` durante o desenvolvimento
 *   local (`npm run dev`) para o backend FastAPI na porta 8000.
 *
 * Em produção (Docker), quem faz esse proxy é o Nginx (`frontend/nginx.conf`).
 * =============================================================================
 */

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
