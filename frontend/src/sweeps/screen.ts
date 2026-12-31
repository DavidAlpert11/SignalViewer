/* What Results and Data have open now, by table: looking only - nothing is saved, no Undo step. */
import { create } from "zustand";

/** The one place under Results' answer: the picture, or what was opened instead of it. */
export type Panel = "picture" | "list" | "recordings" | "why" | "goals" | "choices" | "split" | "journal" | "record" | "differ";
interface Screen {
  panel: Panel;
  /** the line whose evidence the picture draws: "assume:payload", "prefer:gain", "asked" (*What if…?*) */
  line: string;
  /** the runs to record next, as the ticks or the chosen one said them */
  record: { sets: Record<string, string | number>[]; many: "worst" | "all" } | null;
  /** Data: the plot's tools in a row, the groups at the side */
  tools: boolean; groups: boolean;
  /** the tables with every column of theirs, and the ways to choose them */
  every: boolean;
  /** what was checked: "all" of it, only the rounds (the "strip"), closed; missing: by what there is to say */
  checked?: "all" | "strip" | "closed";
  /** *+ Table…* was pressed in *More*: the strip opens and asks for the file at once */
  add?: boolean;
  /** *Choose one…* is open - and the combination it was asked for (*Choose this* on it) */
  choosing: boolean; want?: Record<string, string | number> | null;
  /** where each combination was measured in one scenario: the one the list and the picture are kept to */
  at?: string | null;
  /** the page for the boss as it was saved last: when, and what it told */
  page?: { time: string; key: string; recorded: number };
  /** *Why are they different?*: the two combinations asked about, or a kept answer by its id */
  differ?: { sets?: Record<string, string | number>[]; id?: string } | null;
  /** the input the picture goes along, when it is not the server's first */
  along?: string;
}
const FIRST: Screen = { panel: "picture", line: "", record: null, tools: false, groups: false, every: false, choosing: false };
const useScreens = create<{ at: Record<string, Screen> }>(() => ({ at: {} }));

/** The strip's *Details*, as they were left - also when the table under them is another (one taken out). */
export const useStripDetails = create<{ open: boolean }>(() => ({ open: false }));

export const useScreen = (id: string): Screen => useScreens((s) => s.at[id] ?? FIRST);
export const setScreen = (id: string, p: Partial<Screen>): void => useScreens.setState((s) => ({ at: { ...s.at, [id]: { ...(s.at[id] ?? FIRST), ...p } } }));
