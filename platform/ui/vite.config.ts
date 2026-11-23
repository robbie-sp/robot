import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Core accepts only Host 127.0.0.1:8765 or localhost:8765 and rejects foreign Origins on POST,
// so the proxy rewrites Host (changeOrigin) and sets Origin to Core's own.
const CORE = "http://127.0.0.1:8765";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": { target: CORE, changeOrigin: true, ws: true, headers: { Origin: CORE } },
    },
  },
});
