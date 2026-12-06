/* The studies open when the app last ran, opened again - the area's start page offer, a reload of the window, and
   (TR8) a report with [[sweep]] shown before the area was visited. reopenLast itself runs once per start. */
import { translate } from "../i18n";
import { useApp } from "../store";
import { notify } from "./notify";
import { useSweeps } from "./state";

export async function reopenLastStudies(): Promise<void> {
  const lang = useApp.getState().lang;
  const failed = await useSweeps.getState().reopenLast();
  for (const f of failed) notify(f.why === "damaged" ? translate(lang, "swAutosaveDamaged", { path: f.name })
    : translate(lang, "swReopenFailed", { name: f.name, why: f.why }), "error", 15000);
}
