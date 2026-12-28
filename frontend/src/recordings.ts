/* MR (docs/dev/contracts_up_mr.md §3): a RECORDING is one run as the user sees it - a data file, or files joined into one
   (RG: the backend lists the joined one as a run of format "group" with group.members; its files stay open too). */
import type { RunInfo, SignalInfo } from "./api";
import { runLabels } from "./names";

export interface Recording { id: string; tag: string; color: string; label: string;
  runIds: string[];   // every run id whose signals belong to it: [id], or [groupId, ...members]
  members: string[];  // its files: [id], or the group's members
  joined: boolean }

export function listRecordings(runs: RunInfo[]): Recording[] {
  const inGroup = new Set(runs.flatMap((r) => (r.format === "group" ? r.group?.members ?? [] : [])));
  const labels = runLabels(runs);
  return runs.filter((r) => r.format !== "derived" && !inGroup.has(r.id)).map((r) => {
    const members = r.format === "group" ? r.group?.members ?? [] : [r.id];
    return { id: r.id, tag: r.tag ?? "", color: r.color ?? "", label: labels.get(r.id) ?? r.name,
      runIds: r.format === "group" ? [r.id, ...members] : [r.id], members, joined: r.format === "group" };
  });
}

/** The recording a run id or signal id ("<runId>/<name>") belongs to; null for derived signals and unknown runs. */
export function recordingOf(runs: RunInfo[], runOrSig: string): string | null {
  const rid = runOrSig.split("/")[0];
  const r = runs.find((x) => x.id === rid);
  if (!r || r.format === "derived") return null;
  return runs.find((x) => x.format === "group" && x.group?.members.includes(rid))?.id ?? rid;
}

/** Q91: the sources a derived signal KEEPS when it is made for another file - `params.pinned`, their
 *  indexes: {run_b.csv:Speed} in an expression of x, the baseline of a Compare difference. The other
 *  sources say which file the signal belongs to and are swapped for that file's. */
export const pinnedOf = (s?: SignalInfo): Set<number> =>
  new Set(Array.isArray(s?.params?.pinned) ? (s!.params!.pinned as unknown[]).filter((i): i is number => typeof i === "number") : []);

/** IV perf: what is worked out once per list of the open files - the store hands out a new list whenever a file or a
 *  made signal changes, so an answer is kept as long as its list. homeRecording / homeFile are asked per line on every
 *  colour pass, legend, signal list and hidden-recording check: without this a made signal of made signals walked its
 *  sources (each a search of the list) on every one - once per PATH to the files, exponential in the depth. */
interface PerRuns { made: Map<string, SignalInfo>; home: Map<string, string | null>; file: Map<string, string | null>; of: Map<string, string[]>; count?: number }
const perRuns = new WeakMap<RunInfo[], PerRuns>();
function memoOf(runs: RunInfo[]): PerRuns {
  let m = perRuns.get(runs);
  if (!m) {
    const made = new Map<string, SignalInfo>();
    for (const x of runs.find((r) => r.format === "derived")?.signals ?? []) if (!made.has(x.id)) made.set(x.id, x);
    m = { made, home: new Map(), file: new Map(), of: new Map() };
    perRuns.set(runs, m);
  }
  return m;
}

/** A made signal's home by `leaf` (a recording or a file), each made signal followed once per list of files: the one
 *  home all its free (not pinned) sources have; null when they have two or more, or none. */
function madeHome(runs: RunInfo[], id: string, kept: Map<string, string | null>, leaf: (id: string) => string | null): string | null {
  const got = kept.get(id);
  if (got !== undefined) return got;
  kept.set(id, null);                      // a source that leads back here (the backend refuses one): none
  const s = memoOf(runs).made.get(id);
  if (!s?.sources?.length) return null;
  const pin = pinnedOf(s);
  const all = new Set(s.sources.filter((_x, i) => !pin.has(i)).map((x) => (x.startsWith("derived/") ? madeHome(runs, x, kept, leaf) : leaf(x))));
  const home = all.size === 1 ? [...all][0] : null;
  kept.set(id, home);
  return home;
}

/** IV1: the recording a signal belongs to - as recordingOf, and a derived signal belongs to the one recording all its
 *  free (not pinned) sources are of (derived sources followed); null when they are of two or more, or none. */
export function homeRecording(runs: RunInfo[], id: string): string | null {
  if (!id.startsWith("derived/")) return recordingOf(runs, id);
  return madeHome(runs, id, memoOf(runs).home, (x) => recordingOf(runs, x));
}

/** DRV-1: the made signals by the recording each is listed under (homeRecording); `null`: made from several, or their file is closed. */
export function madeByHome(runs: RunInfo[]): Map<string | null, SignalInfo[]> {
  const out = new Map<string | null, SignalInfo[]>();
  for (const s of runs.find((r) => r.format === "derived")?.signals ?? []) {
    const home = homeRecording(runs, s.id), at = out.get(home);
    if (at) at.push(s); else out.set(home, [s]);
  }
  return out;
}

/** IV3: a made signal's name without the file a copy of it was made for - "q_euler321.roll (run_b.csv)" ->
 *  "q_euler321.roll" (peers.ts peerName adds " (<file name>)" to a copy's stored name); the name itself otherwise. */
export function copyBase(runs: RunInfo[], name: string): string {
  if (!name.endsWith(")")) return name;
  for (const r of runs) if (r.format !== "derived" && name.endsWith(` (${r.name})`)) return name.slice(0, -r.name.length - 3);
  return name;
}

/** DRV-1: every recording a signal is made from, in the list's order: its home alone when it has one (a pinned baseline says
 *  nothing), else each of them ("Speed A - Speed B": A, B). */
export function recordingsMadeFrom(runs: RunInfo[], id: string): string[] {
  const home = homeRecording(runs, id);
  if (home) return [home];
  const order = new Map(runs.map((r, i) => [r.id, i]));
  return [...leavesOf(runs, id)].sort((a, b) => order.get(a)! - order.get(b)!);
}
/** The recordings of all its sources, the pinned ones too. */
function leavesOf(runs: RunInfo[], id: string): Set<string> {
  const { of, made } = memoOf(runs);
  const got = of.get(id);
  if (got) return new Set(got);
  if (!id.startsWith("derived/")) { const r = recordingOf(runs, id); return new Set(r ? [r] : []); }
  of.set(id, []);                                                       // a source that leads back here: nothing more
  const out = new Set((made.get(id)?.sources ?? []).flatMap((x) => [...leavesOf(runs, x)]));
  of.set(id, [...out]);
  return out;
}

const fileNames = (r: RunInfo) => [...new Set([r.name, r.path?.split(/[\\/]+/).pop() ?? ""])].filter(Boolean);
/** DRV-1: a made signal's name as a person reads it - without the files its stored name holds ("derivative(Speed (like_a.csv))
 *  (like_b.csv)" -> "derivative(Speed)": the badge says the file); one made of several recordings says which is which:
 *  "Speed A − Speed B". The stored name and the id stay (formulas, sessions). */
export function shortMade(runs: RunInfo[], s: SignalInfo): string {
  const files = runs.filter((r) => r.format !== "derived").flatMap((r) => fileNames(r).map((f) => ({ f: ` (${f})`, id: r.id })));
  const filesIn = (name: string) => {
    const at: { from: number; to: number; id: string }[] = [];
    for (let i = name.indexOf(" ("); i >= 0; i = name.indexOf(" (", i + 1)) {
      const hit = files.find((x) => name.startsWith(x.f, i));
      if (hit) at.push({ from: i, to: i + hit.f.length, id: hit.id });
    }
    return at;
  };
  // "Speed (a.csv) − Speed (b.csv)" ends with its second source's file, not with the file a copy was made for
  const stored = s.name, several = leavesOf(runs, s.id).size > 1;
  const name = several && filesIn(stored).length === s.sources?.length ? stored : copyBase(runs, stored), at = filesIn(name);
  if (!at.length) return name;
  const tagOf = (rec: string | null) => runs.find((r) => r.id === rec)?.tag ?? "";
  // the k-th file named is the k-th source's (a copy keeps the names of the original's files); else by the file's name,
  // and in a copy, whose names are not its own, not at all
  const inOrder = at.length === s.sources?.length;
  let out = "", from = 0;
  at.forEach((x, k) => {
    const tag = !several ? "" : inOrder ? tagOf(homeRecording(runs, s.sources![k])) : name === stored ? tagOf(recordingOf(runs, x.id)) : "";
    out += name.slice(from, x.from) + (tag ? ` ${tag}` : "");
    from = x.to;
  });
  return out + name.slice(from);
}

/** How many recordings are open (listRecordings' count, without their labels). */
export function recordingCount(runs: RunInfo[]): number {
  const m = memoOf(runs);
  if (m.count === undefined) m.count = countRecordings(runs);
  return m.count;
}
function countRecordings(runs: RunInfo[]): number {
  const inGroup = new Set(runs.flatMap((r) => (r.format === "group" ? r.group?.members ?? [] : [])));
  return runs.filter((r) => r.format !== "derived" && !inGroup.has(r.id)).length;
}

/** IV3: the tag of the recording a made signal belongs to (homeRecording), shown in its label when two or more
 *  recordings are open; "" otherwise. */
export function madeTag(runs: RunInfo[], id: string): string {
  if (!id.startsWith("derived/") || recordingCount(runs) < 2) return "";
  const rec = homeRecording(runs, id);
  return (rec && runs.find((r) => r.id === rec)?.tag) || "";
}

/** The distinct recordings of these signal ids, in listRecordings' order. */
export function recordingsOf(runs: RunInfo[], sigs: string[]): string[] {
  const got = new Set(sigs.map((s) => recordingOf(runs, s)));
  return listRecordings(runs).map((r) => r.id).filter((id) => got.has(id));
}

/** MR6: a name for files joined by hand - what their names share ("nominal_6dof.csv", "nominal_nav.csv" -> "nominal"),
 *  else the first one's. */
export function joinName(names: string[]): string {
  const bare = names.map((n) => n.replace(/\.[A-Za-z0-9]{1,6}$/, ""));
  let p = bare[0] ?? "";
  for (const n of bare.slice(1)) {
    let i = 0;
    while (i < p.length && i < n.length && p[i] === n[i]) i++;
    p = p.slice(0, i);
  }
  p = p.replace(/[\s_.-]+$/, "");
  return p.length >= 2 ? p : bare[0] || "recording";
}

/** MR6: the Join offer's set a file is in, while it still holds - every file open, none joined - else null. */
export function joinHintOf<S extends { ids: string[] }>(hints: S[], runs: RunInfo[], runId: string): S | null {
  const grouped = new Set(runs.flatMap((r) => (r.format === "group" ? r.group?.members ?? [] : [])));
  const open = new Set(runs.map((r) => r.id));
  return hints.find((h) => h.ids.includes(runId) && h.ids.every((x) => open.has(x) && !grouped.has(x))) ?? null;
}

/** MRp: a signal as the recording `recId` names it - a member file's signal in a joined recording is the joined
 *  one's link to it (`<label>.<name>` when two files share the name, else the name; backend svcore/recgroup.py
 *  link_run); null when the signal is not of that recording. */
export function signalInRecording(runs: RunInfo[], recId: string, sig: string): string | null {
  const rid = sig.slice(0, sig.indexOf("/")), name = sig.slice(sig.indexOf("/") + 1);
  if (rid === recId) return sig;
  const g = runs.find((r) => r.id === recId);
  const k = g?.format === "group" ? g.group?.members.indexOf(rid) ?? -1 : -1;
  if (!g || k < 0) return null;
  const label = g.group?.labels[k];
  const has = (n: string) => g.signals.some((s) => s.name === n);
  return label && has(`${label}.${name}`) ? `${recId}/${label}.${name}` : has(name) ? `${recId}/${name}` : null;
}

/** IV2: what an analysis looks at - a recording, or ONE file of a joined recording (`of`: the joined recording's id).
 *  Owner, 2026-12-17: links act on work, analyses choose locally - a joined recording never stops a tool from choosing
 *  one of its files. A file looked at alone is a Recording of its own run ids only. */
export interface Target extends Recording { of?: string }

/** A recording or file as the lists name it (its tag first, as on the legend), and in short (the tag alone). */
export const targetName = (r: Target) => (r.tag ? `${r.tag} · ${r.label}` : r.label);
export const targetShort = (r: Target) => r.tag || r.label;

/** Two targets that share no file: what *Compare with* may name beside the one looked at. */
export const apart = (a: Target, b: Target) => !a.members.some((m) => b.members.includes(m));

/** The choices of a local recording / file selector, in order: each recording, and under a joined one its files. */
export function analysisTargets(runs: RunInfo[]): Target[] {
  const labels = runLabels(runs);
  return listRecordings(runs).flatMap((r): Target[] => [r, ...(r.joined ? r.members.map((id) => {
    const f = runs.find((x) => x.id === id);
    return { id, tag: f?.tag ?? "", color: f?.color ?? r.color, label: labels.get(id) ?? f?.name ?? id,
      runIds: [id], members: [id], joined: false, of: r.id };
  }) : [])]);
}

/** The file a signal of a joined recording links to: `g/nav.lat` -> `b/lat` (the inverse of signalInRecording); the
 *  signal itself for any other run. */
export function memberSignal(runs: RunInfo[], sig: string): string {
  const rid = sig.slice(0, sig.indexOf("/")), name = sig.slice(sig.indexOf("/") + 1);
  const g = runs.find((r) => r.id === rid);
  if (g?.format !== "group" || !g.group) return sig;
  const has = (id: string, n: string) => !!runs.find((r) => r.id === id)?.signals.some((s) => s.name === n);
  const owners = g.group.members.filter((m) => has(m, name));
  if (owners.length === 1) return `${owners[0]}/${name}`;
  for (const [k, m] of g.group.members.entries()) {
    const p = `${g.group.labels[k]}.`;
    if (name.startsWith(p) && has(m, name.slice(p.length))) return `${m}/${name.slice(p.length)}`;
  }
  return sig;
}

/** IV2: the file a signal is of - a joined recording's link followed to its file; a made signal's, when all its free
 *  sources are of one file (as homeRecording, a file at a time); null otherwise. */
export function homeFile(runs: RunInfo[], id: string): string | null {
  const leaf = (x: string) => {
    const m = memberSignal(runs, x);
    return runs.some((r) => r.id === m.slice(0, m.indexOf("/"))) ? m.slice(0, m.indexOf("/")) : null;
  };
  return id.startsWith("derived/") ? madeHome(runs, id, memoOf(runs).file, leaf) : leaf(id);
}

/** IV2: does this signal (original or made) belong to what is looked at? */
export const inTarget = (runs: RunInfo[], t: Target, id: string): boolean =>
  t.of ? homeFile(runs, id) === t.id : homeRecording(runs, id) === t.id;

/** IV2: a signal as the target names it (a joined recording's link, or the file's own signal); null when not of it. */
export function signalInTarget(runs: RunInfo[], t: Target, sig: string): string | null {
  if (!t.of) return signalInRecording(runs, t.id, sig);
  const m = memberSignal(runs, sig);
  return m.startsWith(`${t.id}/`) ? m : null;
}
