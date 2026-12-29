/* What Results' one picture shows (T2.1, T2.9): the answer - by the number of goals -, a working assumption that turns out
   otherwise, a value preferred for other reasons, or, when each combination ran in one scenario only, the runs by scenario
   (T3.8). It puts the server's conclusion and the answer's columns in their places; nothing is worked out. */
import type { TFn } from "../i18n";
import { judgeSaid, numbered, pictureSaid, starOf, val, type Conclusion, type WhatIf } from "./conclusion";
import type { Col, Concluded, ConclusionAssumption, ConclusionPreferred, LinePoint } from "./model";
import { EACH_DOT, xTicks, type Dots, type Limit, type Line, type Mark, type Picture, type PictureXY } from "./picture";
import { labelOf } from "./scales";
import type { Study } from "./state";
import { SOURCE } from "./readyTables";
import { stem } from "./stripText";
import { colLabel, setColumns } from "./view";

/** More of them than this are marked, and not written one by one. */
const BOUNDS_SAID = 6;

export type View = { k: "main" } | { k: "assume"; a: ConclusionAssumption } | { k: "prefer"; p: ConclusionPreferred };
/** What the open line makes the picture show. */
export function viewOf(c: Conclusion | null, line: string, asked: WhatIf | null): View {
  const of = (x: WhatIf): View => (x.kind === "assumption" ? { k: "assume", a: x } : { k: "prefer", p: x });
  if (line === "asked" && asked) return of(asked);
  const [k, col] = [line.slice(0, line.indexOf(":")), line.slice(line.indexOf(":") + 1)];
  const a = k === "assume" ? c?.assumptions.find((x) => x.column === col) : undefined, p = k === "prefer" ? c?.preferred.find((x) => x.column === col) : undefined;
  return a ? { k: "assume", a } : p ? { k: "prefer", p } : { k: "main" };
}

export interface Shown { picture: Picture; title: string; note: string; /** the input its lines move along */ input?: string; /** the input it is drawn along: the server's first, or the one asked for in its title */ along?: string }

const limitsOf = (s: Study, column: string): Limit[] => s.question.conditions.filter((c) => c.column === column && !c.in && [">=", "<=", ">", "<"].includes(c.op)).map((c) => ({ op: c.op, value: c.value }));
const num = (v: unknown): number => (typeof v === "number" ? v : Number.NaN);
/** The holds of each combination: 1, 0, or -1 while no limit judges */
function holdsOf(s: Study, cols: Map<string, Col>): Float32Array {
  const h = cols.get("#holds")!.values;
  return s.question.conditions.length ? h : new Float32Array(h.length).fill(-1);
}

/** The study with the question its answer answers: after an Undo the question is the older one at once, its answer a moment later
 *  - a picture of the one with the columns of the other would name what is not there. */
const answered = (s: Study): Study => (s.answer?.asked && s.answer.asked !== s.question ? { ...s, question: s.answer.asked } : s);

/** The two kinds of point in words, where a limit judges them. */
function legendOf(t: TFn, s: Study): PictureXY["legend"] {
  const one = s.question.conditions.length === 1;
  return s.question.conditions.length ? { holds: t(one ? "rvMeets1" : "rvMeets"), breaks: t(one ? "rvBreaks1" : "rvBreaks") } : undefined;
}

/** "5 combinations, none better than another in everything." - "" where there is no one front (one goal; a front for each choice of scenarios). */
export function frontSaid(t: TFn, live: Study): string {
  const cols = setColumns(answered(live)), on = cols.get("#pareto")?.values, n = on && !cols.has("#apart") ? [...on].filter((v) => v === 1).length : 0;
  return n > 1 ? t("frN", { n }) : n === 1 ? t("frN1") : "";
}

/** `alone`: only the best (the page for the boss) */
export function pictureOf(t: TFn, live: Study, c: Conclusion, view: View, alone = false, along = ""): Shown | null {
  const s = answered(live);
  const cols = setColumns(s), known = cols.get("#goal"), goal = s.question.goal?.column ?? "", under = (c.only_known ?? []).filter((u) => u.column === goal);
  if (!known || !goal) return null;
  // nothing meets it: the picture is of the limit the closest is furthest from, not of the goal
  const near = c.state === "none_holds" ? c.closest : null, far = near?.draw ?? null, cond = far === null ? undefined : s.question.conditions[far];
  const other = cond && cond.column !== goal && cols.has(`#c${far}.worst`) ? cond : null;
  // (known only as "< 0.05": drawn there, and written so)
  let y = under.length ? { ...known, values: Float32Array.from(known.values) } : known;
  for (const u of under) y.values[u.set] = u.x;
  if (other) y = cols.get(`#c${far}.worst`)!;
  const judge = judgeSaid(t, c), of = other ? other.column : goal, label = of === "#score" ? t("cc_score") : of, yText = judge ? t("rvAxisJudged", { c: label, judge }) : label;
  const ok = holdsOf(s, cols), limits = limitsOf(s, of), best = c.places[0], grey = c.state === "luck", none = c.state === "none_holds", open = none || starOf(c) === "○";
  // the chosen one, when it is not the star: a mark, a point and a line of its own (W1); of the places it is, it is told once
  const now = c.chosen?.now ?? null, main = best ? best.set : none ? c.closest?.set : undefined, mine = now && now.set !== main ? now : null, tick = now && !mine ? "✓ " : "";
  const places = c.places.filter((p) => numbered(c, p) && (p.n === 1 || p.set !== mine?.set)), told = (n: number) => { const p = c.places.find((x) => x.n === n); return !p || numbered(c, p); };
  const dots = (x: Col, of: Col): Dots => ({ x: x.values, y: of.values, ok });
  const star = (x: number, v: number, small = false): Mark => ({ kind: open ? "open" : small ? "small" : "star", x, y: v, text: (mine ? "" : tick) + val(v), grey });
  const mineText = under.find((u) => u.set === mine?.set)?.text;
  const check = (x: number, v: number, small = false): Mark => ({ kind: small ? "smallcheck" : "check", x, y: v, text: small ? val(v) : val(mineText ?? v) });

  if (view.k === "assume") {
    const { a } = view, at = [...(a.assumed === null ? [] : [{ value: a.assumed, places: c.places.map((p) => ({ run: true, goal: p.goal })), chosen: mine ? { run: true, goal: mine.goal } : null }]), ...a.values];
    const words = at.some((x) => typeof x.value === "string"), xs = [...at].sort((p, q) => (words ? 0 : num(p.value) - num(q.value)));
    const idx = places.map((p) => c.places.indexOf(p)), px0 = (x: { value: string | number }, k: number) => (words ? k : num(x.value));
    const lines: Line[] = idx.map((i) => ({ star: i === 0, plain: open, pts: xs.map((x, k) => ({ x: px0(x, k), y: x.places[i]?.run ? x.places[i].goal : null })) }));
    if (mine) lines.push({ star: false, check: true, pts: xs.map((x, k) => ({ x: px0(x, k), y: x.chosen?.run ? x.chosen.goal : null })) });
    const marks: Mark[] = idx.flatMap((i) => xs.flatMap((x, k): Mark[] => {
      const p = c.places[i];
      const v = x.places[i]?.goal, px = words ? k : num(x.value), here = x.value === a.assumed;
      if (v === null || v === undefined || !x.places[i].run) return [];
      return i === 0 ? [star(px, v, !here)] : here ? [] : [{ kind: "num", n: String(p.n), x: px, y: v, text: val(v) }];
    }));
    if (mine) xs.forEach((x, k) => { if (x.chosen?.run && x.chosen.goal !== null) marks.push(check(px0(x, k), x.chosen.goal, x.value !== a.assumed)); });
    return { title: t("rvTitleAssume", { goal: label, c: a.column }), note: "",
      picture: { kind: "xy", x: a.assumed === null ? a.column : t("rvChosenFor", { c: a.column, v: val(a.assumed) }), y: yText, ticks: xs.map((x, k) => ({ v: words ? k : num(x.value), label: val(x.value) })),
        dots: { x: [], y: [], ok: [] }, lines, marks, limits, lost: [] } };
  }

  const kind = c.picture?.kind ?? (s.question.objectives.length > 2 ? "many" : s.question.objectives.length === 2 ? "two" : "one");
  if (view.k === "main" && kind !== "one" && !other) {
    const objs = s.question.objectives, at = (k: number) => (k ? cols.get(`#obj${k}`) : y);
    if (kind === "two") {
      const x = at(1);
      if (!x || objs.length < 2) return null;
      const front = cols.get("#pareto")?.values, line: Line[] = [];
      if (front) line.push({ star: true, pts: [...front.keys()].filter((i) => front[i] === 1 && Number.isFinite(x.values[i]) && Number.isFinite(y.values[i])).map((i) => ({ x: x.values[i], y: y.values[i] })).sort((p, q) => p.x - q.x) });
      const marks: Mark[] = places.map((p) => (p.n === 1 ? star(x.values[p.set], y.values[p.set]) : { kind: "num", n: String(p.n), x: x.values[p.set], y: y.values[p.set] }));
      if (mine) marks.unshift(check(x.values[mine.set], y.values[mine.set]));
      return { title: pictureSaid(t, c.head?.picture_title ?? []), note: [frontSaid(t, s), line[0]?.pts.length > 1 ? t("frLine") : ""].filter(Boolean).join(" "),
        picture: { kind: "xy", legend: legendOf(t, s), x: objs[1].column, y: judge ? t("rvAxisJudged", { c: objs[0].column, judge }) : objs[0].column, ticks: xTicks([...x.values].length > 14 ? spread(x.values) : [...x.values]), dots: dots(x, y), lines: line, marks,
          limits: limitsOf(s, objs[0].column), xLimits: limitsOf(s, objs[1].column), lost: [] } };
    }
    const rows = objs.flatMap((o, k) => { const v = at(k); return v ? [{ name: o.column, down: o.direction === "min", values: v.values, ok, limits: limitsOf(s, o.column),
      marks: [...(mine ? [check(v.values[mine.set], 0)] : []), ...places.map((p): Mark => (p.n === 1 ? star(v.values[p.set], 0) : { kind: "num", n: String(p.n), x: v.values[p.set], y: 0, text: val(v.values[p.set]) }))] }] : []; });
    return { title: pictureSaid(t, c.head?.picture_title ?? []), note: frontSaid(t, s), picture: { kind: "rows", rows, legend: legendOf(t, s) } };
  }

  // one goal: along the input that moves the best most - or the one asked about
  const input = view.k === "prefer" ? view.p.column : along && cols.has(along) ? along : ((mine && c.picture?.chosen_input) || c.picture?.input) ?? s.answer!.sets.find((x) => x.group === "param" && x.kind === "num" && new Set(x.values).size > 1)?.name
    ?? s.answer!.sets.find((x) => x.group === "param")?.name;
  const x = input ? cols.get(input) : undefined;
  if (!x) return null;
  const name = colLabel(t, s, x.name);                    // (of several tables: "table", never the app's own column)
  // title, lines and marks of this input come whole from the server: one object, so that they cannot disagree
  const own = c.picture?.inputs?.[x.name], pts = (p: LinePoint[]) => p.map((q) => ({ x: q.x, y: q.run ? q.goal : null }));
  const seen = (own?.lines ?? []).filter((l) => (l.star || l.chosen || typeof l.n !== "number" || told(l.n)) && (alone ? l.chosen || l.star : view.k === "main" || l.star || l.chosen));
  // it may be chance: no line to follow. Sent, the page is about the chosen one: its line, the star a mark beside it
  const lines: Line[] = grey ? [] : seen.filter((l) => !alone || l.chosen || !mine).map((l) => ({ star: l.star, check: l.chosen && !l.star, plain: open && !l.chosen, ...(alone ? {} : { label: l.star ? (open ? "○" : "★") : l.chosen ? "✓" : String(l.n) }), pts: pts(l.points) }));
  const setAt = (i: number) => x.values[i], front = (l: { star: boolean; chosen: boolean }) => (l.star ? 0 : l.chosen ? 1 : 2);
  const marks: Mark[] = own ? [...seen].sort((p, q) => front(p) - front(q)).filter((l) => l.goal !== null).map((l): Mark => (l.star ? star(l.x, l.goal!) : l.chosen ? check(l.x, l.goal!) : { kind: "num", n: String(l.n), x: l.x, y: l.goal!, text: val(l.goal!) }))
    : [...places.filter((p) => (view.k === "main" && !alone) || p.n === 1).map((p): Mark => (p.n === 1 ? star(setAt(p.set), y.values[p.set]) : { kind: "num", n: String(p.n), x: setAt(p.set), y: y.values[p.set], text: val(y.values[p.set]) })),
      ...(mine && Number.isFinite(y.values[mine.set]) ? [check(setAt(mine.set), y.values[mine.set])] : [])];
  if (view.k === "prefer" && view.p.set !== mine?.set && view.p.set !== undefined && view.p.goal !== null && view.p.set !== best?.set) marks.push({ kind: "num", n: String(places.find((p) => p.set === (view.k === "prefer" ? view.p.set : -1))?.n ?? "?"), x: setAt(view.p.set), y: view.p.goal, text: val(view.p.goal) });       // (asked about, not the best: one ★ on a picture)
  if (none && c.closest) marks.push(star(setAt(c.closest.set), y.values[c.closest.set]));
  marks.push(...(other ? [] : under).filter((u) => u.set !== mine?.set).map((u): Mark => ({ kind: "bound", x: setAt(u.set), y: u.x, text: under.length <= BOUNDS_SAID ? val(u.text) : "" })));
  // a value that was asked and has no result at all: "did not come back", not a gap nobody sees
  const has = new Set<number>();
  for (let i = 0; i < x.values.length; i++) if (Number.isFinite(y.values[i])) has.add(x.values[i]);
  const lost = [...new Set(x.values)].filter((v) => Number.isFinite(v) && !has.has(v));
  const picture: PictureXY = { kind: "xy", legend: legendOf(t, s), blank: !s.studyTable, x: lines.length && !alone ? t("rvAlong", { c: x.name }) : name, y: yText, ticks: x.kind === "cat" ? (x.labels ?? []).map((l, i) => ({ v: i, label: x.name === SOURCE ? stem(l) : l })) : xTicks(few(x.values), (v) => labelOf(x, v)), dots: dots(x, y), lines, marks, limits, lost };
  // the title is the server's, of the input it goes along (of a limit's picture: its one sentence)
  const title = other ? pictureSaid(t, [{ code: "h_pic_limit", args: { column: other.column, input: x.name, lim: s.question.conditions.length === 1 ? "one" : "many" }, text: "" }]) : view.k === "prefer" ? t("rvTitlePlain", { goal: label, c: name })          /* (every combination is drawn: the other inputs change too) */ : pictureSaid(t, own?.head ?? c.head?.picture_title ?? []) || t("rvTitlePlain", { goal: label, c: name });
  return { title, note: x.values.length > EACH_DOT ? t("rvDense") : "", picture, along: x.name, ...(lines.some((l) => l.pts.filter((q) => q.y !== null).length > 1) ? { input: x.name } : {}) };
}

/** Each combination ran in one scenario only (T3.8): the runs, a colour for each scenario. */
export function runsPicture(t: TFn, live: Study, runs: Map<string, Col>, kept?: string | null, chosen = -1, head: Concluded[] = []): (Shown & { key: string[]; of: string }) | null {
  const s = answered(live);
  const m = s.answer?.missed, goal = m?.goal, y = goal ? runs.get(goal) : undefined, by = m?.holds.find((h) => runs.has(h)), k = by ? runs.get(by)! : undefined;
  const along = head[0]?.args.input, x = (typeof along === "string" ? runs.get(along) : undefined) ?? m?.params.map((p) => runs.get(p)).find((c) => c?.kind === "num" && new Set(c.values).size > 1);
  if (!y || !k || !x || !goal) return null;
  const limits = s.question.conditions.length > 0, ok = runs.get("#holds")?.values, only = (i: number) => kept === null || kept === undefined || labelOf(k, k.values[i]) === kept;
  const mine = chosen < 0 ? -1 : Array.from(runs.get("#set")?.values ?? []).indexOf(chosen);
  const vals = k.kind === "cat" ? (k.labels ?? []).map((_, i) => i) : [...new Set(k.values)].filter(Number.isFinite).sort((a, b) => a - b), at = new Map(vals.map((v, i) => [v, i]));
  return { title: pictureSaid(t, head), note: "", key: limits ? [] : vals.map((v) => labelOf(k, v)), of: by!,
    picture: { kind: "xy", legend: legendOf(t, s), x: x.name, y: goal, ticks: xTicks(few(x.values), (v) => labelOf(x, v)), dots: { x: x.values, y: kept ? Float32Array.from(y.values, (v, i) => (only(i) ? v : Number.NaN)) : y.values, ok: limits && ok ? ok : new Float32Array(y.values.length).fill(-1),
      // (with a limit: green within it, grey over it, as every picture; which scenario - by the choice in its title)
      ...(limits ? {} : { colour: Float32Array.from(k.values, (v) => at.get(v) ?? -1) }),
      id: runs.get("#set")?.values }, lines: [], marks: mine < 0 || !only(mine) ? [] : [{ kind: "check", x: x.values[mine], y: y.values[mine], text: val(y.values[mine]) }], limits: limitsOf(s, goal), lost: [] } };
}

/** The values there are while they are few; else the ends (the ticks are then round numbers). */
function few(v: ArrayLike<number>): number[] {
  const u = new Set<number>();
  for (let i = 0; i < v.length; i++) { if (Number.isFinite(v[i])) u.add(v[i]); if (u.size > 14) return spread(v); }
  return [...u];
}
function spread(v: ArrayLike<number>): number[] {
  let lo = Infinity, hi = -Infinity;
  for (let i = 0; i < v.length; i++) if (Number.isFinite(v[i])) { lo = Math.min(lo, v[i]); hi = Math.max(hi, v[i]); }
  return hi >= lo ? Array.from({ length: 16 }, (_, i) => lo + ((hi - lo) * i) / 15) : [];
}
