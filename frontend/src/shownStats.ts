/* ANA (B1, F5, F6): numbers the Inspector shows, as the line is DRAWN (its scale and offset), and the cursor
   arithmetic - one place for the table and its copy (TSV). */
import type { Stats } from "./api";

export interface ShownStats { min: number; max: number; mean: number; rms: number; std: number; p2p: number;
  /** when the shown min / max happened (a negative scale swaps them); undefined from an older server */
  tMin?: number; tMax?: number; samples: number }

/** A line's statistics after y' = k·y + o. Min / max swap with a negative k; std and peak-to-peak scale by |k|;
 *  the RMS is sqrt(E[y'^2]) = sqrt(k^2·E[y^2] + 2·k·o·E[y] + o^2) - the offset counts (it was rms·|k|). */
export function shownStats(st: Stats, scale: number, offset: number): ShownStats {
  const k = scale, o = offset, tr = (v: number) => v * k + o;
  const flip = k < 0;
  const ms = k * k * st.rms * st.rms + 2 * k * o * st.mean + o * o;
  return {
    min: flip ? tr(st.max) : tr(st.min), max: flip ? tr(st.min) : tr(st.max),
    tMin: flip ? st.t_max : st.t_min, tMax: flip ? st.t_min : st.t_max,
    mean: tr(st.mean), rms: Math.sqrt(Math.max(0, ms)), std: st.std * Math.abs(k), p2p: st.peak_to_peak * Math.abs(k),
    samples: st.samples,
  };
}

/** The frequency of one period between the two cursors (1/ΔT), null when they meet. */
export function freqOf(t1: number | null, t2: number | null): number | null {
  if (t1 === null || t2 === null || t1 === t2) return null;
  return 1 / Math.abs(t2 - t1);
}

/** F12: a typed time - "12.5", "12.5s", "1:02.5" (m:ss), "1:02:03.5" (h:mm:ss); null when it is not one. */
export function parseTimeText(text: string): number | null {
  const s = text.trim().replace(",", ".").replace(/\s*(s|sec|secs|seconds)$/i, "");
  if (/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) return Number(s);
  const m = /^(-)?(\d+):(\d{1,2})(?::(\d{1,2}(?:\.\d*)?))?(?:\.(\d*))?$/.exec(s);
  if (!m) return null;
  const sign = m[1] ? -1 : 1;
  // m:ss(.f) or h:mm:ss(.f)
  const v = m[4] !== undefined
    ? Number(m[2]) * 3600 + Number(m[3]) * 60 + Number(m[4])
    : Number(m[2]) * 60 + Number(`${m[3]}${m[5] !== undefined ? `.${m[5]}` : ""}`);
  return Number.isFinite(v) ? sign * v : null;
}
