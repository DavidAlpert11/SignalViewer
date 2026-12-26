/* What is drawn is not what is kept. A string of the app is plain: it may become a signal's name, a plot's title, a line of a report,
   a file. In Hebrew the names and the numbers in it need the bidi isolates (held.ts) to be read right: the form with them is kept
   here beside the plain one, and is taken only when an element is made (jsx/jsx-runtime.ts). */
import { held, unheld } from "./held";

const MOST = 8000;                                       // (the older half goes: a line is drawn right after it was made)
const forms = new Map<string, string>();

/** `text` is drawn as `shown`. Returns the plain text. */
export function drawnAs(text: string, shown: string): string {
  if (text === shown) return text;
  if (forms.size >= MOST) for (const k of [...forms.keys()].slice(0, MOST / 2)) forms.delete(k);
  forms.set(text, shown);
  return text;
}
const HE = /[\u0590-\u05ff]/, MARK = /[\u2066-\u2068]/;
const FILE = /(?:^|(?<=[\s,;:()"]))[\w\u0590-\u05ff.-]*[\w\u0590-\u05ff]\.(?:csv|bin|log|txt|mat|h5|hdf5|parquet|mcap|ulg|tlog|json|asc|blf|mf4|pcap|xlsx|yaml|ipynb|html|svsession)(?![\w.])/g;

/** The text as it is drawn on the screen (a Hebrew one: a line nobody said the form of has its files' names held). */
export function drawn(s: string): string {
  const own = forms.get(s);
  if (own !== undefined) return own;
  return s.length < 2000 && HE.test(s) && !MARK.test(s) && s.includes(".") ? s.replace(FILE, (m) => held(m)) : s;
}

let hebrew = false;
/** The page's language, told by whoever sets it: in another one an element is made as it is. */
export const drawInHebrew = (on: boolean): void => { hebrew = on; };
const TIPS = ["title", "aria-label", "placeholder", "alt", "label"];
const RAW = new Set(["style", "script", "code", "pre", "textarea"]);

export function drawnProps(type: string, props: Record<string, unknown>): Record<string, unknown> {
  if (!hebrew || RAW.has(type)) return props;
  let out = props;
  const put = (k: string, v: unknown) => { if (out === props) out = { ...props }; out[k] = v; };
  for (const k of TIPS) { const v = props[k]; if (typeof v === "string") { const d = drawn(v); if (d !== v) put(k, d); } }
  const c = props.children;
  if (typeof c === "string") { const d = drawn(c); if (d !== c) put("children", d); }
  else if (Array.isArray(c) && c.some((x) => typeof x === "string" && drawn(x) !== x)) put("children", c.map((x) => (typeof x === "string" ? drawn(x) : x)));
  return out;
}

/** A thing on its way out of the screen (a file, the server, the clipboard): its texts plain. A signal's id is what the file says. */
export function kept<T>(x: T): T {
  if (typeof x === "string") return (MARK.test(x) && !/^(?:derived|[0-9a-f]{8})\//.test(x) ? unheld(x) : x) as T;
  if (Array.isArray(x)) { let same = true; const y = x.map((v) => { const k = kept(v); if (k !== v) same = false; return k; }); return (same ? x : y) as T; }
  if (x && typeof x === "object" && Object.getPrototypeOf(x) === Object.prototype) {
    let out: Record<string, unknown> | null = null;
    for (const [k, v] of Object.entries(x)) { const q = kept(v); if (q !== v) { out ??= { ...x as Record<string, unknown> }; out[k] = q; } }
    return (out ?? x) as T;
  }
  return x;
}
/** Text the person selected and copied from the screen: without the marks it was drawn with. */
export function copyPlain(e: ClipboardEvent): void {
  const s = document.getSelection(), text = s?.toString() ?? "";
  if (!s || !e.clipboardData || !/[\u2066-\u2069]/.test(text)) return;
  const box = document.createElement("div");
  for (let i = 0; i < s.rangeCount; i++) box.append(s.getRangeAt(i).cloneContents());
  e.clipboardData.setData("text/plain", unheld(text));
  e.clipboardData.setData("text/html", unheld(box.innerHTML));
  e.preventDefault();
}
