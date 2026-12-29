/* SAVE-1 A8: a key of a study that looks like a typed mistake, renamed to the one meant. */
import type { Study, Typo } from "./studyTypes";

const empty = (v: unknown): boolean => v === undefined || v === null || v === "" || (typeof v === "object" && Object.keys(v as object).length === 0);

/** The study with the key at `x.at` under the name meant; null when that name holds something already (or the key is gone). */
export function renameTypo(study: Study, x: Typo): Study | null {
  const out = structuredClone(study);
  const steps = x.at.slice(0, -x.key.length).split(/[.[\]]+/).filter(Boolean);
  let at: unknown = out;
  for (const k of steps) at = (at as Record<string, unknown> | undefined)?.[k];
  const o = at as Record<string, unknown> | undefined;
  if (!o || !(x.key in o) || !empty(o[x.meant])) return null;
  o[x.meant] = o[x.key];
  delete o[x.key];
  return out;
}
