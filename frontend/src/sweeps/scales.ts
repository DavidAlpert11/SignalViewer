/* Axis scales for the parallel plot: a value to 0..1 (bottom..top) and back, and the ticks.
   Linear and log for numbers; category and ordinal put each distinct value at its own place. */
import { inOneWay, pieceAs } from "../i18n/drawn";
import type { Col, Filter, Scale } from "./model";
import { FLAG_COLS } from "./colors";

export interface AxisScale {
  kind: Scale;
  /** 0 (bottom) .. 1 (top); NaN: no place (a missing value, or <= 0 on a log axis) */
  norm: (v: number) => number;
  /** back from 0..1 to a value (ranges); for category / ordinal the nearest place's value */
  inv: (t: number) => number;
  ticks: { t: number; label: string }[];
  /** category / ordinal: the values in order */
  places?: number[];
}

/** In a right-to-left page a minus alone before a number is drawn after it ("20-"): a left-to-right mark keeps it in front. */
export const signed = (s: string): string => (s.startsWith("-") && typeof document !== "undefined" && document.documentElement.dir === "rtl" ? pieceAs(s, `\u200e${s}`) : s);
/** 4.22e-6 is one number: in a Hebrew line its "e-6" would carry the next name and number off to the left with it, and it may not break after the minus. */
const whole = (s: string): string => (typeof document !== "undefined" && document.documentElement.dir === "rtl" ? s.includes("e-") ? pieceAs(s, `\u2066${s.replace("e-", "e-\u2060")}\u2069`) : s : s);
/** 4 significant digits, and never fewer than its whole part (28583, not 28580) - as the server writes it: svcore/sweep/numbers.py. */
export function fmtValue(v: number, digits = 4): string {
  if (!Number.isFinite(v)) return "–";
  const a = Math.abs(v);
  if (a !== 0 && (a >= 1e9 || a < 1e-3)) return whole(v.toExponential(2));
  // (18.715 is 18.72 whether it came as a number or in a Float32 column: seven digits are what both have, and half is rounded up)
  const n = Math.max(digits, Math.floor(Math.log10(a || 1)) + 1), x = n < 7 ? +v.toPrecision(7) * (1 + 1e-10) : v * (1 + 1e-14);
  return signed(String(+x.toPrecision(n)));
}

/** R48-A3: a limit's value to offer, short (4 significant digits) and rounded the way that loosens it - up for "at
 *  most", down for "at least" - so the set it is offered for still holds at the shown value. */
export function roundOutward(v: number, op: string): number {
  if (!Number.isFinite(v) || v === 0) return v;
  const step = 10 ** (Math.floor(Math.log10(Math.abs(v))) - 3);
  const up = op === "<=" || op === "<";
  const r = (up ? Math.ceil(v / step - 1e-9) : Math.floor(v / step + 1e-9)) * step;
  return +r.toPrecision(12);
}

/** a yes / no column of the answer (holds, Pareto...): its axis reads ✓ / ✗ (FT9) */
export const labelOf = (col: Col, v: number) => (col.kind === "cat" ? (col.labels?.[v] ?? "–")
  : FLAG_COLS.has(col.name) && (v === 0 || v === 1) ? (v ? "✓" : "✗") : fmtValue(v));

/** A combination's value in a column of the answer: as `labelOf`, and "<0.05" where it is only as sure as that. */
export const cellOf = (col: Col, i: number): string => (col.bounds?.[i] ? inOneWay(col.bounds[i], false) : labelOf(col, col.values[i]));

/** What a filter keeps, as text: its ranges, or its values by their labels. */
export function filterText(f: Filter, c?: Col): string {
  return f.kind === "ranges" ? f.ranges.map(([a, b]) => `${fmtValue(Math.min(a, b))} – ${fmtValue(Math.max(a, b))}`).join(" ∪ ")
    : f.values.map((x) => (c ? labelOf(c, x) : String(x))).join(", ");
}

export function niceTicks(lo: number, hi: number, n = 5): number[] {
  const span = hi - lo;
  if (!(span > 0)) return [lo];
  const step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) ?? 10 * mag;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step - 1e-6) * step; v <= hi + step * 1e-6; v += step) out.push(+v.toPrecision(12));   // a float32 0.1 is 0.10000000149: the first tick kept
  return out;
}

export function makeScale(col: Col, kind: Scale, reversed = false): AxisScale {
  const vals = col.values;
  const flip = (t: number) => (reversed ? 1 - t : t);
  if (col.kind === "cat" || kind === "category" || kind === "ordinal") {
    let places: number[];
    if (col.kind === "cat") places = (col.labels ?? []).map((_, i) => i);
    else if (col.domain?.places) places = col.domain.places;           // every value of the whole table
    else {
      const set = new Set<number>();
      for (let i = 0; i < vals.length && set.size <= 400; i++) if (Number.isFinite(vals[i])) set.add(vals[i]);
      places = [...set].sort((a, b) => a - b);
    }
    const at = new Map(places.map((v, i) => [v, i]));
    const n = Math.max(1, places.length);
    const every = Math.max(1, Math.ceil(n / 16));
    return {
      kind: col.kind === "cat" && kind !== "ordinal" ? "category" : kind === "linear" || kind === "log" ? "category" : kind,
      places,
      norm: (v) => { const i = at.get(v); return i === undefined ? NaN : flip((i + 0.5) / n); },
      inv: (t) => places[Math.max(0, Math.min(n - 1, Math.floor(flip(t) * n)))],
      ticks: places.map((v, i) => ({ t: flip((i + 0.5) / n), label: labelOf(col, v) })).filter((_, i) => i % every === 0),
    };
  }
  let lo = Infinity, hi = -Infinity;
  const log = kind === "log";
  const d = col.domain;
  if (d && d.lo !== undefined && d.hi !== undefined) {               // the whole table's range (1.29)
    lo = log ? d.loPos ?? Infinity : d.lo; hi = d.hi;
  } else for (let i = 0; i < vals.length; i++) {
    const v = vals[i];
    if (!Number.isFinite(v) || (log && v <= 0)) continue;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  if (!Number.isFinite(lo)) { lo = 0; hi = 1; }
  if (log) {
    const a = Math.log10(lo), b = Math.log10(hi) === a ? a + 1 : Math.log10(hi);
    const ticks: { t: number; label: string }[] = [];
    for (let d = Math.floor(a); d <= Math.ceil(b); d++) { const t = (d - a) / (b - a); if (t >= -1e-9 && t <= 1 + 1e-9) ticks.push({ t: flip(t), label: fmtValue(10 ** d) }); }
    return { kind: "log", norm: (v) => (v > 0 ? flip((Math.log10(v) - a) / (b - a)) : NaN), inv: (t) => 10 ** (a + flip(t) * (b - a)), ticks };
  }
  if (hi === lo) { const pad = Math.abs(lo) * 0.05 || 1; lo -= pad; hi += pad; }
  return {
    kind: "linear",
    norm: (v) => (Number.isFinite(v) ? flip((v - lo) / (hi - lo)) : NaN),
    inv: (t) => lo + flip(t) * (hi - lo),
    ticks: niceTicks(lo, hi).map((v) => ({ t: flip((v - lo) / (hi - lo)), label: fmtValue(v) })),
  };
}
