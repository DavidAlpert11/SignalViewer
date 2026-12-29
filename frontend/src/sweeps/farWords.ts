/* RMT-1: why something about another computer was refused, in the page's language: the server's code (X-Sweeps-Code) with what the words need.
   A reason the page does not know is said as the server said it. */
import type { TFn, TKey } from "../i18n";

/** An address is to be copied: as it is. The rest does not turn the sentence it stands in. */
const vars = (values: Record<string, unknown>) =>
  Object.fromEntries(Object.entries(values).map(([k, x]) => [k, k === "ssh" ? String(x) : `\u2068${String(x ?? "")}\u2069`]));

export function codeWords(t: TFn, code: string, values: Record<string, unknown>, text: string): string {
  const key = `farNo_${code}` as TKey, said = t(key, vars(values));
  return said === key ? text : said;
}
export function okWords(t: TFn, step: string, values: Record<string, unknown>): string { return t(`farOk_${step}` as TKey, vars(values)); }

/** An error of a request (api.ts): not started there (`why` says what stood in the way), not added, not taken back. */
export function refusedWords(t: TFn, e: Error & { code?: string; values?: Record<string, unknown> }): string {
  if (!e.code) return e.message;
  const v = e.values ?? {};
  if (e.code === "refused") return codeWords(t, "refused", { ...v, said: "" }, "").replace("\u2068\u2069", "").trim() + " " + codeWords(t, String(v.why ?? ""), v, String(v.said ?? ""));
  return codeWords(t, e.code, v, e.message);
}
