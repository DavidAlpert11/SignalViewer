/* Hebrew text with Latin names, file names and numbers inside it: each is held in its own direction by the Unicode isolates, or
   the bidi algorithm joins it to its neighbours ("ניסוי_3.csv" beside "230 ש׳" was read 230.3). One place decides how; translate()
   passes every {var} of a Hebrew sentence through it, so a sentence needs nothing of its own. */
import { drawnAs } from "./drawn";

export { held, unheld } from "./marks";

/** The units as they are written in Hebrew - the one table. One that is not here is written as it is. */
const UNITS: Record<string, string> = { m: "מ׳", km: "ק״מ", "m/s": "מ׳/שנ׳", "m/s²": "מ׳/שנ׳²", ft: "רגל", "ft/s": "רגל/שנ׳", NM: "מייל ימי", kt: "קשר", s: "ש׳" };
export const unitWord = (unit: string, lang: string): string => (lang === "he" ? UNITS[unit] ?? unit : unit);
/** A number with its unit: in Hebrew one piece, the number (its sign too) from left to right and the unit after it. */
export const quantity = (num: string, unit: string, lang: string): string => {
  const word = unitWord(unit, lang);
  return lang === "he" ? drawnAs(`${num} ${word}`, `\u2067\u2066${num}\u2069 ${word}\u2069`) : `${num} ${unit}`;
};
