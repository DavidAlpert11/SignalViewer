/* RES-1 C: what the engine knows and the screen must say (svcore/loop.measure, svcore/estimates.py) - the words and the
   presses, for Results and for Run. */
import { joined, marked } from "../i18n/drawn";
import { fmtNum, type TFn } from "../i18n";
import { paramNames, planColumns, setEnvelope } from "./setup";
import { searchedAs } from "./between";
import type { LoopProgress, Study } from "./studyTypes";

type Values = Record<string, unknown>;
const setWords = (v: Values, lang: "en" | "he"): string => marked`\u2066${Object.entries(v).map(([k, x]) => `${k} ${typeof x === "number" ? fmtNum(x, lang, 5) : String(x)}`).join(", ")}\u2069`;
const last = (p: LoopProgress | null | undefined) => p?.points.filter((x) => x.counted !== false).at(-1);

/** The best of all lies outside what is typed now: said, with the one inside the search goes on from. "" - none. */
export function withinSaid(t: TFn, lang: "en" | "he", p: LoopProgress | null | undefined): string {
  const x = last(p);
  if (!p?.best || !x || !("within" in x) || p.running) return "";
  const best = setWords(p.best.values, lang);
  return x.within?.values ? t("lpOutside", { best, inside: setWords(x.within.values, lang) }) : t("lpOutsideNone", { best });
}

/** Results beside each other jump: the best may be a lucky run. "" - they do not. */
export const jumpsSaid = (t: TFn, p: LoopProgress | null | undefined): string => (!p?.running && (last(p)?.jumps ?? 0) > 0 ? t("lpJumps") : "");

/** "temp <= 80 is moved mostly by power (66 %) and cool (27 %)". */
export function movesSaid(t: TFn, lang: "en" | "he", p: LoopProgress | null | undefined): string[] {
  return (p?.estimates?.moves ?? []).map((m) => movedBy(t, lang, m.limit, m.by));
}
export function movedBy(t: TFn, lang: "en" | "he", limit: string, of: { name: string; part: number }[]): string {
  const by = of.map((x) => t("lpMovesBy", { name: marked`\u2068${x.name}\u2069`, pct: fmtNum(Math.round(x.part * 100), lang) }));
  return t("lpMoves", { limit: marked`\u2066${limit}\u2069`, by: by.length > 1 ? t("lpAnd", { a: by.slice(0, -1).join(", "), b: by[by.length - 1] }) : by[0] });
}

/** "Predictions are reliable for: temp <= 80. Not for: rise." - by what they foretold of runs left out. */
export function foretoldSaid(t: TFn, p: LoopProgress | null | undefined, goal: string): string {
  const of = p?.estimates?.foretold ?? [];
  if (!of.length) return "";
  const name = (x: { of: string }) => (x.of === "#goal" ? goal : marked`\u2066${x.of}\u2069`);
  const good = of.filter((x) => x.share >= 0.5), poor = of.filter((x) => x.share < 0.5);
  return joined([good.length ? t("lpForetold", { list: joined(good.map((x) => (x.share >= 0.8 ? name(x) : marked`${name(x)} (${t("lpFairly")})`)), ", ") }) : "",
    poor.length ? t(good.length ? "lpForetoldNot" : "lpForetoldNone", { list: joined(poor.map(name), ", ") }) : ""].filter(Boolean), " ");
}

/** "one more round is expected to better the goal by less than 0.2 % of its range" - "" while it may still bring more. */
export function promiseSaid(t: TFn, lang: "en" | "he", p: LoopProgress | null | undefined, most = 0.05): string {
  const q = p?.estimates?.promise;
  if (q === null || q === undefined || q >= most) return "";
  const pct = Math.max(0.1, q * 100), step = 10 ** Math.floor(Math.log10(pct));
  return t("lpPromise", { pct: fmtNum(Math.ceil(pct / step - 1e-9) * step, lang, 2) });
}
/** So little that it is said before the round is offered. */
export const hardlySaid = (t: TFn, lang: "en" | "he", p: LoopProgress | null | undefined): string => promiseSaid(t, lang, p, 0.005);

/** The study's values widened to hold `values` (null: nothing to widen - they are outside by a condition). */
export function widened(s: Study, values: Values): Study | null {
  let out = s, changed = false;
  for (const name of paramNames(s)) {
    const v = values[name], col = planColumns(s).find((c) => c.name === name);
    if (typeof v !== "number" || !col?.text) continue;
    const got = searchedAs(col.text);
    let text = "";
    if (got?.kind === "list" && !got.values.includes(v)) text = `${col.text}, ${v}`;
    else if (got && got.kind === "range" && (v < got.lo || v > got.hi)) {
      const m = /^([^:,;]+):([^:,;]+):([^:,;]+)$/.exec(col.text.trim());
      const lo = Math.min(got.lo, v), hi = Math.max(got.hi, v);
      text = m ? `${lo}:${m[2].trim()}:${hi}` : /^log\s/i.test(col.text) ? `log ${lo}:${hi}` : `${lo}:${hi}`;
    }
    if (text) { out = setEnvelope(out === s ? structuredClone(s) : out, name, text); changed = true; }
  }
  return changed ? out : null;
}
