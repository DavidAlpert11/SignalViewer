import { plainOf } from "./i18n/drawn";
/* LK-1: a value with its unit inside a Hebrew sentence ("מתחת ל-85 °C") is drawn scrambled ("85 C°") - the degree
   sign and the space take the sentence's direction. The value and its unit are isolated left to right (U+2066 …
   U+2069), as the sentences the app writes itself already do - a range with its unit ("10 - 90 %") as one. Text with no Hebrew is returned as it is. */
const HEBREW = /[\u0590-\u05ff]/;
// a sign only at the start or after a space: the hyphen of "ל-85" joins the Hebrew word, it is not a minus
const VALUE_UNIT = /(?<![\w\u2066])((?:(?<=^|\s)[-+−])?(?:\d[\d.,]*\s?[-–]\s?)?\d[\d.,]*(?:\s?(?:°\s?[A-Za-z]?|%|[A-Za-zµΩ][A-Za-z0-9/²³·µΩ]*)))(?![\w\u2069])/g;

export function isolateUnits(text: string): string {
  if (!HEBREW.test(text)) return text;
  return plainOf(text.replace(VALUE_UNIT, (m) => (/[^\d.,+\-−]/.test(m) ? "\u2066" + m + "\u2069" : m)));
}
