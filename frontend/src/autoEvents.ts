/* N6-N8 (owner, 2026-12-08: "can the app add by itself the mode changes, a dramatic change in a command, an exceedance or a
   large navigation error"): the events a file gives without anyone marking them, worked out by the server
   (svcore/autoevents.py) once per file, its version and the settings - what the names point at is chosen here:
   - the command / response pairs (desired.ts) - not following, or the loop not in control (another mode, a frozen
     command: "inactive", info only);
   - the state signals' changes (a text column, numbers with names; a flight log has its own mode events);
   - each command's big steps;
   - a navigation solution far from the truth of its platform (truthNavPairs);
   - a navigation solution against itself and its IMU (navcheck: position / velocity, velocity / accelerometers,
     attitude / gyros).
   Settings ▸ Events found by themselves holds every threshold (autoEvents). The stretches of the pairs also shade the
   plots that show both (autoMarks). */
import { api, type RunInfo } from "./api";
import { fileLabel, useApp } from "./store";
import { translate, type TKey } from "./i18n";
import { setpointPairs } from "./desired";
import { detectObjects, type Candidate } from "./objectDetect";
import { angleUnit, suggestIns } from "./frames";
import type { Ev } from "./events";
import type { PairMarks } from "./autoSettings";

type NavCheck = { check: "posvel" | "velimu" | "gyroatt"; ids: string[]; params: Record<string, unknown> };
const LLA = (c: Candidate) => c.pos === "lla" && c.picks.lat && c.picks.lon && c.picks.alt;

/** N7: what a file's names give to check its navigation: the navigation solution (a navigation-class object with a
 *  velocity first), its attitude (its own, else the file's), the IMU's accelerometers and gyros (suggestIns) */
/** Every solution of a recording against itself; one that borrowed another's attitude is not judged by it. */
export function navInputsAll(run: RunInfo): { name: string; checks: NavCheck[] }[] {
  const first = navInputs(run);
  if (!first) return [];
  const own = detectObjects(run).candidates.filter((c) => c.cls === "navigation" && LLA(c) && c.picks.vn && c.picks.ve && c.name !== first.name);
  return [first, ...own.map((c) => ({ c, n: navInputs(run, c.name) })).flatMap(({ c, n }) => (n ? [{ ...n, checks: n.checks.filter((k) => k.check === "posvel" || c.attitude !== "none") }] : []))];
}
export function navInputs(run: RunInfo, of?: string | null): { name: string; checks: NavCheck[] } | null {
  const cands = detectObjects(run).candidates.filter((c) => LLA(c) && c.picks.vn && c.picks.ve);
  const c = cands.find((x) => of && x.name === of) ?? cands.find((x) => x.cls === "navigation") ?? cands[0];      // `of`: the solution an answer speaks of
  const ins = suggestIns(run);
  if (!c && !ins.acc) return null;
  const id = (r: keyof Candidate["picks"]) => c?.picks[r]?.id;
  const att = c && c.attitude === "angles" && c.picks.roll && c.picks.pitch && c.picks.yaw
    ? { kind: "euler" as const, sigs: [id("roll")!, id("pitch")!, id("yaw")!], unit: angleUnit(c.picks.roll.name) }
    : c && c.attitude === "quaternion" ? { kind: "quat" as const, sigs: [id("qw")!, id("qx")!, id("qy")!, id("qz")!], unit: "rad" as const }
    : ins.att;
  const vel = c && c.picks.vd ? [id("vn")!, id("ve")!, id("vd")!] : null;
  const ap = att ? { att: att.kind, angleUnit: att.unit } : {};
  const checks: NavCheck[] = [];
  if (c && vel) checks.push({ check: "posvel", ids: [id("lat")!, id("lon")!, id("alt")!, ...vel], params: {} });
  if (vel && att && ins.acc) checks.push({ check: "velimu", ids: [...vel, ...att.sigs, ...ins.acc], params: { ...ap, accUnit: ins.accUnit } });
  if (att && ins.gyro) checks.push({ check: "gyroatt", ids: [...att.sigs, ...ins.gyro], params: { ...ap, gyroUnit: ins.gyroUnit } });
  return checks.length ? { name: c?.name ?? run.name, checks } : null;
}

const cache = new Map<string, { key: string; evs: Omit<Ev, "run">[] }>();
const fmt = (v: number) => (Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 1 ? v.toFixed(2) : v.toPrecision(2));
const leaf = (id: string) => id.slice(id.indexOf("/") + 1);

/** The file's own events (cached per file, its version and the settings); the pairs' stretches into autoMarks. Asked for by the plots, the list, the finding and the map at one moment: one question for each file, and one more after it if the
 *  file or the settings changed meanwhile (the answer kept is by its question). */
const asking = new Map<string, Promise<Omit<Ev, "run">[]>>();
export function autoEventsOf(rid: string): Promise<Omit<Ev, "run">[]> {
  const next = (asking.get(rid) ?? Promise.resolve([])).then(() => workOut(rid), () => workOut(rid));
  asking.set(rid, next);
  void next.finally(() => { if (asking.get(rid) === next) asking.delete(rid); }).catch(() => { /* told to who asked */ });
  return next;
}

async function workOut(rid: string): Promise<Omit<Ev, "run">[]> {
  const st = useApp.getState();
  const run = st.runs.find((r) => r.id === rid);
  if (!run || run.format === "derived") return [];
  const o = st.autoEvents;
  const data = run.signals.filter((s) => !s.labels);
  const statesSigs = run.signals.filter((s) => s.labels);
  const pairs = setpointPairs(data.map((s) => s.id));
  const logModes = (st.logs[rid]?.events ?? []).filter((e) => e.kind === "mode");
  const modeSig = statesSigs.find((s) => /mode|phase|state/i.test(s.name)) ?? statesSigs[0];
  const cands = detectObjects(run).candidates;
  const { truthNavPairs } = await import("./found");
  const truthnav = truthNavPairs(cands).filter((p) => LLA(p.truth) && LLA(p.nav)).map((p) => ({ name: `${p.nav.name} − ${p.truth.name}`,
    truth: ["lat", "lon", "alt"].map((r) => p.truth.picks[r as "lat"]!.id), nav: ["lat", "lon", "alt"].map((r) => p.nav.picks[r as "lat"]!.id) }));
  const navs = navInputsAll(run);
  const req = {
    pairs: pairs.map((p) => [p.setpoint, p.measured]),
    ...(logModes.length ? { modes: { t: logModes.map((e) => e.t), labels: logModes.map((e) => e.text) } } : modeSig ? { modeId: modeSig.id } : {}),
    stateIds: statesSigs.map((s) => s.id),
    states: o.states && !run.log ? statesSigs.slice(0, 50).map((s) => s.id) : [],
    commands: pairs.map((p) => p.setpoint), truthnav, navcheck: navs.flatMap((n) => n.checks.map((c) => ({ ...c, name: n.name }))),
    opts: o,
  };
  const key = `${run.samples}:${run.timeOffset}:${st.lang}:${JSON.stringify(req)}`;
  const hit = cache.get(rid);
  if (hit && hit.key === key) return hit.evs;
  const tr = (k: TKey, v?: Record<string, string | number>) => translate(st.lang, k, v);
  const label = (sid: string, code: number | string) => {
    const s = run.signals.find((x) => x.id === sid);
    return s?.labels?.[String(code)] ?? String(code);
  };
  const modeName = (m: string) => (logModes.length || !modeSig ? m : label(modeSig.id, m));
  const evs: Omit<Ev, "run">[] = [];
  const marks: PairMarks[] = [];
  try {
    const r = await api.autoEvents(req);
    for (const p of r.tracking) {
      const pm: PairMarks = { sp: p.setpoint, ms: p.measured, error: [], inactive: [] };
      for (const sp of p.spans) {
        const off = sp.status === "inactive";
        (off ? pm.inactive : pm.error).push([sp.t0, sp.t1]);
        const v = { name: leaf(p.measured), cmd: leaf(p.setpoint), peak: fmt(sp.peak), s: fmt(sp.t1 - sp.t0), mode: sp.mode ? modeName(sp.mode) : "" };
        evs.push({ t: sp.t0, t2: sp.t1, kind: "tracking", level: off ? "info" : "warning",
          text: off ? tr(sp.why === "mode" ? "evInactiveMode" : "evInactiveFrozen", v) : tr(sp.mode ? "evTrackingMode" : "evTracking", v) });
      }
      marks.push(pm);
    }
    for (const s of r.states) for (const c of s.changes)
      evs.push({ t: c.t, kind: "state", level: "info", text: tr("evState", { name: leaf(s.sig), from: label(s.sig, c.from), to: label(s.sig, c.to) }) });
    for (const c of r.commands) for (const s of c.steps)
      evs.push({ t: s.t, kind: "command", level: "info", text: tr("evCommand", { name: leaf(c.sig), from: fmt(s.from), to: fmt(s.to) }) });
    for (const n of r.naverr) for (const s of n.spans)
      evs.push({ t: s.t0, t2: s.t1, kind: "navigation", level: "warning", text: tr("evNavErr", { name: n.name, peak: fmt(s.peak), s: fmt(s.t1 - s.t0) }) });
    for (const n of r.navcheck) for (const s of n.spans)
      evs.push({ t: s.t0, t2: s.t1, kind: "navigation", level: "warning",
        text: tr(`evNav_${n.check}` as TKey, { name: n.name, peak: fmt(s.peak), unit: n.unit ?? "", s: fmt(s.t1 - s.t0) }) });
  } catch { /* a signal closed meanwhile: nothing this time */ }
  evs.sort((a, b) => a.t - b.t);
  cache.set(rid, { key, evs });
  useApp.setState((s) => ({ autoMarks: { ...s.autoMarks, [rid]: marks } }));
  return evs;
}

/** Every open file's own events, worked out (the Story asks before it starts) */
export async function ensureAutoEvents(): Promise<void> {
  for (const r of useApp.getState().runs) if (r.format !== "derived") await autoEventsOf(r.id);
}
/** The warnings of every file computed so far, as the replay / story marks take them */
export function autoWarnings(): { t: number; text: string; level: "warning" }[] {
  const st = useApp.getState();
  return [...cache.entries()].flatMap(([rid, c]) => {
    const many = st.runs.filter((r) => r.format !== "derived").length > 1;
    return c.evs.filter((e) => e.level === "warning").map((e) => ({ t: e.t, text: (many ? `${fileLabel(st.runs, rid)}: ` : "") + e.text, level: "warning" as const }));
  });
}
