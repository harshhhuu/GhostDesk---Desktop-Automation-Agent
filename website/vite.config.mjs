import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";

const local = (path) => fileURLToPath(new URL(path, import.meta.url));
export default defineConfig({
  plugins: [tailwindcss()],
  esbuild: { jsx: "automatic" },
  resolve: { alias: { "@": local("./") } },
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  build: {
    outDir: local("./assets/"),
    emptyOutDir: false,
    lib: { entry: local("./prompt.tsx"), name: "GhostDeskPrompt", formats: ["iife"], fileName: () => "prompt.js", cssFileName: "prompt" }
  }
});
