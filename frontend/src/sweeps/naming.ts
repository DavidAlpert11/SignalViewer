/* How a combination is called, one way everywhere (the server's own: svcore/sweep/naming.py): each input and its value, and - where several
   tables are looked at together - the table it is from, for the same values may be in two of them: "Kp 2.61, Ki 0.32 (design_A)". */
import { inOneWay, joined, marked } from "../i18n/drawn";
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
const HE = /[\u0590-\u05ff]/, STRONG = /[A-Za-z\u00c0-\u024f\u0370-\u05ff]/;
export const isHebrew = (text: string): boolean => HE.test(text);
/** A list of names and values in one piece, in its own direction: that of its first name - a Hebrew one begins at the right. */
export const inOrder = (text: string): string => inOneWay(text, HE.test(STRONG.exec(text)?.[0] ?? ""));
/** A name and its value: with Hebrew in either, each in a piece of its own ("\u05e7\u05d9\u05d1\u05d5\u05dc\u05ea (mAh) 3110": the number stays the name's, not the next one's). */
export const nameValue = (k: string, v: string): string => (HE.test(k + v) ? marked`\u2068${k}\u2069 \u2068${v}\u2069` : `${k} ${v}`);
/** `called`, to stand inside a sentence or a cell. */
export function calledInOrder(v: Record<string, unknown>, table?: string | null): string {
  const of = table || v[SOURCE];
  const list = joined(Object.entries(v).filter(([k, x]) => k !== SOURCE && x !== null && x !== undefined).map(([k, x]) => nameValue(k, said(x))), ", ");
  return inOrder(of ? marked`${list} (${stemOf(of)})` : list);
}
/** ... of a sentence of the server's ("a 1, b = 2 (table)"). */
export const setInOrder = (text: string): string => (HE.test(text) ? inOrder(joined(text.split(", ").map((x) => { const m = /^(.+?)( = |[ \u00a0])(\S+(?: \([^()]*\))?)$/.exec(x); return m ? nameValue(m[1], m[3]) : x; }), ", ")) : inOrder(text));
/** ... with its table in it, to be found again: never the same values of another table. */
export const ofTable = <V extends Record<string, unknown>>(v: V, table?: string | null): V => (table ? { ...v, [SOURCE]: table } : v);
