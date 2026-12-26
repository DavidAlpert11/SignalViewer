/* The tables closed with ×: what a person set on one - its goal, limits, roles, how the file is read, the choice and its why, the groups - belongs to the file,
   not to its tab. Kept as the autosave keeps an open one (the newest first), so the file opened again, also after a restart, is as it was left. */
import { emptyQuestion } from "./model";
import { readsOf, recipeFiles } from "./recipe";
import type { SavedStudy } from "./studyState";

export const CLOSED_MAX = 300;
const same = (a: string, b: string): boolean => !!a && a.replace(/\\/g, "/") === b.replace(/\\/g, "/");

/** Something of a person's is on it (a table only opened and looked at has nothing to keep). */
export function hasWork(s: Pick<SavedStudy, "log" | "question" | "view" | "tables" | "merged">): boolean {
  return !!s.log?.length || !!s.merged?.length || (s.tables?.length ?? 0) > 1 || !!s.view?.groups?.length || JSON.stringify(s.question) !== JSON.stringify(emptyQuestion())
    || !!s.tables?.some((x) => Object.values(readsOf(x.recipe)).some((r) => Object.keys(r ?? {}).length));
}
/** Can it be opened again: it was read from files. */
export const fromFiles = (s: { path: string; tables: { recipe: Parameters<typeof recipeFiles>[0] }[] }): boolean => !!s.path && s.tables.some((x) => recipeFiles(x.recipe).length > 0);

export const withoutClosed = (list: SavedStudy[], path: string): SavedStudy[] => (list.some((x) => same(x.path, path)) ? list.filter((x) => !same(x.path, path)) : list);
/** The list with this one as it is now: the newest, or gone from it when nothing is set on it any more. */
export const putClosed = (list: SavedStudy[], s: SavedStudy): SavedStudy[] => {
  const rest = withoutClosed(list, s.path);
  return hasWork(s) ? [s, ...rest].slice(0, CLOSED_MAX) : rest;
};
export const closedOf = (list: SavedStudy[], path: string): SavedStudy | undefined => list.find((x) => same(x.path, path));
