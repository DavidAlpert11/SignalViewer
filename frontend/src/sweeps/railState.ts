/* The word each step of the rail says about itself (components/sweeps/FlowNav.tsx): pure, so it is tested without a
   screen. A step with nothing to say has no word. */
import type { TKey } from "../i18n";
import type { FlowStep } from "./flow";

export interface RailFacts {
  /** the round that runs now (0: none), and the rounds sent so far */
  running: number; rounds: number;
  /** it was pressed and waits to begin (a time, another study): nothing of it runs */ waits?: boolean;
  /** runs in the table on screen (null: no table) */
  runs: number | null;
  /** combinations that meet the limits (null: no limit, or no answer yet) */
  meet: number | null;
  /** a table: whether it has a goal or a limit; a study with no table: whether something is still to fill in (null: neither) */
  goal: boolean | null; todo: boolean | null;
}
export type RailWord = { key: TKey; n?: number };

const counted = (n: number, one: TKey, many: TKey): RailWord => ({ key: n === 1 ? one : many, n });

export function railWords(f: RailFacts): Partial<Record<FlowStep, RailWord>> {
  const out: Partial<Record<FlowStep, RailWord>> = {};
  if (f.goal !== null) out.columns = { key: f.goal ? "rlGoal" : "rlNoGoal" };
  else if (f.todo !== null) out.columns = { key: f.todo ? "rlTodo" : "rlReady" };
  if (f.waits) out.next = { key: "rnwSt_begins" };
  else if (f.running) out.next = { key: "rlRunning", n: f.running };
  else if (f.rounds) out.next = counted(f.rounds, "rlRound1", "rlRounds");
  if (f.runs !== null) out.data = counted(f.runs, "rlRun1", "rlRuns");
  if (f.meet !== null) out.results = counted(f.meet, "rlMeet1", "rlMeet");
  return out;
}
