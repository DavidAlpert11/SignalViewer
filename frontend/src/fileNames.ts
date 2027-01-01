/** A name for a new file that none in the folder has: "study.svstudy.json" -> "study 2.svstudy.json". `ext`: its whole ending. */
export function freeName(name: string, there: string[], ext = ""): string {
  const has = new Set(there.map((x) => x.toLowerCase()));
  if (!has.has(name.toLowerCase())) return name;
  const end = ext && name.toLowerCase().endsWith(ext.toLowerCase()) ? name.slice(-ext.length) : /\.[^.]+$/.exec(name)?.[0] ?? "";
  const stem = name.slice(0, name.length - end.length).replace(/ \d+$/, "");
  for (let n = 2; ; n++) if (!has.has(`${stem} ${n}${end}`.toLowerCase())) return `${stem} ${n}${end}`;
}

/** Typed letters that are a path, not a part of a name: a drive, "~" alone, or a separator (no name holds one;
 *  "~backup.csv" is a name). */
export const looksLikePath = (s: string): boolean => /[\\/]|^~$|^[a-zA-Z]:/.test(s);

/** A path that starts somewhere of its own - any other goes from the folder listed. */
export const startsSomewhere = (s: string): boolean => /^([\\/]|~$|~[\\/]|[a-zA-Z]:)/.test(s);

/** A key typed on the file list, after `filter`: the new filter, or a path that goes on in the path box - null: not a
 *  letter (a space on a row presses it, until letters were typed). "~" waits for what follows it. */
export function typedOnList(filter: string, key: string): { filter: string } | { path: string } | null {
  if (key.length !== 1 || (key === " " && !filter)) return null;
  const next = filter + key;
  return looksLikePath(next) && next !== "~" ? { path: next } : { filter: next };
}
