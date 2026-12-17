import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Proxying /api -> the backend container (not just VITE_API_BASE_URL
// pointing at localhost:8000) is what makes exposing only the frontend
// via ngrok actually work: a remote viewer's browser only ever talks to
// the tunneled origin, and this dev server forwards /api server-side —
// no "localhost:8000" ever gets baked into the client bundle.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    // Vite blocks unrecognized Host headers by default (DNS-rebinding
    // guard) — ngrok's free tier mints a new random subdomain per tunnel
    // restart, so this allowlists the domain suffixes instead of one
    // specific hostname that would go stale on the next tunnel restart.
    allowedHosts: [".ngrok-free.dev", ".ngrok-free.app", ".ngrok.io", ".ngrok.app"],
    proxy: {
      "/api": {
        target: "http://backend:8000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
  },
});
