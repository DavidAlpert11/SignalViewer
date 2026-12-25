/* N16 (owner, 2026-12-08: "an end-to-end solution with automatic built-in plots - the user only sets up his recording"):
   the chain's tabs from /api/chain (backend/svcore/chain.py) - a tab per stage the recording has, each element a plot
   titled with its status, the command dashed under its response, the mode as a lane over every time plot. Pure: the
   tabs are worked out here, found.ts endToEnd draws them (chainTabs.test.ts). */
import type { ChainResult, ChainElement } from "./api";
import type { LineStyle } from "./store/model";

export const CHAIN_MARK: Record<string, string> = { ok: "✔", limit: "◐", doubt: "?", error: "✖", inactive: "–", none: "?" };
const leaf = (id: string) => id.slice(id.indexOf("/") + 1).replace(/ \[[^\]]*\]$/, "");
const last = (id: string) => leaf(id).split(/[./]/).pop()!.toLowerCase();

/** WA-5 (owner, 2026-12-24: how he checks a run): the map and the navigation come first (found.ts endToEnd), then what the
 *  sensors said, whether guidance's and control's commands were closed, and the model's own soundness last. */
const TAB_ORDER = ["sensors", "guidance", "control", "actuators", "mixer", "sixdof"] as const;

type ChainPlot = { title: string; ids: string[]; extra?: { hint: string } };
interface ChainTab {
  name: string;
  check: (typeof TAB_ORDER)[number];
  plots: ChainPlot[];
  lanes?: string[];
  look?: Record<string, { lineStyle: LineStyle }>;
}

/** the 6-DOF's own signals in plots of a kind each (the position goes on the map) */
const SIXDOF_GROUPS: [string, RegExp][] = [
  ["alt", /^(alt|altitude|h|height)$/], ["attitude", /^(roll|pitch|yaw|phi|theta|psi)$/], ["velocity", /^(n|e|d|vn|ve|vd|vel_n|vel_e|vel_d)$/],
  ["alpha / beta", /^(alpha|aoa|alfa|beta|aos|sideslip)$/], ["nz", /^(nz|n_z|load_factor|gload|an)$/], ["p / q / r", /^(p|q|r|rollrate|pitchrate|yawrate|wx|wy|wz)$/],
  ["thrust", /^(thrust|thrust_n)$/], ["mass", /^(mass|m|weight)$/],
];

const title = (e: ChainElement, kinds: Record<string, string>) =>
  `${CHAIN_MARK[e.status] ?? ""} ${e.label}${e.kind && kinds[e.kind] ? ` · ${kinds[e.kind]}` : ""}`.trim();

/** What each check of a plot is, in words (`is`: by its kind), and what was found - said when its title is pointed at. */
const said = (e: ChainElement, is?: (kind: string) => string): { extra?: { hint: string } } => {
  const hint = [e.kind && is?.(e.kind), e.text].filter(Boolean).join("\n");
  return hint ? { extra: { hint } } : {};
};

/** The tabs of one file's chain, in the order a run is checked. */
export function chainTabs(ch: ChainResult, is?: (kind: string) => string): ChainTab[] {
  const out: ChainTab[] = [];
  const lanes = ch.mode ? [ch.mode] : undefined;
  const W = ch.stageWords, K = ch.kindWords;
  for (const stage of TAB_ORDER) {
    const s = ch.stages[stage];
    if (!s) continue;
    const name = `${CHAIN_MARK[s.status] ?? ""} ${W[stage]}`.trim();
    const look: Record<string, { lineStyle: LineStyle }> = {};
    const plots: ChainPlot[] = [];
    if (stage === "sixdof") {
      const ids = (s.elements[0]?.ids ?? []).filter((id) => !/^(lat|lon|latitude|longitude)$/.test(last(id)));
      for (const [g, rx] of SIXDOF_GROUPS) {
        const xs = ids.filter((id) => rx.test(last(id)));
        if (xs.length) plots.push({ title: `${s.elements[0].label} · ${K[g] ?? g}`, ids: xs });
      }
    } else if (stage === "sensors") {
      for (const e of s.elements) {
        if (e.sensor === "imu") {
          const acc = e.ids.filter((id) => /acc|^a[xyz]$|^f_[xyz]$/.test(last(id))), gyro = e.ids.filter((id) => !acc.includes(id));
          if (acc.length) plots.push({ title: `${title(e, K)} · acc`, ids: acc });
          if (gyro.length) plots.push({ title: `${title(e, K)} · gyro`, ids: gyro });
          continue;
        }
        // the sensor against the truth it is compared with (the GPS: its altitude; its track is on the map)
        const mine = e.sensor === "gps" ? e.ids.slice(-1) : e.ids;
        const ref = e.sensor === "gps" ? (e.ref ?? []).slice(-1) : (e.ref ?? []);
        for (const r of ref) look[r] = { lineStyle: "dash" };
        plots.push({ title: title(e, K), ids: [...mine, ...ref], ...said(e, is) });
      }
    } else if (stage === "mixer") {
      const head = s.elements[0];
      if (head) plots.push({ title: `${title(head, K)}: ${head.text}`, ids: head.ids });
      const outs = s.elements.slice(1);
      for (const e of outs) plots.push({ title: title(e, K), ids: e.ids, ...said(e, is) });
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
          plots.push({ title: title(e, K), ids: [felt, e.ids[0]] });
          continue;
        }
        if (e.ids.length === 2 && e.kind !== "speedweight") {
          const [sp, ms] = e.ids;
          look[sp] = { lineStyle: "dash" };
          plots.push({ title: title(e, K), ids: [ms, sp], ...said(e, is) });
        } else if (e.kind !== "path") plots.push({ title: title(e, K), ids: e.ids, ...said(e, is) });
      }
    }
    if (plots.length) out.push({ name, check: stage, plots: plots.slice(0, 12), lanes, look });
  }
  return out;
}

/** The chain's counts for the toast: errors, limitations, doubtful */
export function chainCounts(ch: ChainResult): { e: number; l: number; d: number } {
  const n = (st: string) => ch.table.filter((r) => r.status === st).length;
  return { e: n("error"), l: n("limit"), d: n("doubt") };
}
