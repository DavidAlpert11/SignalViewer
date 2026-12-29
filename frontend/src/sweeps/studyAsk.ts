/* SAVE-1: a question with a few answers, each with a line of what it does (*Save as*: the rounds; *Pack the study*) -
   all in sight at once, unlike the one-line `choose`. Drawn by components/sweeps/StudyAsk.tsx. */
import { create } from "zustand";

export interface Answer { value: string; label: string; what: string }
export interface Question { title: string; text: string; answers: Answer[]; value: string; ok: string; note?: string; resolve: (v: string | null) => void }

export const useStudyAsk = create<{ q: Question | null }>(() => ({ q: null }));

/** The answer chosen, or null when it was closed. */
export function ask(q: Omit<Question, "resolve">): Promise<string | null> {
  useStudyAsk.getState().q?.resolve(null);
  return new Promise((resolve) => useStudyAsk.setState({ q: { ...q, resolve: (v) => { useStudyAsk.setState({ q: null }); resolve(v); } } }));
}
