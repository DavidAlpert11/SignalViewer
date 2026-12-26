/* SF-2: the server's readers beside a field while one types - asked a moment after the last key, and an answer that comes
   after newer typing is dropped. A fix taken is one edit of the study (one Undo). */
import { marked } from "../i18n/drawn";
import { useEffect, useState } from "react";
import { helpApi, type Check, type Checked, type ReadValues } from "./helpApi";
import { editStudy, useStudyPanel } from "./studyStore";
import { answerKind, fixOnePlace, planColumns, type PlanRole } from "./setup";
import { notify, notifyError } from "./notify";
import type { TFn } from "../i18n";
import type { Study } from "./studyTypes";

const WAIT = 250;

/** ask(value) a moment after the last change; null until the answer to this very value is here. of: what the
 *  value is of - the last answer about the same thing stays shown while a newer one is on its way (a whole study's checks:
 *  they would blink at every key). */
export function useLate<V, A>(key: string, value: V, ask: (v: V) => Promise<A>, on = true, of = key): A | null {
  const [got, setGot] = useState<{ of: string; a: A } | null>(null);
  useEffect(() => {
    if (!on) return;
    let live = true;
    const timer = window.setTimeout(() => { ask(value).then((a) => { if (live) setGot({ of, a }); }).catch(() => { /* the field stays as it is; the save says it */ }); }, WAIT);
    return () => { live = false; window.clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key stands for the value and the question
  }, [key, on]);
  return on && got?.of === of ? got.a : null;
}
/** What was understood of the values being typed (words: the column takes text too). */
export const useReadValues = (text: string, words = false): ReadValues | null =>
  useLate(`${words}|${text}`, text, (v) => helpApi.readValues(v, words), !!text.trim());

const asked: { id: string; answer: Promise<Checked> }[] = [];        // the same study checked for several parts of a screen: one request
function checkOnce(id: string, study: Study, path: string): Promise<Checked> {
  const had = asked.find((x) => x.id === id);
  if (had) return had.answer;
  const answer = helpApi.check(study, path || undefined);
  asked.unshift({ id, answer }); asked.length = Math.min(asked.length, 3);
  answer.catch(() => { const i = asked.findIndex((x) => x.id === id); if (i >= 0) asked.splice(i, 1); });
  return answer;
}
/** Asked anew the next time (a file or a folder changed, not the study). */
export const forgetChecks = (): void => { asked.length = 0; };
/** What the open study still needs before a round; null until the first answer about it.
 *  tag: what else the answer depends on. */
export function useCheck(tag: string | number = ""): Checked | null {
  const study = useStudyPanel((x) => x.study), path = useStudyPanel((x) => x.path);
  const id = study ? `${path}|${tag}|${JSON.stringify(study)}` : "";
  return useLate(id, study, (s) => checkOnce(id, s!, path), !!study, path);
}

/** Take a check's fix. False: it is not an edit (a folder to choose, a command to paste, a test run) - the screen's own. */
export async function takeFix(c: Check, choice?: string): Promise<boolean> {
  const a = c.fix?.args ?? {}, code = c.fix?.code;
  if (code === "put_words") { editStudy((x) => fixOnePlace(x, a.fixes as { at: number; arg: string }[])); return true; }
  const edits: Record<string, unknown>[] | null = code === "put_values" || code === "choose_values" ? [{ do: "values", name: a.column, values: choice }]
    : code === "choose_kind" ? [{ do: "role", name: a.column, role: choice }]
      : code === "unlink" ? [{ do: "link", names: a.names, on: false }]
        : code === "add_columns" ? (a.names as string[]).map((name) => ({ do: "add", name })) : null;
  if (!edits) return false;
  await editBy(edits);
  return true;
}
/** Edits of the server's own (columns, goal) on the open study, as one Undo; dropped when the study changed meanwhile. also: with them, one more. */
export async function editBy(edits: Record<string, unknown>[], also?: (s: Study) => Study): Promise<boolean> {
  const { study, path } = useStudyPanel.getState();
  if (!study) return false;
  try {
    const got = await helpApi.edit({ study, study_path: path || undefined, edits });
    if (got.refused) throw new Error(got.refused.text ?? got.refused.code);
    if (useStudyPanel.getState().study !== study) return false;
    editStudy(() => (also ? also(got.study) : got.study));
    return true;
  } catch (e) { notifyError(e); return false; }
}

/** What a column is, as the user says it. "You choose it" of words makes it a design choice: said, as the kind on the screen is not the one pressed. */
export function sayKind(t: TFn, name: string, role: PlanRole): void {
  editStudy((s) => answerKind(s, name, role));
  const now = useStudyPanel.getState().study;
  if (role === "param" && now && planColumns(now).find((c) => c.name === name)?.role === "option") notify(t("ecWordsOption", { c: marked`\u2068${name}\u2069` }));
}
