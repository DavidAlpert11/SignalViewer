/* How a combination is called, one way everywhere (the server's own: svcore/sweep/naming.py): each input and its value, and - where several
   tables are looked at together - the table it is from, for the same values may be in two of them: "Kp 2.61, Ki 0.32 (design_A)". */
import { fmtValue } from "./scales";

/** The column a merge adds: which table each row came from. */
export const SOURCE = "_source";
const said = (v: unknown): string => (typeof v === "number" ? fmtValue(v) : String(v ?? "–"));
/** A table by its name, without the file's ending. */
const stemOf = (v: unknown): string => String(v).replace(/\.(csv|tsv|txt|xlsx?|parquet|mat|json|h5|hdf5)$/i, "");

/** (an input of another design choice has no value: it is not named) */
export function called(v: Record<string, unknown>, table?: string | null): string {
  const of = table || v[SOURCE];
  return Object.entries(v).filter(([k, x]) => k !== SOURCE && x !== null && x !== undefined).map(([k, x]) => `${k} ${said(x)}`).join(", ") + (of ? ` (${stemOf(of)})` : "");
}
/** ... with its table in it, to be found again: never the same values of another table. */
export const ofTable = <V extends Record<string, unknown>>(v: V, table?: string | null): V => (table ? { ...v, [SOURCE]: table } : v);
