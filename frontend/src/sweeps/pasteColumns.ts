/* CO-1 (owner, 2026-12-23: "I had to load column after column and set each one"): many columns pasted at once into the
   Columns table's empty row - a line per column, as copied from Excel or written by hand:

     azimuth <TAB> 0:10:180              name, values
     wind <TAB> 0, 5 <TAB> scenario      with its role, before the values or after them
     distance = 500:250:3000             or `distance, 500:250:3000`
     miss_m, output                      a name alone (no values yet) is read too
     azimuth, distance, miss_m           one line of names alone: a header, a column per name (headerLine)

   A line that cannot be read is said by its number; the rest is taken. Pure functions. */
import { baseOf } from "./columnRoles";
import { headerNames, mcOf, parseValues, planRole, readSeeds, setAsked, setEnvelope, setMonteCarlo, setPlanLimit, setPlanRole, setPlanTerm, setSource, wordsOnly, type PlanRole } from "./setup";
import type { Study } from "./studyTypes";

interface PastedRow { line: number; name: string; values: string; role: PlanRole | null; file: string }
/** a cell that names the file the variable is a field of */
const FILE = /\.(?:xml|json|ini|ya?ml|cfg|conf|toml|txt)$/i;

/** The words of the role list in both languages (typed in, not shown: pasteColumns.test.ts holds them to the list's
 *  own), and the short ones of a columns file. */
export const ROLE_WORDS: Record<string, PlanRole> = {
  "parameter to tune": "param", "פרמטר לכוונון": "param", "scenario (must hold in all)": "hold", "תרחיש (חייב לעמוד בכולם)": "hold",
  "design option": "option", "design option (each at its own best)": "option", "אפשרות תכן": "option", "אפשרות תכן (כל אחת במיטבה)": "option",
  "הנחה": "assume",
  parameter: "param", param: "param", "פרמטר": "param", "בוחרים אותו": "param", "you choose it": "param",
  "option (compare)": "option", option: "option", "אפשרות (השוואה)": "option", "אפשרות": "option",
  output: "output", "פלט": "output", "תוצאה": "output", "a result": "output", result: "output",
  scenario: "hold", "תרחיש": "hold", "מצב": "hold", "חייב לעמוד בכל הערכים": "hold", "must hold in every value": "hold",
  "working assumption": "assume", assumption: "assume", "הנחת עבודה": "assume", "assumed, may turn out otherwise": "assume", "הנחה, אולי יהיה אחרת": "assume",
  "monte carlo seed": "mc_seed", seed: "mc_seed", "זרע מונטה קרלו": "mc_seed",
  "not used": "ignore", ignore: "ignore", "לא בשימוש": "ignore",
};
const roleOf = (word: string): PlanRole | null => ROLE_WORDS[word.trim().toLowerCase()] ?? null;
const bare = (x: string): string => x.trim().replace(/^"([\s\S]*)"$/, "$1").replace(/""/g, '"').trim();
/** a number or a range where a name should be: a line of values, not of a column */
const NOT_A_NAME = /^[-+.\d][-+.\d:eE]*$/;

/** Does a paste, or a text typed, hold more than one cell? (One cell copied from Excel ends with a line break: it is a name typed.) */
export const isMany = (text: string): boolean => /[\t\n,;=]/.test(text.replace(/\r/g, "").replace(/\n+$/, ""));

/** role words that are also usual names of a program's columns */
const ALSO_NAMES = new Set(["seed", "result", "input"]);

/** A header line - names and nothing else (`a, b, c`, or cells of tabs / semicolons): the names, once each. Null: a
 *  number or a range among them (a name with its values), a role or a file (a column's line), an empty cell, or one name. */
export function headerLine(text: string): string[] | null {
  const lines = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n").split("\n").filter((l) => l.trim());
  if (lines.length !== 1 || lines[0].includes("=")) return null;
  const cells = lines[0].split(/[\t,;]/).map(bare);
  while (cells.length && !cells[cells.length - 1]) cells.pop();
  if (cells.length < 2 || cells.some((c) => !c || FILE.test(c) || NOT_A_NAME.test(c) || /^(?:log\s|range\s)?\s*[-+]?\.?\d[\d.:]*(?:\s|$)/i.test(c))) return null;
  const role = (c: string) => !!roleOf(c) && !ALSO_NAMES.has(c.toLowerCase());
  if (role(cells[1]) || role(cells[cells.length - 1])) return null;
  return [...new Set(cells)];
}

/** Names and nothing else, over one line or several (what the box of *How do you want to begin?* takes): each once; else null. */
export function namesTyped(text: string): string[] | null {
  const all = text.replace(/\r/g, "").split("\n").map((l) => l.replace(/[\t,;\s]+$/, "").trim()).filter(Boolean).join(",");
  const many = headerLine(all);
  if (many) return many;
  const one = headerNames(all);
  return one.length === 1 && !all.includes("=") && !NOT_A_NAME.test(one[0]) ? one : null;
}

/** The finished table shown on a study with no column (BeginWays): what each column is, the values to run, what is asked. */
export const EXAMPLE_COLUMNS = [
  { name: "angle", role: "param", values: "20:5:80", shown: "20 to 80 step 5" },
  { name: "mode", role: "param", values: "soft, hard" },
  { name: "wind", role: "hold", values: "0, 5, 10" },
  { name: "miss", role: "output", values: "" },
] as const;
export const EXAMPLE_AT_MOST = 30;
export function exampleColumns(s: Study): Study {
  const said = { param: "parameter", hold: "scenario", output: "output" };
  s = pasteColumns(s, EXAMPLE_COLUMNS.map((c) => `${c.name}\t${said[c.role]}\t${c.values}`).join("\n")).study;
  return setPlanTerm(setPlanLimit(s, "miss", "<=", EXAMPLE_AT_MOST), "miss", { direction: "min" });
}

/** The pasted lines; `bad`: the numbers (1 = the first) of those that name no column. Empty lines are passed over. */
export function parsePaste(text: string): { rows: PastedRow[]; bad: number[] } {
  const rows: PastedRow[] = [], bad: number[] = [];
  text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n").split("\n").forEach((l, i) => {
    if (!l.trim()) return;
    const tab = l.includes("\t"), at = tab ? l.indexOf("\t") : l.search(/[=,;]/);
    const name = bare(at < 0 ? l : l.slice(0, at)), rest = at < 0 ? "" : l.slice(at + 1);
    if (!name || NOT_A_NAME.test(name)) { bad.push(i + 1); return; }
    // the role: a cell of its own (tabs), or the first or the last of the pieces
    const cells = (tab ? rest.split("\t") : rest.replace(/"/g, "").split(/[,;]/)).map(bare).filter(Boolean);
    const k = tab ? cells.findIndex((c) => roleOf(c)) : roleOf(cells[0] ?? "") ? 0 : roleOf(cells[cells.length - 1] ?? "") ? cells.length - 1 : -1;
    const role = k >= 0 ? roleOf(cells[k]) : null;
    const f = cells.findIndex((c) => FILE.test(c));
    rows.push({ line: i + 1, name, role, file: f >= 0 ? cells[f] : "", values: cells.filter((_, j) => j !== k && j !== f).join(", ") });
  });
  return { rows, bad };
}

/** A parameter's values are numbers (a list, ranges, `log a:b`) or words one after another: anything else there is
 *  another table's header or notes. */
const numbers = (text: string): boolean => {
  const v = parseValues(text.replace(/^log\s+/i, ""));
  return v.length > 0 && v.every((x) => typeof x === "number");
};

/** The study with the pasted columns: a name already there is updated (its role only when the line says one), a new one
 *  goes to the end - a parameter when nothing else is said. */
export function pasteColumns(s: Study, text: string): { study: Study; taken: number; bad: number[] } {
  const { rows, bad } = parsePaste(text);
  let taken = 0;
  for (const { line, name, values, role: said, file } of rows) {
    const asked = said ?? (mcOf(s)?.column === name ? "mc_seed" : planRole(s, name) ?? "param");
    const role = asked, base = baseOf(role);
    if (values && ((role === "param" && !numbers(values) && !wordsOnly(values)) || (role === "mc_seed" && !readSeeds(values)?.length)
      || (!said && (base === "output" || base === "ignore")))) { bad.push(line); continue; }        // an output has no values to run
    if (role === "mc_seed") s = setMonteCarlo(setPlanRole(s, name, role), values ? { seeds: values, count: readSeeds(values)!.length } : {});
    else {
      const fresh = planRole(s, name) === null;
      s = setPlanRole(s, name, role);
      if (said || fresh) s = setAsked(s, name, !said);          // D5: a new input with no role on its line is asked about
      if (values && (base === "param" || base === "hold")) s = setEnvelope(s, name, values);
      if (file && (base === "param" || base === "hold")) s = setSource(s, name, file);
    }
    taken++;
  }
  return { study: s, taken, bad: bad.sort((a, b) => a - b) };
}
