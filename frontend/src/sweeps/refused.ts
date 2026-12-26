/* Why a file could not be opened as a table, in the interface's language: the server's own sentences (backend svcore/sweep/io.py) by what they say. */
import { translate, type Lang, type TKey } from "../i18n";

const KINDS: Record<string, TKey> = { "a PDF document": "rfPdf", "a picture": "rfPicture", "a text document": "rfText", "a program": "rfProgram", "a web page": "rfWeb", "an Excel or a Word file with another name": "rfOffice",
  "text with an Excel name": "rfTextXls", "a program's own file": "rfProgram", "a text": "rfText" };
const PLAIN: [string, TKey][] = [["The file is empty", "rfEmpty"], ["The table has column names but every row is empty", "rfNoRuns"], ["The table has a header line but no rows", "rfNoRuns"]];

export function refusedText(lang: Lang, text: string): string {
  const kind = /This file is not a table: it is (.+?)\. Open a CSV/.exec(text)?.[1];
  if (kind && KINDS[kind]) return translate(lang, "rfNotTable", { kind: translate(lang, KINDS[kind]) });
  const plain = PLAIN.find(([x]) => text.includes(x));
  return plain ? translate(lang, plain[1]) : text;
}
/** The notices about one file go when the next is opened. */
export const FILE_NOTICE = "sweep-file";
