/* *Paste a header line*: the columns of a results file that is not there yet, from its first line, each with a guessed role.
   The same for names pasted or typed into the table's empty row (PlanColumns). */
import { prompt } from "../components/Overlays";
import type { TFn } from "../i18n";
import { studyApi } from "./studyApi";
import { notify, notifyError } from "./notify";
import { addColumns, columnNames, headerNames, type PlanRole } from "./setup";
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
