/**
 * =============================================================================
 * playwright.config.ts — Configuração E2E contra Docker (http://localhost)
 * =============================================================================
 * Usa o Microsoft Edge já instalado no Windows (`channel: "msedge"`) e executa
 * em fila (`workers: 1`) para garantir sincronização previsível via SSE.
 * =============================================================================
 */

import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 45_000,
  workers: 1,
  retries: 0,
  use: {
    baseURL: "http://localhost",
    channel: "msedge",
    headless: true,
  },
});
