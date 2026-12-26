/* GEN 8: a step of a run's check opens with the plots that prove its answer; the others are a press away (Tab.fold). */
import type { Tab } from "./store/model";

/** Are only the first plots drawn? A plot of the others that was gone to (a finding, a key) opens them. */
export const isFolded = (tab: Tab): boolean => !!tab.fold && tab.fold < tab.plots.length && tab.active < tab.fold;
/** The tab as its fold shows it: the first plots, in as many rows as they need. */
export const foldedTab = (tab: Tab): Tab => {
  const plots = tab.plots.slice(0, tab.fold), cols = plots.length > 3 ? 2 : 1;
  return { ...tab, plots, cols, rows: Math.ceil(plots.length / cols), rowSizes: undefined, colSizes: undefined };
};
