/* SC (owner, 2026-12-17): how each proposed design point meets the scenarios - every scenario for each point (the
   default), one per point (sampled), or the chosen values; a continuous scenario runs N common draws per point. The
   study file's `next.scenarios` (and `start.ranges`), edited through editStudy (one Undo); the server proposes by it
   (svcore/scenarios.py) and counts what a point costs (the pool summary's `scenarios`). The logic the control needs,
   apart from the screen. */
import type { ScenarioMode, ScenarioSettings, Study } from "./studyTypes";

export const DEFAULT_DRAWS = 4;
export const SCENARIO_MODES: ScenarioMode[] = ["all", "sample", "chosen"];

/** The study's setting, defaults filled in (absent: every scenario for each point - as every study before it). */
export function scenarioSettings(s: Study): Required<Pick<ScenarioSettings, "mode" | "draws">> & ScenarioSettings {
  const raw = s.next?.scenarios ?? {};
  const mode = raw.mode && SCENARIO_MODES.includes(raw.mode) ? raw.mode : "all";
  return { ...raw, mode, draws: raw.draws && raw.draws >= 1 ? Math.round(raw.draws) : DEFAULT_DRAWS };
}

/** The setting changed; back to the defaults (every scenario, no choice, the default draws) it is taken out of the
 *  file, so a study that never changed it is saved as it was. */
export function setScenarios(s: Study, patch: Partial<ScenarioSettings>): Study {
  const cur: ScenarioSettings = { ...(s.next?.scenarios ?? {}), ...patch };
  if (cur.mode === "all") delete cur.mode;
  if (cur.draws === DEFAULT_DRAWS || cur.draws == null) delete cur.draws;
  if (cur.chosen && !Object.values(cur.chosen).some((c) => Object.keys(c).length)) delete cur.chosen;
  const next = { ...(s.next ?? {}) };
  if (Object.keys(cur).length) next.scenarios = cur; else delete next.scenarios;
  return { ...s, next };
}

const same = (a: number | string, b: number | string) => (typeof a === "number" && typeof b === "number" ? Math.abs(a - b) < 1e-9 : String(a) === String(b));

/** One value of a scenario column kept or left out of the chosen ones (never all left out: the last stays). */
export function toggleChosen(s: Study, table: string, col: string, value: number | string, all: (number | string)[]): Study {
  const st = scenarioSettings(s);
  const was = st.chosen?.[table]?.[col] ?? all;
  const on = was.some((v) => same(v, value));
  const now = on ? was.filter((v) => !same(v, value)) : all.filter((v) => was.some((w) => same(w, v)) || same(v, value));
  if (!now.length) return s;
  const tbl = { ...(st.chosen?.[table] ?? {}) };
  if (now.length === all.length) delete tbl[col]; else tbl[col] = now;
  return setScenarios(s, { mode: "chosen", chosen: { ...(st.chosen ?? {}), [table]: tbl } });
}

/** Whether a value of a scenario column is among the chosen ones (no choice for the column: every value is) - read
 *  from the study itself, so a tick shows at once. */
export const isChosen = (s: Study, table: string, col: string, value: number | string): boolean => {
  const keep = scenarioSettings(s).chosen?.[table]?.[col];
  return !keep || keep.some((v) => same(v, value));
};

/** How many points the next round proposes, as the study says (null: not known before it runs - all of an envelope by
 *  hand, my optimizer's answer). Round 1: the start grid's sets or what its pick takes. */
export function nextPoints(s: Study, round1Sets: number | null, first: boolean): number | null {
  const n = s.next ?? {};
  const batch = n.batch ?? 20;
  if (first) return s.start?.pick ? (s.start.pick.how === "all" || s.start.pick.how === "where" ? round1Sets : s.start.pick.n ?? round1Sets) : round1Sets;
  switch (n.strategy ?? "near") {
    case "pool": return n.pick?.n ?? batch;
    case "genetic": return n.genetic?.population ?? batch;
    case "manual": return n.manual?.pick && n.manual.pick.how !== "all" && n.manual.pick.how !== "where" ? n.manual.pick.n ?? batch : null;
    default: return batch;
  }
}

/** A budget of runs as design points: how many points `runs` buys at `perPoint` runs each (the honest count). */
export const pointsFor = (runs: number, perPoint: number): number => Math.floor(runs / Math.max(1, perPoint));

/** Runs one point costs in a study that has no runs yet (round 1, counted here as the server does: start.scenarios
 *  crossed, start.ranges drawn) - the server's count (`ScenarioInfo.per_point`) wherever it is known. */
export function perPointLocal(s: Study): number {
  const st = scenarioSettings(s);
  const total = s.tables.reduce((acc, t) => {
    const named = s.start?.scenarios?.[t.id] ?? s.demo?.scenarios?.[t.id] ?? {};
    const local = Object.entries(named).filter(([c]) => t.roles?.[c] === "local");
    const scen = Object.entries(named).filter(([c]) => t.roles?.[c] !== "local");
    const draws = Object.keys(s.start?.ranges?.[t.id] ?? {}).filter((c) => !(c in named)).length ? st.draws : 1;
    const keep = st.chosen?.[t.id] ?? {};
    const cross = scen.reduce((a, [c, v]) => a * Math.max(1, st.mode === "chosen" && keep[c] ? v.filter((x) => keep[c].some((y) => same(x, y))).length || v.length : v.length), 1) * draws;
    const loc = local.reduce((a, [, v]) => a * Math.max(1, v.length), 1);
    const has = scen.length > 0 || draws > 1;
    return acc + (st.mode === "sample" && has ? 1 : cross) * loc;
  }, 0);
  return total || 1;
}
