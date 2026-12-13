import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";

export default defineConfig({
  base: "/assets/",
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  build: {
    outDir: "assets",
    // Product images also live in this directory.
    emptyOutDir: false,
    rollupOptions: {
      input: "src/main.jsx",
      output: {
        entryFileNames: "store.js",
        assetFileNames(asset) {
          if (asset.name?.endsWith(".css")) return "store.css";
          if (/\.(woff2?|ttf|otf)$/i.test(asset.name)) return "fonts/[name]-[hash][extname]";
          return "[name]-[hash][extname]";
        }
      }
    }
  }
});
