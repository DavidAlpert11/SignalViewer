/* CO-1 (owner, 2026-12-23: "I had to load column after column and set each one"): many columns pasted at once into the
   Columns table's empty row - a line per column, as copied from Excel or written by hand:

     azimuth <TAB> 0:10:180              name, values
     wind <TAB> 0, 5 <TAB> scenario      with its role, before the values or after them
     distance = 500:250:3000             or `distance, 500:250:3000`
     miss_m, output                      a name alone (no values yet) is read too

   A line that cannot be read is said by its number; the rest is taken. Pure functions. */
import { baseOf } from "./columnRoles";
import { mcOf, parseValues, planRole, readSeeds, setAsked, setEnvelope, setMonteCarlo, setPlanRole, setSource, wordsOnly, type PlanRole } from "./setup";
import type { Study } from "./studyTypes";

interface PastedRow { line: number; name: string; values: string; role: PlanRole | null; file: string }
/** a cell that names the file the variable is a field of */
const FILE = /\.(?:xml|json|ini|ya?ml|cfg|conf|toml|txt)$/i;

/** The words of the role list in both languages (typed in, not shown: pasteColumns.test.ts holds them to the list's
 *  own), and the short ones of a columns file. */
export const ROLE_WORDS: Record<string, PlanRole> = {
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

/** Does a paste hold more than one cell? (One cell copied from Excel ends with a line break: it is a name typed.) */
export const isMany = (text: string): boolean => /[\t\n]/.test(text.replace(/\r/g, "").replace(/\n+$/, ""));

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

/** A parameter's values are numbers (a list, ranges, `log a:b`): words there are another table's header or notes. */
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
    const role = asked === "param" && said && values && wordsOnly(values) ? "option" : asked, base = baseOf(role);
    if (values && ((role === "param" && !numbers(values)) || (role === "mc_seed" && !readSeeds(values)?.length)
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
