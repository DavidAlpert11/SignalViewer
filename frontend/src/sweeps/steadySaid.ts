/* SWP-2: the words of *is it steady?* - a change with its share ("+0.6, 2 %"), a combination as one text. */
import { fmtNum } from "../i18n";

export function changeSaid(by: number, at: number): string {
  const share = at ? Math.abs((by / at) * 100) : 0;
  return `${by > 0 ? "+" : "−"}${fmtNum(Math.abs(by), "en", 3)}${share ? ` (${fmtNum(share, "en", 2)}%)` : ""}`;
}

export const setSaid = (v: Record<string, unknown>): string => Object.entries(v).map(([k, x]) => `${k} ${typeof x === "number" ? fmtNum(x, "en", 5) : String(x)}`).join(", ");
