// Vite config for the NYC Stay Lens page.
// `npm run dev` serves the page on http://localhost:5173 with live reload and forwards
// /api/* to the FastAPI server (`make serve`, port 8000). `npm run build` writes web/dist,
// which FastAPI serves at / in the demo, so the demo needs only one server.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": API_URL },
  },
});
