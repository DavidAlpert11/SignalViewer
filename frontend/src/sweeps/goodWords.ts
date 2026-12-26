/* T2: what is asked of a column, and the whole goal, as one says it: "at most 30, as small as possible"; "Good: miss at most
   30, as small as possible; overshoot < 4." Pure: the words come through `t`. */
import { marked } from "../i18n/drawn";
import type { TFn } from "../i18n";
import { simpleLimit } from "./limits";
import { condText, type GoalVariant } from "./model";
import { shareOf } from "./objective";

/** also: what is asked of the column in other forms ("below 4"), in words; i: its place where it is kept */
export interface Also { words: string; i: number }
export interface Asked { limits: { ">="?: number; "<="?: number }; direction?: "" | "min" | "max"; weight?: number; share?: number; also?: Also[] }

const ltr = (s: string): string => marked`\u2066${s}\u2069`;
const OPS = { "<": "ecGoodBelow", ">": "ecGoodAbove", "<=": "ecGoodMost", ">=": "ecGoodLeast", "==": "ecGoodIs", "!=": "ecGoodNot" } as const;
const TURNED: Record<string, keyof typeof OPS> = { "<": ">", ">": "<", "<=": ">=", ">=": "<=", "==": "==", "!=": "!=" };
const NAME = String.raw`[\p{L}_][\p{L}\p{N}_]*`, NUM = String.raw`-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?`, OP = "(<=|>=|==|!=|<|>)";
const PLAIN = new RegExp(`^\\(?\\s*(${NAME})\\s*${OP}\\s*(${NUM})\\s*\\)?$`, "u"), TURN = new RegExp(`^\\(?\\s*(${NUM})\\s*${OP}\\s*(${NAME})\\s*\\)?$`, "u");

/** Conditions of the study written by hand: those about one column, for its cell - however written ("x < 4", "4 > x",
 *  "x * 2 < 9") - and the rest, which no cell can hold. */
export function byColumn(t: TFn, other: string[], columns: string[]): { also: Record<string, Also[]>; rest: string[] } {
  const also: Record<string, Also[]> = {}, rest: string[] = [], known = new Set(columns);
  other.forEach((c, i) => {
    const m = PLAIN.exec(c.trim()), r = m ? null : TURN.exec(c.trim());
    const named = [...new Set(c.match(new RegExp(NAME, "gu")) ?? [])].filter((x) => known.has(x));
    const col = m?.[1] ?? r?.[3] ?? (named.length === 1 ? named[0] : "");
    if (!known.has(col)) { rest.push(c); return; }
    (also[col] ??= []).push({ i, words: m ? t(OPS[m[2] as keyof typeof OPS], { v: m[3] }) : r ? t(OPS[TURNED[r[2]]], { v: r[1] }) : ltr(c) });
  });
  return { also, rest };
}

/** The same of a table's goal: every condition is on one column. */
export function conditionsByColumn(t: TFn, g: GoalVariant): { limits: Record<string, Asked["limits"]>; also: Record<string, Also[]> } {
  const limits: Record<string, Asked["limits"]> = {}, also: Record<string, Also[]> = {};
  g.conditions.forEach((c, i) => {
    if (simpleLimit(c) && (c.op === ">=" || c.op === "<=") && limits[c.column]?.[c.op] === undefined) { (limits[c.column] ??= {})[c.op] = c.value; return; }
    const some = c.mode !== "all" || (c.where && Object.keys(c.where).length);
    (also[c.column] ??= []).push({ i, words: c.in ? ltr(c.in.join(", ")) : `${t(OPS[c.op as keyof typeof OPS] ?? "ecGoodIs", { v: c.value })}${some ? ` ${t("ecGoodSome")}` : ""}` });
  });
  return { limits, also };
}

export function goodWords(t: TFn, a: Asked): string {
  const { ">=": lo, "<=": hi } = a.limits;
  const share = a.share !== undefined && a.share < 1 ? ` (${Math.round(a.share * 100)}%)` : "";
  return [lo !== undefined && hi !== undefined ? t("ecGoodBetween", { a: lo, b: hi }) : lo !== undefined ? t("ecGoodLeast", { v: lo }) : hi !== undefined ? t("ecGoodMost", { v: hi }) : "",
    ...(a.also ?? []).map((x) => x.words), a.direction ? `${t(a.direction === "max" ? "ecGoodMax" : "ecGoodMin")}${share}` : ""].filter(Boolean).join(", ");
}

/** The whole goal, column by column, then what no one column's cell holds. "": nothing is asked. */
export function goalWords(t: TFn, limits: Record<string, Asked["limits"]>, terms: { column: string; direction: "min" | "max"; weight: number }[], also: Record<string, Also[]>, rest: string[] = [], expr = "", sense: "min" | "max" = "min"): string {
  const weights = terms.map((x) => x.weight);
  const cols = [...new Set([...terms.map((x) => x.column), ...Object.keys(limits), ...Object.keys(also)])];
  const said = cols.map((c) => {
    const i = terms.findIndex((x) => x.column === c);
    return `${ltr(c)} ${goodWords(t, { limits: limits[c] ?? {}, also: also[c], ...(i >= 0 ? { direction: terms[i].direction, share: shareOf(weights, i) } : {}) })}`;
  });
  if (expr) said.unshift(`${ltr(expr)} ${t(sense === "max" ? "ecGoodMax" : "ecGoodMin")}`);
  return [...said, ...rest.map(ltr)].join("; ");
}

/** The goal in words, of the goal that is on: its limits, what is optimised, the conditions of other forms. */
export function goalSaid(t: TFn, g: GoalVariant): string {
  if (g.combine === "or" && g.conditions.length > 1) return goalWords(t, {}, g.optimize, {}, [g.conditions.map(condText).join(` ${t("swOr")} `)]);
  const { limits, also } = conditionsByColumn(t, g);
  return goalWords(t, limits, g.optimize, also);
}
