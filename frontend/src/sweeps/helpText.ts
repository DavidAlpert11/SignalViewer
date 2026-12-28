/* The page's words for what the server's readers, checks and help say (helpApi.ts `Said`): by area and code, in the page's
   language. A code with no words here shows the server's English - never nothing. Keys: `hx_<area>_<code>` in
   i18n/sweepsHelp.ts. Said through <ReadLine> beside a field, or by these where it goes into a line of its own. */
import { roleName } from "./columnRoles";
import { marked } from "../i18n/drawn";
import { dictionaries, type TFn, type TKey } from "../i18n";
import { useApp } from "../store";
import type { Check, FieldHelpAnswer, ReadValues, Said } from "./helpApi";

/** who said it: the values reader, the command reader, the study's checks, an edit refused, what the columns changed do to the final table */
export type Area = "values" | "command" | "check" | "edit" | "loop";

/** Names, numbers and paths inside a Hebrew line keep their own order ("40, 45 ... 80", "../model"). */
const held = (s: string): string => (useApp.getState().lang === "he" && /[^\w\s]|\s/.test(s) && !/[\u0590-\u05ff\u2066-\u2069]/.test(s) ? marked`\u2066${s}\u2069` : s);
const arg = (v: unknown): string | number => (typeof v === "number" ? v : held(Array.isArray(v) ? v.join(", ") : String(v ?? "")));
const word = (key: string): TKey | null => (key in dictionaries.en ? key as TKey : null);

/** What the server said, in the page's language. */
export function saidText(t: TFn, area: Area, s: Said): string {
  const key = word(`hx_${area}_${s.code}`);
  if (!key) return s.text ?? s.code;
  const a = { ...(s.args ?? {}) };
  // why the values of a column cannot be read is itself a code, of the values reader
  if (area === "check" && s.code === "values") a.why = saidText(t, "values", { code: String(a.reading), args: a.reading_args as Said["args"], text: String(a.why) });
  const r = a.reading as ReadValues | undefined;
  if (area === "edit" && s.code === "values" && (r?.error ?? r?.ask)) a.why = saidText(t, "values", (r!.error ?? r!.ask)!);
  return t(key, Object.fromEntries(Object.entries(a).map(([k, v]) => [k, arg(v)])));
}

/** The values as they are shown while typing: `40, 45, 50 ... 80`. */
export function seenValues(r: Pick<ReadValues, "values" | "count" | "last">, most = 3): string {
  const n = r.count ?? r.values.length;
  if (n <= most + 1 && r.values.length >= n) return held(r.values.join(", "));
  return held(`${r.values.slice(0, most).join(", ")} ... ${r.last}`);
}
/** What was understood of the values typed: "9 values: 40, 45, 50 ... 80" (nothing while it asks or cannot read). */
export function readText(t: TFn, r: ReadValues): string {
  if (r.error || r.ask) return "";
  if (r.kind === "open" || r.count === null) return r.text ? t("hxReadAny", { text: held(r.text) }) : "";
  return t(r.count === 1 ? "hxReadOne" : "hxRead", { count: r.count, seen: seenValues(r) });
}

/** The help of a field in the page's language: what goes here, the example, the common mistake. */
export function helpText(t: TFn, a: FieldHelpAnswer): { what: string; example: string; mistake: string } {
  const args = a.args ?? {}, names = /^every (?!scenario$)(.+)$/.exec(String(args.scenarios ?? ""))?.[1];
  const vars = { column: a.column ? held(a.column) : t("hxThisColumn"), scenarios: names ? t("hxEvery", { names: held(names) }) : t("hxEveryScenario") };
  const what = word(`hx_help_${a.code}`), wrong = word(`hx_wrong_${a.code}`);
  return { what: what ? t(what, vars) : a.what, example: exampleText(t, a), mistake: wrong ? t(wrong, vars) : a.mistake };
}
/** An example with words in it: read by its English wording (the same as the server's), written in the page's. */
function exampleText(t: TFn, a: FieldHelpAnswer): string {
  const key = word(`hx_ex_${a.code === "scenario_values" ? "values" : a.code}`);
  if (!key) return held(a.example);
  const names: string[] = [];
  const form = dictionaries.en[key].replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(/\{(\w+)\}/g, (_, k: string) => { names.push(k); return "(.+?)"; });
  const got = new RegExp(`^${form}$`).exec(a.example);
  return got ? t(key, Object.fromEntries(names.map((k, i) => [k, /^\d+$/.test(got[i + 1]) ? +got[i + 1] : held(got[i + 1])]))) : held(a.example);
}

/** The buttons of a check's fix: a label each, and what is chosen by it. */
export function fixButtons(t: TFn, c: Check): { label: string; choice?: string }[] {
  const a = c.fix?.args ?? {};
  switch (c.fix?.code) {
    case "put_values": return [{ label: t("hxPutValues", { values: held(String(a.values)) }), choice: String(a.values) }];
    case "choose_values": return (a.choices as { text: string; step?: number; count: number }[]).map((x) => ({ label: stepLabel(t, x), choice: x.text }));
    case "choose_kind": return (a.choices as ("param" | "hold")[]).map((k) => ({ label: t(roleName(k).one), choice: k }));
    case "unlink": return [{ label: t("hxUnlink") }];
    case "paste_command": return [{ label: t("hxPaste") }];
    case "add_columns": return [{ label: t("hxAddColumns", { names: held((a.names as string[]).join(", ")) }) }];
    case "put_words": if (c.code === "round_twice") return [{ label: t("hxRoundOut") }];
      return [{ label: t((a.fixes as { words: string }[]).some((f) => f.words) ? "hxPutWords" : "hxAddColumns", { [(a.fixes as { words: string }[]).some((f) => f.words) ? "put" : "names"]: held((a.fixes as { put: string }[]).map((f) => f.put).join(" ")) }) }];
    case "choose_folder": return [{ label: t("hxFolder") }];
    case "test_run": return [{ label: t("hxTest") }];
    default: return [];
  }
}
export const stepLabel = (t: TFn, x: { text: string; step?: number; count: number }): string => (x.step === undefined ? held(x.text) : t("hxStep", { step: x.step, count: x.count }));
