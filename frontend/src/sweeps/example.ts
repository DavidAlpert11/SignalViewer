/* Rule S: the example of a field that does not disappear - the parts with no screen: its text in words, clean of direction
   marks, and where the small box may stand so that it covers nothing one goes to next. The box: components/sweeps/Example.tsx. */
import type { TFn } from "../i18n";
import type { FieldHelpAnswer } from "./helpApi";
import type { Study } from "./studyTypes";

/** Without the Unicode direction marks: what goes to the clipboard and into a field. */
export const clean = (s: string): string => s.replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, "");

/** Values to run said in words, as a person says them (Noam: not `20:20:100`): the first form is what is put in - the
 *  field reads it -, the other one more way. From the app's short text (`from:step:to`, or a list). */
export function valuesInWords(t: TFn, short: string): { text: string; or?: string } {
  const m = /^\s*(-?[\d.]+)\s*:\s*(-?[\d.]+)\s*:\s*(-?[\d.]+)\s*$/.exec(short);
  if (!m) return { text: short.trim() };
  const [a, s, b] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const list = [0, 1, 2].map((i) => Number((a + i * s).toPrecision(12))).filter((v) => (s > 0 ? v <= b : v >= b));
  return { text: t("exRangeWords", { a: m[1], b: m[3], s: m[2] }), or: list.length > 1 ? list.join(", ") : undefined };
}

/** The example of a field's help (svcore/field_help.py) as one text to put in. */
export function exampleOf(t: TFn, a: FieldHelpAnswer): { text: string; or?: string } {
  if (a.code === "values" && a.put !== null) return valuesInWords(t, String(a.put));
  // (the command as one types it: what is put by the "?" is the kept form, with its {{...}})
  return { text: a.code === "command" || a.put === null ? a.example : String(a.put) };
}

/** A study of one input at one value: the help's example is then made of that value (the start screen has no study yet). */
export const oneInput = (name: string, value?: string): Study =>
  ({ version: 1, name: "", tables: [{ id: "T1", roles: {} }], shared: [{ name }], search: { params: { [name]: value === undefined ? {} : { text: value } }, constraints: [] } }) as unknown as Study;

export interface Box { left: number; top: number; right: number; bottom: number }
const hit = (a: Box, b: Box): boolean => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;

/** Where the box stands: the first place that is wholly in the window and covers none of `next` - under the field, or in a
 *  table (cell, row given) under the row and beside the column, so that the cell under it stays free; else over the field,
 *  else beside it. None is free: the one that covers the least of them. */
export function placeBox(field: Box, size: { w: number; h: number }, win: { w: number; h: number }, rtl: boolean, next: Box[], cell?: { cell: Box; row: Box }): { left: number; top: number } {
  const GAP = 4, EDGE = 8;
  const x = (start: number) => Math.max(EDGE, Math.min(start, win.w - size.w - EDGE));
  const start = x(rtl ? field.right - size.w : field.left), end = x(rtl ? field.left : field.right - size.w);
  const side = (b: Box) => (rtl ? b.left - GAP - size.w : b.right + GAP);
  const under = field.bottom + GAP, over = field.top - GAP - size.h;
  const at: { left: number; top: number }[] = [
    ...(cell ? [{ left: side(cell.cell), top: cell.row.bottom + 1 }] : []),
    { left: start, top: under }, { left: end, top: under }, { left: start, top: over }, { left: end, top: over }, { left: side(field), top: field.top }];
  const cost = (p: { left: number; top: number }) => {
    const b = { left: p.left, top: p.top, right: p.left + size.w, bottom: p.top + size.h };
    const out = b.left < 0 || b.top < 0 || b.right > win.w || b.bottom > win.h;
    return (out ? 1000 : 0) + (hit(b, field) ? 100 : 0) + next.filter((n) => hit(b, n)).length;
  };
  return at.reduce((best, p) => (cost(p) < cost(best) ? p : best));
}
