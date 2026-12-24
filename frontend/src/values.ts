import type { RunInfo } from "./api";

/** File types the app opens (file dialogs, "choose the original", "locate"...). */
export const DATA_EXTS = [".csv", ".txt", ".tsv", ".dat", ".mat", ".bin", ".tlog", ".ulg", ".mcap", ".h5", ".hdf5", ".parquet", ".pq", ".asc", ".log", ".blf", ".mf4", ".nmea", ".svraw", ".pcap", ".pcapng", ".cap", ".raw", ".dump"];
/** F34: the part of the run list that says "the data changed" - for the effects that fetch data.
 *  The versions come from the server: a reload or a live update of a file, a derived signal
 *  replaced under the same name, a Python operation whose code changed. */
export function runsDataKey(runs: RunInfo[]): string {
  return runs.map((r) => `${r.id}:${r.timeOffset}:${r.samples}:${r.signals.length}:${r.version ?? ""}`
    + (r.format === "derived" ? `:${r.signals.map((s) => s.version ?? "").join(",")}` : "")).join("|");
}

/** T60: the extensions of the user's own readers join the list (it is read wherever it is used). */
export function addDataExts(exts: string[]) {
  for (const e of exts) if (!DATA_EXTS.includes(e.toLowerCase())) DATA_EXTS.push(e.toLowerCase());
}
/** Flight-log formats: their own time per message, a Log panel, health checks. */
export const LOG_FORMATS = new Set(["bin", "tlog", "ulg"]);

/* ------------------------------------------------------------------ text values
   A signal with text values (a CSV column such as "IDLE" / "ARMED", an ArduPilot flight mode)
   holds integer codes; its `labels` map turns them back into text everywhere a value is shown. */

const cache = new WeakMap<RunInfo[], Map<string, Record<string, string> | undefined>>();

export function labelsOf(runs: RunInfo[], sig: string): Record<string, string> | undefined {
  let m = cache.get(runs);
  if (!m) { m = new Map(); cache.set(runs, m); }
  if (m.has(sig)) return m.get(sig);
  const rid = sig.slice(0, sig.indexOf("/"));
  const info = runs.find((r) => r.id === rid)?.signals.find((x) => x.id === sig);
  const l = info?.labels && Object.keys(info.labels).length ? info.labels : undefined;
  m.set(sig, l);
  return l;
}

/** The text of a code (unknown code: the number itself). */
export function labelText(labels: Record<string, string> | undefined, v: number | null | undefined): string | null {
  if (v === null || v === undefined || !Number.isFinite(v)) return null;
  if (labels && Number.isInteger(v) && labels[String(v)] !== undefined) return labels[String(v)];
  return null;
}

/* ------------------------------------------------------------------ state colours
   Distinct, calm colours that keep white or dark text readable; the same code always gets the
   same colour (in every plot and in the legend). */
const STATE_LIGHT = ["#4C78A8", "#F58518", "#54A24B", "#B279A2", "#E45756", "#72B7B2",
  "#9D755D", "#EECA3B", "#FF9DA6", "#79706E", "#3189AE", "#A0CBE8"];
const STATE_DARK = ["#5B8FD0", "#F59A3D", "#62B85A", "#C08CC0", "#EA6B6A", "#7FCAC4",
  "#B08A70", "#E6C547", "#FFA8B2", "#9A918E", "#3E9CC4", "#A9D1EE"];

export function stateColor(code: number, theme: "light" | "dark"): string {
  const pal = theme === "dark" ? STATE_DARK : STATE_LIGHT;
  const i = ((Math.round(code) % pal.length) + pal.length) % pal.length;
  return pal[i];
}

/** Black or white text on a colour (WCAG contrast). */
export function inkOn(hex: string): string {
  const n = parseInt(hex.slice(1), 16);
  const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => { const s = c / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; });
  const L = 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  return (L + 0.05) / 0.05 > 1.05 / (L + 0.05) ? "#111418" : "#ffffff";
}

/** A size in bytes for people: 512 B, 40 KB, 3.2 MB, 1.25 GB. */
export function fmtSize(n?: number | null) {
  if (n == null) return "";
  if (n < 1024) return `${n} B`;
  if (n < 1048576) return `${(n / 1024).toFixed(0)} KB`;
  if (n < 1073741824) return `${(n / 1048576).toFixed(1)} MB`;
  return `${(n / 1073741824).toFixed(2)} GB`;
}

/** UAT: the files a plot's lines come from - a made signal counts as the files it was made from (a condition on Euler
 *  angles made from a quaternion is a stretch of the quaternion's file: its lane belongs in their plot) */
export function runsBehind(runs: RunInfo[], sigIds: string[]): Set<string> {
  const out = new Set<string>(), seen = new Set<string>();
  const made = new Map((runs.find((r) => r.format === "derived")?.signals ?? []).map((s) => [s.id, s.sources ?? []]));
  const walk = (id: string) => {
    if (seen.has(id)) return;
    seen.add(id);
    const rid = id.slice(0, id.indexOf("/"));
    out.add(rid);
    for (const src of made.get(id) ?? []) walk(src);
  };
  sigIds.forEach(walk);
  return out;
}

/** UAT2: how many decimals a time needs in these files - their finest sample step (0.02 s: 2; 0.001 s: 3), so a
 *  cursor time reads 230.11, not 230.1081111 (float noise of a drag) */
export function timeDecimals(runs: RunInfo[]): number {
  let dt = Infinity;
  for (const r of runs) {
    if (r.format === "derived" || r.format === "group" || !(r.samples > 1) || !(r.end > r.start)) continue;
    dt = Math.min(dt, (r.end - r.start) / (r.samples - 1));
  }
  if (!Number.isFinite(dt)) return 3;
  return Math.min(6, Math.max(0, Math.ceil(-Math.log10(dt) - 1e-9)));
}

/** RW-1.9: ONE text for a cursor's time, wherever it is written (the Inspector's field, the plot's flag, the timeline,
 *  the status bar - they read "30", "30.00" and "29.995" for one cursor). A cursor stands between samples too and its
 *  values are interpolated there, so the time keeps one decimal more than the files' sample step (0.01 s: 29.995) -
 *  the float noise of a drag still goes (230.1081111 -> 230.108). */
export const cursorDecimals = (runs: RunInfo[]): number => Math.min(6, timeDecimals(runs) + 1);
/** The cursor's time as a number, rounded as it is written. */
export const cursorTime = (t: number, dec: number): number => Number(t.toFixed(dec));
/** ... and as text: plain digits (no grouping), no trailing zeros - or `fixed`, for a place that must not change its
 *  width while the time runs (the timeline's clock). */
export function cursorTimeText(t: number | null | undefined, dec: number, fixed = false): string {
  if (t === null || t === undefined || !Number.isFinite(t)) return "—";
  // WA-1: a clock's time (seconds since 1970, 2000 .. 2100) as its axis writes it - "09:22:35.5", not 1797844955.5
  if (t >= 946684800 && t < 4102444800) {
    const s = new Date(Math.round(t * 1000)).toISOString().slice(11, 23);
    const cut = dec > 0 ? s.slice(0, 9 + Math.min(3, dec)) : s.slice(0, 8);
    return fixed ? cut : cut.includes(".") ? cut.replace(/\.?0+$/, "") : cut;
  }
  return fixed ? t.toFixed(dec) : String(cursorTime(t, dec));
}
