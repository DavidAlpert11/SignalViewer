/* SM-E15 (owner, 2026-12-22: "a file of my own only for these settings of the columns ... and keep it as a template"):
   the Columns step's definition as a CSV a person can write in Excel - a line per column:

     name,role,values,file,link,at_least,at_most,optimize,weight
     azimuth,parameter,0:10:180,,,,,,
     distance,parameter,500:250:3000,../model/config.xml,,,,,
     wind,scenario,"0, 5",,,,,,
     miss_m,output,,,,,30,min,3
     flight_s,output,,,,,,min,1

   and, when the study has them, lines whose role is `condition` (on the inputs), `choices` (the design choices' tree)
   and `monte_carlo` (its settings), their text in `values`. SM-E17 (owner, 2026-12-22: "a template that keeps the
   optimisation too"): the last four are the goal, written when the study has one, with lines for its rarer parts -
   `requirement` (a condition of another form), `objective` (an expression) and `judge`. A file without them (written
   before, or for the columns alone) leaves the study's goal as it is. No command. Written here (Save ▾ ▸ Export); read by the
   server (svcore/setup_file.py read_columns), as every set-up is (From a template…). */
import { hasGoal, linkGroups, mcOf, planColumns, planGoal, type PlanRole } from "./setup";
import type { Study } from "./studyTypes";

const HEAD = ["name", "role", "values", "file", "link"] as const;
const GOAL = ["at_least", "at_most", "optimize", "weight"] as const;
const WORD: Record<PlanRole, string> = { param: "parameter", option: "option", output: "output", hold: "scenario", assume: "assumption", mc_seed: "seed", ignore: "ignore" };
const cell = (v: string) => (/[",;\t\n]/.test(v) || v !== v.trim() ? `"${v.replace(/"/g, '""')}"` : v);

/** The study's columns as the file's text. */
export function columnsText(s: Study): string {
  const src = s.launcher?.sources ?? {}, mc = mcOf(s);
  const link = Object.fromEntries(Object.entries(linkGroups(s)).flatMap(([g, ns]) => ns.map((n) => [n, g])));
  const goal = hasGoal(s), g = planGoal(s);
  const asked = (n: string): string[] => {
    const l = g.limits[n], o = g.terms.find((x) => x.column === n);
    return [l?.[">="] ?? "", l?.["<="] ?? "", o?.direction ?? "", o && g.terms.length > 1 ? o.weight : ""].map(String);
  };
  const line = (name: string, role: string, values: string, file = "", l = "", more: string[] = ["", "", "", ""]) => [name, role, values, file, l, ...(goal ? more : [])];
  const rows: string[][] = planColumns(s).filter((c) => c.name !== mc?.column).map((c) => line(c.name, WORD[c.role], c.text, src[c.name], link[c.name], asked(c.name)));
  for (const c of s.search?.constraints ?? []) rows.push(line("", "condition", c));
  if (s.options) rows.push(line("", "choices", JSON.stringify(s.options)));
  if (mc) rows.push(line(mc.column, "monte_carlo", JSON.stringify(s.monte_carlo)));
  if (goal) {
    for (const c of g.other) rows.push(line("", "requirement", c));
    if (!g.terms.length && g.expr) rows.push(line("", "objective", g.expr, "", "", ["", "", g.sense, ""]));
    const j = s.tables[0]?.aggregate;
    if (j && j !== "worst") rows.push(line("", "judge", j));
  }
  return [[...HEAD, ...(goal ? GOAL : [])], ...rows].map((r) => r.map(cell).join(",")).join("\n") + "\n";
}
