import { defineConfig } from "vite";

export default defineConfig({
  server: { proxy: { "/api/azure": "http://127.0.0.1:8765" } },
  preview: { proxy: { "/api/azure": "http://127.0.0.1:8765" } },
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          charts: ["recharts"],
          interface: ["react", "react-dom", "react-router-dom"],
        },
      },
    },
  },
});
