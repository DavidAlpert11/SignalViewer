/* "Where else does it look like this?" (flagship 3): the stretch between the cursors is looked for in every open file
   (backend svcore/shape.py), at the loosest once - the slider filters here; stepped through with ] / [; kept as a check:
   a condition like({signal}, "name") of the session (undo), and a check of places in the recording's folder's checks.json,
   which the command line and the next recording are judged by (backend app/beside.py). */
import { api, type FoundPlace, type LikenessCounts } from "./api";
import { evaluateAll, saveCondition } from "./conditions";
import { translate, type TKey } from "./i18n";
import { actions, activeTab, useApp } from "./store";
import type { KeptShape } from "./store/model";

export const DEFAULT_R = 0.75, LOOSEST_R = 0.5, STRICTEST_R = 0.95;

export interface WhereElse {
  a: number; b: number;
  /** the plot it was asked on: where another file's signal is added when stepping there */
  plotId?: string;
  sig?: string;
  /** several lines and none of them picked: one press chooses */
  choose?: string[];
  /** why there is nothing to look for (state, flat, short, gaps, or the server's own words) */
  code?: string;
  shape?: KeptShape;
  places?: FoundPlace[];
  counts?: LikenessCounts;
  /** the shape upside down, where no better place lies (asked after the answer is shown) */
  upside?: LikenessCounts;
  missed?: { rid: string; s: number }[];
  skipped?: { rid: string; code: string }[];
  r: number;                                 // looser - stricter
  at: number;                                // the place stepped to, among the shown ones (0: the marked one)
}

/** The span between the two cursors, ordered; null with fewer than two cursors or none between them. */
export function cursorSpan(): { a: number; b: number } | null {
  const c = useApp.getState().cursor;
  if (!c.on || !c.dual || c.t1 === null || c.t2 === null || c.t1 === c.t2) return null;
  return { a: Math.min(c.t1, c.t2), b: Math.max(c.t1, c.t2) };
}

/** The places at this strictness - the marked one first and always. */
export const shownPlaces = (w: WhereElse): FoundPlace[] => (w.places ?? []).filter((p) => p.self || p.r >= w.r);

const atLeast = (hist: number[] | undefined, r: number) => (hist ?? []).slice(Math.round((r - LOOSEST_R) * 100)).reduce((s, n) => s + n, 0);
const total = (c: LikenessCounts | undefined, r: number) => Object.values(c ?? {}).reduce((s, h) => s + atLeast(h, r), 0);

/** What the bar says, of all the places however long the list: the others at this strictness, the files they are in, the
 *  most in one file (the marked one counted - what a check of each file would count), and how often the shape turns up
 *  upside down when that is a third of the others or more. */
export function tally(w: WhereElse): { others: number; files: number; perFile: number; upside: number } {
  const mine = w.sig?.slice(0, w.sig.indexOf("/")) ?? "";
  const each = new Map(Object.entries(w.counts ?? {}).map(([rid, h]) => [rid, atLeast(h, w.r)]));
  each.set(mine, (each.get(mine) ?? 0) + 1);
  const others = total(w.counts, w.r), up = total(w.upside, w.r);
  return { others, files: [...each.values()].filter((n) => n > 0).length, perFile: Math.max(...each.values()), upside: up > 0 && 3 * up >= others ? up : 0 };
}

/** The signal asked about: the line under the pointer, else the plot's selected one, else its only one; none: the lines. */
export function pickLine(lines: string[], under?: string, selected?: string): { sig: string } | { choose: string[] } {
  const sig = [under, selected].find((x) => x && lines.includes(x)) ?? (lines.length === 1 ? lines[0] : undefined);
  return sig ? { sig } : { choose: lines };
}

export function askWhereElse(plotId: string, under?: string): void {
  const span = cursorSpan();
  const st = useApp.getState();
  const plot = activeTab(st.ws).plots.find((p) => p.id === plotId);
  if (!span || !plot) return;
  const values = plot.signals.filter((s) => !s.state).map((s) => s.sig);
  const lines = values.length ? values : plot.signals.map((s) => s.sig);
  if (!lines.length) return;
  const picked = pickLine(lines, under, st.selected?.plotId === plotId ? st.selected.sig : undefined);
  useApp.setState({ whereElse: { ...span, ...picked, plotId, r: DEFAULT_R, at: 0 } });
  if ("sig" in picked) void lookFor(picked.sig);
}

export async function lookFor(sig: string): Promise<void> {
  const asked = useApp.getState().whereElse;
  if (!asked) return;
  const w: WhereElse = { a: asked.a, b: asked.b, plotId: asked.plotId, sig, r: asked.r, at: 0 };
  useApp.setState({ whereElse: w });
  let got: Partial<WhereElse>;
  try { got = await api.whereElse(sig, w.a, w.b); } catch (e) { got = { code: String((e as Error).message) }; }
  // closed, or asked anew, meanwhile
  if (useApp.getState().whereElse !== w) return;
  useApp.setState({ whereElse: { ...w, ...got } });
  if (!got.shape || !got.places) return;
  // the second search, after the first answer is on the screen
  const up = await api.whereElseUpside(sig, w.a, w.b, got.shape).catch(() => null);
  const now = useApp.getState().whereElse;
  if (up && now?.shape === got.shape) useApp.setState({ whereElse: { ...now, upside: up.counts } });
}

/** The place's signal on the screen: in a plot of this tab it is left as it is; else added to the plot asked on (one Undo
 *  step, and only the first time). */
function showLine(sig: string, plotId?: string) {
  const tab = activeTab(useApp.getState().ws);
  if (tab.plots.some((p) => p.signals.some((s) => s.sig === sig))) return;
  const plot = tab.plots.find((p) => p.id === plotId) ?? tab.plots[tab.active];
  if (plot) actions.addSignal(sig, plot.id);
}

export function stepPlace(dir: 1 | -1): void {
  const w = useApp.getState().whereElse;
  if (!w?.places) return;
  const list = shownPlaces(w);
  const at = (w.at + dir + list.length) % list.length;
  const p = list[at];
  const pad = Math.max(p.b - p.a, 0.5);
  showLine(p.sig, w.plotId);
  actions.showSpan(p.a - pad, p.b + pad);
  useApp.setState({ whereElse: { ...w, at }, cursor: { ...useApp.getState().cursor, on: true, dual: true, t1: p.a, t2: p.b, active: 1 } });
}

export function setStrictness(r: number): void {
  const w = useApp.getState().whereElse;
  if (!w) return;
  const now = shownPlaces(w)[w.at];
  const next = { ...w, r };
  useApp.setState({ whereElse: { ...next, at: Math.max(0, shownPlaces(next).indexOf(now)) } });
}

export const closeWhereElse = () => useApp.setState({ whereElse: null });

/** A shape's name as it can stand in like(x, "name"). */
export const cleanName = (s: string) => s.replace(/["{}\\]/g, "").trim();

/** "Keep as a check": at most `atMost` places. The condition is one Undo step; the checks file follows Undo and Redo. */
export async function keepAsCheck(given: string, atMost: number): Promise<boolean> {
  const st = useApp.getState();
  const w = st.whereElse;
  const name = cleanName(given);
  const tr = (k: TKey, p?: Record<string, string | number>) => translate(useApp.getState().lang, k, p);
  if (!w?.sig || !w.shape || !name) return false;
  if (st.ws.shapes?.[name] || (st.ws.conditions ?? []).some((c) => c.name === name)) {
    st.toast({ kind: "error", text: tr("weNameTaken", { name }) });
    return false;
  }
  const rid = w.sig.slice(0, w.sig.indexOf("/")), signal = w.sig.slice(rid.length + 1);
  const shape: KeptShape = { ...w.shape, r: w.r };
  const before = st.ws;
  st.commit((ws) => { ws.shapes = { ...ws.shapes, [name]: shape }; return ws; });
  saveCondition({ name, text: `like({${signal}}, "${name}")` }, { join: true });
  const after = useApp.getState().ws;
  useApp.setState({ whereElse: null, condFocus: after.conditions?.find((c) => c.name === name)?.id ?? null });
  const undo = () => { useApp.getState().undo(); void evaluateAll(); };
  const say = (text: string, kind: "info" | "error" = "info") => useApp.getState().toast({ kind, text, undoesWs: true, action: { label: tr("undo"), run: undo } });
  if (rid === "derived") { say(tr("weKeptHere", { name })); return true; }
  const body = { kind: "like" as const, like: { name, signal, at_most: atMost }, shape };
  try {
    const kept = await api.putBeside(rid, body);
    say(tr("weKept", { name, file: kept.file ?? "" }));
    useApp.subscribe((s, old) => {
      if (old.ws === after && s.ws === before) void api.putBeside(rid, { kind: "like", drop: name }).catch(() => {});
      else if (old.ws === before && s.ws === after) void api.putBeside(rid, body).catch(() => {});
    });
  } catch (e) { say(tr("weNoFile", { name, why: String((e as Error).message) }), "error"); }
  return true;
}
