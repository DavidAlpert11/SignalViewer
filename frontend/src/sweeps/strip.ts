/* Rule L: what the strip knows (the server's answer, asked again with every change of the question or of the counted) and
   what its presses do - each one Undo. The study's choices are the study's (studyStore.ts); ready tables' are the question's. */
import { useEffect, useRef, useState } from "react";
import { stripApi, type Answers, type Chip, type Cut, type StripAnswer } from "./stripApi";
import { assumptionsOf, useSweeps, wireQuestion, type Study } from "./state";
import { useApp } from "../store";
import { editStudy, roundChoice, useStudyPanel } from "./studyStore";
import type { Study as StudyFile } from "./studyTypes";

export function useStrip(study: Study): { s: StripAnswer | null; busy: boolean; error: string } {
  const path = useStudyPanel((x) => x.path);
  const asked = useRef(0);
  const [got, setGot] = useState<{ of: string; key: string; at: unknown; s: StripAnswer | null; error: string }>({ of: "", key: "", at: null, s: null, error: "" });
  const at = study.answer?.sets;                              // a new answer (a table read again, a round that came back): asked again
  const key = study.answer ? JSON.stringify([study.tableId, path, wireQuestion(study)]) : "";
  useEffect(() => {
    if (!key) return;
    const my = ++asked.current;
    const h = window.setTimeout(() => {
      stripApi.strip(study.tableId, wireQuestion(study), study.name).then((s) => { if (my === asked.current) setGot({ of: study.tableId, key, at, s, error: "" }); })
        .catch((e) => { if (my === asked.current) setGot({ of: study.tableId, key, at, s: null, error: (e as Error).message }); });
    }, 60);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what is asked
  }, [key, at]);
  const mine = got.of === study.tableId;
  return { s: mine ? got.s : null, busy: !mine || got.key !== key || got.at !== at, error: mine ? got.error : "" };
}

/** The table is the study's in hand: its choices are the study's, its rounds can be merged and run again. */
export const inHand = (study: Study): boolean => {
  const c = useStudyPanel.getState();
  return c.open && !c.demo && !!study.studyTable && !!c.study?.history?.length;
};
/** The chips can be ticked: ready tables, a table alone with rounds of its own (G7), or a study's own table while its study is in hand. */
export const canTick = (study: Study, s: StripAnswer): boolean => s.kind === "tables" || inHand(study) || (!study.studyTable && s.chips.every((c) => c.table === undefined));

/** Both choices of the study written at once: one Undo. */
function put(r: { not_counted: number[]; tables_not_counted: string[] }): void {
  editStudy((x: StudyFile) => {
    if (r.not_counted.length) x.not_counted = r.not_counted; else delete x.not_counted;
    if (r.tables_not_counted.length) x.tables_not_counted = r.tables_not_counted; else delete x.tables_not_counted;
    return x;
  });
}
/** The condition that keeps these rounds; none left out: no condition. */
export function roundsFilter(all: number[], out: number[]): string | undefined {
  const on = all.filter((k) => !out.includes(k));
  return !out.length ? undefined : on.length === 1 ? `round == ${on[0]}` : `round in (${on.join(", ")})`;
}
const countable = (s: StripAnswer): Chip[] => s.chips.filter((c) => c.can_count);
/** Exactly these chips counted (of those that can be); never none. */
export function countThese(s: StripAnswer, on: (c: Chip) => boolean): boolean {
  const all = countable(s), out = all.filter((c) => !on(c));
  if (out.length === all.length) return false;
  const st = useSweeps.getState(), study = st.studies[st.active], own = !!study && inHand(study);
  if (s.round_filter) {                                     // G6: the rounds are chosen by *Keep runs where*: it is what changes
    st.editTable({ rowFilter: roundsFilter(all.flatMap((c) => c.round ?? []), out.flatMap((c) => c.round ?? [])) });
    if (all.every((c) => c.round !== undefined || c.counted === on(c)) && !all.some((c) => c.round !== undefined && on(c) && !c.counted && c.why !== "where")) return true;
  }
  if (!own) st.setQuestion({ sourcesNotCounted: out.flatMap((c) => c.table ?? []), roundsNotCounted: out.flatMap((c) => c.round ?? []) });
  else put({ not_counted: out.flatMap((c) => c.round ?? []), tables_not_counted: out.flatMap((c) => c.table ?? []) });
  return true;
}
/** A tick, *Only this*, *Count all*. The study's are the server's to work out (the same rule as the command line's). */
export async function count(s: StripAnswer, what: "only" | "all" | "on" | "off", c?: Chip): Promise<void> {
  const st = useSweeps.getState(), at = st.studies[st.active], study = at && inHand(at) ? useStudyPanel.getState().study : null;
  if (s.kind === "tables" || s.round_filter || !study) {
    countThese(s, (x) => (what === "all" ? true : what === "only" ? x === c : x === c ? what === "on" : x.counted));
    return;
  }
  put(await stripApi.count(study, { do: what, ...(c?.round !== undefined ? { round: c.round } : c?.table ? { table: c.table } : {}) }));
}
/** J13: where a chosen combination is from, when that is not counted now - its rounds (the runs that were sent), or its table. */
export function uncountedOf(s: StripAnswer | null, d: { set: Record<string, unknown>; table?: string | null } | null | undefined): Chip[] {
  if (!s || !d) return [];
  const was = (v: Record<string, unknown>) => Object.entries(d.set).every(([k, x]) => !(k in v) || String(v[k]) === String(x)) && Object.keys(d.set).some((k) => k in v);
  const rounds = new Set((useStudyPanel.getState().study?.history ?? []).filter((r) => (r.proposals ?? []).some((p) => was(p.values))).map((r) => r.round));
  return s.chips.filter((c) => !c.counted && c.can_count && (c.round !== undefined ? rounds.has(c.round) : !!d.table && c.table === d.table));
}
/** the last one counted cannot be unticked */
export const isLast = (s: StripAnswer, c: Chip): boolean => c.counted && countable(s).filter((x) => x.counted).length === 1;

/** C1, *Go on without them*: the runs that did not come back are left as they are - kept on the study, one Undo. */
export const goOnWithout = (w: { round?: number | null; rounds?: number[] }): void =>
  editStudy((x) => ({ ...x, gone_on_without: [...new Set([...roundChoice(x, "gone_on_without"), ...(w.rounds ?? (typeof w.round === "number" ? [w.round] : []))])].sort((a, b) => a - b) }));

/** A table from outside to be asked about (N): its file; `id`: one the study has already, with the answers it was taken with. */
export interface Asked { file: string; id?: string; answers?: Answers }
/** The card of an added table again. */
export function askAgain(c: Chip, onAsk: (a: Asked) => void): void {
  const x = useStudyPanel.getState().study?.ready_tables?.find((y) => y.id === c.table) as ({ id: string; path: string; answers?: Answers } | undefined);
  if (x) onAsk({ file: x.path, id: x.id, answers: x.answers });
}
/** N4: an added table joined, only compared, taken as its file is now, or taken out - one Undo; the file never changes. A
 *  question that is open again is asked (the card). */
export async function changeTable(c: Chip, what: { as_?: "join" | "compare"; remove?: boolean }, onAsk: (a: Asked) => void): Promise<void> {
  const st = useStudyPanel.getState();
  if (!st.study || !c.table) return;
  const r = await stripApi.tableApply({ study: st.study, study_path: st.path }, { id: c.table, ...what });
  if (r.study) editStudy(() => r.study!);
  else askAgain(c, onAsk);
}

/** M1: a table from the open recordings - defined in the Runs matrix (measures, parameters from the file names). */
export const fromRecordings = (): void => useApp.setState({ area: "recordings", matrixOpen: true, panel: "investigate", matrixFolder: null });

/** What is left out of the calculation by somebody's hand (an assumption's other values are out by what it is). */
export const cutsOf = (s: StripAnswer, study: Study): Cut[] => {
  const assumed = new Set(assumptionsOf(study));
  return s.computed_on.cut.filter((x) => !(x.code === "values" && Object.keys(x.columns ?? {}).every((k) => assumed.has(k))) && !["older", "double", "again", "only", "other"].includes(x.code));
};
