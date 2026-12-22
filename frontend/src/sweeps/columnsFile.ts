/* SM-E15 (owner, 2026-12-22: "a file of my own only for these settings of the columns ... and keep it as a template"):
   the Columns step's definition as a CSV a person can write in Excel - a line per column:

     name,role,values,file,link
     azimuth,parameter,0:10:180,,
     distance,parameter,500:250:3000,../model/config.xml,
     wind,scenario,"0, 5",,
     miss_m,output,,,

   and, when the study has them, lines whose role is `condition` (on the inputs), `choices` (the design choices' tree)
   and `monte_carlo` (its settings), their text in `values`. Only Columns: no command, no goal. Pure functions. */
import type { OptionNode } from "./options";
import { linkGroups, mcOf, planColumns, removeColumn, setEnvelope, setLink, setMonteCarlo, setPlanRole, setSource, type PlanRole } from "./setup";
import type { Study } from "./studyTypes";

const HEAD = ["name", "role", "values", "file", "link"] as const;
type Row = Record<typeof HEAD[number], string>;
const WORD: Record<PlanRole, string> = { param: "parameter", option: "option", output: "output", hold: "scenario", assume: "assumption", mc_seed: "seed", ignore: "ignore" };
/** the words a person may write for a role */
const ROLE: Record<string, PlanRole> = {
  ...Object.fromEntries(Object.entries(WORD).map(([r, w]) => [w, r as PlanRole])), param: "param", input: "param", hold: "hold", assume: "assume", mc_seed: "mc_seed", unused: "ignore", "": "param",
};

/** What is wrong in a file: the line (1 = the header) and its word; the screen says it. */
export class ColumnsFileError extends Error {
  readonly kind: "header" | "role" | "twice" | "empty" | "extra"; readonly line: number; readonly word: string;
  constructor(kind: ColumnsFileError["kind"], line: number, word: string) { super(`${kind} ${line} ${word}`); this.kind = kind; this.line = line; this.word = word; }
}

const cell = (v: string) => (/[",;\t\n]/.test(v) || v !== v.trim() ? `"${v.replace(/"/g, '""')}"` : v);

/** Lines of cells: quotes keep the separator, a doubled quote is one. */
function csv(text: string, sep: string): string[][] {
  const out: string[][] = [[]];
  let at = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c !== '"') at += c; else if (text[i + 1] === '"') { at += '"'; i++; } else quoted = false;
    } else if (c === '"' && !at.trim()) { quoted = true; at = ""; }
    else if (c === sep) { out[out.length - 1].push(at.trim()); at = ""; }
    else if (c === "\n") { out[out.length - 1].push(at.trim()); at = ""; out.push([]); }
    else if (c !== "\r") at += c;
  }
  out[out.length - 1].push(at.trim());
  return out;
}

/** The study's columns as the file's text. */
export function columnsText(s: Study): string {
  const src = s.launcher?.sources ?? {}, mc = mcOf(s);
  const link = Object.fromEntries(Object.entries(linkGroups(s)).flatMap(([g, ns]) => ns.map((n) => [n, g])));
  const rows: string[][] = planColumns(s).filter((c) => c.name !== mc?.column).map((c) => [c.name, WORD[c.role], c.text, src[c.name] ?? "", link[c.name] ?? ""]);
  for (const c of s.search?.constraints ?? []) rows.push(["", "condition", c, "", ""]);
  if (s.options) rows.push(["", "choices", JSON.stringify(s.options), "", ""]);
  if (mc) rows.push([mc.column, "monte_carlo", JSON.stringify(s.monte_carlo), "", ""]);
  return [[...HEAD], ...rows].map((r) => r.map(cell).join(",")).join("\n") + "\n";
}

/** The file's lines read and checked - before the study is touched. Commas, semicolons (Excel in many countries) or tabs. */
export function readColumns(text: string): Row[] {
  const body = text.replace(/^\uFEFF/, "");
  const first = body.split("\n", 1)[0];
  const sep = [",", ";", "\t"].reduce((a, b) => (first.split(b).length > first.split(a).length ? b : a));
  const [head, ...lines] = csv(body, sep);
  const at = HEAD.map((h) => head.findIndex((x) => x.toLowerCase() === h));
  if (at[0] < 0) throw new ColumnsFileError("header", 1, head.join(", ").slice(0, 80));
  const seen = new Set<string>(), out: Row[] = [];
  lines.forEach((l, i) => {
    if (l.every((x) => !x)) return;
    const r = Object.fromEntries(HEAD.map((h, k) => [h, at[k] < 0 ? "" : l[at[k]] ?? ""])) as Row;
    r.role = r.role.toLowerCase();
    const extra = ["condition", "choices", "monte_carlo"].includes(r.role);
    if (extra) {
      if (r.role !== "condition") try { if (typeof JSON.parse(r.values) !== "object") throw new Error(); } catch { throw new ColumnsFileError("extra", i + 2, r.role); }
    } else {
      if (!(r.role in ROLE)) throw new ColumnsFileError("role", i + 2, r.role);
      if (!r.name) throw new ColumnsFileError("empty", i + 2, r.role);
      if (seen.has(r.name)) throw new ColumnsFileError("twice", i + 2, r.name);
      seen.add(r.name);
    }
    out.push(r);
  });
  if (!seen.size) throw new ColumnsFileError("empty", 1, "");
  return out;
}

/** The study with these columns in place of its own; its command, goal, rounds and the rest stay. */
export function withColumns(s: Study, rows: Row[]): Study {
  for (const c of planColumns(s)) s = removeColumn(s, c.name);
  if (mcOf(s)) s = setMonteCarlo(s, { on: false });
  delete s.monte_carlo; delete s.options;
  const cols = rows.filter((r) => r.role in ROLE);
  for (const r of cols) {
    const role = ROLE[r.role];
    s = setPlanRole(s, r.name, role);
    if (r.values && role !== "mc_seed") s = setEnvelope(s, r.name, r.values);
    if (r.values && role === "mc_seed") s = setMonteCarlo(s, { seeds: r.values });
    if (r.file) s = setSource(s, r.name, r.file);
  }
  for (const g of new Set(cols.map((r) => r.link).filter(Boolean))) s = setLink(s, cols.filter((r) => r.link === g).map((r) => r.name), g);
  s = { ...s, search: { params: {}, ...s.search, constraints: rows.filter((r) => r.role === "condition").map((r) => r.values) } };
  const tree = rows.find((r) => r.role === "choices"), mc = rows.find((r) => r.role === "monte_carlo");
  if (tree) s.options = JSON.parse(tree.values) as OptionNode;
  if (mc) s.monte_carlo = JSON.parse(mc.values) as Study["monte_carlo"];
  return s;
}
