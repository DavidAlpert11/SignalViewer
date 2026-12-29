/* RES-1 A1: how an input's values are searched after round 1, as the server does it (svcore/next_sets._refined): a list of
   numbers at its values only - until *search between them too* (`between` on the parameter); a range between its values. */
import { parseValues } from "./setup";
import { editStudy } from "./studyStore";
import type { Study } from "./studyTypes";

export interface Searched { kind: "list" | "range"; /** how many values are typed (null: a range with no step) */ n: number | null; values: number[]; lo: number; hi: number; whole: boolean; between: boolean }

export function searchedAs(text: string, between = false, fractions = false): Searched | null {
  const x = text.trim(), log = /^log\s+(.+):(.+)$/i.exec(x), list = /[,;]/.test(x), colons = x.split(":").length - 1;
  const numbers = (v: (number | string)[]) => (v.every((q) => typeof q === "number") ? (v as number[]) : []);
  if (log || (!list && colons === 1)) {
    const [a, b] = (log ? [log[1], log[2]] : x.split(":")).map(Number);
    return Number.isFinite(a) && Number.isFinite(b) && a !== b ? { kind: "range", n: null, values: [], lo: Math.min(a, b), hi: Math.max(a, b), whole: false, between: true } : null;
  }
  const values = [...new Set(numbers(parseValues(x)))].sort((a, b) => a - b);
  if (values.length < 2) return null;
  const kind = !list && colons === 2 ? "range" : "list";
  return { kind, n: values.length, values, lo: values[0], hi: values[values.length - 1], whole: !fractions && values.every(Number.isInteger), between: kind === "range" || between };
}

/** The parameters searched at their listed values only - "kd was tried only at 0.2 and 1". */
export function shutIn(s: Study | null | undefined): { name: string; values: number[] }[] {
  return Object.entries(s?.search?.params ?? {}).flatMap(([name, p]) => {
    const got = !p.link && p.text ? searchedAs(p.text, !!p.between) : null;
    return got && got.kind === "list" && !got.between && s!.shared?.some((x) => x.name === name) ? [{ name, values: got.values }] : [];
  });
}

export function setBetween(name: string, on: boolean): void {
  editStudy((s) => {
    const p = s.search?.params?.[name];
    if (!p) return s;
    const next: typeof p = { ...p, between: on };
    if (!on) delete next.between;
    s.search = { ...s.search!, params: { ...s.search!.params, [name]: next } };
    return s;
  });
}
