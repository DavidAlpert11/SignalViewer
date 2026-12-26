import { getPref } from "../prefs";

/** The Inspector as its button left it (inspector.ts writes it); null: never touched. */
export const INSPECTOR_KEY = "sv3.inspector";
export function inspectorPref(): "open" | "closed" | null {
  const v = getPref(INSPECTOR_KEY);
  return v === "open" || v === "closed" ? v : null;
}
