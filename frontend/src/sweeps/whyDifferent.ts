/* *Why are they different?* (backend app/routes/sweeps_why.py, svcore/which_input.py): two combinations of the study, run as
   mixtures of the two. The words of an answer are the server's, in both languages. */
import { useEffect, useState } from "react";
import { create } from "zustand";
import { call } from "./stillOpen";
import { dictionaries, type TFn, type TKey } from "../i18n";
import { val, type SetValues } from "./conclusion";
import { notify } from "./notify";
import { isUnsaved, lookAtFile, useStudyPanel } from "./studyStore";
import { whyText } from "./record";

interface Said { whose: string; stale: string; head: string; lines: string[]; facts: string[]; proofs: Record<string, string>; chance: boolean; shares: { input: string; label: string; percent: number | null; text: string; named: boolean }[] }
export interface Words { en: Said; he: Said }
interface Side { run_index: number | null; set: SetValues; scenario: SetValues; value: number | null; recording: string | null }
export interface WhyInput { id: string; label: string; a: unknown[]; b: unknown[]; chance: boolean }
interface Refusal { code: string; args?: Record<string, unknown>; text: string; [k: string]: unknown }
export interface WhyPlan { error?: Refusal; refused?: Refusal | null; said: Words | null; table: string; output: string; outputs: string[]; scenarios: SetValues[]; count: number; more: number; random: boolean; seconds: number | null; a: Side; b: Side; inputs: WhyInput[] }
export interface Proof { role: string; input: string; value: number | null; folder?: string; files: { path: string; gone?: boolean }[] }
export interface WhyAnswer {
  id: string; when: string; output: string; state: string; a: Side; b: Side; said: Words; proofs: Proof[]; ran?: number;
  answer?: { unexplained: number; unexplained_noise?: number; verdict: string } | null;
}
export interface WhyNow { a: Side; b: Side; running: boolean; count: number; done: number; record: WhyAnswer | null; error: string; problem?: Refusal | null }
interface Status { now: WhyNow | null; answers: WhyAnswer[] }

const reqOf = () => ({ study_path: useStudyPanel.getState().path });
export const whyApi = {
  plan: (sets: SetValues[], output: string, table: string, scenario: SetValues = {}) => call<WhyPlan>("/api/sweeps/why/plan", { ...reqOf(), study: useStudyPanel.getState().study, sets, output, table, scenario }),
  start: (sets: SetValues[], output: string, table: string, scenario: SetValues = {}) => call<WhyNow>("/api/sweeps/why/start", { ...reqOf(), sets, output, table, scenario }),
  status: () => call<Status>("/api/sweeps/why/status", reqOf()),
  stop: () => call<{ stopped: boolean }>("/api/sweeps/why/stop", reqOf()),
};

/** Why it cannot be asked, in the page's language (whyText knows the codes `rec_…` and `hx_check_…`; its own are here). */
export const refusalText = (t: TFn, r: Refusal): string => (`wd_err_${r.code}` in dictionaries.en
  ? t(`wd_err_${r.code}` as TKey, Object.fromEntries(Object.entries(r.args ?? {}).map(([k, v]) => [k, String(v)])))
  : whyText(t, r));

/** Are these the two asked about (in either order)? Only their answer and their search are shown as theirs. */
export function samePair(sets: SetValues[] | undefined, x: { a: { set: SetValues }; b: { set: SetValues } } | null | undefined): boolean {
  if (!sets || sets.length !== 2 || !x) return false;
  const is = (asked: SetValues, had: SetValues) => Object.entries(had).every(([k, v]) => k in asked && String(asked[k]) === String(v));
  return (is(sets[0], x.a.set) && is(sets[1], x.b.set)) || (is(sets[0], x.b.set) && is(sets[1], x.a.set));
}

/** Two values as they are shown side by side: told apart when they differ (the short form may round them together). */
export function apart(a: unknown, b: unknown): [string, string] {
  const short: [string, string] = [val(a), val(b)];
  return short[0] === short[1] && a !== b ? [String(a), String(b)] : short;
}

const useStarted = create(() => ({ n: 0 }));

/** The search going and the answers kept, followed while it runs; when it ends the study is read again (the answer is in it). */
export function useWhy(on: boolean): Status | null {
  const path = useStudyPanel((s) => (s.open && !s.demo ? s.path : ""));
  const kept = useStudyPanel((s) => (s.study?.why_different ?? []).map((x) => x.id).join());
  const started = useStarted((s) => s.n);
  const [got, setGot] = useState<Status | null>(null);
  useEffect(() => {
    if (!on || !path) return;
    let live = true, timer = 0, was = false;
    const ask = () => {
      whyApi.status().then((r) => {
        if (!live) return;
        setGot(r);
        if (r.now?.running) { was = true; timer = window.setTimeout(ask, 500); } else if (was) { was = false; void lookAtFile(); }
      }).catch(() => { if (live) timer = window.setTimeout(ask, 3000); });
    };
    ask();
    return () => { live = false; window.clearTimeout(timer); };
  }, [on, path, started, kept]);
  return got;
}

/** *Find which one did it*: the study saved first - its command runs from its file. */
export async function findWhich(t: TFn, sets: SetValues[], output: string, table: string, scenario: SetValues, saveFirst: () => Promise<boolean>): Promise<boolean> {
  if ((isUnsaved() || !useStudyPanel.getState().path) && !(await saveFirst())) return false;
  const p = await whyApi.plan(sets, output, table, scenario);
  const no = p.error ?? p.refused;
  if (no) { notify(refusalText(t, no), "error"); return false; }
  await whyApi.start(sets, output, table, scenario);
  useStarted.setState((s) => ({ n: s.n + 1 }));
  return true;
}
