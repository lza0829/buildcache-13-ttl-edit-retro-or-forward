import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 本地直跑前端时把 /api 代理到后端（容器内由 nginx 代理，不走此配置）。
const apiTarget = process.env.VITE_API_TARGET || "http://127.0.0.1:13400";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
    },
  },
  preview: {
    host: true,
    port: 4173,
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
    },
  },
});
