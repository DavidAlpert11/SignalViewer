/* What is said beside *Save* in the top row (components/sweeps/SweepsWorkName): saved at a time, not saved, or changed
   since. Pure, so it is tested without a screen. */
import type { TKey } from "../i18n";

export interface Saving {
  /** there is a file of its own */ file: boolean;
  /** what is here differs from it */ changed: boolean;
  /** when it was written (ms); none: opened from it, not written here */ at?: number;
}
export function saveSaid(s: Saving, lang: string): { key: TKey; time: string; unsaved: boolean } {
  const time = s.at ? new Date(s.at).toLocaleTimeString(lang === "he" ? "he-IL" : "en-GB", { hour: "2-digit", minute: "2-digit" }) : "";
  if (!s.file) return { key: "svNever", time, unsaved: true };
  if (s.changed) return { key: s.at ? "svSince" : "svChanged", time, unsaved: true };
  return { key: s.at ? "svAt" : "svSaved", time, unsaved: false };
}
