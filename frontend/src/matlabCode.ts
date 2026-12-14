import type { RunInfo } from "./api";

/** N3 (student review): "Copy as MATLAB code" beside "Copy as pandas code" - the plot's signals as a few lines of
 *  MATLAB. A CSV file is read by MATLAB itself (`readtable`, the columns as the file names them, the span by its time
 *  column); any other file through the app's own reader from MATLAB's Python (`py.signalviewer.load`, the same table as
 *  Export CSV - MATLAB R2024a or newer turns the pandas DataFrame into a table). Signals made in the app have no file:
 *  named in a comment, not lost silently. */
export function matlabCode(sigIds: string[], runs: RunInfo[], span?: [number, number] | null): string {
  const byRun = new Map<string, string[]>();
  const made: string[] = [];
  for (const id of sigIds) {
    const k = id.indexOf("/");
    const run = runs.find((r) => r.id === id.slice(0, k));
    if (!run || run.format === "derived" || !run.path) { made.push(id.slice(k + 1)); continue; }
    if (!(byRun.get(run.id) ?? []).includes(id.slice(k + 1))) byRun.set(run.id, [...(byRun.get(run.id) ?? []), id.slice(k + 1)]);
  }
  const str = (s: string) => `"${s.replace(/"/g, '""')}"`;          // a MATLAB string literal ("" is a quote)
  const num = (x: number) => String(Number(x.toPrecision(12)));
  const lines: string[] = [];
  const many = byRun.size > 1;
  let i = 0;
  let viaPython = false;
  for (const [rid, names] of byRun) {
    const run = runs.find((r) => r.id === rid)!;
    const v = many ? `T${++i}` : "T";
    lines.push(`% ${run.name}`);
    if (run.format === "csv" && /\.(csv|txt|tsv)$/i.test(run.path)) {
      const time = run.timeAxis?.column ?? null;
      lines.push(`${v} = readtable(${str(run.path)}, "VariableNamingRule", "preserve");`);
      const cols = [...(time ? [time] : []), ...names.filter((n) => n !== "Time" && n !== time)];
      lines.push(`${v} = ${v}(:, {${cols.map(str).join(", ")}});`);
      if (span && time) lines.push(`${v} = ${v}(${v}.(${str(time)}) >= ${num(span[0])} & ${v}.(${str(time)}) <= ${num(span[1])}, :);`);
    } else {
      viaPython = true;
      const at = span ? `, pyargs("t0", ${num(span[0])}, "t1", ${num(span[1])})` : "";
      lines.push(`${v} = table(py.signalviewer.load(${str(run.path)}).to_dataframe(py.list({${names.map(str).join(", ")}})${at}));`);
    }
  }
  if (viaPython) lines.unshift("% through the app's reader: Python with  pip install signalviewer  (pyenv), MATLAB R2024a or newer");
  if (made.length) lines.push(`% made in the app, not in a file: ${made.join(", ")}`);
  if (byRun.size) lines.push(many ? [...Array(i)].map((_x, k) => `head(T${k + 1})`).join("\n") : "head(T)");
  return lines.join("\n") + "\n";
}
