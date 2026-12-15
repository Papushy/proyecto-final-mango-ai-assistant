/// <reference types="vitest/config" />
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
// @ts-expect-error type error without @types/node package
import process from "node:process";
// @ts-expect-error type error without @types/node package
import { readFileSync } from "node:fs";
// @ts-expect-error type error without @types/node package
import { dirname, resolve } from "node:path";
// @ts-expect-error type error without @types/node package
import { fileURLToPath } from "node:url";

const host = process.env.TAURI_DEV_HOST;
const dpiaSource = resolve(dirname(fileURLToPath(import.meta.url)), "../docs/dpia.md");

function serveRepoDpia(): Plugin {
  const body = () => readFileSync(dpiaSource, "utf8");
  return {
    name: "mango-serve-dpia",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const requestUrl = (req as { url?: string }).url?.split("?")[0];
        if (requestUrl !== "/docs/dpia.md") {
          next();
          return;
        }
        res.setHeader("Content-Type", "text/markdown; charset=utf-8");
        res.end(body());
      });
    },
    generateBundle() {
      this.emitFile({
        type: "asset",
        fileName: "docs/dpia.md",
        source: body(),
      });
    },
  };
}

// https://vite.dev/config/
export default defineConfig(() => ({
  plugins: [react(), serveRepoDpia()],
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },

  // Vite options tailored for Tauri development and only applied in `tauri dev` or `tauri build`
  //
  // 1. prevent Vite from obscuring rust errors
  clearScreen: false,
  // 2. tauri expects a fixed port, fail if that port is not available
  server: {
    port: 1420,
    strictPort: true,
    host: host || false,
    hmr: host
      ? {
          protocol: "ws",
          host,
          port: 1421,
        }
      : undefined,
    watch: {
      // 3. tell Vite to ignore watching `src-tauri`
      ignored: ["**/src-tauri/**"],
    },
  },
}));
