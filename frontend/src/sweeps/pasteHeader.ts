/* *Paste a header line*: the columns of a results file that is not there yet, from its first line, each with a guessed role.
   The same for names pasted or typed into the table's empty row (PlanColumns) or the box of *How do you want to begin?*
   (BeginWays), and for the header of a results file chosen there. */
import { prompt } from "../components/Overlays";
import { marked } from "../i18n/drawn";
import { pickPath } from "../store";
import type { TFn } from "../i18n";
import { studyApi } from "./studyApi";
import { notify, notifyError } from "./notify";
import { headerLine, namesTyped, pasteColumns } from "./pasteColumns";
import { addColumns, addInput, columnNames, headerNames, type PlanRole } from "./setup";
import { editStudy, useStudyPanel } from "./studyStore";

/** The names added as columns (those there already keep what they are), their kinds guessed; how many came. */
export async function addHeader(t: TFn, header: string[]): Promise<void> {
  try {
    const { roles } = await studyApi.fromHeader(header);
    const were = columnNames(useStudyPanel.getState().study!).length;
    editStudy((x) => addColumns(x, Object.fromEntries(header.map((n) => [n, ({ param: "param", hold: "hold", output: "output", mc_seed: "mc_seed" } as Record<string, PlanRole>)[roles[n]] ?? "ignore"]))));
    const came = columnNames(useStudyPanel.getState().study!).length - were;
    notify(came ? t("plAdded", { n: String(came) }) : t("plAddedNone"));
  } catch (e) { notifyError(e); }
}

export async function pasteHeader(t: TFn): Promise<void> {
  const line = await prompt(t("plPasteTitle"), t("plPasteLabel"), "");
  const header = line ? headerNames(line) : [];
  if (header.length) await addHeader(t, header);
}

/** Many cells at once, pasted or typed: a header line is a column per name, anything else a line per column. */
export function addCells(t: TFn, text: string): void {
  const header = headerLine(text);
  if (header) { void addHeader(t, header); return; }
  let got = { taken: 0, bad: [] as number[] };
  editStudy((x) => { const p = pasteColumns(x, text); got = p; return p.study; });
  if (got.bad.length) notify(t("plPastedBad", { n: String(got.taken), l: got.bad.join(", ") }), "error", 12000);
  else notify(t("plPasted", { n: String(got.taken) }));
}

/** The names typed in the box of *How do you want to begin?*: names alone, over any lines, are a header; else as pasted.
 *  One name is no header (its guess would always be a result): as typed in the table's empty row, a parameter to ask about. */
export function addTyped(t: TFn, text: string): void {
  const names = namesTyped(text);
  if (names?.length === 1) editStudy((x) => addInput(x, names[0]));
  else if (names) void addHeader(t, names);
  else addCells(t, text);
}

/** A CSV or an Excel file the program wrote: its header becomes the columns; its rows are not joined. */
export async function fromResultsFile(t: TFn): Promise<void> {
  const path = await pickPath({ mode: "open", title: t("bgFile"), exts: [".csv", ".tsv", ".txt", ".xlsx", ".xls"] });
  if (!path) return;
  try {
    const { names } = await studyApi.fileHeader(path);
    if (names.length) await addHeader(t, names);
    else notify(t("bgFileNoNames", { f: marked`\u2066${path.split(/[\\/]/).pop() ?? path}\u2069` }), "error", 12000);
  } catch (e) { notifyError(e); }
}
