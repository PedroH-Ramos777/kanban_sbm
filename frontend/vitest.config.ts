/**
 * =============================================================================
 * vitest.config.ts — Configuração dos Testes Unitários de UI (Vitest + jsdom)
 * =============================================================================
 * Separado do `vite.config.ts` para não exigir tipos de teste no build Docker.
 * =============================================================================
 */

import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: "./src/tests/setup.ts",
    clearMocks: true,
  },
});
