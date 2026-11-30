import type { RunInfo } from "./api";

/** "Copy as pandas code" (ROADMAP Later, built 2026-11-30): the plot's signals as a few lines of Python that read
 *  them from their files into a pandas DataFrame with the app's own reader (`signalviewer.load(...).to_dataframe`,
 *  the same table as Export CSV: one time base, the first signal's). One DataFrame per file; signals made in the
 *  app (derived) have no file - named in a comment, not lost silently. */
export function pandasCode(sigIds: string[], runs: RunInfo[], span?: [number, number] | null): string {
  const byRun = new Map<string, string[]>();
  const made: string[] = [];
  for (const id of sigIds) {
    const k = id.indexOf("/");
    const run = runs.find((r) => r.id === id.slice(0, k));
    if (!run || run.format === "derived" || !run.path) { made.push(id.slice(k + 1)); continue; }
    if (!(byRun.get(run.id) ?? []).includes(id.slice(k + 1))) byRun.set(run.id, [...(byRun.get(run.id) ?? []), id.slice(k + 1)]);
  }
  const py = (s: string) => JSON.stringify(s);                       // a valid Python string literal for any name / path
  const num = (x: number) => String(Number(x.toPrecision(12)));
  const lines = ["import signalviewer as sv", ""];
  const many = byRun.size > 1;
  let i = 0;
  for (const [rid, names] of byRun) {
    const run = runs.find((r) => r.id === rid)!;
    const v = many ? `df${++i}` : "df";
    const at = span ? `, t0=${num(span[0])}, t1=${num(span[1])}` : "";
    lines.push(`${v} = sv.load(${py(run.path)}).to_dataframe([${names.map(py).join(", ")}]${at})   # ${run.name}`);
  }
  if (made.length) lines.push(`# made in the app, not in a file: ${made.join(", ")}`);
  if (byRun.size) lines.push(many ? `print(${[...Array(i)].map((_x, k) => `df${k + 1}.head()`).join(", ")})` : "print(df.head())");
  return lines.join("\n") + "\n";
}
