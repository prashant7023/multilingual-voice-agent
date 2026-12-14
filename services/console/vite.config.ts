import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Served by the bank service at /app (services/bank mounts dist/). In development,
// `npm run dev` proxies the API to the bank that `poe phone` or `poe voice` runs on :8001.
const bank = "http://127.0.0.1:8001";

export default defineConfig({
  base: "/app/",
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/console": { target: bank, changeOrigin: false },
      "/demo": { target: bank, changeOrigin: false },
      "/try": { target: bank, changeOrigin: false },
      "/web": { target: "ws://127.0.0.1:8000", ws: true }, // the demo page's audio line, to the agent
    },
  },
  build: { outDir: "dist", emptyOutDir: true, sourcemap: false },
});
