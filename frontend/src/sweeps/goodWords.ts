/* T2: what is asked of a column, and the whole goal, as one says it: "at most 30, as small as possible"; "Good: miss at most
   30, as small as possible; overshoot < 4." Pure: the words come through `t`. */
import type { TFn } from "../i18n";
import { simpleLimit } from "./limits";
import { condText, type GoalVariant } from "./model";
import { shareOf } from "./objective";

export interface Asked { limits: { ">="?: number; "<="?: number }; direction?: "" | "min" | "max"; weight?: number; share?: number }

const ltr = (s: string): string => `\u2066${s}\u2069`;

export function goodWords(t: TFn, a: Asked): string {
  const { ">=": lo, "<=": hi } = a.limits;
  const share = a.share !== undefined && a.share < 1 ? ` (${Math.round(a.share * 100)}%)` : "";
  return [lo !== undefined && hi !== undefined ? t("ecGoodBetween", { a: lo, b: hi }) : lo !== undefined ? t("ecGoodLeast", { v: lo }) : hi !== undefined ? t("ecGoodMost", { v: hi }) : "",
    a.direction ? `${t(a.direction === "max" ? "ecGoodMax" : "ecGoodMin")}${share}` : ""].filter(Boolean).join(", ");
}

/** The whole goal, column by column, then what is asked in other forms. "": nothing is. */
export function goalWords(t: TFn, limits: Record<string, Asked["limits"]>, terms: { column: string; direction: "min" | "max"; weight: number }[], other: string[], expr = "", sense: "min" | "max" = "min"): string {
  const weights = terms.map((x) => x.weight);
  const cols = [...new Set([...terms.map((x) => x.column), ...Object.keys(limits)])];
  const said = cols.map((c) => {
    const i = terms.findIndex((x) => x.column === c);
    return `${ltr(c)} ${goodWords(t, { limits: limits[c] ?? {}, ...(i >= 0 ? { direction: terms[i].direction, share: shareOf(weights, i) } : {}) })}`;
  });
  if (expr) said.unshift(`${ltr(expr)} ${t(sense === "max" ? "ecGoodMax" : "ecGoodMin")}`);
  return [...said, ...other.map(ltr)].join("; ");
}

/** The goal in words, of the goal that is on: its limits, what is optimised, the conditions of other forms. */
export function goalSaid(t: TFn, g: GoalVariant): string {
  const limits: Record<string, { ">="?: number; "<="?: number }> = {}, other: string[] = [];
  for (const c of g.conditions) if (simpleLimit(c) && (c.op === ">=" || c.op === "<=") && limits[c.column]?.[c.op] === undefined && g.combine !== "or") (limits[c.column] ??= {})[c.op] = c.value; else other.push(condText(c));
  if (g.combine === "or" && other.length > 1) return goalWords(t, {}, g.optimize, [other.join(` ${t("swOr")} `)]);
  return goalWords(t, limits, g.optimize, other);
}
