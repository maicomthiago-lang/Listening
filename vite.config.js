import {defineConfig} from "vite";
import {resolve} from "node:path";

export default defineConfig({
  root: "static",
  base: "./",
  build: {
    outDir: "../dist",
    emptyOutDir: true,
    rollupOptions: {input: resolve(import.meta.dirname, "static/index.html")},
  },
});
