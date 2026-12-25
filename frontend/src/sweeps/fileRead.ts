/* Which tables *How the file is read* can be asked of (components/sweeps/FileRead.tsx). */
import { recipeFiles } from "./recipe";
import type { Study } from "./state";

/** Can the file's rows be chosen: it is a file with rows (never a study's own collected results, which the app writes). */
export const canChoose = (study: Study): boolean => !study.studyTable && recipeFiles(study.tables[study.use]?.recipe ?? {}).some((f) => /\.(csv|tsv|txt|xlsx?)$/i.test(f));

/** "21, 30-32" -> the rows of the file; anything else in it is no row. */
export function rowsOf(text: string): number[] {
  const out = new Set<number>();
  for (const x of text.split(/[,;\s]+/)) {
    const m = /^(\d+)(?:[-\u2013](\d+))?$/.exec(x);
    if (!m) continue;
    const a = Number(m[1]), b = Math.min(Number(m[2] ?? a), a + 100000);
    for (let i = a; i <= b; i++) out.add(i);
  }
  return [...out].sort((a, b) => a - b);
}
/** ... and back. */
export function rowsSaid(rows: number[]): string {
  const out: string[] = [];
  for (let i = 0; i < rows.length; i++) { const a = i; while (rows[i + 1] === rows[i] + 1) i++; out.push(a === i ? `${rows[i]}` : `${rows[a]}-${rows[i]}`); }
  return out.join(", ");
}
