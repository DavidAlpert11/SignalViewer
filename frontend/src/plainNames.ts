/* GEN (owner, 2026-12-25: "generic recordings, not only in ArduPilot's shape"): a name written another way, read as the plain
   one - truthLat as truth_lat, Rollwinkel_Soll_deg as roll_setpoint_deg, a Hebrew name by its words. One step before the one
   recogniser (objectDetect.ts, desired.ts, found.ts), asked only where the name as it is written says nothing. The server's
   twin is backend/svcore/plain_names.py; the words: object_names.json; shared vectors: tests/data/plain_name_cases.json. */
import NAMES from "../../backend/svcore/object_names.json";

const WORDS = NAMES.plain_words as Record<string, string>;
const RESPONSE = new Set(NAMES.response_words);
const COMMAND = new Set([...NAMES.command_words, "c"]);
const FLAT_GROUPS = new Set(NAMES.flat_groups);
/** camel case cut into words (no look-behind in the pattern: an older WebKit window cannot read one) */
const camel = (s: string) => s.replace(/([a-z])(?=[A-Z])/g, "$1 ").replace(/([0-9])(?=[A-Z][a-z])/g, "$1 ").replace(/([A-Z])(?=[A-Z][a-z]{2})/g, "$1 ").split(" ").filter(Boolean);
const UNIT = /\s*[[(][^[\]()]*[\])]\s*$/;
const INDEX = /^\s*\[\d*\]\s*$/;

// most names say nothing else in plain words: told at once, or 5,000 of them are half a second
const CAMEL_IN = /[a-z][A-Z]|[0-9][A-Z][a-z]|[A-Z]{2}[a-z]{2}|[^\x00-\x7f]/;          // eslint-disable-line no-control-regex
const WORD_IN = new RegExp(Object.keys(WORDS).filter((w) => /^[a-z]+$/.test(w)).join("|"), "i");
/** Can a name read otherwise in plain words at all (but for its separators)? */
export const otherwise = (name: string) => CAMEL_IN.test(name) || WORD_IN.test(name);

/** the plain word, where it ends in the name as written, what stood before it */
interface Token { w: string; end: number; before: string }

const kept = new Map<string, Token[]>();
/** The words of a name: cut at . / _ - and blanks and in camel case, each by the table; a unit in brackets is left out. */
export function tokens(name: string): Token[] {
  const old = kept.get(name);
  if (old) return old;
  const m = UNIT.exec(name);
  const end = m && !INDEX.test(m[0]) ? m.index : name.length;
  const cut: Token[] = [];
  let i = 0;
  for (const part of name.slice(0, end).split(/([./_\- ])/)) {
    if (/^[./_\- ]$/.test(part)) { i += 1; continue; }
    let at = i;
    camel(part).forEach((w, k) => {
      const from = at;
      at += w.length;
      cut.push({ w, end: at, before: from === 0 ? "" : k || !"./".includes(name[from - 1]) ? "_" : "." });
    });
    i += part.length;
  }
  const out: Token[] = [];
  for (let k = 0; k < cut.length; k++) {
    const two = k + 1 < cut.length && cut[k + 1].before === "_" ? `${cut[k].w}_${cut[k + 1].w}`.toLowerCase() : "";
    if (two && Object.hasOwn(WORDS, two)) { out.push({ w: WORDS[two], end: cut[k + 1].end, before: cut[k].before }); k++; continue; }
    const low = cut[k].w.toLowerCase();
    out.push({ ...cut[k], w: Object.hasOwn(WORDS, low) ? WORDS[low] : cut[k].w });
  }
  if (kept.size > 20000) kept.clear();
  kept.set(name, out);
  return out;
}

/** The name in plain words: "truthVelN" -> "truth_Vel_N"; as it is written when there is nothing to change. */
export function plain(name: string): string {
  const m = UNIT.exec(name);
  return tokens(name).map((t) => t.before + t.w).join("") + (m && !INDEX.test(m[0]) ? m[0] : "");
}

/** A prefix of the plain name, as it is written in the name itself. */
export function asWritten(name: string, prefix: string): string {
  let got = "";
  for (const t of tokens(name)) {
    got += t.before + t.w;
    if (got === prefix) return name.slice(0, t.end);
    if (got.length > prefix.length) break;
  }
  return prefix;
}

/** What is commanded or answers, without the word that says which; whether that word was a command's. */
export function pairKey(name: string): { key: string; cmd: boolean } {
  const tk = tokens(name).map((t) => ({ w: t.w.toLowerCase(), b: t.before }));
  let leaf = 0;
  for (let i = tk.length - 1; i >= 0; i--) if (tk[i].b === "." || i === 0) { leaf = i; break; }
  const say = (xs: { w: string; b: string }[]) => xs.map((x) => x.b + x.w).join("");
  if (tk.length - leaf < 2) return { key: say(tk), cmd: false };
  for (const [words, cmd] of [[COMMAND, true], [RESPONSE, false]] as const) {
    for (let k = tk.length - 1; k >= leaf; k--) {
      if (!words.has(tk[k].w) || (tk[k].w === "c" && k !== tk.length - 1)) continue;
      const rest = [...tk.slice(0, k), ...(k + 1 < tk.length ? [{ w: tk[k + 1].w, b: tk[k].b }, ...tk.slice(k + 2)] : [])];
      return { key: say(rest), cmd };
    }
  }
  return { key: say(tk), cmd: false };
}

/** (command, answer) of one file's names that the plain rules (desired.ts actualNames) did not pair. One answer only - of
 *  several, the one that calls itself an answer; a bare `_c` is a command only where two of a group have it. */
export function morePairs(names: string[], used: Set<string>): [string, string][] {
  const whole = oneSource(names);
  const answers = new Map<string, string[]>(), asks: [string, string][] = [];
  for (const n of names) {
    if (used.has(n)) continue;
    const { key, cmd } = pairKey(whole.get(n) ?? n);
    if (cmd) asks.push([n, key]); else answers.set(key, [...(answers.get(key) ?? []), n]);
  }
  const says = new RegExp([...RESPONSE].sort().join("|"));
  const out: [string, string][] = [];
  for (const [n, key] of asks) {
    let got = answers.get(key) ?? [];
    if (got.length > 1) got = got.filter((x) => says.test(plain(x).toLowerCase()));
    if (got.length === 1) out.push([n, got[0]]);
  }
  const head = (n: string) => n.slice(0, Math.max(0, n.lastIndexOf(".")));
  const short = out.filter(([c]) => tokens(c).at(-1)!.w.toLowerCase() === "c");
  return out.filter((q) => !short.includes(q) || short.filter((x) => head(x[0]) === head(q[0])).length > 1);
}

/** The parts of one source sent in several frames (a CAN message of eight bytes, a log's message of a few fields): phys,
 *  phys_1, phys_2 - the first is there and no field is twice in them - read as phys. {name: the name in its source} */
export function oneSource(names: string[]): Map<string, string> {
  const by = new Map<string, Map<string, string>>(), heads = new Set(names.map((n) => n.slice(0, Math.max(0, n.indexOf(".")))));
  const base = (g: string) => /^(.*\p{L})_?\d+$/u.exec(g)?.[1] ?? "";
  const asked = new Set([...heads].filter((g) => heads.has(base(g))).flatMap((g) => [g, base(g)]));
  if (!asked.size) return new Map();
  for (const n of names) {
    const i = n.indexOf(".");
    if (i > 0 && asked.has(n.slice(0, i))) { const g = by.get(n.slice(0, i)) ?? new Map<string, string>(); g.set(n.slice(i + 1), n); by.set(n.slice(0, i), g); }
  }
  const more = new Map<string, string[]>(), out = new Map<string, string>();
  for (const g of by.keys()) {
    const m = /^(.*[\p{L}])_?(\d+)$/u.exec(g);
    if (m && by.has(m[1])) more.set(m[1], [...(more.get(m[1]) ?? []), g]);
  }
  for (const [base, gs] of more) {
    const fields = [base, ...gs].flatMap((g) => [...by.get(g)!.keys()].map((f) => f.toLowerCase()));
    if (fields.length !== new Set(fields).size) continue;
    for (const g of gs) for (const [f, n] of by.get(g)!) out.set(n, `${base}.${f}`);
  }
  return out;
}

/** The group words and the leaf of a name in plain words: a first word that is a stage or a sensor stands for a group. */
export function splitPlain(name: string): { group: string[]; leaf: string } {
  const segs = plain(name.replace(/ \[[^\]]*\]$/, "")).split(/[./]/).filter(Boolean).map((s) => s.toLowerCase());
  const group = segs.slice(0, -1), leaf = segs.at(-1) ?? "", tk = leaf.split("_");
  return !group.length && tk.length > 1 && FLAT_GROUPS.has(tk[0]) ? { group: [tk[0]], leaf: tk.slice(1).join("_") } : { group, leaf };
}
