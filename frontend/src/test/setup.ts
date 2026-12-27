// T1: the little of a browser the store reads when it is created (no DOM library: the tests are of
// logic; the e2e tests drive the real page)
const g = globalThis as Record<string, unknown>;
const mem = new Map<string, string>();
g.window ??= globalThis;
g.localStorage ??= {
  getItem: (k: string) => mem.get(k) ?? null, setItem: (k: string, v: string) => { mem.set(k, String(v)); },
  removeItem: (k: string) => { mem.delete(k); }, clear: () => mem.clear(), key: (i: number) => [...mem.keys()][i] ?? null,
  get length() { return mem.size; },
};
(g.window as Record<string, unknown>).matchMedia ??= () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
g.document ??= { documentElement: { style: {}, dataset: {} }, body: {}, addEventListener() {}, removeEventListener() {} };
g.getComputedStyle ??= () => ({ getPropertyValue: () => "", fontFamily: "sans-serif" });

// UR23: the Hebrew words are a chunk loaded on demand in the app; the tests read both languages at once
// (imported here, after the globals above - a static import would be hoisted before them)
await (await import("../i18n")).loadLang("he");
await (await import("../i18n")).loadWords();          // FINB: Ctrl+K's / Help's words, a chunk of their own in the app

// ARCH-3: the operations' cards the app reads at its start (backend/tests/test_operations.py keeps the file as the backend's)
(await import("../operations")).setOperations((await import("./operations.json")).default as never);
