/* The answer of *Why did this jump here?* and the curves it is drawn on, asked as one: words over other samples than they were read from would be untrue, and look right.
   Each of the two says what the samples of its rows are (svcore/spread.py `stamp`); while they differ both are asked again. And what was read, as the page knows it: when
   that is another thing - a shifted time, a file read again, a signal's own change - the pair is asked anew; a recording that only goes on leaves it true as of its end then. */
import { api, type JumpHere, type RunInfo } from "./api";
import { behindOf, spreadRows, spreadWindow, type SpreadCurves } from "./spread";

export interface Pair { r: JumpHere; c: SpreadCurves }
export interface JumpQuestion { signal: string; a: number; b: number; at?: number; sigs: string[]; runs: string[] }

const TRIES = 4;
/** "changing": the samples were others each time they were read. */
export async function askPair(q: JumpQuestion, px: number, going: () => boolean): Promise<Pair | null> {
  for (let k = 0; k < TRIES && going(); k++) {
    const r = await api.jumpHere(q);
    if (!going()) return null;
    const rows = spreadRows(r), [a, b] = spreadWindow(r, rows), at = r.jump ? r.jump.t : (r.stretch[0] + r.stretch[1]) / 2;
    const ids = rows.length ? rows.map((x) => x.id) : [r.about.id];
    const quiet = rows.length ? Math.min(...rows.map((x) => x.change.lo)) - at : undefined;
    const c = await api.jumpCurves({ ids, at, others: behindOf(r).at, a, b, px, quiet, span: r.read?.span });
    if (ids.every((i) => c.rows[i].read === (r.read?.of[i] ?? null))) return { r, c };
  }
  if (going()) throw new Error("changing");
  return null;
}

/** What is read, as the page knows it: `same` - the files, their time and the signals' own changes; `data` - their samples; where they end; the shift of the time of the
 *  file that is asked about. */
export interface ReadNow { same: string; data: string; end: number; shift: number }
export function readNow(runs: RunInfo[], home: string, ids: string[]): ReadNow {
  const all = runs.filter((r) => r.format === "derived" || r.id === home || ids.includes(r.id)), files = all.filter((r) => r.format !== "derived");
  return {
    same: JSON.stringify(all.map((r) => [r.id, r.timeOffset, r.importSettings, r.signals.map((s) => [s.name, s.transform, s.unit, s.discrete, s.op, s.sources, s.params])])),
    data: JSON.stringify([...files.map((r) => [r.version, r.start, r.end, r.samples]), ...all.filter((r) => r.format === "derived").flatMap((r) => r.signals.map((s) => s.version))]),
    end: Math.max(...files.map((r) => r.end)), shift: runs.find((r) => r.id === home)?.timeOffset ?? 0,
  };
}
/** Of what was read then and what there is now: the same, only longer (a recording that is followed), or another thing. */
export function readSince(then: ReadNow, now: ReadNow, live: boolean): "same" | "longer" | "other" {
  if (then.same !== now.same) return "other";
  return then.data === now.data ? "same" : live && now.end > then.end ? "longer" : "other";
}
