/* Columns' parts (components/sweeps/ColumnsPage.tsx): what one is, opening one, one of a column's values chosen. */
import type { ReactNode } from "react";
import { choose } from "../components/Overlays";
import { useSweeps, type ColumnsPart } from "./state";

/** A part of the step: its card's name, what it is for, the words of the button that opens it, what it says while in use
 *  ("": it is not), its fields. */
export interface PagePart { id: ColumnsPart; title: string; tip: string; add: string; used?: string; mark?: ReactNode; body: () => ReactNode }

export const openPart = (id: ColumnsPart | null): void => useSweeps.setState({ columnsPart: id });

/** One of a column's values chosen, or none: the value assumed, the value rather taken. undefined: given up. */
export async function askValue(title: string, note: string, none: string, values: (string | number)[], now: string | number | undefined): Promise<string | number | null | undefined> {
  const r = await choose(title, "", [{ value: "", label: none }, ...values.map((v) => ({ value: String(v), label: String(v) }))], now === undefined ? "" : String(now), note);
  return r === null ? undefined : r === "" ? null : values.find((v) => String(v) === r) ?? null;
}
