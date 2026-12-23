/* The page's words for what the server's readers and checks say (helpApi.ts `Said`): by code, in the page's language. A
   code with no words here shows the server's English - never nothing. Keys: `hx_<code>` in i18n/sweepsHelp.ts. */
import type { TKey } from "../i18n";
import type { Said } from "./helpApi";

type T = (k: TKey, vars?: Record<string, string | number>) => string;

export function saidText(t: T, s: Said, words: ReadonlySet<string>): string {
  const key = `hx_${s.code}`;
  if (!words.has(key)) return s.text ?? s.code;
  const args = Object.fromEntries(Object.entries(s.args ?? {}).map(([k, v]) => [k, Array.isArray(v) ? v.join(", ") : typeof v === "number" ? v : String(v ?? "")]));
  return t(key as TKey, args);
}
