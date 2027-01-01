/** A name for a new file that none in the folder has: "study.svstudy.json" -> "study 2.svstudy.json". `ext`: its whole ending. */
export function freeName(name: string, there: string[], ext = ""): string {
  const has = new Set(there.map((x) => x.toLowerCase()));
  if (!has.has(name.toLowerCase())) return name;
  const end = ext && name.toLowerCase().endsWith(ext.toLowerCase()) ? name.slice(-ext.length) : /\.[^.]+$/.exec(name)?.[0] ?? "";
  const stem = name.slice(0, name.length - end.length).replace(/ \d+$/, "");
  for (let n = 2; ; n++) if (!has.has(`${stem} ${n}${end}`.toLowerCase())) return `${stem} ${n}${end}`;
}

/** Typed letters that are a path, not a part of a name: a drive, ~, or a separator (no name holds one). */
export const looksLikePath = (s: string): boolean => /[\\/]|^~|^[a-zA-Z]:/.test(s);
