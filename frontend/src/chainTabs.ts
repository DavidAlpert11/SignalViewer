/* N16 (owner, 2026-12-08: "an end-to-end solution with automatic built-in plots - the user only sets up his recording"):
   the chain's tabs from /api/chain (backend/svcore/chain.py) - a tab per stage the recording has, each element a plot
   titled with its status, the command dashed under its response, the mode as a lane over every time plot. Pure: the
   tabs are worked out here, found.ts endToEnd draws them (chainTabs.test.ts). */
import type { ChainResult, ChainElement } from "./api";
import type { LineStyle } from "./store/model";

export const CHAIN_MARK: Record<string, string> = { ok: "✔", partial: "◐", limit: "◐", doubt: "?", error: "✖", inactive: "–", none: "?" };
const leaf = (id: string) => id.slice(id.indexOf("/") + 1).replace(/ \[[^\]]*\]$/, "");
const last = (id: string) => leaf(id).split(/[./]/).pop()!.toLowerCase();

/** WA-5 (owner, 2026-12-24: how he checks a run): the map and the navigation come first (found.ts endToEnd), then what the
 *  sensors said, whether guidance's and control's commands were closed, and the model's own soundness last. */
const TAB_ORDER = ["sensors", "guidance", "control", "actuators", "mixer", "sixdof"] as const;

type ChainPlot = { title: string; ids: string[]; extra?: { hint: string } };
type Look = Record<string, { lineStyle?: LineStyle; label?: string }>;
interface ChainTab {
  name: string;
  check: (typeof TAB_ORDER)[number];
  plots: ChainPlot[];
  lanes?: string[];
  look?: Look;
  /** GEN 8: the first plots, that prove the stage's answer; the others are a press away */
  fold?: number;
}

/** the 6-DOF's own signals in plots of a kind each (the position goes on the map) */
const SIXDOF_GROUPS: [string, RegExp][] = [
  ["alt", /^(alt|altitude|h|height)$/], ["attitude", /^(roll|pitch|yaw|phi|theta|psi)$/], ["velocity", /^(n|e|d|vn|ve|vd|vel_n|vel_e|vel_d)$/],
  ["alpha / beta", /^(alpha|aoa|alfa|beta|aos|sideslip)$/], ["nz", /^(nz|n_z|load_factor|gload|an)$/], ["p / q / r", /^(p|q|r|rollrate|pitchrate|yawrate|wx|wy|wz)$/],
  ["thrust", /^(thrust|thrust_n)$/], ["mass", /^(mass|m|weight)$/],
];

/** The model's symbols, as every engineer writes them: they stay, and the legend says what each is */
const SYMBOLS: [string, RegExp][] = [["alpha", /^(alpha|aoa|alfa)$/], ["beta", /^(beta|aos|sideslip)$/], ["nz", /^(nz|n_z)$/], ["p", /^p$/], ["q", /^q$/], ["r", /^r$/]];

/** A mark follows its sentence: a stage in which nothing stands out is sound, whatever its table holds that is worth knowing. */
export function stageMark(ch: ChainResult, stage: string): string {
  const st = (ch.stages as Record<string, { status: string } | undefined>)[stage]?.status ?? "none", f = ch.answer?.front;
  if (!f?.list || !f.stages) return CHAIN_MARK[st] ?? "?";
  if (f.stages[stage]) return st === "ok" || st === "none" || st === "inactive" ? CHAIN_MARK.limit : CHAIN_MARK[st] ?? "?";
  return st === "none" || st === "inactive" ? CHAIN_MARK[st] : f.cards?.[stage]?.ok ? CHAIN_MARK.ok : CHAIN_MARK[st] ?? "?";
}
/** ... and an element's: off only where the list names one of its signals. */
function mark(e: ChainElement, ch: ChainResult): string {
  const f = ch.answer?.front;
  if (!f?.list || !["error", "limit", "partial", "doubt"].includes(e.status)) return CHAIN_MARK[e.status] ?? "";
  const named = new Set(f.list.items.flatMap((q) => [...q.signals, ...q.also]));
  return e.ids.some((i) => named.has(i.slice(i.indexOf("/") + 1)) || named.has(leaf(i))) ? CHAIN_MARK[e.status] : "";
}
const title = (e: ChainElement, kinds: Record<string, string>, ch: ChainResult) =>
  `${mark(e, ch)} ${e.label}${e.kind && kinds[e.kind] ? ` · ${kinds[e.kind]}` : ""}`.trim();

/** What each check of a plot is, in words (`is`: by its kind), and what was found - said when its title is pointed at. */
const said = (e: ChainElement, is?: (kind: string) => string): { extra?: { hint: string } } => {
  const hint = [e.kind && is?.(e.kind), e.text].filter(Boolean).join("\n");
  return hint ? { extra: { hint } } : {};
};

const PROOF = 2;
/** The plots in the order they prove the stage's answer: of what departs in it, the heaviest first, then as its table stands; `fold`:
 *  how many are drawn at once - the others below them (one that would be left alone is drawn as well). */
export function proof(ch: ChainResult, stage: string, plots: ChainPlot[]): { plots: ChainPlot[]; fold?: number } {
  const f = ch.answer?.front, mine = (f?.list?.items ?? []).flatMap((q) => (q.stage === stage ? [...q.signals].reverse() : []));
  const beside = f?.list?.named ?? [];                    // one that is off beside another is off as well: before what is sound
  const table = (f?.cards?.[stage]?.rows ?? []).flatMap((r) => r.ids.map((i) => i.slice(i.indexOf("/") + 1)));
  const at = (xs: string[], p: ChainPlot) => { const k = p.ids.map((i) => xs.indexOf(i.slice(i.indexOf("/") + 1))).filter((x) => x >= 0); return k.length ? Math.min(...k) : Infinity; };
  const by = plots.slice(0, 12).map((p, i) => ({ p, i, a: Math.min(at(mine, p), at(beside, p) + 1000), b: at(table, p) }));
  by.sort((x, y) => (x.a === y.a ? 0 : x.a - y.a) || (x.b === y.b ? 0 : x.b - y.b) || x.i - y.i);
  const off = by.filter((x) => x.a !== Infinity).length, fold = off ? Math.min(off, PROOF) : PROOF;
  return { plots: by.map((x) => x.p), ...(f?.cards && by.length > fold + 1 ? { fold } : {}) };
}

/** A finding's own signal is on its stage's screen: one that no check of the stage draws gets a plot, with its command. */
function accused(ch: ChainResult, stage: string, plots: ChainPlot[], look: Look) {
  const rid = ch.runId, has = (n: string) => plots.some((p) => p.ids.includes(`${rid}/${n}`));
  const new_: ChainPlot[] = [];
  for (const q of ch.answer?.front?.list?.items ?? []) {
    const own = q.signals[q.signals.length - 1];
    if (q.stage !== stage || !own || has(own) || new_.some((p) => p.ids.includes(`${rid}/${own}`))) continue;
    new_.push({ title: leaf(`${rid}/${own}`), ids: [`${rid}/${own}`], extra: { hint: q.text } });
    for (const c of q.signals.slice(0, -1)) if (!has(c)) { new_[new_.length - 1].ids.push(`${rid}/${c}`); look[`${rid}/${c}`] = { lineStyle: "dash" }; }
  }
  plots.unshift(...new_);
}

/** The tabs of one file's chain, in the order a run is checked. */
export function chainTabs(ch: ChainResult, is?: (kind: string) => string): ChainTab[] {
  const out: ChainTab[] = [];
  const lanes = ch.mode ? [ch.mode] : undefined;
  const W = ch.stageWords, K = ch.kindWords;
  for (const stage of TAB_ORDER) {
    const s = ch.stages[stage];
    if (!s) continue;
    const name = `${stageMark(ch, stage)} ${W[stage]}`.trim();
    const look: Look = {};
    const plots: ChainPlot[] = [];
    if (stage === "sixdof") {
      const ids = (s.elements[0]?.ids ?? []).filter((id) => !/^(lat|lon|latitude|longitude)$/.test(last(id)));
      for (const [g, rx] of SIXDOF_GROUPS) {
        const xs = ids.filter((id) => rx.test(last(id)));
        for (const id of xs) {
          const k = SYMBOLS.find(([, q]) => q.test(last(id)))?.[0], w = k && is?.(`sym_${k}`);
          if (w) look[id] = { label: `${leaf(id)} - ${w}` };
        }
        if (xs.length) plots.push({ title: `${s.elements[0].label} · ${K[g] ?? g}`, ids: xs });
      }
    } else if (stage === "sensors") {
      for (const e of s.elements) {
        if (e.sensor === "imu") {
          const acc = e.ids.filter((id) => /acc|^a[xyz]$|^f_[xyz]$/.test(last(id))), gyro = e.ids.filter((id) => !acc.includes(id));
          if (acc.length) plots.push({ title: `${title(e, K, ch)} · acc`, ids: acc });
          if (gyro.length) plots.push({ title: `${title(e, K, ch)} · gyro`, ids: gyro });
          continue;
        }
        // the sensor against the truth it is compared with (the GPS: its altitude; its track is on the map)
        const mine = e.sensor === "gps" ? e.ids.slice(-1) : e.ids;
        const ref = e.sensor === "gps" ? (e.ref ?? []).slice(-1) : (e.ref ?? []);
        for (const r of ref) look[r] = { lineStyle: "dash" };
        plots.push({ title: title(e, K, ch), ids: [...mine, ...ref], ...said(e, is) });
      }
    } else if (stage === "mixer") {
      const head = s.elements[0];
      if (head) plots.push({ title: `${title(head, K, ch)}: ${head.text}`, ids: head.ids });
      const outs = s.elements.slice(1);
      for (const e of outs) plots.push({ title: title(e, K, ch), ids: e.ids, ...said(e, is) });
    } else {
      // loops: each command / response pair, the command dashed; an output with no feedback alone; the speed weight
      const byKind = [...s.elements].sort((a, b) => (a.kind ?? "").localeCompare(b.kind ?? ""));
      const answered = new Set(s.elements.filter((e) => e.ids.length === 2).map((e) => e.ids[0]));
      for (const e of byKind) {
        if (!e.ids.length) continue;
        // an acceleration command against the acceleration achieved: with its answer recorded that plot stands already; without
        // one, beside the IMU's axis that felt it - a command alone shows nothing achieved
        if (e.kind === "accel" && e.ids.length === 1) {
          const ax = /[xyz]$/.exec(((e.numbers ?? {}) as { axis?: string }).axis ?? "")?.[0];
          const felt = (ch.stages.sensors?.elements ?? []).flatMap((q) => (q.sensor === "imu" ? q.ids : [])).find((id) => ax && new RegExp(`(acc.*${ax}|^a${ax}|^f_${ax})$`).test(last(id)));
          if (answered.has(e.ids[0]) || !felt) continue;
          look[e.ids[0]] = { lineStyle: "dash" };
          plots.push({ title: title(e, K, ch), ids: [felt, e.ids[0]] });
          continue;
        }
        if (e.ids.length === 2 && e.kind !== "speedweight") {
          const [sp, ms] = e.ids;
          look[sp] = { lineStyle: "dash" };
          plots.push({ title: title(e, K, ch), ids: [ms, sp], ...said(e, is) });
        } else if (e.kind !== "path") plots.push({ title: title(e, K, ch), ids: e.ids, ...said(e, is) });
      }
    }
    accused(ch, stage, plots, look);
    if (plots.length) out.push({ name, check: stage, ...proof(ch, stage, plots), lanes, look });
  }
  return out;
}

/** The chain's counts for the toast: errors, limitations, doubtful */
export function chainCounts(ch: ChainResult): { e: number; l: number; d: number } {
  const n = (st: string) => ch.table.filter((r) => r.status === st).length;
  return { e: n("error"), l: n("limit"), d: n("doubt") };
}
