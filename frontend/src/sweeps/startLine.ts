/* What was said on the start screen about a pasted line, or about the names of *Build it with me* (H1, D5) - and what is
   still open. The reading itself is the server's (helpApi.ts readCommand). */
import type { Correction } from "./helpApi";

export type Kind = "param" | "hold" | "assume" | "stays";
/** what was said about an input; `count`: how many values were understood (null: not yet, or not understood) */
export interface Answer { kind?: Kind; values?: string; count?: number | null;
  /** assume: the value it is planned by, as written among its values */
  assumed?: string }

/** What of an input is still open: its kind, or values that are typed and not understood ("" when nothing is). */
export function openOf(name: string, a: Answer | undefined, stays: boolean): "" | "kind" | "values" | "assumed" {
  if (a?.kind === "stays") return "";
  if (a?.values?.trim() && !a.count) return "values";
  if (a?.kind === "assume" && (a.count ?? 0) > 1 && !a.assumed) return "assumed";
  // a value typed once more, or nothing typed yet: only one that will vary is asked about - in *Build it* (stays: false)
  return a?.kind || (!stays && (a?.count ?? 0) < 2) ? "" : name ? "kind" : "";
}

/** what is still open, said on the way on */
export const OPEN_WORDS = { kind: "ssOpenKind", values: "ssOpenValues", assumed: "ssOpenAssumed" } as const;

/** The answers as the server takes them. */
export const wireAnswers = (names: string[], answers: Record<string, Answer>): Record<string, { role?: string; values?: string; assumed?: string }> =>
  Object.fromEntries(names.map((n) => {
    const a = answers[n];
    return [n, !a || a.kind === "stays" ? {} : { ...(a.kind ? { role: a.kind } : {}), ...(a.values?.trim() ? { values: a.values.trim() } : {}), ...(a.kind === "assume" && a.assumed ? { assumed: a.assumed } : {}) }];
  }));

/** What was said about the line so far, kept by the screen above (the box stays the same element while it is read). */
export interface LineState { fixes: Record<number, Correction>; folder: string; later: boolean; answers: Record<string, Answer>;
  /** an input of the open study the line does not send: out of the study, or kept */
  lost?: Record<string, "out" | "keep"> }
export const EMPTY_LINE: LineState = { fixes: {}, folder: "", later: false, answers: {} };

/** A row corrected. An input that gets a name takes with it what was said of it under the name it had (L3: its values were typed, then it was
 *  named, and they were gone); one said of the new name already stays. */
export function corrected(s: LineState, i: number, was: string, c: Omit<Correction, "i">): LineState {
  const fixes = { ...s.fixes, [i]: { ...s.fixes[i], i, ...c } }, name = "name" in c ? c.name : undefined;
  if (!name || !was || name === was || !s.answers[was]) return { ...s, fixes };
  const { [was]: mine, ...rest } = s.answers;
  return { ...s, fixes, answers: { [name]: mine, ...rest } };
}
