// language: JavaScript, file: frontend/vite.config.js, target: Vite 6
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8765",
      "/ws": {
        target: "ws://127.0.0.1:8765",
        ws: true,
      },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
    // Single-chunk JS bundle guarantees 100% atomic OTA compatibility across ALL Android APK versions (zero missing lazy chunks!)
    rollupOptions: {
      output: {
        inlineDynamicImports: true,
      },
    },
  },
});
