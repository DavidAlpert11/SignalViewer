/* UG: the docs pages the app shows offline in its docs dialog (GuideDialog.tsx), per language. Vite bundles each one
   into the UI (?raw, a lazy chunk), so every package that carries frontend/dist carries them; run.py's UI_SOURCES lists
   them so a changed page builds the UI again (backend test_launcher.py checks the two lists agree). */
export const GUIDE_PAGES = {
  guide: { title: "menuGuide", en: () => import("../../docs/GUIDE.md?raw"), he: () => import("../../docs/GUIDE.he.md?raw") },
  updates: { title: "upgGuideTitle", en: () => import("../../docs/updates.md?raw"), he: () => import("../../docs/updates.he.md?raw") },
} as const;
