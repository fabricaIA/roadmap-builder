import process from "node:process";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Em dev, encaminha /api para o backend FastAPI (mesma origem no browser →
// cookie de sessão SameSite=Lax funciona e não há CORS no caminho crítico).
// Alvo configurável por VITE_PROXY_TARGET (no docker compose: http://backend:8000).
// https://vite.dev/config/
const proxyTarget = process.env.VITE_PROXY_TARGET || "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": { target: proxyTarget, changeOrigin: true },
    },
  },
});
