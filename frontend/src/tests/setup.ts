/**
 * =============================================================================
 * tests/setup.ts — Configuração Global dos Testes (jest-dom + cleanup)
 * =============================================================================
 */

import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Limpa o DOM virtual após cada teste para evitar vazamento entre cenários
afterEach(() => {
  cleanup();
});
