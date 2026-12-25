import type { RunInfo } from "./api";
import { fileLabel, useApp } from "./store";
import { fuzzySort } from "./fuzzy";
import { nameShown, signalUnit } from "./units";

import { FUNC_NAMES } from "./formulaHelp";

/** Functions understood by the server (backend/svcore/formula.py), from the shared list. */
const FORMULA_FUNCS = FUNC_NAMES;
const CONSTS = new Set(["t", "pi", "e"]);
const LOGIC = new Set(["and", "or", "not"]);      // conditions: Speed > 3 and Alt < 9 (a signal of that very name still wins)

// {any text}  or  a bare name (letters incl. Hebrew, digits, _ . [ ])
const TOKEN = /\{([^}]+)\}|([A-Za-z_\u0590-\u05FF][\w.\u0590-\u05FF[\]]*)/g;

interface Resolved { expr: string; sources: string[]; error?: string; pinned?: number[] }

/** Turn "2*Speed - {run_b.csv:RPM}/95" into "2*v0 - v1/95" + [id of Speed, id of RPM]. */
const PARAM = /param\(\s*"([^"]*)"\s*\)/g;

/** param("NAME") / param("file:NAME") -> the parameter's value from an open flight log (its value at
 *  the end of the log). prefer: files to look in first (e.g. the signals being transformed). */
export function substituteParams(text: string, runs: RunInfo[], lang: (k: string, v?: Record<string, string | number>) => string,
  prefer: string[] = []): { text: string; error?: string } {
  if (!text.includes("param(")) return { text };
  const logs = useApp.getState().logs;
  let error: string | undefined;
  const out = text.replace(PARAM, (whole, raw: string) => {
    if (error) return whole;
    let name = raw.trim(), files = runs.filter((r) => logs[r.id]);
    const i = name.lastIndexOf(":");
    if (i > 0) {
      const f = name.slice(0, i).trim();
      files = files.filter((r) => fileLabel(runs, r.id) === f || r.name === f);
      name = name.slice(i + 1).trim();
      if (!files.length) { error = lang("fxParamNoFile", { name: f }); return whole; }
    }
    if (!files.length) { error = lang("fxParamNoLog"); return whole; }
    const has = files.filter((r) => logs[r.id].params.some((p) => p.name === name));
    const pick = has.filter((r) => prefer.includes(r.id));
    const cands = pick.length ? pick : has;
    if (!cands.length) {
      const all = files.flatMap((r) => logs[r.id].params.map((p) => p.name));
      const guess = fuzzySort(Array.from(new Set(all)), (x) => x, name)[0];
      error = lang("fxParamUnknown", { name }) + (guess ? " " + lang("fxDidYouMean", { name: `param("${guess}")` }) : "");
      return whole;
    }
    const vals = cands.map((r) => logs[r.id].params.find((p) => p.name === name)!.value);
    if (new Set(vals).size > 1) {
      error = lang("fxParamAmbiguous", { name, example: `param("${fileLabel(runs, cands[1].id)}:${name}")` });
      return whole;
    }
    return `(${vals[0]})`;
  });
  return { text: out, error };
}

/** opts (RE1, a report's values): more function names (max, rms...), names that are not signals (the report's
 *  variables), and no error when the text uses no signal ({{ peak * 2 }}). */
interface ResolveOpts { funcs?: readonly string[]; names?: readonly string[]; noSignalOk?: boolean;
  /** a report's values read a name as the server's report does (F31, svcore/naming.py), so one text works in the app
   *  and on the command line: a name with no such signal is tried without the signals' units - Flow for "Flow [l/min]" */
  unitless?: boolean }
const withoutUnit = (name: string) => name.replace(/\s+\[[^\]]*\]$/, "");

export function resolveFormula(textIn: string, runs: RunInfo[], lang: (k: string, v?: Record<string, string | number>) => string,
  opts: ResolveOpts = {}): Resolved {
  const sub = substituteParams(textIn, runs, lang);
  if (sub.error) return { expr: textIn, sources: [], error: sub.error };
  const text = sub.text;
  const sources: string[] = [];
  const pinned = new Set<number>();          // Q91: written {file:name} - kept when made for another file
  const all = runs.flatMap((r) => r.signals.map((s) => ({ s, r })));
  let error: string | undefined;
  const out = text.replace(TOKEN, (whole, braced: string | undefined, bare: string | undefined, offset: number) => {
    if (error) return whole;
    let name = (braced ?? bare ?? "").trim();
    if (bare) {
      if (/[\d.]/.test(text[offset - 1] ?? "")) return whole;                    // 1e3, 2.5E-3, 1_000: a number
      const after = text.slice(offset + whole.length).trimStart();
      if (after.startsWith("(") && (FORMULA_FUNCS.includes(bare) || opts.funcs?.includes(bare))) return whole;     // a function call
      if (CONSTS.has(bare) || opts.names?.includes(bare)) return whole;
      if (LOGIC.has(bare) && !all.some(({ s }) => s.name === bare)) return whole;
    }
    let candidates = all;
    let withFile = false;
    if (braced && name.includes(":")) {                     // {file:signal}
      const i = name.indexOf(":");
      const file = name.slice(0, i).trim(), sig = name.slice(i + 1).trim();
      const inFile = all.filter(({ r }) => r.format !== "derived" && (fileLabel(runs, r.id) === file || r.name === file));
      if (inFile.length) { candidates = inFile; name = sig; withFile = true; }
    }
    let hits = candidates.filter(({ s }) => s.name === name);
    if (!hits.length) hits = candidates.filter(({ s }) => s.name.toLowerCase() === name.toLowerCase());
    if (!hits.length && opts.unitless) hits = candidates.filter(({ s }) => withoutUnit(s.name) === name);
    if (!hits.length && opts.unitless) hits = candidates.filter(({ s }) => withoutUnit(s.name).toLowerCase() === name.toLowerCase());
    // NC2-F: the name as the list shows it ("Speed setpoint", its unit beside it), and as a changed signal reads now
    // ("Shaft [rpm]") - when it means one signal
    if (!hits.length && !opts.unitless) {
      const q = name.toLowerCase(), bare = withoutUnit(name).toLowerCase();
      hits = candidates.filter(({ s }) => nameShown(s).toLowerCase() === q);
      if (!hits.length) hits = candidates.filter(({ s }) => withoutUnit(s.name).toLowerCase() === q || s.stem?.toLowerCase() === q);
      if (!hits.length && bare !== q) hits = candidates.filter(({ s }) => s.name.toLowerCase() === bare);
    }
    if (!hits.length) {
      const guess = fuzzySort(all, ({ s }) => s.name, name)[0];
      // a name with spaces or a unit is only read whole in braces: suggest it the way it can be typed
      error = lang("fxUnknown", { name }) + (guess ? " " + lang("fxDidYouMean", { name: refFor(runs, guess.s.id) }) : "")
        + (name === "if" || name === "else" ? " " + lang("fxNoIf") : "");
      return whole;
    }
    if (hits.length > 1) {
      const files = hits.map(({ r }) => (r.format === "derived" ? "ƒ" : fileLabel(runs, r.id)));
      const other = new Set(hits.map(({ s }) => s.name)).size > 1;      // "Speed" for "Speed [rpm]" and "Speed [km/h]"
      error = other ? lang("fxAmbiguousNames", { name, names: hits.slice(0, 4).map(({ s }) => refFor(runs, s.id)).join(", ") })
        : lang("fxAmbiguous", { name, example: `{${files[1]}:${name}}`, files: files.join(", ") });
      return whole;
    }
    const id = hits[0].s.id;
    let k = sources.indexOf(id);
    if (k < 0) { sources.push(id); k = sources.length - 1; }
    if (withFile) pinned.add(k);
    return `v${k}`;
  });
  if (!error && !sources.length && text.trim() && !opts.noSignalOk) error = lang("fxNoSignal");
  return { expr: out, sources, error, ...(pinned.size ? { pinned: [...pinned].sort((a, b) => a - b) } : {}) };
}

/** Word being typed at the caret (for suggestions). */
export function wordAt(text: string, caret: number): { start: number; word: string } {
  let i = caret;
  while (i > 0 && /[\w.\u0590-\u05FF[\]{:]/.test(text[i - 1])) i--;
  return { start: i, word: text.slice(i, caret) };
}

/** How a signal is written in a formula: bare when that is unambiguous and simple, else {file:name}. */
export function refFor(runs: RunInfo[], id: string): string {
  const [rid, ...rest] = id.split("/");
  const name = rest.join("/");
  const same = runs.flatMap((r) => r.signals).filter((s) => s.name === name).length;
  const simple = /^[A-Za-z_\u0590-\u05FF][\w.\u0590-\u05FF[\]]*$/.test(name) && !FORMULA_FUNCS.includes(name) && !CONSTS.has(name);
  if (same <= 1) return simple ? name : `{${name}}`;
  const run = runs.find((r) => r.id === rid);
  return `{${run && run.format !== "derived" ? fileLabel(runs, rid) : "ƒ"}:${name}}`;
}

/** NC2-F: a rate per hour (or per minute) under integ(): the integral runs in seconds - what to divide by, and the unit
 *  it then has ("lb/h" -> 3600, "lb"). */
export function perTime(unit: string | null | undefined): { by: number; unit: string } | null {
  const m = /^(.+)\/(h|hr|min)$/.exec((unit ?? "").trim());
  return m && !m[1].includes("/") ? { by: m[2] === "min" ? 60 : 3600, unit: m[1] } : null;
}
/** `integ(...)` calls of the text not divided yet, each written with its division: integ(Flow) -> integ(Flow)/3600 */
export function dividedInteg(text: string, by: number): string {
  let out = "", i = 0;
  for (let k = text.indexOf("integ(", i); k >= 0; k = text.indexOf("integ(", i)) {
    let depth = 0, j = k + 5;
    for (; j < text.length; j++) { if (text[j] === "(") depth++; else if (text[j] === ")" && !--depth) break; }
    if (j >= text.length) break;
    out += text.slice(i, j + 1) + (/^\s*\//.test(text.slice(j + 1)) ? "" : `/${by}`);
    i = j + 1;
  }
  return out + text.slice(i);
}
/** The inputs of a formula as it reads them: each signal's name and the unit it is shown in - what the formula takes. */
export const inputUnits = (runs: RunInfo[], ids: string[]) => ids.map((id) => {
  const s = runs.flatMap((r) => r.signals).find((x) => x.id === id);
  return { id, name: s ? s.name : id, unit: signalUnit(runs, id), changed: !!s?.transform };
});
