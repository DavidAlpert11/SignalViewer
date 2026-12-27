/* A column by its name in an expression (a limit, a goal, a formula): a plain name stands as it is; any other - a space, a unit in
   brackets, a dot, a `#`, a word of the formulas - as col("miss distance [m]"), which the server's formulas read. Nothing else puts a
   name into an expression or takes it out; the same as svcore/formula.py ref / column_of / limit_of / rename_names. Pure functions. */

const WORDS = new Set(["pi", "e", "nan", "inf", "True", "False", "None", "and", "as", "assert", "async", "await", "break", "class", "continue", "def", "del", "elif", "else", "except",
  "finally", "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try", "while", "with", "yield"]);
const PLAIN = /^[\p{L}_][\p{L}\p{M}\p{N}_]*$/u;
const COL = String.raw`\bcol\(\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\s*\)`;
const TOKEN = new RegExp(String.raw`${COL}|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|((?<![\p{L}\p{M}\p{N}_.])[\p{L}_][\p{L}\p{M}\p{N}_]*(?!\s*\())`, "gu");
const ONE = new RegExp(`^\\s*${COL}\\s*$`);
const NUM = String.raw`[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?`;
export type Op = ">=" | "<=" | "==" | "!=" | ">" | "<";
const OP = "(>=|<=|==|!=|>|<)";
const TURNED: Record<Op, Op> = { ">=": "<=", "<=": ">=", ">": "<", "<": ">", "==": "==", "!=": "!=" };

export const plainName = (c: string): boolean => PLAIN.test(c) && !WORDS.has(c) && !/^__|__$/.test(c) && c.normalize("NFKC") === c;
export const ref = (c: string): string => (plainName(c) ? c : `col(${JSON.stringify(c)})`);
/** What a quoted name says ("..." as JSON writes it, '...' as Python does). */
const unquote = (q: string): string => q.slice(1, -1).replace(/\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)/g, (_m, x: string) => (x.length > 1 ? String.fromCharCode(parseInt(x.slice(1), 16)) : ({ n: "\n", t: "\t", r: "\r" } as Record<string, string>)[x] ?? x));

/** The column an expression is, when it is one column and nothing else; null: a formula, a number, nothing. */
export function columnOf(expr: string): string | null {
  const x = expr.trim(), m = ONE.exec(x);
  return m ? unquote(m[1]) : plainName(x) ? x : null;
}

const strip = (s: string): string => s.trim().replace(/^\(((?:[^()"']|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\((?:[^()"']|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')*\))*)\)$/, "$1").trim();
/** `miss distance [m]` before an operator, as a person writes it and a file of before has it: a name, not a formula. */
const typed = (s: string): string | null => {
  const x = s.trim();
  return /["']|\bcol\(|[-+*/%^(,]\s*$|^\s*[)*/%^,]|(?<![\p{L}\p{N}_])(?:and|or|not|in|if|else)(?![\p{L}\p{N}_])|[\p{L}\p{N}_]\(|__|[<>=!]/u.test(x) || (x.match(/\(/g)?.length ?? 0) !== (x.match(/\)/g)?.length ?? 0)
    || !/[\p{L}\p{N}_)\]]\s+[\p{L}_([]|[#[\]{}$@?]|[\p{L}_]\.[\p{L}_]/u.test(x) ? null : x;
};

/** A limit on one column, also with its sides swapped; null: any other condition. */
export function limitOf(expr: string): { column: string; op: Op; value: number } | null {
  const x = strip(expr);
  let m = new RegExp(`^(.+?)\\s*${OP}\\s*(${NUM})$`, "u").exec(x);
  const name = (s: string) => columnOf(s) ?? typed(s);
  // (the operator may be inside a quoted name: the whole left side must be one column)
  if (m && name(m[1]) === null) { const whole = new RegExp(`^\\s*(${COL})\\s*${OP}\\s*(${NUM})$`).exec(x); m = whole && ([whole[0], whole[1], whole[3], whole[4]] as unknown as RegExpExecArray); }
  if (m) { const c = name(m[1]); return c === null ? null : { column: c, op: m[2] as Op, value: Number(m[3]) }; }
  m = new RegExp(`^(${NUM})\\s*${OP}\\s*(.+)$`, "u").exec(x);
  const c = m && columnOf(m[3]);
  return m && c ? { column: c, op: TURNED[m[2] as Op], value: Number(m[1]) } : null;
}

const eachName = (expr: string, put: (name: string, was: string) => string): string =>
  expr.replace(TOKEN, (was: string, quoted?: string, text?: string, name?: string) => (quoted !== undefined ? put(unquote(quoted), was) : text !== undefined ? was : put(name!, was)));
/** Columns under other names, all at once (a -> b, b -> a swaps). Text in quotes and functions stay. */
export function renameNames(expr: string, names: Record<string, string>): string {
  const keys = Object.keys(names).filter((k) => names[k] !== k);
  if (!keys.length) return expr;
  const m = /["']/.test(expr) ? null : limitOf(expr), said = m && !plainName(m.column) ? `${ref(m.column)} ${m.op} ${m.value}` : expr;
  return eachName(said, (n, was) => (keys.includes(n) ? ref(names[n]) : was));
}
/** The columns an expression names, each once. */
export function namesIn(expr: string): string[] {
  const out = new Set<string>(), m = /["']/.test(expr) ? null : limitOf(expr);
  if (m) return [m.column];
  eachName(expr, (n, was) => { if (was.startsWith("col(") || !WORDS.has(n)) out.add(n); return was; });
  return [...out];
}
/** An expression for a reader: `miss distance [m] < 5`, never col("..."). */
export const readable = (expr: string): string => eachName(expr, (n) => n);
