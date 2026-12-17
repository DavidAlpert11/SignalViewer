/* FINB (1.58): what the first paint loads stays small - the modules below are loaded on demand (lazyPreload, import())
   and must not come back into the start-up bundle through a static import. A scan of the static import graph from
   main.tsx (`import type` and `import()` do not count). */
import { describe, expect, it } from "vitest";

const FILES = import.meta.glob(["./**/*.ts", "./**/*.tsx", "!./**/*.test.ts"], { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const LAZY = ["i18n/commandWords.ts", "i18n/he/commandWords.ts", "components/CommandPalette.tsx", "commands.ts", "commandsMenus.ts",
  "howTo.ts", "whatsNew.ts", "guidePages.ts", "components/AboutDialog.tsx", "components/VectorSection.tsx",
  "components/FrfChart.tsx", "vectorOps.ts", "updates.ts", "components/CapabilitiesDialog.tsx"].map((f) => `./${f}`);

function norm(path: string): string {
  const out: string[] = [];
  for (const p of path.split("/")) { if (p === "..") out.pop(); else if (p !== "." && p !== "") out.push(p); }
  return `./${out.join("/")}`;
}
function fileOf(from: string, spec: string): string | null {
  if (!spec.startsWith(".")) return null;
  const base = norm(`${from.slice(0, from.lastIndexOf("/"))}/${spec}`);
  return ["", ".ts", ".tsx", "/index.ts", "/index.tsx"].map((e) => base + e).find((f) => f in FILES) ?? null;
}

function staticGraph(entry: string): Set<string> {
  const seen = new Set<string>(), todo = [entry];
  while (todo.length) {
    const f = todo.pop()!;
    if (seen.has(f)) continue;
    seen.add(f);
    const text = FILES[f].replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
    for (const m of text.matchAll(/^\s*(?:import|export)\s+(type\s+)?(?:[^"';]*?\s+from\s+)?["']([^"']+)["']/gm)) {
      if (m[1]) continue;                                   // import type: no code
      const g = fileOf(f, m[2]);
      if (g) todo.push(g);
    }
  }
  return seen;
}

describe("FINB: the start-up bundle", () => {
  it("does not import the parts loaded on demand", () => {
    const graph = staticGraph("./main.tsx");
    expect(graph.size).toBeGreaterThan(100);                  // the scan found the app
    expect(graph.has("./components/PlotView.tsx")).toBe(true);
    expect(LAZY.filter((f) => graph.has(f))).toEqual([]);
  });
});
