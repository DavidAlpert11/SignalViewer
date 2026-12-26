/* *Paste a header line*: the columns of a results file that is not there yet, from its first line, each with a guessed role. */
import { prompt } from "../components/Overlays";
import type { TFn } from "../i18n";
import { studyApi } from "./studyApi";
import { notifyError } from "./notify";
import { addColumns, headerNames, type PlanRole } from "./setup";
import { editStudy } from "./studyStore";

export async function pasteHeader(t: TFn): Promise<void> {
  const line = await prompt(t("plPasteTitle"), t("plPasteLabel"), "");
  const header = line ? headerNames(line) : [];
  if (!header.length) return;
  try {
    const { roles } = await studyApi.fromHeader(header);
    editStudy((x) => addColumns(x, Object.fromEntries(header.map((n) => [n, ({ param: "param", hold: "hold", output: "output", mc_seed: "mc_seed" } as Record<string, PlanRole>)[roles[n]] ?? "ignore"]))));
  } catch (e) { notifyError(e); }
}
