/* What is drawn is not what is kept. A string of the app is plain: it may become a signal's name, a plot's title, a line of a report,
   a file - and one that came from a person or a file is never changed. In Hebrew the names and the numbers in a line need the bidi
   isolates (held.ts) to be read right: the form with them is kept here beside the plain one, and is taken only when an element is
   made (jsx/jsx-runtime.ts) or a canvas is written on. */
import { held, unheld } from "./marks";

const MOST = 8000;                                       // (the older half goes: a line is drawn right after it was made)
const forms = new Map<string, string>();                 // a whole line's form
const parts = new Map<string, string>();                 // a name's or a value's form inside a line: alone it is drawn as it is
const put = (to: Map<string, string>, k: string, v: string) => {
  if (to.size >= MOST) for (const x of [...to.keys()].slice(0, MOST / 2)) to.delete(x);
  to.set(k, v);
};
const HE = /[\u0590-\u05ff]/, LATIN = /[A-Za-z]/, MARK = /[\u2066-\u2068]/, LINE = /[\u0590-\u05ff]|\S\s+\S/, WRAP = /^[\u2066-\u2068]\|\u2069$/;

/** `text` is drawn as `shown` (the same: it is known, nothing is added to it). Returns the plain text. */
export function drawnAs(text: string, shown: string): string {
  if (text !== shown || HE.test(text) && LATIN.test(text)) put(forms, text, shown);
  return text;
}
/** A name or a value for a line: `nameIn` goes by its own first letter, `ltrIn` reads from left to right. Plain text; its place in a
 *  line made by translate() or by `marked` is held. */
export const nameIn = (v: unknown): string => partAs(String(v ?? ""), "\u2068");
export const ltrIn = (v: unknown): string => partAs(String(v ?? ""), "\u2066");
function partAs(s: string, open: string): string { if (s) put(parts, s, `${open}${s}\u2069`); return s; }
/** The form a piece has inside a line. */
export const pieceOf = (s: string): string => parts.get(s) ?? forms.get(s) ?? s;

/** A line written with the marks in its template (`${...}` between U+2068 and U+2069): the plain line, its form kept. */
export function marked(texts: TemplateStringsArray, ...values: unknown[]): string {
  if (values.length === 1 && WRAP.test(`${texts[0]}|${texts[1]}`)) {          // one name held whole: its own form, never one more around it
    const v = String(values[0]), f = forms.get(v) ?? v;
    if (v) put(parts, v, isWhole(f) ? f : `${texts[0]}${f}${texts[1]}`);
    return v;
  }
  let plain = "", shown = "";
  texts.forEach((x, i) => {
    plain += unheld(x); shown += x;
    if (i < values.length) { const v = String(values[i]); plain += v; shown += pieceOf(v); }
  });
  if (plain !== shown) { put(parts, plain, shown); if (LINE.test(plain)) put(forms, plain, shown); }
  return plain;
}
/** Is all of it inside one isolate? */
function isWhole(s: string): boolean {
  if (!/^[\u2066-\u2068]/.test(s)) return false;
  let deep = 0;
  for (let i = 0; i < s.length; i++) { if (/[\u2066-\u2068]/.test(s[i])) deep++; else if (s[i] === "\u2069" && --deep === 0) return i === s.length - 1; }
  return false;
}
/** A piece with a form of its own, alone as well as inside a line (a value with a minus or an "e-6", a list in one direction). */
export function pieceAs(plain: string, shown: string): string {
  if (plain !== shown) { put(parts, plain, shown); put(forms, plain, shown); }
  return plain;
}
/** A list in one piece that reads from the right (`rtl`) or from the left, also when it stands alone. */
export function inOneWay(text: string, rtl: boolean): string {
  const f = forms.get(text) ?? text;
  return !text || isWhole(f) ? text : pieceAs(text, `${rtl ? "\u2067" : "\u2066"}${f}\u2069`);
}
/** A sentence cut or changed (its last stop off, its first letter large): the same is done to its form. */
export function changed(s: string, how: (x: string) => string): string {
  const out = how(s), form = forms.get(s);
  if (form !== undefined) { const f = how(form); if (unheld(f) === out) drawnAs(out, f); }
  return out;
}
/** Names said one after another: each held by itself, so a list keeps the line's order. */
export function joined(list: readonly unknown[], by: string): string {
  if (list.length < 2) return list.map(String).join(by);
  const all = list.map(String), plain = all.join(by), shown = all.map(pieceOf).join(by);
  if (plain !== shown) { put(parts, plain, shown); if (LINE.test(plain)) put(forms, plain, shown); }
  return plain;
}
/** A sentence the app itself wrote with marks in it (the server's words, the partings' story): plain, its form kept. */
export const plainOf = (s: string): string => (MARK.test(s) ? drawnAs(unheld(s), s) : s);
/** ... every sentence of an answer; what names a thing (an id, a signal) is not a sentence and stays. */
export function plainWords<T>(x: T, words: ReadonlySet<string>, key = ""): T {
  if (typeof x === "string") return (words.has(key) ? plainOf(x) : x) as T;
  if (Array.isArray(x)) return x.map((v) => plainWords(v, words, key)) as T;
  if (x && typeof x === "object") return Object.fromEntries(Object.entries(x).map(([k, v]) => [k, plainWords(v, words, k)])) as T;
  return x;
}

// in a Hebrew line nobody said the form of (a saved title, two pieces put together): a word that ends in a Latin ending, and each
// run of Latin words with the numbers and signs inside it
const NAMED = /[^\s,;:()"'\u2066-\u2069]*[\u0590-\u05ff][^\s,;:()"'\u2066-\u2069]*\.[A-Za-z][\w.]*/;
// (a sentence that ends is not inside it: "RMS 1.152. 11"; the report's page has the same rule: backend/app/report.py names_ltr)
const UNIT = "m/s²|m/s2|m/s|km/h|km|mm|cm|µm|m|ms|s|rad/s|rad|deg/s|deg|kHz|MHz|Hz|kg|g|kN|N|kW|W|mV|V|mA|A|bar|kPa|Pa|l/min|rpm|kB|MB|ft|kt|NM";
const WORD = "[\\w./\\\\@#%°²³µΩ[\\]-]*", FREE = "(?<![\\w.)\\]\\u0590-\\u05ff])";
const COUNT = "[\\d.,]+[ \u00a0][\u0590-\u05ff]";                                  // "GPS 3 פעמים": the number is the Hebrew word's
const RUN = new RegExp(`${NAMED.source}|${FREE}[-\u2212]?\\d[\\d.,]*[ \u00a0]?(?:${UNIT})(?![\\w/])|(?:${FREE}-?(?:\\.{0,2}[/\\\\])?)?(?:(?<![\\w.])\\d[\\d_.]*)?[A-Za-z]${WORD}(?:(?<![.:])(?:[ _×]+|:)(?!${COUNT})[A-Za-z0-9]${WORD})*`, "g");
const NUM = "(?:\\d{4}-\\d\\d-\\d\\d )?[-\u2212]?\\d(?:[\\d.,:]*\\d)?", END = `(?:[\u2066\u2068]${NUM}\u2069|${NUM})`;
const RANGE = new RegExp(`(?<![\\w.\u2066–-])${END}[ \u00a0\u2060]*–[ \u00a0\u2060]*${END}(?![\\w–]|\u2069)`, "g");
/** "from – to" is one piece, read from left to right, wherever it stands: "50.8 – 55.8", never "55.8 – 50.8". */
export const ranges = (s: string): string => (s.includes("–") ? s.replace(RANGE, "\u2066$&\u2069") : s);
const WORD_END = /[.:·,\s-]+$/;
/** A Hebrew line with its Latin runs held; any other text as it is. */
export function latinHeld(s: string): string {
  if (!HE.test(s) || !LATIN.test(s) || MARK.test(s) || s.length > 4000) return s;
  return s.replace(RUN, (m) => { const tail = WORD_END.exec(m)?.[0] ?? "", body = tail ? m.slice(0, -tail.length) : m; return `${held(body)}${tail}`; });
}
/** The text as it is drawn on the screen or on a canvas. (Outside the Hebrew page a line with no Hebrew letter needs nothing.) */
export function drawn(s: string): string {
  if (!hebrew && !HE.test(s)) return MARK.test(s) ? told(s, s) : s;
  const out = forms.get(s) ?? (hebrew ? latinHeld(s) : s);
  return told(s, hebrew ? ranges(out) : out);
}
/** What was drawn otherwise than it is kept, by its form: what a person copies off the page (undrawn). */
const drew = new Map<string, string>();
function told(s: string, out: string): string { if ((s !== out || MARK.test(s)) && drew.get(out) === undefined) put(drew, out, s); return out; }

const PIECE = /[\u2066-\u2068][^\u2066-\u2069]*(?:[\u2066-\u2068][^\u2066-\u2069]*(?:[\u2066-\u2068][^\u2066-\u2069]*\u2069[^\u2066-\u2069]*)*\u2069[^\u2066-\u2069]*)*\u2069|\u200e(?=[-\u2212]\d)/g;
/** Text taken off the page and put into what is kept (a note, a report, a name): the marks this app drew round a name or a number are taken
 *  off it; one that it did not draw, or that is part of somebody's own name, stays - it is their data. */
export function undrawn(text: string): string {
  if (!/[\u200e\u2066-\u2069]/.test(text)) return text;
  const lines = [...drew];
  // a piece is the app's when a line was drawn with it whose own text has no such piece - and no text of a person's has it
  const mine = (p: string) => { let yes = false; for (const [shown, s] of lines) { if (s.includes(p)) return false; yes ||= shown.includes(p); } return yes; };
  const off = (x: string): string => x.replace(PIECE, (p, at: number) => {
    if (p === "\u200e") return mine(p + (/^[-\u2212][\d.]+/.exec(x.slice(at + 1))?.[0] ?? "")) ? "" : p;
    if (!mine(p)) return p;
    const body = p.slice(1, -1);
    return off(body.includes("e-\u2060") && !lines.some(([, s]) => s.includes("e-\u2060")) ? body.replaceAll("e-\u2060", "e-") : body);
  });
  // a selection that began or ended inside a name has half of its pair
  let out = off(text);
  const open = /[\u2066-\u2068][^\u2066-\u2069]*$/.exec(out);
  if (open && mine(open[0])) out = out.slice(0, open.index) + open[0].slice(1);
  const close = /^[^\u2066-\u2069]*\u2069/.exec(out);
  if (close && mine(close[0])) out = close[0].slice(0, -1) + out.slice(close[0].length);
  return out;
}
/** Pasted into any box of the app: `undrawn`, unless the box reads the clipboard itself (it does the same there). */
export function pastePlain(e: ClipboardEvent): void {
  const at = e.target;
  if (e.defaultPrevented || !(at instanceof HTMLInputElement || at instanceof HTMLTextAreaElement)) return;
  const text = e.clipboardData?.getData("text/plain") ?? "", plain = undrawn(text);
  if (plain === text) return;
  e.preventDefault();
  document.execCommand("insertText", false, at instanceof HTMLInputElement ? plain.replace(/[\r\n]+/g, " ") : plain);        // (the box's own Undo has it)
}

let hebrew = false;
/** The page's language, told by whoever sets it: in another one only a line whose form was said has one. */
export const drawInHebrew = (on: boolean): void => { hebrew = on; };
const TIPS = ["title", "aria-label", "placeholder", "alt", "label"];
const RAW = new Set(["style", "script", "code", "pre", "textarea"]);

const flat = (x: unknown): x is string | number => typeof x === "string" || typeof x === "number";
/** `{a} – {b}`: the pieces of one text, each its own child - a range that runs over them is held too (the text then stands in the first). */
function rangesAcross(c: unknown[]): unknown[] {
  let out = c;
  for (let i = 0; i < c.length; i++) {
    if (!flat(c[i])) continue;
    let e = i;
    while (e + 1 < c.length && flat(c[e + 1])) e++;
    if (e > i) {
      const text = c.slice(i, e + 1).join(""), held = ranges(text);
      if (held !== text) { if (out === c) out = [...c]; for (let k = i; k <= e; k++) out[k] = ""; out[i] = told(text, held); }
    }
    i = e;
  }
  return out;
}

/** The props of an element (`type` null: of a fragment) as they are drawn. */
export function drawnProps(type: string | null, props: Record<string, unknown>): Record<string, unknown> {
  // an <option> with no value of its own takes its text for one
  if (type !== null && (RAW.has(type) || type === "option" && props.value === undefined)) return props;
  let out = props;
  const set = (k: string, v: unknown) => { if (out === props) out = { ...props }; out[k] = v; };
  if (type !== null) for (const k of TIPS) { const v = props[k]; if (typeof v === "string") { const d = drawn(v); if (d !== v) set(k, d); } }
  const c = props.children;
  if (typeof c === "string") { const d = drawn(c); if (d !== c) set("children", d); }
  else if (Array.isArray(c) && c.some((x) => typeof x === "string")) {
    let out2: unknown[] = c.map((x) => (typeof x === "string" ? drawn(x) : x));
    if (hebrew) out2 = rangesAcross(out2);
    if (out2.some((x, i) => x !== c[i])) set("children", out2);
  }
  return out;
}
