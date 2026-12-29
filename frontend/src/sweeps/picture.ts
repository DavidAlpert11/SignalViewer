/* The one picture of Results (T2.9, T3.3 - 4), as geometry: what is where, and the drawing itself as SVG text - one drawing for
   the screen and for the page that is sent. Every point counts: up to EACH_DOT each is a circle; above it, how many fall in a
   small cell is its darkness, and a lone one is a dot of its own. Nothing is computed here: values, lines and what holds are
   the server's. Pure (picture.test.ts). */
import { drawn } from "../i18n/drawn";
import { fmtValue, niceTicks } from "./scales";
import { category } from "./colors";

export const EACH_DOT = 2000;
const CELL = 3;                                       // px: the cell a dense picture counts in
const L = 46, R = 22, T = 34, B = 44, PAD = 24;       // px at 13 px text: the axes' room, and the first / last value's from the frame

export interface Mark { kind: "star" | "small" | "num" | "open" | /** the chosen one (W1) */ "check" | "smallcheck" | /** only known as below, or above */ "bound"; n?: string; x: number; y: number; text?: string; grey?: boolean }
export interface Line { star: boolean; /** the chosen one's: whole, in ink */ check?: boolean; pts: { x: number; y: number | null }[]; label?: string; plain?: boolean }
export interface Dots { x: ArrayLike<number>; y: ArrayLike<number>; /** 1 holds, 0 does not, -1 not judged */ ok: ArrayLike<number>; colour?: ArrayLike<number>; /** whose number each dot is */ id?: ArrayLike<number> }
export interface Limit { op: string; value: number }
export interface PictureXY { kind: "xy"; /** the two kinds of point in words, where a limit judges them: filled meet every one, hollow break one */ legend?: { holds: string; breaks: string }; /** a table with no program: nothing was sent that could come back */ blank?: boolean; x: string; y: string; ticks: { v: number; label: string }[]; dots: Dots; lines: Line[]; marks: Mark[]; limits: Limit[]; xLimits?: Limit[]; lost: number[] }
export interface PictureRows { kind: "rows"; legend?: PictureXY["legend"]; rows: { name: string; down: boolean; values: ArrayLike<number>; ok: ArrayLike<number>; limits: Limit[]; marks: Mark[] }[] }
export type Picture = PictureXY | PictureRows;
export interface Draw { w: number; h: number; ink: (name: string) => string; words: { limit: string; lost: string }; /** px of the page's text (13 at the default size) */ px?: number }

const esc = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const HE = /[\u0590-\u05FF]/;
const n1 = (v: number): string => String(Math.round(v * 10) / 10);

/** The values under the x axis: each one there is while they are few, else round numbers. */
export function xTicks(values: number[], label: (v: number) => string = fmtValue): { v: number; label: string }[] {
  const u = [...new Set(values.filter(Number.isFinite))].sort((a, b) => a - b);
  if (u.length <= 14) return u.map((v) => ({ v, label: label(v) }));
  return niceTicks(u[0], u[u.length - 1], 8).map((v) => ({ v, label: label(v) }));
}

export interface Scales { x: (v: number) => number; y: (v: number) => number; yTicks: number[]; left: number; right: number; top: number; bottom: number }
export function scalesOf(p: PictureXY, w: number, h: number, px = 13): Scales {
  const k = px / 13;
  let xlo = Infinity, xhi = -Infinity, ylo = Infinity, yhi = -Infinity;
  const seeX = (v: number) => { if (Number.isFinite(v)) { xlo = Math.min(xlo, v); xhi = Math.max(xhi, v); } };
  const seeY = (v: number | null) => { if (v !== null && Number.isFinite(v)) { ylo = Math.min(ylo, v); yhi = Math.max(yhi, v); } };
  for (let i = 0; i < p.dots.x.length; i++) { if (Number.isFinite(p.dots.y[i])) { seeX(p.dots.x[i]); seeY(p.dots.y[i]); } }
  for (const l of p.lines) for (const q of l.pts) { seeX(q.x); seeY(q.y); }
  // (of another design choice, with no value of this input: it has no place here - never a mark cut off at the edge)
  for (const m of p.marks) { seeX(m.x); seeY(m.y); }
  for (const v of p.lost) seeX(v);
  if (p.dots.x.length === 0) for (const q of p.ticks) seeX(q.v);
  for (const c of p.limits) seeY(c.value);
  for (const c of p.xLimits ?? []) seeX(c.value);
  if (!(xhi >= xlo)) { xlo = 0; xhi = 1; }
  if (!(yhi >= ylo)) { ylo = 0; yhi = 1; }
  if (xhi === xlo) { xlo -= 1; xhi += 1; }
  // from zero where zero is near: a value reads as its height
  if (ylo > 0 && ylo < 0.6 * yhi) ylo = 0; else if (yhi < 0 && yhi > 0.6 * ylo) yhi = 0;
  if (yhi === ylo) { ylo -= Math.abs(ylo) / 10 || 1; yhi += Math.abs(yhi) / 10 || 1; }
  const step = niceTicks(ylo, yhi, 5), d = step.length > 1 ? step[1] - step[0] : yhi - ylo;
  const lo = Math.floor(ylo / d + 1e-9) * d, hi = Math.ceil(yhi / d - 1e-9) * d, yTicks: number[] = [];
  for (let v = lo; v <= hi + d * 1e-6; v += d) yTicks.push(+v.toPrecision(12));
  // room for the widest number beside the axis ("2.00e-5"): it was cut at the edge
  const wide = Math.max(...[...yTicks, ...p.limits.map((c) => c.value)].map((v) => fmtValue(v).length));
  const left = Math.max(L, 12 + 7.4 * wide) * k, right = w - R * k, top = T * k, bottom = h - B * k, pad = PAD * k;
  return { x: (v) => left + pad + ((v - xlo) / (xhi - xlo)) * (right - left - 2 * pad), y: (v) => bottom - ((v - lo) / (hi - lo)) * (bottom - top), yTicks, left, right, top, bottom };
}

/** How many points fall in each cell, by what they are (holds or not): every one is in the count. */
export function cells(p: PictureXY, s: Scales): Map<string, { x: number; y: number; n: number; ok: number; colour: number }> {
  const out = new Map<string, { x: number; y: number; n: number; ok: number; colour: number }>();
  const { x, y, ok, colour } = p.dots;
  for (let i = 0; i < x.length; i++) {
    if (!Number.isFinite(x[i]) || !Number.isFinite(y[i])) continue;
    const cx = Math.floor(s.x(x[i]) / CELL), cy = Math.floor(s.y(y[i]) / CELL), key = `${ok[i]}|${colour ? colour[i] : -1}|${cx}|${cy}`, was = out.get(key);
    if (was) was.n += 1; else out.set(key, { x: cx * CELL, y: cy * CELL, n: 1, ok: ok[i], colour: colour ? colour[i] : -1 });
  }
  return out;
}

const starPath = (x: number, y: number, r: number): string => Array.from({ length: 10 }, (_, k) => {
  const q = k % 2 ? r * 0.43 : r, a = -Math.PI / 2 + (k * Math.PI) / 5;
  return `${k ? "L" : "M"}${n1(x + q * Math.cos(a))} ${n1(y + q * Math.sin(a))}`;
}).join("") + "Z";

/** The point nearest to a place on the picture (within 9 px), its number in the answer; -1: none. */
export function nearest(p: PictureXY, s: Scales, px: number, py: number): number {
  let best = 81, at = -1;
  for (let i = 0; i < p.dots.x.length; i++) {
    const d = (s.x(p.dots.x[i]) - px) ** 2 + (s.y(p.dots.y[i]) - py) ** 2;
    if (d < best) { best = d; at = i; }
  }
  return at < 0 ? -1 : p.dots.id ? p.dots.id[at] : at;
}

function pen(d: Draw) {
  const k = (d.px ?? 13) / 13, out: string[] = [];
  const text = (x: number, y: number, s: string, o: { anchor?: "start" | "middle" | "end"; ink?: string; bold?: boolean; halo?: boolean; big?: boolean } = {}) => {
    const he = HE.test(s), a = o.anchor ?? "start", anchor = he ? (a === "start" ? "end" : a === "end" ? "start" : a) : a;
    out.push(`<text x="${n1(x)}" y="${n1(y)}" text-anchor="${anchor}"${he ? ' direction="rtl"' : ""} fill="${d.ink(o.ink ?? "muted")}" font-size="${n1((o.big ? 13 : 11) * k)}"${o.bold ? ' font-weight="600"' : ""}${
      o.halo ? ` paint-order="stroke" stroke="${d.ink("panel")}" stroke-width="4" stroke-linejoin="round"` : ""}>${esc(drawn(s))}</text>`);
  };
  const mark = (x: number, y: number, m: Mark) => {
    if (m.kind === "star" || m.kind === "small") out.push(`<path data-mark="star" d="${starPath(x, y, (m.kind === "star" ? 13 : 9) * k)}" fill="${d.ink(m.grey ? "muted" : "ok")}" stroke="${d.ink("panel")}" stroke-width="2.5" paint-order="stroke"/>`);
    else if (m.kind === "open") out.push(`<circle data-mark="open" cx="${n1(x)}" cy="${n1(y)}" r="${n1(9 * k)}" fill="none" stroke="${d.ink("ink-strong")}" stroke-width="2"/>`);
    else if (m.kind === "bound") out.push(`<circle data-mark="bound" cx="${n1(x)}" cy="${n1(y)}" r="${n1(6 * k)}" fill="${d.ink("panel")}" stroke="${d.ink("muted")}" stroke-width="1.5" stroke-dasharray="3 2"/>`);
    else if (m.kind === "check" || m.kind === "smallcheck") {
      const r = (m.kind === "check" ? 10.5 : 7.5) * k, c = r * 0.45;
      out.push(`<circle data-mark="check" cx="${n1(x)}" cy="${n1(y)}" r="${n1(r)}" fill="${d.ink("ink-strong")}" stroke="${d.ink("panel")}" stroke-width="2"/>`,
        `<path d="M${n1(x - c)} ${n1(y)}L${n1(x - c * 0.2)} ${n1(y + c * 0.8)}L${n1(x + c)} ${n1(y - c * 0.7)}" fill="none" stroke="${d.ink("panel")}" stroke-width="${n1(2.2 * k)}" stroke-linecap="round" stroke-linejoin="round"/>`);
    } else { out.push(`<circle data-mark="num" cx="${n1(x)}" cy="${n1(y)}" r="${n1(9.5 * k)}" fill="${d.ink("panel")}" stroke="${d.ink("ink-strong")}" stroke-width="2"/>`); text(x, y + 4 * k, m.n ?? "", { anchor: "middle", ink: "ink-strong", bold: true }); }
  };
  return { out, k, text, mark };
}

export function drawPicture(p: Picture, d: Draw): string { return p.kind === "rows" ? drawRows(p, d) : drawXY(p, d); }

function drawXY(p: PictureXY, d: Draw): string {
  const s = scalesOf(p, d.w, d.h, d.px), { out, k, text, mark } = pen(d), up = (op: string) => op.startsWith(">");
  const line = (x1: number, y1: number, x2: number, y2: number, ink: string, w = 1) => out.push(`<line x1="${n1(x1)}" y1="${n1(y1)}" x2="${n1(x2)}" y2="${n1(y2)}" stroke="${d.ink(ink)}" stroke-width="${w}"/>`);
  for (const c of p.limits) { const y = s.y(c.value); out.push(`<rect x="${n1(s.left)}" y="${n1(up(c.op) ? s.top : y)}" width="${n1(s.right - s.left)}" height="${n1(Math.max(0, up(c.op) ? y - s.top : s.bottom - y))}" fill="${d.ink("ok-soft")}"/>`); }
  for (const v of s.yTicks) { line(s.left, s.y(v), s.right, s.y(v), "line"); if (!p.limits.some((c) => Math.abs(s.y(c.value) - s.y(v)) < 11 * k)) text(s.left - 8 * k, s.y(v) + 4 * k, fmtValue(v), { anchor: "end" }); }
  let last = -Infinity;
  for (const q of p.ticks) { const x = s.x(q.v), half = (q.label.length * 3.4 + 4) * k; if (x - half < last) continue; last = x + half; text(x, s.bottom + 18 * k, q.label, { anchor: "middle", ink: p.lost.includes(q.v) ? "warn" : "muted" }); }
  text(0, 14 * k, p.y); text(s.right, d.h - 5 * k, p.x, { anchor: "end" });
  // (the words fit beside each other or they are said once, with how many: 70 of them over each other said nothing)
  const lostAt = p.lost.map((v) => s.x(v)).sort((a, b) => a - b), crowded = lostAt.some((x, i) => i > 0 && x - lostAt[i - 1] < 16 * k);
  for (const v of p.lost) {
    const x = s.x(v), m = (s.top + s.bottom) / 2;
    out.push(`<rect data-lost="${v}" x="${n1(x - 13 * k)}" y="${n1(s.top)}" width="${n1(26 * k)}" height="${n1(s.bottom - s.top)}" fill="${d.ink("warn-soft")}" stroke="${d.ink("warn")}" stroke-dasharray="3 3"/>`);
    if (crowded) continue;
    out.push(`<g transform="rotate(-90 ${n1(x + 4 * k)} ${n1(m)})">`); text(x + 4 * k, m, d.words.lost, { anchor: "middle", ink: "ink" }); out.push("</g>");
  }
  if (crowded) text((lostAt[0] + lostAt[lostAt.length - 1]) / 2, s.top + 14 * k, `${p.lost.length} ${d.words.lost}`, { anchor: "middle", ink: "ink" });
  // the points: each a circle, or - when they are many - how many fall in a cell, a lone one a dot
  const ink = (ok: number, c: number) => (c >= 0 ? category(c) : d.ink(ok === 1 ? "ok" : "muted"));
  let count = 0;
  if (p.dots.x.length <= EACH_DOT) {
    for (let i = 0; i < p.dots.x.length; i++) {
      if (!Number.isFinite(p.dots.x[i]) || !Number.isFinite(p.dots.y[i])) continue;
      count += 1;
      const c = ink(p.dots.ok[i], p.dots.colour ? p.dots.colour[i] : -1), at = `cx="${n1(s.x(p.dots.x[i]))}" cy="${n1(s.y(p.dots.y[i]))}"`;
      // (one that breaks a limit is hollow: told apart without a colour)
      out.push(p.dots.ok[i] === 0 && !p.dots.colour ? `<circle data-hollow="1" ${at} r="${n1(3.4 * k)}" fill="none" stroke="${c}" stroke-width="${n1(1.4 * k)}" opacity="0.8"/>`
        : `<circle ${at} r="${n1(3.2 * k)}" fill="${c}" opacity="0.5"/>`);
    }
  } else {
    const all = [...cells(p, s).values()], most = all.reduce((m, c) => Math.max(m, c.n), 1), paths = new Map<string, string[]>();
    for (const c of all.sort((a, b) => a.ok - b.ok)) {
      count += c.n;
      const dark = c.n === 1 ? 0 : Math.min(8, 1 + Math.floor((7 * Math.log(c.n)) / Math.log(Math.max(most, 2)) + 1e-9)), key = `${ink(c.ok, c.colour)}|${dark}|${!dark && c.ok === 0 && c.colour < 0 ? 1 : 0}`;
      const a = paths.get(key) ?? []; paths.set(key, a);
      a.push(dark ? `M${c.x} ${c.y}h${CELL}v${CELL}h-${CELL}z` : `M${c.x} ${c.y + 1.5}a1.7 1.7 0 1 0 3.4 0a1.7 1.7 0 1 0 -3.4 0z`);
    }
    for (const [key, a] of paths) {
      const [c, dark, hollow] = key.split("|");
      out.push(`<path d="${a.join("")}" ${hollow === "1" ? `fill="none" stroke="${c}" stroke-width="1.2"` : `fill="${c}"`} opacity="${dark === "0" ? 0.9 : n1(0.15 + (0.7 * Number(dark)) / 8)}"/>`);
    }
  }
  for (const c of p.xLimits ?? []) line(s.x(c.value), s.top, s.x(c.value), s.bottom, "ink", 1.5);
  for (const c of p.limits) {
    const y = s.y(c.value);
    line(s.left, y, s.right, y, "ink", 1.5);
    text(s.left - 8 * k, y + 4 * k, fmtValue(c.value), { anchor: "end", ink: "ink" });
    text(p.ticks.length > 1 ? (s.x(p.ticks[0].v) + s.x(p.ticks[1].v)) / 2 : s.left + 30 * k, y - 7 * k, d.words.limit, { anchor: "middle", ink: "ink", halo: true });
  }
  if (p.legend) legend(d, out, text, k, p.legend, p.dots.ok);
  // each line is one combination with only this input moved: broken where a run is missing (T3.4)
  const ends: number[] = [];
  for (const l of [...p.lines].sort((a, b) => Number(a.star) * 2 + Number(!!a.check) - Number(b.star) * 2 - Number(!!b.check))) {
    let path = "", on = false;
    for (const q of l.pts) { if (q.y === null || !Number.isFinite(q.y)) { on = false; continue; } path += `${on ? "L" : "M"}${n1(s.x(q.x))} ${n1(s.y(q.y))}`; on = true; }
    if (!path) continue;
    const c = d.ink(l.plain || !l.star ? "ink-strong" : "ok"), dash = l.star || l.check ? "" : ' stroke-dasharray="6 4"';
    out.push(`<path d="${path}" fill="none" stroke="${d.ink("panel")}" stroke-width="5" opacity="0.8"/>`, `<path data-line="${l.star ? "star" : l.check ? "check" : "other"}" d="${path}" fill="none" stroke="${c}" stroke-width="2.5" stroke-linejoin="round"${dash}/>`);
  }
  for (const l of p.lines) {
    const q = [...l.pts].reverse().find((x) => x.y !== null && Number.isFinite(x.y));
    if (!q || !l.label || l.pts.filter((x) => x.y !== null && Number.isFinite(x.y)).length < 2) continue;      // one point is no line: its mark says it
    let y = s.y(q.y as number) + 5 * k;
    while (ends.some((e) => Math.abs(e - y) < 15 * k)) y += 15 * k;
    ends.push(y);
    text(s.x(q.x) + 12 * k, y, l.label, { ink: l.star && !l.plain ? "ok" : "ink-strong", bold: true, halo: true, big: true });
  }
  const taken: { x: number; y: number }[] = [];
  // two combinations at one point: their marks side by side, and the value once
  const same = (a: Mark, b: Mark) => Math.abs(s.x(a.x) - s.x(b.x)) < 4 * k && Math.abs(s.y(a.y) - s.y(b.y)) < 4 * k;
  for (const m of [...p.marks].reverse().filter((q) => Number.isFinite(q.x) && Number.isFinite(q.y))) {           // the star last: on top
    const x = s.x(m.x), y = s.y(m.y), before = p.marks.slice(0, p.marks.indexOf(m)).filter((q) => same(q, m)).length;
    mark(x + before * 22 * k * (x > s.right - 60 * k ? -1 : 1), y, m);
    if (!m.text || before) continue;
    // two close together: the upper one's value above it, the lower one's under it
    const other = p.marks.find((q) => q !== m && q.text && Math.abs(s.x(q.x) - x) < 34 * k && Math.abs(s.y(q.y) - y) < 44 * k);
    let ty = other && s.y(other.y) > y ? y - 15 * k : y + 29 * k;
    if (ty > s.bottom - 2 || p.limits.some((c) => Math.abs(s.y(c.value) - (ty - 4 * k)) < 11 * k) || taken.some((q) => Math.abs(q.x - x) < 34 * k && Math.abs(q.y - ty) < 13 * k)) ty = y - 17 * k;
    taken.push({ x, y: ty });
    text(x, ty, m.text, { anchor: "middle", ink: "ink-strong", bold: true, halo: true, big: true });
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" font-family="IBM Plex Sans, IBM Plex Sans Hebrew, system-ui, sans-serif" width="${d.w}" height="${d.h}" viewBox="0 0 ${d.w} ${d.h}" data-points="${count}" data-dense="${p.dots.x.length > EACH_DOT ? 1 : 0}">${out.join("")}</svg>`;
}

/** The two kinds of point in words, under the picture at its start: only those it has. */
function legend(d: Draw, out: string[], text: ReturnType<typeof pen>["text"], k: number, words: NonNullable<PictureXY["legend"]>, ok: ArrayLike<number>): void {
  const has = new Set(Array.from(ok));
  let x = 0;
  for (const [there, hollow, word] of [[has.has(1), false, words.holds], [has.has(0), true, words.breaks]] as const) {
    if (!there) continue;
    const y = d.h - 5 * k, he = HE.test(word), w = word.length * 6 * k;
    out.push(`<circle data-legend="${hollow ? "breaks" : "holds"}" cx="${n1(x + 5 * k)}" cy="${n1(y - 4 * k)}" r="${n1(3.6 * k)}" ${hollow ? `fill="none" stroke="${d.ink("muted")}" stroke-width="${n1(1.4 * k)}"` : `fill="${d.ink("ok")}"`}/>`);
    text(x + 13 * k + (he ? w : 0), y, word, { anchor: he ? "end" : "start" });
    x += 13 * k + w + 16 * k;
  }
}

/** Three goals or more: a line for each, every combination a stroke on it, left is better. */
function drawRows(p: PictureRows, d: Draw): string {
  const { out, k, text, mark } = pen(d), left = 110 * k, right = d.w - 24 * k, each = (d.h - (p.legend ? 40 : 20) * k) / Math.max(1, p.rows.length);
  let count = 0;
  p.rows.forEach((r, j) => {
    const y = 10 * k + each * (j + 0.42);
    let lo = Infinity, hi = -Infinity;
    const see = (v: number) => { if (Number.isFinite(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } };
    for (let i = 0; i < r.values.length; i++) see(r.values[i]);
    for (const c of r.limits) see(c.value);
    if (!(hi > lo)) hi = lo + 1;
    const x = (v: number) => { const q = (v - lo) / (hi - lo); return left + (r.down ? q : 1 - q) * (right - left); };
    for (const c of r.limits) { const a = x(c.value), from = Math.min(a, left); out.push(`<rect x="${n1(from)}" y="${n1(y - 14 * k)}" width="${n1(a - from)}" height="${n1(28 * k)}" fill="${d.ink("ok-soft")}"/>`); }
    out.push(`<line x1="${n1(left)}" x2="${n1(right)}" y1="${n1(y)}" y2="${n1(y)}" stroke="${d.ink("line")}"/>`);
    const at = new Map<string, number>();
    for (let i = 0; i < r.values.length; i++) if (Number.isFinite(r.values[i])) { const key = `${r.ok[i]}|${Math.round(x(r.values[i]))}`; at.set(key, (at.get(key) ?? 0) + 1); if (!j) count += 1; }
    const most = Math.max(1, ...at.values());
    // (one that breaks a limit is a hollow point, as in the other pictures; the rest a stroke)
    for (const [key, n] of at) {
      const [ok, px] = key.split("|"), dark = n1(0.45 + 0.5 * (Math.log(n + 1) / Math.log(most + 1)));
      out.push(ok === "0" ? `<circle data-hollow="1" cx="${px}" cy="${n1(y)}" r="${n1(3.4 * k)}" fill="none" stroke="${d.ink("muted")}" stroke-width="${n1(1.4 * k)}" opacity="${dark}"/>`
        : `<rect x="${px}" y="${n1(y - 7 * k)}" width="1.4" height="${n1(14 * k)}" fill="${d.ink(ok === "1" ? "ok" : "muted")}" opacity="${dark}"/>`);
    }
    for (const c of r.limits) { out.push(`<line x1="${n1(x(c.value))}" x2="${n1(x(c.value))}" y1="${n1(y - 14 * k)}" y2="${n1(y + 14 * k)}" stroke="${d.ink("ink-strong")}" stroke-width="2"/>`); text(x(c.value) + 4 * k, y - 16 * k, `${d.words.limit} ${fmtValue(c.value)}`, { ink: "ink" }); }
    text(left - 12 * k, y + 4 * k, r.name, { anchor: "end", ink: "ink-strong", bold: true });
    const below: number[] = [];
    r.marks.forEach((m) => { const mx = x(m.x), close = below.some((q) => Math.abs(q - mx) < 44 * k); below.push(mx); mark(mx, y + (close ? 13 * k : 0), m); if (m.text) text(mx, y + (close ? 42 : 28) * k, m.text, { anchor: "middle", ink: "ink-strong", bold: m.kind === "star", halo: true }); });
  });
  if (p.legend) legend(d, out, text, k, p.legend, p.rows[0]?.ok ?? []);
  return `<svg xmlns="http://www.w3.org/2000/svg" font-family="IBM Plex Sans, IBM Plex Sans Hebrew, system-ui, sans-serif" width="${d.w}" height="${d.h}" viewBox="0 0 ${d.w} ${d.h}" data-points="${count}">${out.join("")}</svg>`;
}
