/* OR-N7: a finding handed over - *Copy as an issue*: its sentence, the file, where in it, the signals behind it and the
   thresholds in force, as Markdown for the tracker a team already uses (GitHub, GitLab, Jira's Markdown). Pure. */

import { momentFull, stretchText } from "./moment";

interface IssueInput {
  sentence: string; level: string; file: string; path?: string;
  t: number | null; spans: [number, number][]; signals: string[];
  /** thresholds the user or the recording's file changed from the defaults: name -> [value, default, from] */
  changed: Record<string, [number, number, string]>;
  thresholdsFile?: string | null; version?: string;
  words: { file: string; level: string; when: string; signals: string; thresholds: string; defaults: string; found: string; at: string };
}

const n = (v: number) => String(+v.toPrecision(7));

export function issueMarkdown(x: IssueInput): string {
  const w = x.words;
  const out = [`### ${x.sentence}`, ""];
  out.push(`- **${w.file}:** \`${x.file}\`${x.path && x.path !== x.file ? ` (\`${x.path}\`)` : ""}`);
  out.push(`- **${w.level}:** ${x.level}`);
  const when = [...(x.t !== null ? [`${w.at} ${momentFull(x.t, "en", 7)}`] : []), ...x.spans.slice(0, 8).map(([a, b]) => stretchText(a, b, "en", 7))];
  if (x.spans.length > 8) when.push(`+${x.spans.length - 8}`);
  if (when.length) out.push(`- **${w.when}:** ${when.join(", ")}`);
  if (x.signals.length) out.push(`- **${w.signals}:** ${x.signals.map((s) => `\`${s}\``).join(", ")}`);
  const ch = Object.entries(x.changed);
  out.push(`- **${w.thresholds}:** ${ch.length ? ch.map(([k, [v, d, from]]) => `\`${k}\` = ${n(v)} (${from}; ${n(d)})`).join(", ") : w.defaults}`
    + (x.thresholdsFile ? ` - \`${x.thresholdsFile}\`` : ""));
  out.push("", `<sub>${w.found}${x.version ? ` ${x.version}` : ""}</sub>`);
  return out.join("\n") + "\n";
}
