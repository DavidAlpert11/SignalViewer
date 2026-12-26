/* The columns only some of the tables put together have, in a line that stays short: 54 of them are one line with their count, not 54 notes. */
import type { TFn } from "../i18n";
import { stem } from "./stripText";

const NAMED = 3;

export function onlyInSaid(t: TFn, xs: { column: string; tables: string[] }[]): string {
  const by = new Map<string, string[]>();
  for (const x of xs) { const k = x.tables.map(stem).join(", "); by.set(k, [...(by.get(k) ?? []), x.column]); }
  return [...by].map(([list, cs]) => (cs.length <= NAMED ? cs.map((c) => t("swOnlyInTables", { c, list })).join(" \u00b7 ")
    : t("swOnlyInMany", { n: cs.length, list, c: cs.slice(0, NAMED).join(", ") }))).join(" \u00b7 ");
}
