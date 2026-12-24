/* SF-1b (rule I.3; the owner, 2026-12-23: "it is not logical that someone opens an example in the middle of building... it
   runs over everything"): the study in hand, put aside whole when another takes its place - unsaved edits, with or
   without a file, its open tables, the step. The ones that wait are in the area's autosave, so they survive closing the
   app; `studyStore.ts` puts aside and brings back, this file holds the shape and the pure parts. */
import { recipeFiles } from "./recipe";
import type { Part, SavedStudy, SweepsState } from "./studyState";
import type { Study } from "./studyTypes";

export interface KeptStudy {
  id: string;
  /** what the line says: the file's name, the study's, or its first columns ("" - nothing to name it by) */
  name: string;
  path: string;
  /** as it was on the screen (a study with a file: without its rounds - they are the file's) */
  study: Study;
  /** the study as read from its file, when it was edited since (JSON) - the next save compares with it */
  saved?: string;
  unsaved: boolean;
  fromTemplate?: string;
  /** opened as an example: how many rounds it had then */
  example?: { rounds: number };
  studies: SavedStudy[];
  active: number;
  part: Part;
}

/** How many wait at once; one more, and the oldest gives way (`dropped`: the unsaved ones among them, to be said). */
export const KEPT_MAX = 5;

const samePath = (a: string, b: string) => !!a && a.replace(/\\/g, "/").toLowerCase() === b.replace(/\\/g, "/").toLowerCase();

export function putKept(list: KeptStudy[], k: KeptStudy): { kept: KeptStudy[]; dropped: KeptStudy[] } {
  // the same file twice: the newer one stands for both, unless the older has edits of its own
  const all = [k, ...list.filter((x) => x.id !== k.id && !(samePath(x.path, k.path) && !x.unsaved))];
  const dropped: KeptStudy[] = [];
  while (all.length > KEPT_MAX) {
    let i = all.length - 1;
    while (i > 0 && all[i].unsaved) i--;               // one that is in its file gives way first
    if (i === 0) i = all.length - 1;
    dropped.push(...all.splice(i, 1));
  }
  return { kept: all, dropped: dropped.filter((x) => x.unsaved) };
}

export const keptOf = (list: KeptStudy[], path: string): KeptStudy | undefined => list.find((x) => samePath(x.path, path));

/** The tables of a study by what it says of them: the ones opened as its own, and a file it names. */
export const isOwn = (study: Study, t: { path: string; studyTable?: string }): boolean =>
  !!t.studyTable || study.tables.some((x) => x.paths.some((p) => samePath(p, t.path)));

/** A path the study's file says, from the study's own folder. */
function fromStudy(p: string, study: string): string {
  if (/^([a-z]:)?[\\/]/i.test(p) || !study) return p;
  const at = study.replace(/\\/g, "/").split("/").slice(0, -1);
  for (const x of p.replace(/\\/g, "/").split("/")) { if (x === "..") at.pop(); else if (x !== ".") at.push(x); }
  return at.join("/");
}
/** J1: is what is on screen the study in hand? No, when the tab is a table opened beside it: nothing of the study - its Run,
 *  its rounds, its set-up, its file - belongs there. (No table on screen: the study itself is.) */
export function onStudy(st: Pick<SweepsState, "studies" | "active" | "common">): boolean {
  const c = st.common, t = st.studies[st.active];
  if (!c.open || !c.study || !t) return c.open;
  const own = { ...c.study, tables: c.study.tables.map((x) => ({ ...x, paths: x.paths.map((p) => fromStudy(p, c.path)) })) };
  return isOwn(own, t) || t.tables.some((x) => recipeFiles(x.recipe).some((path) => isOwn(own, { path })));
}

/** What to call a study in a line: its file, its name, or its first columns. */
export function studyLabel(study: Study, path: string): string {
  const file = path.replace(/\\/g, "/").split("/").pop()!.replace(/\.svstudy\.json$/i, "");
  if (file || study.name) return file || study.name!;
  const cols = [...new Set([...(study.shared ?? []).map((x) => x.name), ...Object.keys(study.search?.params ?? {}), ...study.tables.flatMap((t) => Object.keys(t.roles ?? {}))])].filter(Boolean);
  return cols.slice(0, 3).join(", ") + (cols.length > 3 ? ", …" : "");
}
