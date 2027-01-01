/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ command, mode }) => {
  // Mock mode is strictly restricted to dev server (`vite --mode mock`) and can never be enabled in `vite build`.
  const isDevMock = command === "serve" && mode === "mock";

  return {
    plugins: [react()],
    define: {
      __AURA_DEV_MOCK_MODE__: JSON.stringify(isDevMock),
    },
    server: {
      port: 5173,
      proxy: {
        "/v1": {
          target: "http://127.0.0.1:8000",
          changeOrigin: true,
        },
        "/health": {
          target: "http://127.0.0.1:8000",
          changeOrigin: true,
        },
      },
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
      css: true,
    },
  };
});
