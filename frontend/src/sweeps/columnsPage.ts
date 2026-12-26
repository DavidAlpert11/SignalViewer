/* Columns' rarer parts (components/sweeps/ColumnsPage.tsx): what one is, opening one, one of a column's values chosen. */
import type { ReactNode } from "react";
import { choose } from "../components/Overlays";
import { useSweeps, type ColumnsPart } from "./state";

/** A rarer part: its name in *More*, what it says while in use ("": it is not), its fields. */
export interface PagePart { id: ColumnsPart; group: "goal" | "inputs" | "table"; title: string; used?: string; /** rarely needed: under *All tools…* (in use, its own line opens it) */ tool?: boolean; mark?: ReactNode; body: () => ReactNode }

export const openPart = (id: ColumnsPart | null): void => useSweeps.setState({ columnsPart: id });

/** One of a column's values chosen, or none: the value assumed, the value rather taken. undefined: given up. */
export async function askValue(title: string, note: string, none: string, values: (string | number)[], now: string | number | undefined): Promise<string | number | null | undefined> {
  const r = await choose(title, "", [{ value: "", label: none }, ...values.map((v) => ({ value: String(v), label: String(v) }))], now === undefined ? "" : String(now), note);
  return r === null ? undefined : r === "" ? null : values.find((v) => String(v) === r) ?? null;
}
