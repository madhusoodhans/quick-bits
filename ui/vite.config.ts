import { resolve } from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Builds into ../web, which the engine serves at /. Dev: /api and /apps go to the engine ($API, default :8610).
const api = process.env.API || "http://127.0.0.1:8610";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": resolve(__dirname, "src") } },
  base: "./",
  build: { outDir: "../web", emptyOutDir: true, assetsDir: "assets" },
  server: { port: 5188, strictPort: true, proxy: { "/api": api, "/apps": api } },
});
