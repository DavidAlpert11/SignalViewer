/* Hebrew text with Latin names, file names and numbers inside it: each is held in its own direction by the Unicode isolates, or
   the bidi algorithm joins it to its neighbours ("ניסוי_3.csv" beside "230 ש׳" was read 230.3). One place decides how; translate()
   passes every {var} of a Hebrew sentence through it, so a sentence needs nothing of its own. */
const HE = /[\u0590-\u05ff]/, LATIN = /[A-Za-z]/, FILE = /[\w\u0590-\u05ff)\]]\.[A-Za-z][A-Za-z0-9]{0,6}$/, HELD = /^[\u2066-\u2068][\s\S]*\u2069$/;

/** A name or a value inside Hebrew text. A file's name reads from left to right, its extension last, as in every file manager;
 *  anything else goes by its own first letter. A plain number, or words that are only Hebrew, need nothing. */
export function held(s: string): string {
  if (!s || HELD.test(s)) return s;
  if (FILE.test(s) && !/\s{2,}|\n/.test(s)) return `\u2066${s}\u2069`;
  if (/^[-\u2212]\d/.test(s) && !HE.test(s)) return `\u2066${s}\u2069`;
  return LATIN.test(s) || (HE.test(s) && /[\d_./]/.test(s)) ? `\u2068${s}\u2069` : s;
}
/** The text with no isolates in it: for a file's name, a comparison, drawing that knows no direction. */
export const unheld = (s: string): string => s.replace(/[\u2066-\u2069]/g, "");
