import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { cpSync, existsSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";

/* The 3D view (CesiumJS) needs its web workers and a few data files next to the page, under
   /cesium/. They are copied from node_modules into the build - nothing is fetched from the
   internet. Left out: sky / moon textures (switched off in the app) and the celestial data used
   only for space views. */
const CESIUM = join("node_modules", "cesium", "Build", "Cesium");
let outDir = "dist";
const cesiumFiles = (): Plugin => ({
  name: "sv-cesium-files",
  apply: "build",
  configResolved(c) { outDir = c.build.outDir; },          // (into the build's own output folder)
  closeBundle() {
    const out = join(outDir, "cesium");
    for (const part of ["Workers", "ThirdParty", join("Assets", "approximateTerrainHeights.json"), join("Assets", "Images"),
      join("Widgets", "CesiumWidget")]) {
      const src = join(CESIUM, part);
      if (!existsSync(src)) continue;
      mkdirSync(dirname(join(out, part)), { recursive: true });
      cpSync(src, join(out, part), { recursive: true });
    }
  },
});

// `npm run dev`: start the backend first with `python run.py --port 8765 --no-open`.
export default defineConfig({
  plugins: [react({ jsxImportSource: "@jsx" }), cesiumFiles()],
  // The engines the app is built for: offline computers often keep an old Edge WebView2 / Edge /
  // Chrome for years, and code built for newer engines does not even start there (a blank window).
  // Chromium 87 (late 2020) is the floor - run.py checks the same number (MIN_CHROMIUM) and
  // polyfills.ts adds the few newer functions the code and CesiumJS call.
  build: { target: ["es2020", "chrome87", "edge88", "firefox78", "safari14"],
    cssTarget: ["chrome87", "edge88", "firefox78", "safari14"],
    // CC23: the libraries in chunks of their own (cached across versions, the app's own code smaller), and the
    // i18n tables apart from the API code they were bundled with - no chunk over Vite's 500 kB warning
    rollupOptions: { output: { manualChunks(id: string) {
      if (/node_modules[\\/](react|react-dom|scheduler)[\\/]/.test(id)) return "react";
      if (/node_modules[\\/]uplot[\\/]/.test(id)) return "uplot";
      if (/node_modules[\\/]zustand[\\/]/.test(id)) return "react";
      const lang = /[\\/]src[\\/]i18n[\\/](\w+)\.ts$/.exec(id);
      if (lang?.[1] === "commandWords") return undefined;     // FINB: loaded on demand (i18n loadWords), not with the areas
      if (lang) return /^(app|common|files|plots|signals|welcome|templates|index)$/.test(lang[1]) ? "i18n-core" : "i18n-areas";
      return undefined;
    } } } },
  // CesiumJS: its ready-built bundle (its ES sources re-export internals the bundler cannot resolve)
  // (SV_CESIUM_UNMINIFIED=1: its readable build, for profiling)
  resolve: { alias: [{ find: /^@jsx\//, replacement: join(process.cwd(), "src", "jsx") + "/" }, { find: /^cesium$/, replacement: join(process.cwd(), process.env.SV_CESIUM_UNMINIFIED
    ? join("node_modules", "cesium", "Build", "CesiumUnminified") : CESIUM, "index.js") }] },
  // L12: the object names table is in backend/svcore (one file for the app and Python): let the dev server read it
  server: { proxy: { "/api": "http://127.0.0.1:8765" }, fs: { allow: [".."] } },
});
