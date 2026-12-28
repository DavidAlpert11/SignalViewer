/* The words of the parallel plot's page (backend/app/report_assets/sweep_plot.html), in the user's language: one list for
   both ways it is made. {n}, {of} and {name} are filled in by the page. */
import type { TFn } from "../i18n";

export function pageWords(t: TFn): Record<string, string> {
  const n = "{n}", of = "{of}", name = "{name}";
  return {
    "#shown": t("swShown", { n, of }), "#clear": t("swRepClear"), "#hint": t("swRepHtmlHint"), "#colour": t("swColourByThis"), "#resetZoom": t("swResetZoom"),
    "#keep": t("swKeepSel"), "#keepHint": t("swKeepHint"), "#exclude": t("swExcludeSel"), "#excludeHint": t("swExcludeHint"),
    "#back": t("swStepBack"), "#restore": t("swRestore", { n }), "#reverse": t("swReverse"), "#unreverse": t("swUnreverse"),
    "#clearAxis": t("swClearFilter"), "#run": t("swPickedRun"), "#log": t("swPgLog"), "#linear": t("swPgLinear"), "#noLog": t("swPgNoLog"),
    "#axisMenu": t("swPgAxis", { name }), "#left": t("swPgLeft"), "#right": t("swPgRight"), "#csv": t("swPgCsv"), "#csvHint": t("swPgCsvHint"),
    "#link": t("swPgLink"), "#linkHint": t("swPgLinkHint"), "#linkDone": t("swPgLinkDone"), "#linkBar": t("swPgLinkBar"),
    "#table": t("swPgTable"), "#rows": t("swPgRows", { n, of }), "#more": t("swPgMore", { n }), "#sampled": t("swPgSampled", { n, of }),
  };
}
