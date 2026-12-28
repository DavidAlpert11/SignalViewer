import { beforeAll, describe, expect, it, vi } from "vitest";
// (modules that reach for the page when loaded: not needed to rank or to read the words)
vi.mock("./clip", () => ({ copyForConfluence: vi.fn(), sendToConfluence: vi.fn() }));
import { dictionaries, type Lang } from "./i18n";
import { COMMANDS, entryOf, needKey, rankEntries, type Ctx, type Entry, type Need } from "./commands";
import { useApp, type Plot } from "./store";
import type { RunInfo } from "./api";
import { HOW_TOS, howKey } from "./howTo";
import { WHATS_NEW, whatsNewFor } from "./whatsNew";
import VERSION_PY from "../../backend/app/version.py?raw";

/* DS1: every ability can be found - the registry keeps its words, Ctrl+K finds a command by what a user would type in
   either language, and every menu item is a command (or says why it is not). */

const words = (l: Lang) => (dictionaries[l] ?? dictionaries.en) as Record<string, string>;

describe("DS1 (1): every command has its words in both languages", () => {
  it("a label, keywords and one line of help, en and he; unique ids", () => {
    const missing: string[] = [];
    for (const c of COMMANDS)
      for (const l of ["en", "he"] as const)
        for (const k of [c.labelKey, `kw_${c.id}`, `hp_${c.id}`]) {
          if (typeof k !== "string") { if (!k[l]?.trim() || !c.find?.[l]?.trim() || !c.helpOf?.(l)?.trim()) missing.push(`${l}:${c.id} (its card)`); continue; }   // (ARCH-3)
          if (typeof c.labelKey !== "string") continue;
          if (k !== c.labelKey && (k.startsWith("kw_") ? c.words : c.helpOf)) continue;   // (a formula function: its own words)
          if (!words(l)[k]?.trim()) missing.push(`${l}:${k}`);
        }
    expect(missing).toEqual([]);
    expect(new Set(COMMANDS.map((c) => c.id)).size).toBe(COMMANDS.length);
  });
  it("every need says what to do, in both languages", () => {
    const needs = new Set(COMMANDS.map((c) => c.needs).filter((n): n is Need => !!n));
    for (const n of needs) for (const l of ["en", "he"] as const) expect(words(l)[needKey(n)]?.trim(), `${l}:${n}`).toBeTruthy();
  });
});

/* ------------------------------------------------------------------ the phrases a user types */
const sig = (run: string, name: string) => ({ id: `${run}/${name}`, name });
const RUNS = [
  { id: "a", name: "flight_a.bin", path: "/d/flight_a.bin", format: "bin", tag: "A", color: "#111", signals: ["ATT.Roll", "ATT.Pitch", "ATT.DesRoll", "RCOU.C1", "BARO.Alt", "GPS.Spd", "Mean_Throttle"].map((n) => sig("a", n)) },
  { id: "b", name: "model_b.mat", path: "/d/model_b.mat", format: "mat", tag: "B", color: "#222", signals: ["roll", "pitch", "delay_cmd", "update_rate", "axis_ref"].map((n) => sig("b", n)) },
] as unknown as RunInfo[];
const PLOT = { id: "p1", signals: [{ sig: "a/ATT.Roll" }, { sig: "a/ATT.DesRoll" }] } as unknown as Plot;
const CTX: Ctx = { plot: PLOT, line: null, file: RUNS[0], files: RUNS, sel: [], span: null };

// the phrase, the command it must find in the first three rows - in English and in Hebrew
const PHRASES: [string, string, string][] = [
  ["difference", "הפרש", "sel-sub"], ["subtract", "חיסור", "sel-sub"], ["delete plot", "מחק גרף", "ly-remove-plot"],
  ["remove line", "הסר קו", "line-remove"], ["mean", "ממוצע", "sel-mean"], ["join files", "איחוד קבצים", "mrj-join"],
  ["align time", "יישור זמן", "syncalign"], ["update", "עדכון", "upg-check"], ["what's new", "מה חדש", "whatsnew"],
  ["shortcuts", "קיצורי מקשים", "help"], ["axis limits", "גבולות ציר", "plot-axis"], ["caption", "כיתוב", "plot-caption"],
  ["right axis", "ציר ימני", "line-axis"], ["x axis", "ציר x", "line-asx"], ["histogram", "היסטוגרמה", "mode-hist"],
  ["data quality", "איכות נתונים", "file-quality"], ["rename file", "שינוי שם קובץ", "file-rename"], ["clear plot", "ניקוי גרף", "plot-clear"],
  ["add plot", "הוספת גרף", "plot-add-beside"], ["properties", "מאפיינים", "line-props"],
];

function entries(lang: Lang): Entry[] {
  const out = COMMANDS.map((c) => entryOf(c, lang, CTX)).filter((e): e is Entry => !!e);
  for (const r of RUNS) for (const s of r.signals) out.push({ id: s.id, label: s.name, group: r.name, signal: true, run: () => {} });
  return out;
}
const top3 = (lang: Lang, q: string) => rankEntries(entries(lang), q).slice(0, 3).map((e) => e.id);

describe("DS1 (palette): what a user types finds the command", () => {
  beforeAll(() => { useApp.setState({ runs: RUNS, multi: [], listSel: [] }); });
  for (const lang of ["en", "he"] as const) {
    it(`20 phrases in English and in Hebrew, with the app in ${lang}: the command in the first three rows`, () => {
      const bad: string[] = [];
      for (const [e, h, id] of PHRASES)
        for (const q of [e, h]) { const got = top3(lang, q); if (!got.includes(id)) bad.push(`${q} -> ${got.join(", ")} (want ${id})`); }
      expect(bad).toEqual([]);
    });
  }
  // UAT (acceptance walk): what an engineer typed that found nothing - phrases with small words, the job's habits
  const WALK: [string, string, string][] = [
    ["subtract two signals", "הפרש בין שני אותות", "sel-sub"], ["side by side", "גרף ליד", "plot-add-beside"],
    ["power spectrum", "ספקטרום הספק", "sel-fft"], ["cross correlation", "קורלציה צולבת", "sel-delay"],
    ["gimbal lock", "נעילת גימבל", "vec-compare"], ["find peak", "מצא שיא", "line-find"], ["rising edge", "מעל ערך", "line-find"],
    ["scatter", "פיזור", "line-asx"], ["integrate", "אינטגרציה", "line-create"], ["smooth", "החלקה", "line-change"],
    ["unit conversion", "המרת יחידות", "line-change"], ["zoom out", "תצוגה מלאה", "reset"], ["dark mode", "מצב כהה", "theme"],
    ["goto", "עבור לזמן", "goto-time"], ["statistics", "סטטיסטיקה", "inspector"], ["rename the file", "שנה שם קובץ", "file-rename"],
  ];
  for (const lang of ["en", "he"] as const) {
    it(`UAT: the walk's phrases, with the app in ${lang}`, () => {
      const bad: string[] = [];
      for (const [e, h, id] of WALK)
        for (const q of [e, h]) { const got = top3(lang, q); if (!got.includes(id)) bad.push(`${q} -> ${got.join(", ")} (want ${id})`); }
      expect(bad).toEqual([]);
    });
  }
  // DS2: the round's abilities (the same phrases as e2e test_discoverability.py)
  const ROUND: [string, string, string][] = [
    ["frequency response", "תגובת תדר", "sel-frf"], ["delay", "השהיה", "sel-delay"], ["cross product", "מכפלה וקטורית", "vec-cross"],
    ["compare attitudes", "השוואת זוויות מצב", "vec-compare"], ["unwrap", "unwrap", "fn-unwrap"], ["band-pass", "מעביר פס", "fn-bandpass"],
    ["dead band", "אזור מת", "fn-deadband"], ["go to time", "מעבר לזמן", "goto-time"], ["copy image", "העתקת תמונה", "plot-copyimg"],
    ["same signal", "אותו סיגנל", "line-samefrom"], ["instead", "במקום", "plot-instead"], ["new plot beside", "גרף חדש ליד", "line-tonewplot"],
  ];
  for (const lang of ["en", "he"] as const) {
    it(`the round's abilities in English and in Hebrew, with the app in ${lang}`, () => {
      const bad: string[] = [];
      for (const [e, h, id] of ROUND)
        for (const q of [e, h]) { const got = top3(lang, q); if (!got.includes(id)) bad.push(`${q} -> ${got.join(", ")} (want ${id})`); }
      expect(bad).toEqual([]);
    });
  }
  // NC-7: what a test engineer typed for the averages of a step, and found the Change dialog or nothing
  const NC: [string, string, string][] = [
    ["average", "ממוצע לפני", "before-after"], ["before after", "לפני אחרי", "before-after"], ["average before", "ממוצע אחרי", "before-after"],
    ["statistics between cursors", "סטטיסטיקה בין הסמנים", "inspector"], ["note on span", "הערה על הקטע", "span-note"],
  ];
  for (const lang of ["en", "he"] as const) {
    it(`a person's words for the statistics, with the app in ${lang}`, () => {
      const bad: string[] = [];
      for (const [e, h, id] of NC)
        for (const q of [e, h]) { const got = top3(lang, q); if (!got.includes(id)) bad.push(`${q} -> ${got.join(", ")} (want ${id})`); }
      expect(bad).toEqual([]);
    });
  }
  // H (2026-12-25): what left the first screens is found by the word a person types
  const MOVED: [string, string, string][] = [
    ["refresh", "רענון", "refreshall"], ["reload", "קריאה מחדש", "refreshall"], ["clear", "ניקוי", "clear"], ["live", "חי", "live"],
    ["messages", "הודעות", "messages"], ["runs matrix", "מטריצת ריצות", "matrix"], ["cases", "תיקים", "cases"],
    ["find similar", "חיפוש דומים", "span-similar"], ["state lane", "רצועת מצבים", "line-states"], ["step response", "תגובת מדרגה", "line-step"],
    ["instruments", "מכשירים", "instruments"], ["slope", "שיפוע", "cursor-rates"], ["frequency", "תדירות", "cursor-rates"], ["1/ΔT", "1/ΔT", "cursor-rates"],
    ["link time", "קישור זמן", "link"],
  ];
  for (const lang of ["en", "he"] as const) {
    it(`H: what was folded, with the app in ${lang}`, () => {
      const bad: string[] = [];
      for (const [e, h, id] of MOVED)
        for (const q of [e, h]) { const got = top3(lang, q); if (!got.includes(id)) bad.push(`${q} -> ${got.join(", ")} (want ${id})`); }
      expect(bad).toEqual([]);
    });
  }
  // the sceptical pass of round IV: what a first-time user typed and found nothing (or not this)
  const IV: [string, string, string][] = [
    ["why differ", "למה שונות", "runs-parted"], ["where did they part", "היכן נפרדו", "runs-parted"],
    ["what changed between the runs", "מה השתנה בין הריצות", "runs-parted"], ["report case", "תיק בדוח", "cases"],
  ];
  for (const lang of ["en", "he"] as const) {
    it(`round IV's questions in English and in Hebrew, with the app in ${lang}`, () => {
      const bad: string[] = [];
      for (const [e, h, id] of IV)
        for (const q of [e, h]) { const got = top3(lang, q); if (!got.includes(id)) bad.push(`${q} -> ${got.join(", ")} (want ${id})`); }
      expect(bad).toEqual([]);
    });
  }
  it("commands come before signals; a signal is still found by its letters in order when nothing else matches", () => {
    const r = rankEntries(entries("en"), "update");
    expect(r[0].signal).toBeFalsy();
    expect(r.findIndex((e) => e.id === "b/update_rate")).toBeGreaterThan(r.findIndex((e) => e.id === "upg-check"));
    expect(rankEntries(entries("en"), "atpitch").map((e) => e.id)).toContain("a/ATT.Pitch");     // letters in order
  });
  it("no letters-in-order for commands: 'delay' does not find 'Move plot to tab' or 'Data quality'", () => {
    const r = rankEntries(entries("en"), "delay").map((e) => e.id);
    expect(r).not.toContain("file-quality");
    expect(r[0]).toBe("sel-delay");                 // (DS2: Delay and correlation is a command)
    expect(r).toContain("b/delay_cmd");
  });
  it("FD-1: the areas are found by their names, in either language, first", () => {
    for (const lang of ["en", "he"] as const) {
      for (const q of ["sweeps", "מעטפות ריצה"]) expect(rankEntries(entries(lang), q)[0]?.id, `${lang}:${q}`).toBe("area-sweeps");
      for (const q of ["recordings", "הקלטות"]) expect(rankEntries(entries(lang), q)[0]?.id, `${lang}:${q}`).toBe("area-recordings");
    }
    for (const id of ["area-recordings", "area-sweeps", "report"]) expect(COMMANDS.find((c) => c.id === id)?.everywhere, id).toBe(true);
  });
  it("FD-1: a word a command has whole does not list rows one letter off ('theme' ~ 'them', 'these' in a how-to's sentence)", () => {
    const how: Entry = { id: "how-x", label: "Join files of one recording", group: "How do I…", late: true, more: "How do I… select them, then these are one recording", run: () => {} };
    const r = rankEntries([...entries("en"), how], "theme").map((e) => e.id);
    expect(r[0]).toBe("theme");
    expect(r).not.toContain("how-x");
    // with no command of that word the typo still finds it ("thme")
    expect(rankEntries([how], "thes").map((e) => e.id)).toEqual(["how-x"]);
  });
  it("FD-1: with nothing open, what acts on the open files says so (and is not offered untyped)", () => {
    const none: Ctx = { plot: null, line: null, file: null, files: [], sel: [], span: null };
    for (const id of ["savesession", "exportrec", "retarget-current", "clearall", "live", "refreshall"]) {
      const c = COMMANDS.find((x) => x.id === id)!;
      expect(entryOf(c, "en", none)?.unmet, id).toBe(words("en").need_file);
      expect(entryOf(c, "en", CTX)?.unmet, id).toBeUndefined();
    }
    for (const id of ["open", "opensession", "quickopen", "settings"]) expect(entryOf(COMMANDS.find((x) => x.id === id)!, "en", none)?.unmet, id).toBeUndefined();
  });
  it("an unmet need stays listed, greyed with what it needs; met, it names the signals", () => {
    const e = entries("en").find((x) => x.id === "sel-sub")!;
    expect(e.unmet).toBe("Ctrl-click two signals in the list, or their chips");
    expect(e.label).toBe("A − B (difference)");
    const met = entryOf(COMMANDS.find((c) => c.id === "sel-sub")!, "en", { ...CTX, sel: ["a/ATT.Roll", "a/ATT.Pitch"] })!;
    expect(met.unmet).toBeUndefined();
    expect(met.label).toBe("ATT.Roll − ATT.Pitch");
    expect(entryOf(COMMANDS.find((c) => c.id === "sel-sub")!, "he", CTX)!.unmet).toBe("Ctrl+לחיצה על שני סיגנלים ברשימה, או על השבבים שלהם");
  });
  it("with two signals selected, their operations come before what still needs more", () => {
    const ctx = { ...CTX, sel: ["a/ATT.Roll", "a/ATT.Pitch"] };
    const es = COMMANDS.map((c) => entryOf(c, "he", ctx)).filter((e): e is Entry => !!e);
    expect(rankEntries(es, "הפרש")[0].id).toBe("sel-sub");
    expect(rankEntries(COMMANDS.map((c) => entryOf(c, "en", ctx)).filter((e): e is Entry => !!e), "difference")[0].id).toBe("sel-sub");
  });
  it("pairs inside one file (vx, vy with vx1, vy1: one name difference) are A − B in pairs too (MT6)", () => {
    const v = { id: "v", name: "v.csv", path: "/d/v.csv", format: "csv", tag: "C", color: "#333", signals: ["vx", "vy", "vx1", "vy1"].map((n) => sig("v", n)) };
    useApp.setState({ runs: [...RUNS, v] as unknown as RunInfo[] });
    try {
      const c = COMMANDS.find((x) => x.id === "sel-pairs")!;
      const e = entryOf(c, "en", { ...CTX, sel: ["v/vx", "v/vx1", "v/vy", "v/vy1"] })!;
      expect(e.unmet).toBeUndefined();
      expect(e.label).toBe("Differences in pairs: v* − v*1 (2 pairs)");
      expect(entryOf(c, "en", { ...CTX, sel: ["v/vx", "v/vy"] })!.unmet).toBeTruthy();
    } finally { useApp.setState({ runs: RUNS }); }
  });
  it("the exact label first: what the e2e tests type and press Enter on", () => {
    for (const [q, id] of [["Report", "report"], ["Align time", "syncalign"], ["Check for updates", "upg-check"], ["Settings", "settings"],
      ["Clear everything", "clearall"], ["Undo", "undo"], ["commanded / measured", "sppairs"], ["Link value axes", "linky"]] as const)
      expect(rankEntries(entries("en"), q)[0]?.id, q).toBe(id);
  });
});

/* ------------------------------------------------------------------ (2) every menu item is a command */
// screens whose menus are their own place's (another area, a dialog's own list) - not commands of the Recordings area
const NOT_COMMANDS_FILES: Record<string, string> = {
  "components/ReportScreen.tsx": "the report editor's own menus (the report's commands: areaCommands.ts)",
  "components/ByteView.tsx": "the byte view's own menu (Messages panel)",
  "components/TemplateLibrary.tsx": "the template library's own lists",
  "components/OverviewStrip.tsx": "a row of the strip's own menu (on that row)",
  "components/InvestigatePanel.tsx": "a condition's own menu (on that condition)",
  "components/CaseList.tsx": "a case's own menu (on that case)",
  "components/MessagesPanel.tsx": "the Messages panel's own steps",
  "components/AnalysisPanel.tsx": "the Create signals panel's own lists",
  "components/StructureEditor.tsx": "the structure editor's own lists",
  "components/StreamEditor.tsx": "the stream editor's own lists",
  "components/KeepAreaDialog.tsx": "a dialog's own choice",
  "components/InsSection.tsx": "the Inspector section's own choice",
  "components/HealthRow.tsx": "a health row's own menu",
  "components/CompareSimilarDialog.tsx": "a dialog's own choice",
  "components/ComparePanel.tsx": "the Compare panel's own list",
  "components/TolPropose.tsx": "a part of the Compare panel: Undo on the message of the tolerances it set",
  "components/ChannelCompare.tsx": "the channel comparison's own list",
  "components/AddStream.tsx": "the add-stream dialog's own list",
};
// single labels that are not commands, each with why
const NOT_COMMANDS: Record<string, string> = {
  ancQuatCompare: "the button of a message about a quaternion just made (the command is make-attconv's list: the error angle)",
  anaGoToT: "Ctrl+K's own row for a typed time (the command is goto-time)",
  anbLinkXTab: "the command link (Link X), worded for the menu beside its button",
  menuTour: "the tour (Help) - a walk, not an action to find by name",
  menuExamples: "a list of examples (Help ▸ Examples; each example is also a welcome card)",
  copyErrorDetails: "Help's error details - for a report to the developers",
  menuReportProblem: "Help's report a problem - for the developers",
  menuReleases: "the online Releases page (offline app: What's new is the in-app way)",
  upgMenu: "the same as upg-check (Help's wording)",
  helpUpdates: "Help ▸ Updates - the head of a second list (its rows: upg-check, upg-guide, the Releases page)",
  recentNone: "a greyed note in the Recent list",
  openFiles: "File ▾ > Open files (the open command)",
  recentFiles: "a list of files (Ctrl+P: quick open)",
  saveTemplate: "the tab's Save as a template - Ctrl+K: tplSave",
  cfSendTab: "in Ctrl+K under Confluence… (its second list)",
  clipTab: "in Ctrl+K under Confluence… (its second list)",
  closeOthers: "in Ctrl+K: Clear: the other tabs (clearothertabs)",
  mrfEdit: "an action of fxActions.ts - fxMenuItems gives it its command (fx-edit)",
  mrfRemoveLast: "an action of fxActions.ts - fxMenuItems gives it its command (fx-last)",
  mrfOriginal: "an action of fxActions.ts - fxMenuItems gives it its command (fx-original)",
  mrfEditMade: "an action of fxActions.ts - fxMenuItems gives it its command (fx-made)",
  mrfAlso: "an action of fxActions.ts - its rows carry fx-also (fxMenuItems)",
  alsoFor: "an action of fxActions.ts - fxMenuItems gives it its command (fx-also)",
  ancLagShift: "a button on the Delay result's message (sel-delay)",
  ancLagCopy: "a button on the Delay result's message (sel-delay)",
  rdAddResult: "a button on the Delay result's message (sel-delay): its sentence into the report",
};

// the sources, read as text (Vite's glob: no Node types in the app's TypeScript)
const SOURCES: Record<string, string> = Object.fromEntries(Object.entries({
  ...import.meta.glob("./components/*.tsx", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob(["./quickOps.ts", "./spanActions.ts", "./fxActions.ts", "./lineMenu.ts", "./vectorOps.ts", "./pairOps.ts"], { query: "?raw", import: "default", eager: true }),
} as Record<string, string>).map(([k, v]) => [k.slice(2), v]));

// each menu row - an object literal with a translated label - and whether it names its command (cmd: "id")
function objectAt(src: string, at: number): string {
  let a = at, depth = 0;
  for (; a > 0; a--) { const ch = src[a]; if (ch === "}") depth++; else if (ch === "{") { if (depth === 0) break; depth--; } }
  let b = at; depth = 0;
  for (; b < src.length; b++) { const ch = src[b]; if (ch === "{") depth++; else if (ch === "}") { if (depth === 0) break; depth--; } }
  // the object's own fields only: the nested objects (a submenu's rows) are checked by themselves
  let own = "", d = 0;
  for (const ch of src.slice(a + 1, b)) { if (ch === "{" || ch === "[") d++; else if (ch === "}" || ch === "]") d--; else if (d === 0) own += ch; if (d === 0 && ch !== "}" && ch !== "]") continue; }
  return own;
}
function menuRows(file: string): { key: string; cmd: boolean }[] {
  const src = SOURCES[file];
  return [...src.matchAll(/label: (?:t|tr)\("([A-Za-z0-9_-]+)"/g)].map((m) => ({ key: m[1], cmd: /\b(cmd|heading): /.test(objectAt(src, m.index!)) }));   // (a heading is no command)
}
describe("DS1 (2): every menu item is a registry command, or says why not", () => {
  it("the menus of components/*.tsx and the menu builders: each row carries its cmd, and that command exists", () => {
    const ids = new Set(COMMANDS.map((c) => c.id));
    const files = Object.keys(SOURCES);
    expect(files).toContain("components/PlotView.tsx");
    expect(files).toContain("lineMenu.ts");
    const bad: string[] = [];
    for (const f of files) {
      if (NOT_COMMANDS_FILES[f]) continue;
      for (const r of menuRows(f)) if (!r.cmd && !NOT_COMMANDS[r.key]) bad.push(`${f}: ${r.key} (no cmd)`);
      for (const m of SOURCES[f].matchAll(/\bcmd: "([^"]+)"/g)) if (!ids.has(m[1])) bad.push(`${f}: cmd "${m[1]}" is not in the registry`);
    }
    expect(bad).toEqual([]);
  });
});

/* ------------------------------------------------------------------ (3) How do I…? and What's new point at commands */

describe("DS1 (3, 4): How do I…? and What's new", () => {
  it("every task has its question and steps in both languages, and its command exists", () => {
    const ids = new Set(COMMANDS.map((c) => c.id));
    expect(HOW_TOS.length).toBeGreaterThanOrEqual(30);
    for (const h of HOW_TOS) {
      for (const l of ["en", "he"] as const) for (const k of [howKey(h), howKey(h, true)]) expect(words(l)[k]?.trim(), `${l}:${k}`).toBeTruthy();
      if (h.cmd) expect(ids.has(h.cmd), h.cmd).toBe(true);
    }
  });
  it("every version's lines have their words in both languages, and their commands exist", () => {
    const ids = new Set(COMMANDS.map((c) => c.id));
    for (const w of WHATS_NEW) for (const it of w.items) {
      for (const l of ["en", "he"] as const) expect(words(l)[it.key]?.trim(), `${l}:${it.key}`).toBeTruthy();
      if (it.cmd) expect(ids.has(it.cmd), it.cmd).toBe(true);
    }
  });
  it("the current version has its What's new (sv-release fills it)", () => {
    const v = /__version__\s*=\s*"([^"]+)"/.exec(VERSION_PY)?.[1];
    expect(v).toBeTruthy();
    expect(whatsNewFor(v!), `whatsNew.ts has no entry for ${v}`).toBeTruthy();
  });
});

describe("WC (Hebrew walk): the error between two lines is named as the plot menu names it", () => {
  it("the same signal from two recordings: each with its recording's tag, B − A", () => {
    const runs = [RUNS[0], { ...RUNS[1], signals: [sig("b", "ATT.Roll")] }] as unknown as RunInfo[];
    useApp.setState({ runs, multi: [], listSel: [] });
    const plot = { id: "p2", signals: [{ sig: "a/ATT.Roll" }, { sig: "b/ATT.Roll" }] } as unknown as Plot;
    const e = entryOf(COMMANDS.find((c) => c.id === "plot-error")!, "en", { ...CTX, plot, files: runs });
    useApp.setState({ runs: RUNS });
    expect(e?.label).toContain("ATT.Roll·B − ATT.Roll·A");
  });
});

it("WA: a vector / attitude result is found by its label and by its name (formulas)", () => {
  const items = [{ id: "derived/XKQ_Q_euler321.roll", label: "XKQ_Q → Euler 3-2-1 · roll", group: "derived", more: "XKQ_Q_euler321.roll", signal: true, run: () => {} },
    { id: "a/GPS.Spd", label: "GPS.Spd", group: "anc.csv", more: "", signal: true, run: () => {} }] as unknown as Entry[];
  for (const q of ["Euler 3-2-1 roll", "XKQ_Q_euler321.roll"]) expect(rankEntries(items, q).map((e) => e.id)[0]).toBe("derived/XKQ_Q_euler321.roll");
});
