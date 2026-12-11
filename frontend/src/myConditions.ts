/* REV-S2: My conditions - conditions kept in the app's folder (as My places), by signal name, so they hold on any file
   with the names they read; *Save to my conditions*, *Add from my conditions*, and a file to give a colleague. Adding
   one goes through saveCondition (the session: Undo); the library itself is not workspace. */
import { api, type SavedCondition } from "./api";
import { saveCondition } from "./conditions";
import { translate } from "./i18n";
import { pickPath, useApp, type Condition, type MenuItem } from "./store";

const kept = (c: Condition): SavedCondition => ({ name: c.name, text: c.text, ...(c.exit ? { exit: c.exit } : {}),
  ...(c.minDur ? { minDur: c.minDur } : {}), ...(c.mergeGap ? { mergeGap: c.mergeGap } : {}) });

const tr = (k: Parameters<typeof translate>[1], v?: Record<string, string | number>) => translate(useApp.getState().lang, k, v);
const say = (text: string, kind: "info" | "error" = "info") => useApp.getState().toast({ kind, text });
const fail = (e: unknown) => say(e instanceof Error ? e.message : String(e), "error");

/** the session's conditions (one, or all that are not made of others) added to My conditions - one per name */
export async function saveToMine(conds: Condition[]) {
  const mine = conds.filter((c) => !c.combine && c.text.trim()).map(kept);
  if (!mine.length) { say(tr("myCondNone")); return; }
  try {
    const have = (await api.myConditions()).conditions;
    await api.putMyConditions([...have.filter((h) => !mine.some((m) => m.name === h.name)), ...mine]);
    say(tr(mine.length === 1 ? "myCondSavedOne" : "myCondSaved", { n: mine.length, name: mine[0].name }));
  } catch (e) { fail(e); }
}

/** conditions into the session (the same name and text already there: left as it is) */
export function addToSession(list: SavedCondition[]) {
  const now = useApp.getState().ws.conditions ?? [];
  const fresh = list.filter((c) => !now.some((x) => x.name === c.name && x.text === c.text));
  for (const c of fresh) saveCondition({ name: c.name, text: c.text, exit: c.exit, minDur: c.minDur, mergeGap: c.mergeGap });
  say(tr(fresh.length === 1 ? "myCondAddedOne" : "myCondAdded", { n: fresh.length }));
}

/** the menu of the Conditions panel's *My conditions* button */
export async function myConditionsMenu(): Promise<MenuItem[]> {
  const conds = useApp.getState().ws.conditions ?? [];
  let mine: SavedCondition[] = [];
  try { mine = (await api.myConditions()).conditions; } catch { /* an unreadable library: offered empty */ }
  return [
    { label: tr("myCondSaveAll"), run: () => { void saveToMine(conds); }, disabled: !conds.some((c) => !c.combine) },
    { label: "", run: () => {}, sep: true },
    ...(mine.length ? [
      { label: tr("myCondAddAll", { n: mine.length }), run: () => addToSession(mine) },
      ...mine.map((c) => ({ label: `${c.name}  ·  ${c.text}`, run: () => addToSession([c]) })),
    ] : [{ label: tr("myCondEmpty"), run: () => {}, disabled: true }]),
    { label: "", run: () => {}, sep: true },
    { label: tr("myCondImport"), run: async () => {
      const path = await pickPath({ mode: "open", title: tr("myCondImport"), exts: [".json"] });
      if (!path) return;
      try { addToSession((await api.importConditions(path)).conditions); } catch (e) { fail(e); }
    } },
    { label: tr("myCondExport"), disabled: !mine.length, run: async () => {
      const path = await pickPath({ mode: "save", title: tr("myCondExport"), exts: [".json"], defaultName: "conditions.json" });
      if (!path) return;
      try { const r = await api.exportConditions(path, mine); say(tr("myCondExported", { n: r.conditions, path: r.path })); } catch (e) { fail(e); }
    } },
  ];
}
