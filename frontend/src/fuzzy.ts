/**
 * Smart search (S-02). Every query word must match the text in one of three ways,
 * best first:
 *   1. substring                 "temp"   -> Temperature   (bonus at a word start)
 *   2. letters in order          "spd"    -> Speed, "eng rpm" -> Engine_RPM
 *   3. one typo (words >= 4)     "sepeed" -> Speed, "temprature" -> Temperature
 * Returns a score (higher = better) or null when it does not match.
 */
const SEP = /[\s._\-/:()[\]·,]+/;

function damerau1(a: string, b: string): boolean {
  // true when edit distance (with transposition) <= 1
  if (a === b) return true;
  const la = a.length, lb = b.length;
  if (Math.abs(la - lb) > 1) return false;
  let i = 0;
  while (i < la && i < lb && a[i] === b[i]) i++;
  if (la === lb) {
    if (a.slice(i + 1) === b.slice(i + 1)) return true;                      // substitution
    return i + 1 < la && a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2); // swap
  }
  return la > lb ? a.slice(i + 1) === b.slice(i) : a.slice(i) === b.slice(i + 1); // deletion / insertion
}

function subsequence(text: string, tok: string): number | null {
  let pos = -1, gaps = 0;
  for (const ch of tok) {
    const j = text.indexOf(ch, pos + 1);
    if (j < 0) return null;
    if (pos >= 0) gaps += j - pos - 1;
    pos = j;
  }
  return gaps;
}

/** A text made ready once for many queries (BC2: Ctrl+K ranks thousands of signals on every key typed). */
export interface FuzzyText { text: string; t: string; words: string[] }
export const fuzzyText = (text: string): FuzzyText => { const t = text.toLowerCase(); return { text, t, words: t.split(SEP).filter(Boolean) }; };
/** The query's words, once for many texts. */
export const fuzzyQuery = (query: string): string[] => query.toLowerCase().split(/\s+/).filter(Boolean);

export function fuzzyScore(raw: string | FuzzyText, query: string | string[]): number | null {
  const toks = typeof query === "string" ? fuzzyQuery(query) : query;
  if (!toks.length) return 0;
  const { text, t, words } = typeof raw === "string" ? fuzzyText(raw) : raw;
  let score = 0;
  for (const tok of toks) {
    const i = t.indexOf(tok);
    if (i >= 0) {
      const start = i === 0 || SEP.test(t[i - 1]) || (/[a-z]/.test(text[i] ?? "") && /[A-Z]/.test(text[i] ?? "") );
      score += 100 + (start ? 40 : 0) - Math.min(i, 30) + (tok.length === t.length ? 50 : 0);
      continue;
    }
    if (tok.length >= 2) {
      const g = subsequence(t, tok);
      if (g !== null && g <= tok.length * 3) { score += 50 - Math.min(g, 40); continue; }
    }
    // typo tolerance only for real words: "s123" must not match "s124"
    if (tok.length >= 4 && !/\d/.test(tok) && words.some((w) => damerau1(w, tok) || (w.length > tok.length && damerau1(w.slice(0, tok.length), tok)))) {
      score += 30;
      continue;
    }
    return null;
  }
  return score;
}

/** Filter keeping the original order (lists, trees). */
export const fuzzyMatch = (text: string, q: string) => !q.trim() || fuzzyScore(text, q) !== null;

/** Exact (substring) match for every word. */
export function exactMatch(text: string, q: string): boolean {
  const t = text.toLowerCase();
  return q.toLowerCase().split(/\s+/).filter(Boolean).every((tok) => t.includes(tok));
}

/** Filter and sort best-first (pickers, palette). */
export function fuzzySort<T>(items: T[], text: (t: T) => string, q: string): T[] {
  if (!q.trim()) return items;
  const scored: [T, number][] = [];
  for (const it of items) { const s = fuzzyScore(text(it), q); if (s !== null) scored.push([it, s]); }
  scored.sort((a, b) => b[1] - a[1]);
  return scored.map((x) => x[0]);
}

/** The palette (review R9): best-first, and exact matches first: the approximate matches only when nothing
 *  matches exactly - "roll" lists the Roll signals, not "Open a template or collection" (r..o..l..l). */
export function tieredSort<T>(items: T[], text: (t: T) => string, q: string): T[] {
  const all = fuzzySort(items, text, q);
  if (!q.trim()) return all;
  const exact = all.filter((it) => exactMatch(text(it), q));
  return exact.length ? exact : all;
}
