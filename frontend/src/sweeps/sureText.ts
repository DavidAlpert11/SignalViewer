/* C2, how sure the best is, in words (the facts are the server's: /api/sweep/sure). Pure. */
import type { TFn } from "../i18n";
import { iso, valueText } from "./stripText";
import type { Sure } from "./stripApi";

const n1 = (v: number): string => valueText(Number(v.toPrecision(3)));
export function sureLines(t: TFn, s: Sure | null): string[] {
  if (!s?.best) return [];
  const out: string[] = [], goals = (s.beside ?? []).map((x) => x.goal).filter((x): x is number => x !== null);
  const n = s.beside?.length ?? 0, goal = iso(s.column === "#score" ? t("swScoreOne") : s.column ?? ""), best = iso(valueText(s.best.goal));
  if (!n || !goals.length) out.push(t("tpSureNone"));
  else {
    const v = { hold: s.hold ?? 0, n, goal, lo: iso(valueText(Math.min(...goals))), hi: iso(valueText(Math.max(...goals))), best };
    // nothing to hold: only how the goal moves
    out.push(n === 1 ? t("tpSureOne", v) : !s.limits?.length ? t(s.how === "steps" ? "tpSureStepsGoal" : "tpSureClosestGoal", v) : t(s.how === "steps" ? "tpSureSteps" : "tpSureClosest", v));
  }
  const thin = s.limits?.[0];
  if (thin) out.push(t(thin.pct === null ? "tpSureThinN" : "tpSureThin", { label: iso(thin.label), margin: iso(n1(thin.margin)), pct: iso(n1(thin.pct ?? 0)) }));
  return out;
}
