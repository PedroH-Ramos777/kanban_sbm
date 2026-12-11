/**
 * =============================================================================
 * tailwind.config.js — Tokens Visuais do Design System SBM Fundição
 * =============================================================================
 * Define a sombra mínima `shadow-xs` e a família tipográfica limpa (`Inter` /
 * `Roboto`) exigidas pelo guia de Design System industrial.
 * =============================================================================
 */

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "Roboto", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
      },
      boxShadow: {
        xs: "0 1px 2px 0 rgb(0 0 0 / 0.04)",
      },
    },
  },
  plugins: [],
};
